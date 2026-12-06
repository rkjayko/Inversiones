"""Informe HTML del portafolio (una sola página, sin dependencias): semana, mes y año; asignación contra objetivo; riesgo; meta; mercado y consejos.
Estructura tomada de los informes de desempeño de Empower, Morningstar y los reportes de asesores: qué cambió, por qué importa y qué hacer después."""
import datetime as dt
import html
import json
from pathlib import Path

import numpy as np
import pandas as pd

import advisor
import config
import data
import entities
import events
import fx_model
import goal
import ledger
import macro_us
import portfolio
import risk
import sentiment
from fmt import money

OUT = Path(__file__).with_name("reports")
H = html.escape
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
M = lambda v: f"COP {v / 1e6:,.1f} M"
PCT = lambda v, d=1: f"{v:+.{d}%}"


# ---------------------------------------------------------------- series estimadas
def _cop(sym: str, fx: pd.Series, idx, usd: bool = True) -> pd.Series:
    s = data.close(sym, "5y")
    s = s * fx.reindex(s.index).ffill() if usd else s
    return s.reindex(idx.union(s.index)).ffill().reindex(idx).bfill()


def estimated_series(pf: dict, A: dict, days: int = 400) -> pd.DataFrame:
    """Valor diario estimado por bloque si hubieras tenido hoy las mismas posiciones durante el periodo (no son tus saldos históricos reales)."""
    idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=days, freq="D")
    fx = data.close("COP=X", "5y"); fxs = fx.reindex(idx.union(fx.index)).ffill().reindex(idx).bfill()
    t = (idx - idx[-1]).days.values / 365.25                    # años relativos a hoy (negativos)
    out = {}
    crypto = pd.Series(0.0, index=idx)
    for sym, h in pf["holdings_usd"].items():
        v = h.get("value_usd")
        if not v:
            continue
        s = _cop(sym, fx, idx)
        val = v * A["fx"] * s / s.iloc[-1]
        if sym.endswith("-USD"):
            crypto += val
        else:
            out["S&P 500 (VOO)"] = val
    out["Cripto"] = crypto
    col = pf["colombia_cop"]
    bc = pd.Series(0.0, index=idx)
    for k, w in (col.get("composicion") or {}).items():
        s = _cop(k, fx, idx, usd=(k == "CIB"))
        bc += col["value"] * w * s / s.iloc[-1]
    out["Bolsa colombiana"] = bc
    if A.get("usdc_cop"):
        out["USDC (dólares)"] = A["usdc_cop"] * fxs / fxs.iloc[-1]
    ces = pf.get("cesantias", {}).get("value", 0)
    if ces:
        rv = pf["cesantias"].get("renta_variable_pct", 0.3)
        v1, v2 = _cop("VOO", fx, idx), _cop("ICOLCAP.CL", fx, idx, usd=False)
        out["Cesantías (estimado)"] = ces * ((1 - rv) * 1.09 ** t + rv * 0.5 * v1 / v1.iloc[-1] + rv * 0.5 * v2 / v2.iloc[-1])
    b = pf.get("bolsillos", {})
    if b:
        out["Bolsillos"] = pd.Series(b["value"] * (1 + b["tasa_ea"] / 100) ** t, index=idx)
    pr = pf.get("prestamos", {})
    if pr:
        out["Préstamos (supuesto)"] = pd.Series(pr["valor_cop"] * (1 + pr.get("rendimiento_supuesto", 0.10)) ** t, index=idx)
    bk = pf.get("bancolombia_ahorro", {})
    if bk:
        out["Ahorro Bancolombia"] = pd.Series(bk["valor_cop"] * (1 + bk.get("tasa_ea", 0.07)) ** t, index=idx)
    if pf.get("caja_compensacion"):
        out["Caja de compensación"] = pd.Series(float(pf["caja_compensacion"]["valor_cop"]), index=idx)
    if pf.get("efectivo_operativo"):
        out["Efectivo del día a día"] = pd.Series(float(pf["efectivo_operativo"]["valor_cop"]), index=idx)
    cd = pf.get("cdt_existente", {})
    if cd:
        out[f"CDT {cd.get('entidad', '')}"] = pd.Series(cd["valor_cop"] * (1 + cd.get("rendimiento_supuesto", 0.13)) ** t, index=idx)
    em = pf.get("ahorro_empresa", {})
    if em:
        out["Ahorro empresa (Protección)"] = pd.Series(em["valor_cop"] * (1 + em.get("rendimiento_supuesto", 0.09)) ** t, index=idx)
    inm = pf.get("inmuebles", {})
    if inm:
        out["Casas (tu dato)"] = pd.Series(inm["valor_cop"] * (1 + inm.get("valorizacion_anual", 0.10)) ** t, index=idx)
    df = pd.DataFrame(out)
    df["Total"] = df.sum(axis=1)
    return df


def period_stats(df: pd.DataFrame, days: int, fx_series: pd.Series, rt: dict) -> dict:
    a, b = df.iloc[-1 - days], df.iloc[-1]
    ch = (b - a)
    contrib = ch / a["Total"]
    fxr = float(fx_series.iloc[-1] / fx_series.iloc[-1 - days] - 1)
    usd_cols = [c for c in ("Cripto", "S&P 500 (VOO)", "USDC (dólares)") if c in df.columns]
    fx_effect = fxr * float(a[usd_cols].sum())
    yrs = days / 365.25
    return {"days": days, "start": df.index[-1 - days], "a": a, "b": b, "ch": ch, "pct": b / a - 1, "contrib": contrib, "fxr": fxr, "fx_effect": fx_effect,
            "cdt": (1 + rt["cdt_360"] / 100) ** yrs - 1, "infl": (1 + rt["inflacion_anual"] / 100) ** yrs - 1}


# ---------------------------------------------------------------- SVG
COLORS = ["#2563eb", "#16a34a", "#d97706", "#7c3aed", "#dc2626", "#0891b2", "#64748b", "#be185d", "#4d7c0f"]


