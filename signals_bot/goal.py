"""Meta de rentabilidad (portfolio.json > meta) y proyección por simulación con aportes mensuales, en pesos.
Dos escenarios: historia desde 2018 (incluye el auge de cripto) y supuestos prudentes (misma volatilidad, rendimiento esperado más bajo)."""
import pickle
import datetime as dt

import numpy as np
import pandas as pd

import data
import portfolio

START = "2018-01-01"
PRUDENT = {"cripto": .15, "acciones_eeuu": .12, "colombia_acciones": .10, "diversificadores": .08, "renta_fija_cop": .12}


def _returns(rf: float) -> pd.DataFrame:
    fx = data.close("COP=X", "max")
    idx = pd.date_range(START, pd.Timestamp.today().normalize(), freq="D")
    f = fx.reindex(idx).ffill()

    def cop(sym, usd=True):
        s = data.close(sym, "max").reindex(idx).ffill()
        return (s * f if usd else s).pct_change().fillna(0)
    r = pd.DataFrame({"cripto": 0.6 * cop("BTC-USD") + 0.4 * cop("ETH-USD"), "acciones_eeuu": cop("VOO"),
                      "colombia_acciones": cop("ICOLCAP.CL", usd=False),
                      "diversificadores": 0.4 * cop("GLD") + 0.4 * cop("VXUS") + 0.2 * cop("SCHD")})
    r["renta_fija_cop"] = (1 + rf) ** (1 / 365) - 1
    return r