def line_chart(series: dict, w=760, h=250, ylab=lambda v: f"{v:,.0f}", dashed: dict | None = None) -> str:
    allv = [v for s in series.values() for v in s[1]] + [v for s in (dashed or {}).values() for v in s[1]]
    lo, hi = min(allv), max(allv)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    L, R, T, B = 62, 14, 12, 28
    xs0 = min(series[k][0][0] for k in series); xs1 = max(series[k][0][-1] for k in series)
    X = lambda x: L + (x - xs0) / (xs1 - xs0 or 1) * (w - L - R)
    Y = lambda y: T + (1 - (y - lo) / (hi - lo)) * (h - T - B)
    parts = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img">']
    for i in range(5):
        y = lo + (hi - lo) * i / 4
        parts.append(f'<line x1="{L}" y1="{Y(y):.1f}" x2="{w - R}" y2="{Y(y):.1f}" class="grid"/><text x="{L - 6}" y="{Y(y) + 4:.1f}" class="tick" text-anchor="end">{ylab(y)}</text>')
    for j, (name, (xs, ys, lab)) in enumerate(series.items()):
        pts = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in zip(xs, ys))
        parts.append(f'<polyline fill="none" stroke="{COLORS[j % len(COLORS)]}" stroke-width="2.2" points="{pts}"/>')
    for j, (name, (xs, ys, lab, *col)) in enumerate((dashed or {}).items()):
        pts = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in zip(xs, ys))
        parts.append(f'<polyline fill="none" stroke="{col[0] if col else "#94a3b8"}" stroke-dasharray="6 4" stroke-width="1.9" points="{pts}"/>')
    first = list(series.values())[0]
    parts.append(f'<text x="{L}" y="{h - 8}" class="tick">{H(str(first[2][0]))}</text><text x="{w - R}" y="{h - 8}" class="tick" text-anchor="end">{H(str(first[2][-1]))}</text>')
    parts.append("</svg>")
    leg = "".join(f'<span class="lg"><i style="background:{COLORS[j % len(COLORS)]}"></i>{H(n)}</span>' for j, n in enumerate(series)) + "".join(f'<span class="lg"><i style="background:{(v[3] if len(v) > 3 else "#94a3b8")}"></i>{H(n)}</span>' for n, v in (dashed or {}).items())
    return "".join(parts) + f'<div class="legend">{leg}</div>'


def bars(rows: list[tuple[str, float, float | None, str]], maxv: float | None = None, fmt=lambda v: f"{v:.0%}", ref_word: str = "objetivo") -> str:
    """rows: (etiqueta, valor, referencia/objetivo o None, color)."""
    maxv = maxv or max([r[1] for r in rows] + [r[2] or 0 for r in rows] + [0.01])
    out = ['<div class="bars">']
    for lab, v, ref, col in rows:
        out.append(f'<div class="brow"><span class="blab">{H(lab)}</span><span class="btrack"><span class="bfill" style="width:{min(v / maxv, 1) * 100:.1f}%;background:{col}"></span>'
                   + (f'<span class="bref" style="left:{min(ref / maxv, 1) * 100:.1f}%" title="objetivo"></span>' if ref is not None else "")
                   + f'</span><span class="bval">{fmt(v)}' + (f' <small>/ {ref_word} {fmt(ref)}</small>' if ref is not None else "") + '</span></div>')
    out.append("</div>")
    return "".join(out)


def table(head: list[str], rows: list[list[str]], cls="") -> str:
    th = "".join(f"<th>{H(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>'


def pill(txt: str, kind: str) -> str:
    return f'<span class="pill {kind}">{H(txt)}</span>'


def kpi(title: str, value: str, sub: str = "", kind: str = "") -> str:
    return f'<div class="kpi {kind}"><div class="kt">{H(title)}</div><div class="kv">{H(value)}</div><div class="ks">{H(sub)}</div></div>'


def chg(v: float, d=1) -> str:
    return f'<span class="{"up" if v >= 0 else "down"}">{PCT(v, d)}</span>'


# ---------------------------------------------------------------- contenido
def commentary(stat: dict, label: str) -> list[str]:
    c = stat["contrib"].drop("Total").sort_values()
    out = []
    best, worst = c.index[-1], c.index[0]
    out.append(f"En {label} tu patrimonio estimado cambió <b>{M(stat['ch']['Total'])}</b> ({PCT(stat['pct']['Total'], 2)}). "
               f"Lo que más sumó fue <b>{H(best)}</b> ({c.iloc[-1] * 100:+.2f} puntos del patrimonio) y "
               + (f"lo que más restó fue <b>{H(worst)}</b> ({c.iloc[0] * 100:+.2f} puntos)." if c.iloc[0] < 0 else f"lo que menos aportó fue <b>{H(worst)}</b> ({c.iloc[0] * 100:+.2f} puntos)."))
    out.append(f"Referencias en el mismo periodo: un CDT al 13% habría dado {PCT(stat['cdt'], 2)} y la inflación fue de ≈ {PCT(stat['infl'], 2)}. "
               + ("Tu patrimonio estimado le ganó al CDT." if stat["pct"]["Total"] > stat["cdt"] else "El CDT rindió más que tu patrimonio completo (las casas y los préstamos se mueven poco día a día)."))
    out.append(f"El dólar cambió {PCT(stat['fxr'], 1)}: sobre tus activos en dólares eso pesó ≈ <b>{M(stat['fx_effect'])}</b>.")
    return out


def advice_items(A: dict, pf: dict, R: dict, df: pd.DataFrame, rt: dict, usd: dict, sigs: dict) -> dict:
    tot_wealth = float(df["Total"].iloc[-1])
    todo, watch, avoid, tips = [], [], [], []
    # --- qué hacer (aporte)
    pretty = lambda k: "CDT a 360 días" if k == "cdt_360" else "Bolsillo (acumulando)" if k.startswith("bolsillo") else k
    parts = [f"{pretty(k)}: <b>{M(v)}</b>" for k, v in sorted(A["per_asset"].items(), key=lambda kv: -kv[1]) if v > 1000]
    todo.append(("Invertir el aporte de este mes", f"Aporte total {M(A['budget'])}" + (f" (COP {A['monthly'] / 1e6:,.1f} M del mes + tramo de USDC {M(A['tranche'])})" if A.get("tranche") else "") + ": " + "; ".join(parts) + ".",
                 "Reparto calculado con el modelo de retorno esperado y riesgo; cada compra cumple el mínimo de COP 2 M."))
    if A.get("deferred"):
        todo.append(("Guardar en el bolsillo lo que no llega al mínimo", f"{', '.join(A['deferred'])}: se junta en tu bolsillo hasta llegar a COP 2 M y entonces se compra.", "El CDT es a un año cerrado; el bolsillo sigue líquido."))
    ev = events.upcoming(14)
    if ev:
        watch.append(("Evento próximo", ev[0], "Evita mover montos grandes el día de la decisión."))
    # --- cripto
    cr = [(k, w, rc) for k, w, rc in zip(R["cols"], R["w"], R["rc"]) if k.endswith("-USD")]
    if cr:
        wsum, rsum = sum(w for _, w, _ in cr), sum(rc for _, _, rc in cr)
        top = max(cr, key=lambda x: x[2])
        todo.append(("Mantener la cripto sin añadir", f"La cripto pesa {wsum:.0%} de tus inversiones y aporta {rsum:.0%} del riesgo; {top[0].replace('-USD', '').replace('32196', '')} sola aporta {top[2]:.0%}.",
                     "Tu plan: no vender por estar en pérdida y vender solo si recuperas tu precio promedio y después se rompe la tendencia."))
    # --- bolsillos y fondo
    g = pf.get("gastos_mensuales_cop") or 0
    if g:
        col = pf["bolsillos"].get("colchon_meses", 6) * g
        extra = pf["bolsillos"]["value"] - col
        watch.append(("Fondo de oportunidad", f"Tienes {M(extra)} listos (sobre un colchón de {M(col)}). Se mueven en 3 tramos si el S&P 500 cae 15% o el VIX pasa de 30.", "Esperar cuesta ≈ " + M(extra * (rt['cdt_360'] - pf['bolsillos']['tasa_ea']) / 100) + " al año frente a un CDT."))
    # --- concentración patrimonio
    inm = pf.get("inmuebles", {}).get("valor_cop", 0)
    pr = pf.get("prestamos", {}).get("valor_cop", 0)
    liquid = pf["bolsillos"]["value"] + A.get("usdc_cop", 0)
    tips.append(("Tu patrimonio está concentrado en lo ilíquido", f"Casas + préstamos son {(inm + pr) / tot_wealth:.0%} de tu patrimonio. Tus bolsillos cubren ≈ {pf["bolsillos"]["value"] / g:.0f} meses de gastos (el USDC está reservado para invertir)." if g else "",
                 "Mantén el colchón de 6 meses y no dependas de vender casas o cobrar préstamos para una emergencia."))
    if pr:
        tips.append(("Cuida el riesgo de los préstamos", f"Son {M(pr)}. Si el 10% no se pagara perderías {M(pr * 0.1)}.", "Regla práctica: ningún deudor debería pasar de ≈ 5% de tu patrimonio, y conviene tener pagaré firmado y cobrar a tiempo."))
    # --- aporte vs meta
    mp = pf.get("meta_patrimonio", {})
    if mp.get("cop"):
        tips.append(("El aporte mensual es tu mayor palanca", f"Tu meta de {M(mp['cop'])} a los {mp['edad_meta']} años exige que tus inversiones rindan ≈ 14% con aportes que suben COP 0.5 M cada año.", "Cada COP 1 M más al mes pesa más que elegir bien entre ETFs. Subir el aumento anual (por ejemplo a COP 1 M) acerca la meta."))
    # --- riesgo / desvíos
    drift = [(advisor.NAMES.get(c, c).split(" (")[0], A["cur"].get(c, 0) / A["total_after"], t) for c, t in A["targets"].items() if abs(A["cur"].get(c, 0) / A["total_after"] - t) > 0.05]
    if drift:
        watch.append(("Desvíos frente a tu objetivo (con el USDC ya desplegado)", "; ".join(f"{n}: {a:.0%} contra {t:.0%}" for n, a, t in drift), "Se corrigen con los aportes nuevos, sin vender."))
    # --- dólar
    tips.append(("Los activos en dólares diversifican tu moneda", f"Solo ≈ {A['usd_cop'] and (sum(A['cur'].get(c, 0) for c in ('cripto', 'acciones_eeuu', 'diversificadores')) + A.get('usdc_cop', 0)) / tot_wealth:.0%} de tu patrimonio está en dólares; el resto depende del peso colombiano.",
                "Aunque el CDT rinde más hoy, tener una parte en dólares te protege si el peso se debilita."))
    oper = pf.get("efectivo_operativo", {}).get("valor_cop", 0)
    if oper and g and oper > 2 * g:
        tips.append(("Tu efectivo del día a día es de ≈ " + f"{oper / g:.1f} meses", f"Tienes {M(oper)} sin rentar.", f"Si de ahí sobra más de 1 o 2 meses de gastos, en un bolsillo al {pf['bolsillos']['tasa_ea']}% rendiría ≈ {M((oper - 2 * g) * pf['bolsillos']['tasa_ea'] / 100)} al año; si es para el pan del día a día, déjalo."))
    tips.append(("Anota cada compra", "Registra compras y aportes (comando --compra y --aporte) con la TRM del día.", "Sin ese historial no se puede medir tu rentabilidad real en pesos ni preparar tu declaración."))
    avoid.append(("No vender cripto por pánico", "Cripto en miedo extremo: la historia no muestra ventaja en vender en ese momento.", "Tampoco compres más solo por eso."))
    avoid.append(("No abrir posiciones menores a COP 2 M", "Las comisiones de entrada y salida se comen la ganancia.", "Junta primero en el bolsillo."))
    return {"todo": todo, "watch": watch, "avoid": avoid, "tips": tips}


def cards(items: list[tuple[str, str, str]], kind: str) -> str:
    return "".join(f'<div class="card {kind}"><h4>{H(t)}</h4><p>{d if d.startswith("Aporte") or "<b>" in d else H(d)}</p><p class="why">{H(w)}</p></div>' for t, d, w in items)


def projection_chart(pf: dict, A: dict) -> str:
    mp = pf.get("meta_patrimonio", {})
    if not mp.get("cop"):
        return ""
    yrs = mp["anios"]
    inm, hr = pf["inmuebles"]["valor_cop"] / 1e6, pf["inmuebles"].get("valorizacion_anual", 0.1)
    pr, lr = pf["prestamos"]["valor_cop"] / 1e6, pf["prestamos"].get("rendimiento_supuesto", 0.1)
    pk, pr_r = pf["bolsillos"]["value"] / 1e6, pf["bolsillos"]["tasa_ea"] / 100
    emp, er = pf.get("ahorro_empresa", {}).get("valor_cop", 0) / 1e6, pf.get("ahorro_empresa", {}).get("rendimiento_supuesto", 0.09)
    fin0 = (A["total_now"] + A.get("usdc_cop", 0)) / 1e6
    c0, step = pf["monthly_budget_cop"] / 1e6, portfolio.growth(pf)
    base = dt.date.today().year
    series = {}
    for r in (0.11, 0.13, 0.15):
        m = (1 + r) ** (1 / 12) - 1
        v, xs, ys = fin0, [0], [fin0 + inm + pr + pk + emp + goal.extra_fixed(pf, 0)]
        for k in range(1, yrs * 12 + 1):
            v = v * (1 + m) + c0 * (1 + step) ** ((k - 1) // 12)
            if k % 12 == 0:
                t = k / 12
                xs.append(t); ys.append(v + inm * (1 + hr) ** t + pr * (1 + lr) ** t + pk * (1 + pr_r) ** t + emp * (1 + er) ** t + goal.extra_fixed(pf, t))
        series[f"inversiones al {r:.0%}"] = (xs, ys, [base + int(x) for x in xs])
    tgt = mp["cop"] / 1e6
    dashed = {f"meta {tgt:,.0f} M": ([0, yrs], [tgt, tgt], [base, base + yrs])}
    return line_chart(series, ylab=lambda v: f"{v:,.0f} M", dashed=dashed)


def traffic_lights(A, pf, R, df, st, rt, c, s, tot, first_snapshot, n_snap) -> list[tuple[str, str, str]]:
    """Semáforo de salud del portafolio: (tema, estado, explicación)."""
    out = []
    a = st["ano"]
    gap = a["pct"]["Total"] - a["cdt"]
    out.append(("Rendimiento a 12 meses", "ok" if gap >= 0 else "warn",
                f"{PCT(a['pct']['Total'], 1)} contra {PCT(a['cdt'], 1)} de un CDT. " + ("Le ganas al CDT." if gap >= 0 else "El CDT va por delante; la cripto restó y casas y préstamos suben despacio.")))
    top = max(zip(R["cols"], R["rc"]), key=lambda x: x[1])
    out.append(("Concentración del riesgo", "bad" if top[1] > 0.5 else "warn" if top[1] > 0.3 else "ok",
                f"{top[0].replace('-USD', '').replace('32196', '')} aporta {top[1]:.0%} del riesgo con solo {R['w'][R['cols'].index(top[0])]:.0%} del dinero invertido."))
    g = pf.get("gastos_mensuales_cop") or 0
    months = (pf["bolsillos"]["value"] + pf.get("bancolombia_ahorro", {}).get("valor_cop", 0) + pf.get("efectivo_operativo", {}).get("valor_cop", 0)) / g if g else 0
    out.append(("Liquidez (colchón)", "ok" if months >= 6 else "warn", f"Bolsillos, ahorro de Bancolombia y efectivo cubren ≈ {months:.0f} meses de gastos (meta: 6 o más); el USDC está reservado para invertir."))
    mp = pf.get("meta_patrimonio", {})
    if mp.get("cop"):
        inm, hr = pf["inmuebles"]["valor_cop"] / 1e6, pf["inmuebles"].get("valorizacion_anual", 0.1)
        ln, lr = pf["prestamos"]["valor_cop"] / 1e6, pf["prestamos"].get("rendimiento_supuesto", 0.1)
        pk, pr_ = pf["bolsillos"]["value"] / 1e6, pf["bolsillos"]["tasa_ea"] / 100
        emp_, er_ = pf.get("ahorro_empresa", {}).get("valor_cop", 0) / 1e6, pf.get("ahorro_empresa", {}).get("rendimiento_supuesto", 0.09)
        fixed = lambda t: inm * (1 + hr) ** t + ln * (1 + lr) ** t + pk * (1 + pr_) ** t + emp_ * (1 + er_) ** t + goal.extra_fixed(pf, t)
        yy = goal.years_to(mp["cop"] / 1e6, (A["total_now"] + A.get("usdc_cop", 0)) / 1e6, pf["monthly_budget_cop"] / 1e6, 0.13, portfolio.growth(pf), fixed)
        out.append(("Camino a tu meta", "ok" if yy and yy <= mp["anios"] + 0.05 else "warn" if yy and yy <= mp["anios"] + 2 else "bad",
                    f"Con 13% anual en tus inversiones llegarías en ≈ {yy:.1f} años (tu plazo: {mp['anios']}); hoy llevas {tot / mp['cop']:.0%} de la meta." if yy else "Con 13% no llegas en 60 años."))
    vix = s["vix"] if s else 0
    mood = ("cripto en " + c["label"].lower() if c else "") + (f"; VIX {vix:.0f}" if s else "")
    out.append(("Mercado", "bad" if vix > 30 else "warn" if (c and "MIEDO" in c["label"]) or vix > 25 else "ok", mood.strip("; ") + ". No decidas por pánico."))
    out.append(("Historial real", "info", f"{n_snap} foto(s) del patrimonio guardada(s)." + (" Hoy se guardó la primera: desde la próxima semana verás tu evolución real." if n_snap <= 1 else " Ya hay evolución real (sección 2).")))
    return out


def one_minute(tot, st, adv, lights, mp) -> str:
    acts = " ".join(f"<li>{x[1] if x[0].startswith('Invertir') else H(x[0])}</li>" for x in adv["todo"][:3])
    rows = "".join(f"<tr><td>{H(a)}</td><td>{pill({'ok': 'bien', 'warn': 'ojo', 'bad': 'atención', 'info': 'info'}[b], b)}</td><td>{H(c_)}</td></tr>" for a, b, c_ in lights)
    return (f'<div class="one"><h3>Resumen de 1 minuto</h3><p>Tu patrimonio vale <b>{M(tot)}</b>: {chg(st["sem"]["pct"]["Total"], 2)} esta semana, {chg(st["mes"]["pct"]["Total"], 2)} este mes y '
            f'{chg(st["ano"]["pct"]["Total"], 1)} en 12 meses. Lo que debes hacer ahora:</p><ol>{acts}</ol>'
            f'<table class="sem"><thead><tr><th>Semáforo</th><th>Estado</th><th>Por qué</th></tr></thead><tbody>{rows}</tbody></table></div>')


def real_history_section(rt) -> str:
    hh = ledger.net_history()
    if len(hh) < 2:
        return ('<h3>Tu historial real</h3><div class="note">Hoy guardé la primera foto de tu patrimonio. Cada vez que generes este informe se guarda una foto nueva; con dos o más fotos '
                'aquí verás tu evolución <b>real</b> (saldos de verdad, no estimados), con los aportes registrados descontados.</div>')
    hh["sem"] = hh["fecha"].dt.strftime("%G-W%V")
    last = hh.groupby("sem").tail(1).reset_index(drop=True)
    rows, prev = [], None
    for _, r in last.iterrows():
        if prev is not None:
            aportes = ledger.contributions_between(prev["fecha"], r["fecha"])
            ch = r["Total"] - prev["Total"]
            rows.append([f"{r['fecha']:%d-%m-%Y}", M(r["Total"]), M(ch), M(aportes), M(ch - aportes), chg((ch - aportes) / prev["Total"], 2)])
        prev = r
    xs = list(range(len(hh))); labs = [d.strftime("%d-%b") for d in hh["fecha"]]
    chart = line_chart({"Patrimonio (saldos reales)": (xs, (hh["Total"] / 1e6).tolist(), labs)}, ylab=lambda v: f"{v:,.0f} M") if len(hh) > 1 else ""
    return '<h3>Tu historial real (una foto por día de uso)</h3>' + chart + (table(["Fecha", "Patrimonio", "Cambio", "Aportes registrados", "Ganancia sin aportes", "%"], rows) if rows else "")


def export_pdf(html_path: Path) -> Path | None:
    import subprocess
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if not Path(chrome).exists():
        return None
    pdf = html_path.with_suffix(".pdf")
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", f"file://{html_path}"], capture_output=True, timeout=120)
    return pdf if pdf.exists() else None


CSS = """
:root{--bg:#f6f7fb;--card:#fff;--ink:#0f172a;--mut:#64748b;--line:#e2e8f0;--blue:#2563eb;--green:#16a34a;--red:#dc2626;--amber:#d97706}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:22px 16px 60px}h1{margin:0 0 4px;font-size:26px}h2{margin:34px 0 10px;font-size:20px;border-bottom:2px solid var(--line);padding-bottom:6px}h3{margin:18px 0 6px;font-size:16px}
.sub{color:var(--mut)}.grid{display:grid;gap:12px}.g4{grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}.g2{grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
.kpi,.card,.panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}.kt{color:var(--mut);font-size:12.5px;text-transform:uppercase;letter-spacing:.04em}.kv{font-size:24px;font-weight:700;margin:2px 0}.ks{color:var(--mut);font-size:13px}
.up{color:var(--green);font-weight:600}.down{color:var(--red);font-weight:600}.card h4{margin:0 0 6px}.card p{margin:4px 0}.why{color:var(--mut);font-size:13.5px}.card.todo{border-left:5px solid var(--blue)}.card.watch{border-left:5px solid var(--amber)}.card.avoid{border-left:5px solid var(--red)}.card.tip{border-left:5px solid var(--green)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:14px}th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right}th:first-child,td:first-child{text-align:left}th{background:#f1f5f9;font-size:12.5px;color:#334155}
.tabs{display:flex;gap:6px;margin:10px 0}.tab{padding:8px 16px;border:1px solid var(--line);border-radius:999px;background:#fff;cursor:pointer;font-weight:600}.tab.on{background:var(--blue);color:#fff;border-color:var(--blue)}.pane{display:none}.pane.on{display:block}
.chart{width:100%;height:auto;background:#fff;border:1px solid var(--line);border-radius:10px}.grid{stroke:#e5e7eb}line.grid{stroke:#e5e7eb;stroke-width:1}.tick{font-size:11px;fill:#64748b}.legend{display:flex;flex-wrap:wrap;gap:12px;margin:6px 2px 10px;font-size:13px;color:#334155}.lg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
.bars .brow{display:grid;grid-template-columns:190px 1fr 190px;gap:10px;align-items:center;margin:7px 0;font-size:14px}.btrack{position:relative;height:14px;background:#eef2f7;border-radius:7px}.bfill{position:absolute;left:0;top:0;bottom:0;border-radius:7px}.bref{position:absolute;top:-4px;bottom:-4px;width:3px;background:#0f172a;border-radius:2px}.bval small{color:var(--mut)}
.pill{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12.5px;font-weight:600}.pill.ok{background:#dcfce7;color:#166534}.pill.warn{background:#fef3c7;color:#92400e}.pill.bad{background:#fee2e2;color:#991b1b}.pill.info{background:#dbeafe;color:#1e40af}
.note{background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:10px 14px;color:#78350f;font-size:13.5px}.gl dt{font-weight:700;margin-top:8px}.gl dd{margin:0 0 0 0;color:#334155}
ul.clean{padding-left:18px;margin:6px 0}
.one{background:#eff6ff;border:1px solid #bfdbfe;border-radius:12px;padding:14px 18px;margin:14px 0}.one h3{margin:0 0 6px}.sem{width:100%}.sem td{padding:6px 8px}.sem td:last-child,.sem th:last-child{text-align:left}
@page{size:A4;margin:12mm}
@media print{body{background:#fff;font-size:12.5px}.tabs{display:none}.pane{display:block !important;margin-top:14px;break-inside:avoid-page}.pane::before{content:"Resumen " attr(data-title);display:block;font-size:17px;font-weight:700;border-bottom:2px solid #e2e8f0;margin:12px 0 6px}
.card,.panel,.kpi,table,.chart{break-inside:avoid}h2{break-after:avoid;margin-top:22px}.wrap{max-width:none;padding:0}}@media(max-width:700px){.bars .brow{grid-template-columns:1fr}}
"""

JS = """
document.querySelectorAll('.tab').forEach(t=>t.addEventListener('click',()=>{document.querySelectorAll('.tab').forEach(x=>x.classList.remove('on'));document.querySelectorAll('.pane').forEach(x=>x.classList.remove('on'));t.classList.add('on');document.getElementById(t.dataset.p).classList.add('on');}));
"""


def build(sigs: dict, fed: dict, usd: dict, pf: dict) -> Path:
    A = advisor.plan(sigs, pf, fed, usd)
    rt = A["rt"]
    fx = data.close("COP=X", "5y")
    df = estimated_series(pf, A)
    R = risk.analyze(A, pf)
    st = {p: period_stats(df, d, fx.reindex(df.index).ffill(), rt) for p, d in (("sem", 7), ("mes", 30), ("ano", 365))}
    tot = float(df["Total"].iloc[-1])
    adv = advice_items(A, pf, R, df, rt, usd, sigs)
    mp = pf.get("meta_patrimonio", {})
    today = dt.date.today()
    c, s = sentiment.crypto(), sentiment.stocks()
    ind = fx_model.indicators(usd["rate"])
    H_ = []
    H_.append(f"<h1>Informe de tu portafolio</h1><div class='sub'>{today.day} de {MESES[today.month - 1]} de {today.year} · patrimonio, inversiones, riesgo, meta y decisiones · valores en pesos colombianos</div>")
    H_.append('<div class="note" style="margin:12px 0">Los cambios por semana, mes y año son <b>estimados</b>: valoran tus posiciones de hoy con los precios históricos (no son tus saldos reales de esas fechas, que aún no tengo). '
              'Las cesantías, los préstamos y las casas se estiman con supuestos (cesantías 70% renta fija al 9% y 30% acciones; préstamos 10%; casas 10% anual, dato tuyo). Esta guía es técnica; no es asesoría financiera.</div>')
    # KPIs
    k = [kpi("Patrimonio total", M(tot), "inversiones, USDC, cesantías, bolsillos, préstamos y casas"),
         kpi("Esta semana", PCT(st["sem"]["pct"]["Total"], 2), M(st["sem"]["ch"]["Total"]), "up" if st["sem"]["ch"]["Total"] >= 0 else "down"),
         kpi("Este mes", PCT(st["mes"]["pct"]["Total"], 2), M(st["mes"]["ch"]["Total"])),
         kpi("Últimos 12 meses", PCT(st["ano"]["pct"]["Total"], 1), M(st["ano"]["ch"]["Total"]) + f" (CDT: {PCT(st['ano']['cdt'], 1)})")]
    if mp.get("cop"):
        k.append(kpi("Meta", f"{tot / mp['cop']:.0%}", f"de {M(mp['cop'])} a los {mp['edad_meta']} años"))
    H_.append('<div class="grid g4">' + "".join(k) + "</div>")
    first_snap = ledger.snapshot_net({c_: float(df[c_].iloc[-1]) for c_ in df.columns})
    n_snap = len(ledger.net_history())
    lights = traffic_lights(A, pf, R, df, st, rt, c, s, tot, first_snap, n_snap)
    H_.append(one_minute(tot, st, adv, lights, mp))
    # Qué hacer
    H_.append("<h2>1. Qué hacer ahora</h2>")
    H_.append('<div class="grid g2">' + cards(adv["todo"], "todo") + cards(adv["watch"], "watch") + cards(adv["avoid"], "avoid") + "</div>")
    # Evolución
    H_.append("<h2>2. Cómo va tu portafolio</h2>")
    H_.append('<div class="tabs"><div class="tab on" data-p="p-sem">Semanal</div><div class="tab" data-p="p-mes">Mensual</div><div class="tab" data-p="p-ano">Anual</div></div>')
    names = {"sem": ("la última semana", 7, "Para la próxima semana"), "mes": ("el último mes", 30, "Para el próximo mes"), "ano": ("los últimos 12 meses", 365, "Para el próximo año")}
    for key, (label, days, nxt) in names.items():
        stt = st[key]
        sub = df.iloc[-1 - days:]
        xs = list(range(len(sub))); labs = [d.strftime("%d-%b") for d in sub.index]
        yrs_ = np.array([(d - sub.index[0]).days / 365.25 for d in sub.index])
        base_ = float(sub["Total"].iloc[0]) / 1e6
        total_chart = line_chart({"Patrimonio total": (xs, (sub["Total"] / 1e6).tolist(), labs)}, ylab=lambda v: f"{v:,.0f} M",
                                 dashed={"Si todo hubiera estado en un CDT al 13%": (xs, (base_ * (1 + rt["cdt_360"] / 100) ** yrs_).tolist(), labs, "#16a34a"),
                                         f"Inflación ({rt['inflacion_anual']}%)": (xs, (base_ * (1 + rt["inflacion_anual"] / 100) ** yrs_).tolist(), labs, "#94a3b8")})
        inv_cols = [c_ for c_ in ("Cripto", "S&P 500 (VOO)", "Bolsa colombiana", "USDC (dólares)") if c_ in sub.columns]
        inv_chart = line_chart({c_: (xs, ((sub[c_] / sub[c_].iloc[0] - 1) * 100).tolist(), labs) for c_ in inv_cols}, ylab=lambda v: f"{v:+.0f}%",
                               dashed={"CDT al 13%": (xs, (((1 + rt["cdt_360"] / 100) ** yrs_ - 1) * 100).tolist(), labs, "#16a34a"),
                                       "Inflación": (xs, (((1 + rt["inflacion_anual"] / 100) ** yrs_ - 1) * 100).tolist(), labs, "#94a3b8")})
        rows = []
        for c_ in [c_ for c_ in df.columns if c_ != "Total"]:
            rows.append([H(c_), M(stt["a"][c_]), M(stt["b"][c_]), M(stt["ch"][c_]), chg(stt["pct"][c_], 1), f"{stt['contrib'][c_] * 100:+.2f}"])
        rows.append(["<b>Total</b>", f"<b>{M(stt['a']['Total'])}</b>", f"<b>{M(stt['b']['Total'])}</b>", f"<b>{M(stt['ch']['Total'])}</b>", f"<b>{chg(stt['pct']['Total'], 2)}</b>", "100"])
        todo_next = {"sem": ["Revisa el calendario y los niveles a vigilar (sección 8).", "Mira el ánimo del mercado (miedo/codicia) antes de decidir; no vendas por pánico.", "Si llega el día del aporte, ejecuta el reparto de la sección 1."],
                     "mes": ["Invierte el aporte del mes según el reparto; un solo cambio a dólares al mes por el costo fijo.", "Revisa si la tasa del CDT cambió antes de abrirlo.", "Compara tus porcentajes con el objetivo (sección 3) y registra lo que compraste (--compra y --aporte).", "Revisa si algún disparador del fondo de oportunidad se activó."],
                     "ano": ["Revisa tu meta y el aporte: ¿puedes subir el aumento anual?", "Haz el balance del año: cuánto vino de tus aportes y cuánto de rentabilidad.", "Actualiza supuestos: portafolio de cesantías, valorización de casas, rendimiento de préstamos.", "Reúne soportes (compras, TRM, saldos al 31-dic) para tu declaración con tu contador.", "Vuelve a pensar los objetivos por clase si cambió tu vida o tu tolerancia al riesgo."]}[key]
        comm = "".join(f"<li>{x}</li>" for x in commentary(stt, label))
        extra = ""
        if key == "ano":
            contrib_year = sum(pf["aporte"]["base_cop"] * 12 for _ in [0]) / 1e6 if pf.get("aporte") else 0
            extra = f"<p>En los últimos 12 meses habrías aportado ≈ {contrib_year:,.0f} M (si hubieras ahorrado el aporte actual); el resto del cambio vendría de rentabilidad y valorización.</p>"
        H_.append(f'<div class="pane{" on" if key == "sem" else ""}" id="p-{key}" data-title="{dict(sem="Semanal", mes="Mensual", ano="Anual")[key]}"><h3>Resumen</h3><ul class="clean">{comm}</ul>{extra}'
                  f'<h3>Evolución del patrimonio</h3>{total_chart}<h3>Evolución de tus inversiones (base 0% al inicio del periodo)</h3>{inv_chart}'
                  + table(["Bloque", "Inicio", "Hoy", "Cambio", "%", "Aporte al total (puntos)"], rows) + f'<h3>{nxt}</h3><ul class="clean">' + "".join(f"<li>{H(x)}</li>" for x in todo_next) + "</ul></div>")
    H_.append(real_history_section(rt))
    # Asignación
    H_.append("<h2>3. Cómo está repartido tu dinero frente a lo que te conviene</h2>")
    cls_rows = []
    palette = {"cripto": "#7c3aed", "acciones_eeuu": "#2563eb", "colombia_acciones": "#d97706", "diversificadores": "#0891b2", "renta_fija_cop": "#16a34a"}
    after = A["total_after"]
    cur_after = dict(A["cur"])
    for cl, t in A["targets"].items():
        cls_rows.append((advisor.NAMES.get(cl, cl).split(" (")[0], A["cur"].get(cl, 0) / after, t, palette.get(cl, "#64748b")))
    H_.append("<p>Inversiones (cripto, bolsa, ETFs y renta fija) incluyendo las cesantías y con tu USDC ya desplegado. La marca negra es el objetivo del modelo.</p>" + bars(cls_rows))
    H_.append("<h3>Por moneda y por liquidez (patrimonio total)</h3>")
    usd_amt = sum(A["cur"].get(c_, 0) for c_ in ("cripto", "acciones_eeuu", "diversificadores")) + A.get("usdc_cop", 0)
    inst = pf["bolsillos"]["value"] + A.get("usdc_cop", 0) + pf.get("bancolombia_ahorro", {}).get("valor_cop", 0) + pf.get("efectivo_operativo", {}).get("valor_cop", 0)
    cdtv = pf.get("cdt_existente", {}).get("valor_cop", 0)
    ill = pf["inmuebles"]["valor_cop"] + pf["prestamos"]["valor_cop"] + pf["cesantias"]["value"] + pf.get("ahorro_empresa", {}).get("valor_cop", 0) + cdtv
    H_.append(bars([("En dólares o ligado a él", usd_amt / tot, None, "#2563eb"), ("En pesos", 1 - usd_amt / tot, None, "#16a34a")]) +
              bars([("Disponible al instante", inst / tot, None, "#16a34a"), ("En días (bolsa, cripto)", (A["total_now"] - pf["cesantias"]["value"] - cdtv) / tot, None, "#d97706"), ("Ilíquido o restringido", ill / tot, None, "#dc2626")]))
    ent = entities.exposure(A, pf)
    net_total = tot
    H_.append("<h3>Por entidad (a quién le confías tu dinero, sin contar las casas)</h3>" + table(["Entidad", "Monto", "% del patrimonio", "Qué debes saber"],
              [[H(n), M(v), f"{v / net_total:.0%}", H(note)] for n, v, kind, note in ent]))
    lim = pf.get("fogafin", {}).get("limite_cop", 50_000_000)
    cd = pf.get("cdt_existente", {})
    if cd:
        H_.append(f'<div class="note" style="margin-top:10px">Tu CDT en {H(cd["entidad"])} (COP {cd["valor_cop"] / 1e6:,.1f} M) está casi en el límite de cobertura de Fogafín (≈ COP {lim / 1e6:,.0f} M por persona y entidad; verifícalo en fogafin.gov.co). '
                  f'Con intereses pasaría de ese límite, así que el CDT nuevo conviene abrirlo en otra entidad.</div>')
    # Riesgo
    H_.append("<h2>4. Dónde está tu riesgo</h2>")
    rrows = [(k_.replace("-USD", "").replace("32196", ""), rc, w, "#dc2626" if rc > w + 0.1 else "#2563eb") for k_, w, rc in sorted(zip(R["cols"], R["w"], R["rc"]), key=lambda x: -x[2])]
    H_.append("<p>La barra es cuánto <b>aporta cada posición al riesgo</b>; la marca negra es cuánto pesa en dinero. Si la barra pasa la marca, esa posición mueve más tu resultado de lo que parece.</p>" + bars(rrows, ref_word="pesa"))
    H_.append(f"<p>Volatilidad anual ≈ <b>{R['vol']:.0%}</b>. Un mal mes (1 de cada 20) ≈ <b>{R['var95']:.0%}</b> (≈ {M(abs(R['var95']) * R['total'])}). Peor mes de los últimos 2 años: {R['worst_month']:.0%}.</p>")
    stress = risk.stress(A, pf)
    if stress:
        H_.append("<h3>Si volviera una crisis pasada</h3><ul class='clean'>" + "".join(f"<li>{H(x.strip('• ').strip())}</li>" for x in stress) + "</ul>")
    # Meta
    H_.append("<h2>5. Tu meta</h2>")
    if mp.get("cop"):
        H_.append(f"<p>Meta: <b>{M(mp['cop'])}</b> a los {mp['edad_meta']} años (hoy {mp['edad_actual']}). Llevas <b>{tot / mp['cop']:.0%}</b>. Las líneas muestran tu patrimonio si tus inversiones rinden 11%, 13% o 15% con aportes que suben COP 0.5 M al año; la raya gris es la meta.</p>")
        H_.append(projection_chart(pf, A))
        H_.append("<ul class='clean'>" + "".join(f"<li>{H(x.strip().lstrip('•').strip())}</li>" for x in goal.meta_lines(A, pf)[3:9]) + "</ul>")
    # Mercado
    H_.append("<h2>6. El mercado hoy</h2>")
    badges = []
    if c:
        badges.append(f"Cripto: {c['label']} ({c['value']:.0f}/100) " + pill("miedo", "warn" if "MIEDO" in c["label"] else "ok"))
    if s:
        badges.append(f"Acciones: VIX {s['vix']:.1f} ({s['label']}) " + pill("normal" if s["vix"] < 30 else "pánico", "ok" if s["vix"] < 30 else "bad"))
    macro_l = macro_us.lines()
    H_.append('<div class="grid g2"><div class="panel"><h3>Ánimo del mercado</h3><p>' + "</p><p>".join(badges) + f"</p></div>"
              f'<div class="panel"><h3>Dólar</h3><p>USD/COP {usd["rate"]:,.0f}; percentil {ind["pct_1y"]:.0%} del último año y {ind["pct_5y"]:.0%} de 5 años. Estimado a 12 meses: {fx_model.expected_change(pf):+.1%} (rango histórico {ind["hist12"][0]:+.0%} a {ind["hist12"][2]:+.0%}).</p></div>'
              f'<div class="panel"><h3>Tasas en Colombia</h3><p>Banrep {rt["tasa_banrep"]}% · CDT 360 días {rt["cdt_360"]}% · bolsillos {pf["bolsillos"]["tasa_ea"]}% · inflación {rt["inflacion_anual"]}% · TES 10 años {rt["tes_10y"]}%.</p></div>'
              f'<div class="panel"><h3>Fed y EE. UU.</h3><p>{H(fed["label"])}.</p><p>{H(macro_l[0]) if macro_l else ""}</p></div></div>')
    # Eventos y vigilancia
    H_.append("<h2>7. Calendario</h2>")
    ev = events.upcoming(60)
    H_.append("<ul class='clean'>" + "".join(f"<li>{H(e)}</li>" for e in ev) + "</ul>" if ev else "<p>Sin eventos grandes en 60 días.</p>")
    import alerts
    H_.append("<h2>8. Qué vigilar</h2><ul class='clean'>" + "".join(f"<li>{H(x.strip().lstrip('•').strip())}</li>" for x in alerts.lines(A, sigs, pf, usd, rt)[1:]) + "</ul>")
    # Consejos
    H_.append("<h2>9. Consejos para mejorar</h2><div class='grid g2'>" + cards(adv["tips"], "tip") + "</div>")
    H_.append("""<h2>10. Cómo leer este informe</h2><dl class="gl">
<dt>Patrimonio estimado</dt><dd>Suma de lo que tienes hoy valorado con precios históricos. Sirve para ver la tendencia, no para auditar.</dd>
<dt>Objetivo del modelo</dt><dd>Reparto que pesa retorno esperado y riesgo; se actualiza con la valoración (CAPE del S&P 500, P/E, tasas).</dd>
<dt>Aporte al riesgo</dt><dd>Qué parte de las subidas y bajadas de tu portafolio explica cada posición.</dd>
<dt>VIX / Fear &amp; Greed</dt><dd>Medidores de miedo del mercado; el miedo extremo suele ser mal momento para vender, pero no una señal segura de compra.</dd>
<dt>CDT, TES</dt><dd>CDT: depósito a plazo cerrado (aquí a 360 días). TES: bonos del gobierno; su precio sube o baja si cambian las tasas.</dd>
<dt>Mínimo de COP 2 M</dt><dd>Regla tuya para que las comisiones no se coman la inversión.</dd></dl>""")
    body = "".join(H_)
    OUT.mkdir(exist_ok=True)
    f = OUT / f"informe_{today:%Y-%m-%d}.html"
    f.write_text(f'<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Informe del portafolio {today}</title><style>{CSS}</style></head><body><div class="wrap">{body}</div><script>{JS}</script></body></html>', encoding="utf-8")
    (OUT / "ultimo.html").write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    return f