def _simulate(r: pd.DataFrame, w: dict, start_value: float, monthly: float, years: int, sims: int, seed: int = 11, step: float = 0.0):
    arr = r[list(w)].values
    N, days, blk = len(arr), int(years * 365), 30
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, N, (sims, days // blk + 1))
    idx = ((starts[:, :, None] + np.arange(blk)[None, None, :]) % N).reshape(sims, -1)[:, :days]
    wt = np.array(list(w.values()))
    v = np.tile(start_value * wt, (sims, 1))
    flows_t, flows_a = [0.0], [-start_value]
    for d in range(days):
        v = v * (1 + arr[idx[:, d]])
        if d % 30 == 29:
            amt = monthly * (1 + step) ** (((d + 1) // 30 - 1) // 12)        # el aporte sube `step` (fracción) cada año
            v = v + amt * wt
            flows_t.append((d + 1) / 365); flows_a.append(-amt)
    final = v.sum(axis=1)
    lo, hi = np.full(sims, -0.5), np.full(sims, 3.0)
    ft, fa = np.array(flows_t), np.array(flows_a)
    for _ in range(45):
        m = (lo + hi) / 2
        npv = (fa[None, :] / (1 + m[:, None]) ** ft[None, :]).sum(axis=1) + final / (1 + m) ** (days / 365)
        lo, hi = np.where(npv > 0, m, lo), np.where(npv > 0, hi, m)
    return final, (lo + hi) / 2


def projection(pf: dict, goal: float = 0.15, targets: dict | None = None, start_value: float | None = None) -> list[str]:
    f = data.CACHE / f"goal_{dt.date.today()}.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    w = targets or pf["targets"]
    rf = 0.12
    base = _returns(rf)
    prud = base.copy()
    for c, t in PRUDENT.items():
        if c == "renta_fija_cop":
            prud[c] = (1 + t) ** (1 / 365) - 1
        else:
            lg = np.log1p(prud[c]); prud[c] = np.expm1(lg - lg.mean() + np.log(1 + t) / 365)
    cur = sum(v.get("value_usd") or 0 for v in pf["holdings_usd"].values())
    start = start_value if start_value else (pf["colombia_cop"]["value"] + cur * 3500) / 1e6
    monthly = pf["monthly_budget_cop"] / 1e6
    out = []
    for name, r in [("historia desde 2018 (incluye el auge de cripto)", base),
                    ("supuestos prudentes (cripto 15%, S&P 12%, bolsa colombiana 10%, diversificadores 8%, renta fija 12% al año en COP)", prud)]:
        for years in (5, 10):
            final, tir = _simulate(r, w, start, monthly, years, 600, step=portfolio.growth(pf))
            out.append(f"   {years} años con {name}: patrimonio entre {np.percentile(final, 10):,.0f} y {np.percentile(final, 90):,.0f} millones COP (mediana {np.median(final):,.0f}); "
                       f"rentabilidad anual mediana {np.median(tir):.1%}; probabilidad de superar {goal:.0%}: {(tir > goal).mean():.0%}.")
    f.write_bytes(pickle.dumps(out))
    return out


def extra_fixed(pf: dict, t: float) -> float:
    """Millones de COP en el año t de los ahorros pequeños: Bancolombia (7%), caja de compensación y efectivo del día a día (sin crecimiento)."""
    b, c, e = pf.get("bancolombia_ahorro", {}), pf.get("caja_compensacion", {}), pf.get("efectivo_operativo", {})
    return (b.get("valor_cop", 0) * (1 + b.get("tasa_ea", 0.07)) ** t + c.get("valor_cop", 0) + e.get("valor_cop", 0)) / 1e6


def years_to(target: float, start: float, monthly: float, r: float, step: float = 0.0, fixed=lambda t: 0.0) -> float | None:
    """Años para llegar a `target` (millones) con aportes mensuales que suben `step` (fracción) cada año, retorno anual r, y un valor fijo que crece aparte (fixed(años))."""
    m = (1 + r) ** (1 / 12) - 1
    v = start
    for k in range(1, 12 * 60 + 1):
        v = v * (1 + m) + monthly * (1 + step) ** ((k - 1) // 12)
        if v + fixed(k / 12) >= target:
            return k / 12
    return None


def required_table(A: dict, pf: dict) -> list[str]:
    start, monthly = A["total_now"] / 1e6, pf["monthly_budget_cop"] / 1e6
    mp = pf.get("meta_patrimonio", {})
    targets = [mp["cop"] / 1e6] if mp.get("cop") else [250, 500, 1000, 2000]
    out = [f"🏁 ¿EN CUÁNTO TIEMPO LLEGAS A UN PATRIMONIO META? (parto de COP {start:,.0f}M en inversiones y cesantías, aportes de COP {monthly:,.0f}M al mes, retorno constante)",
           f"   {'meta':>14}{'al 11%':>10}{'al 13%':>10}{'al 15%':>10}"]
    for t in targets:
        row = f"   {'COP ' + format(t, ',.0f') + 'M':>14}"
        for r in (0.11, 0.13, 0.15):
            y = years_to(t, start, monthly, r)
            row += f"{(f'{y:.1f} años' if y is not None else '>60 años'):>10}"
        out.append(row)
    if not mp.get("cop"):
        out.append("   Dime tu meta (monto en pesos) y la guardo para que el informe muestre tu avance.")
    return out


def lines(pf: dict, rt: dict, short: bool, A: dict | None = None) -> list[str]:
    goal = pf.get("meta", {}).get("rentabilidad_anual_cop", 0.15)
    cdt = rt["cdt_360"] / 100
    out = [f"🎯 META: SUPERAR {goal:.0%} ANUAL EN PESOS (sin fecha límite)",
           f"   Referencia: el CDT paga {cdt:.0%}, así que tu meta exige ganarle al CDT por {max(goal - cdt, 0) * 100:.0f} puntos porcentuales al año, con riesgo. Inflación {rt['inflacion_anual']}%: la meta equivale a ≈ {((1 + goal) / (1 + rt['inflacion_anual'] / 100) - 1):.1%} real."]
    try:
        proj = projection(pf, goal, A["targets"] if A else None, A["total_now"] / 1e6 if A else None)
        out += [proj[1], proj[3]] if short else proj
    except Exception as e:
        out.append(f"   (no se pudo calcular la proyección: {type(e).__name__})")
    out.append("   Lectura: con tu reparto objetivo, la historia reciente superó la meta con holgura (por el auge de cripto y del S&P en pesos), pero con supuestos prudentes "
               "es casi una moneda al aire. Las palancas son seguir aportando cada mes y mantener la disciplina; más riesgo sube el potencial pero también la probabilidad de perder.")
    return out


def meta_lines(A: dict, pf: dict) -> list[str]:
    """Meta de patrimonio (monto y plazo): lo que deben aportar las inversiones una vez descontado lo que crecen las casas y los bolsillos."""
    mp = pf.get("meta_patrimonio", {})
    if not mp.get("cop"):
        return []
    target, yrs = mp["cop"] / 1e6, mp["anios"]
    inm = pf.get("inmuebles", {})
    house0, hr = inm.get("valor_cop", 0) / 1e6 - (inm.get("deuda_cop") or 0) / 1e6, inm.get("valorizacion_anual", 0.0)
    pock = pf.get("bolsillos", {}).get("value", 0) / 1e6
    pr = pf["bolsillos"]["tasa_ea"] / 100 if pf.get("bolsillos") else 0.0
    loans0 = pf.get("prestamos", {}).get("valor_cop", 0) / 1e6
    lr = pf.get("prestamos", {}).get("rendimiento_supuesto", 0.10)
    emp0 = pf.get("ahorro_empresa", {}).get("valor_cop", 0) / 1e6
    er_ = pf.get("ahorro_empresa", {}).get("rendimiento_supuesto", 0.09)
    fin0 = (A["total_now"] + A.get("usdc_cop", 0.0)) / 1e6        # inversiones + cesantías + USDC por desplegar
    c0, step = pf["monthly_budget_cop"] / 1e6, portfolio.growth(pf)
    n = yrs * 12

    def fixed(t, h_rate=hr):
        return house0 * (1 + h_rate) ** t + pock * (1 + pr) ** t + loans0 * (1 + lr) ** t + emp0 * (1 + er_) ** t + extra_fixed(pf, t)

    def fin_value(r, c=c0):
        m = (1 + r) ** (1 / 12) - 1
        v = fin0
        for k in range(1, n + 1):
            v = v * (1 + m) + c * (1 + step) ** ((k - 1) // 12)
        return v
    lo, hi = 0.0, 2.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fin_value(mid) + fixed(yrs) < target else (lo, mid)
    need_r = (lo + hi) / 2
    total_now = fin0 + pock + house0 + loans0 + emp0 + extra_fixed(pf, 0)
    out = [f"🏁 TU META: COP {target:,.0f}M a los {mp['edad_meta']} años (hoy {mp['edad_actual']}; {yrs} años).",
           f"   Patrimonio de hoy: COP {total_now:,.0f}M (inversiones, cesantías y USDC {fin0:,.0f}M, bolsillos {pock:,.0f}M, casas {house0:,.0f}M, préstamos {loans0:,.0f}M, ahorro de la empresa {emp0:,.0f}M). "
           f"Sin hacer nada, en {yrs} años las casas al {hr:.0%} valdrían ≈ COP {house0 * (1 + hr) ** yrs:,.0f}M, los préstamos al {lr:.0%} supuesto ≈ COP {loans0 * (1 + lr) ** yrs:,.0f}M y los bolsillos ≈ COP {pock * (1 + pr) ** yrs:,.0f}M: "
           f"eso es {fixed(yrs) / target:.0%} de tu meta. Lo que faltaría lo tienen que construir tus inversiones y tus aportes.",
           f"   Aportes: COP {c0:,.1f}M al mes hoy, subiendo {step:.1%} cada año (inflación + extra; llegarían a COP {c0 * (1 + step) ** (yrs - 1):,.1f}M el último año)."]
    out.append(f"   • Con ese plan, tus inversiones y cesantías (hoy COP {fin0:,.0f}M) tendrían que rendir ≈ {need_r:.0%} anual durante {yrs} años para llegar a la meta. "
               + ("Es alcanzable con un reparto de mercado." if need_r <= 0.15 else "Es más que tu meta de 15% y que el CDT (13%): exige riesgo extra." if need_r <= 0.25 else "Es muy exigente: exige apostar casi todo a cripto."))
    for r in (0.11, 0.13, 0.15, 0.20):
        yy = years_to(target, fin0, c0, r, step, fixed)
        out.append(f"   • Ganando {r:.0%} anual, llegas en ≈ {yy:.1f} años (a los {mp['edad_actual'] + yy:.0f})." if yy else f"   • Ganando {r:.0%} anual, no llegas en 60 años.")
    for h in (0.07,):
        yy = years_to(target, fin0, c0, 0.13, step, lambda t, h=h: fixed(t, h))
        out.append(f"   • Si las casas suben solo {h:.0%} al año (en vez de {hr:.0%}) y ganas 13%: llegas en ≈ {yy:.1f} años." if yy else "")
    try:
        w = A["targets"]
        base = _returns(0.12)
        prud = base.copy()
        for c_, t_ in PRUDENT.items():
            if c_ == "renta_fija_cop":
                prud[c_] = (1 + t_) ** (1 / 365) - 1
            else:
                lg = np.log1p(prud[c_]); prud[c_] = np.expm1(lg - lg.mean() + np.log(1 + t_) / 365)
        out.append(f"   • Probabilidad de llegar a COP {target:,.0f}M en {yrs} años con el reparto del modelo y tus aportes crecientes (casas al {hr:.0%} anual y al 7%):")
        for nm, r_ in [("historia desde 2018", base), ("supuestos prudentes", prud)]:
            fin, _ = _simulate(r_, w, fin0, c0, yrs, 500, seed=21, step=step)
            row = []
            for h in (hr, 0.07):
                row.append(f"casas {h:.0%}: {float(((fin + fixed(yrs, h)) >= target).mean()):.0%}")
            out.append(f"      - {nm}: " + "; ".join(row) + f" (patrimonio mediano COP {float(np.median(fin + fixed(yrs))):,.0f}M con casas al {hr:.0%})")
    except Exception as e:
        out.append(f"   (no se pudo simular: {type(e).__name__})")
    out.append("   • Lectura honesta: con las casas valorizándose 10% anual la meta se acerca bastante, pero la mayor parte de lo que aportan las casas es valorización que no puedes gastar ni rebalancear, "
               "y depende de que el mercado inmobiliario mantenga ese ritmo (10% está por encima de la inflación de 6.3%). La parte que tú controlas son los aportes y su reparto.")
    return [l for l in out if l]


def quick(A: dict, pf: dict) -> dict | None:
    """Retorno anual necesario y años a 13% para la meta, sin simulaciones (rápido)."""
    mp = pf.get("meta_patrimonio", {})
    if not mp.get("cop"):
        return None
    target, yrs = mp["cop"] / 1e6, mp["anios"]
    inm, hr = pf["inmuebles"]["valor_cop"] / 1e6, pf["inmuebles"].get("valorizacion_anual", 0.1)
    pk, pr = pf["bolsillos"]["value"] / 1e6, pf["bolsillos"]["tasa_ea"] / 100
    ln, lr = pf["prestamos"]["valor_cop"] / 1e6, pf["prestamos"].get("rendimiento_supuesto", 0.1)
    em, er = pf.get("ahorro_empresa", {}).get("valor_cop", 0) / 1e6, pf.get("ahorro_empresa", {}).get("rendimiento_supuesto", 0.09)
    fixed = lambda t: inm * (1 + hr) ** t + pk * (1 + pr) ** t + ln * (1 + lr) ** t + em * (1 + er) ** t + extra_fixed(pf, t)
    fin0 = (A["total_now"] + A.get("usdc_cop", 0)) / 1e6
    c0, step = pf["monthly_budget_cop"] / 1e6, portfolio.growth(pf)
    lo, hi = 0.0, 2.0
    for _ in range(50):
        mid = (lo + hi) / 2
        m = (1 + mid) ** (1 / 12) - 1
        v = fin0
        for k in range(1, yrs * 12 + 1):
            v = v * (1 + m) + c0 * (1 + step) ** ((k - 1) // 12)
        lo, hi = (mid, hi) if v + fixed(yrs) < target else (lo, mid)
    total = fin0 + inm + pk + ln + em + extra_fixed(pf, 0)
    return {"necesario": (lo + hi) / 2, "avance": total / target, "anios13": years_to(target, fin0, c0, 0.13, step, fixed), "total": total, "meta": target}
