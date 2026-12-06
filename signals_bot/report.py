"""Informe para leer en el chat. build_short() = una página con lo accionable; build_full() = informe completo."""
import datetime as dt
import pickle

import advisor
import config
import data
import events
import fx as fxmod
import goal
import alerts
import benchmarks
import crypto_fundamentals
import entities
import factors
import income
import ledger
import macro_us
import networth
import opportunity
import rationale
import risk
import sentiment
import signal_log
import taxes
from explain import DISCLAIMER
from fmt import is_cop, money

CRYPTO = config.CRYPTO
SHORT = lambda t: t.split("(")[0].strip()


def price(sig, fx) -> str:
    p = money(sig.symbol, sig.price)
    if fx and not is_cop(sig.symbol):
        p += f" (≈ COP {sig.price * fx:,.0f})"
    return p


def held_advice(sig, pf=None) -> str:
    if sig.symbol in CRYPTO:
        plan = (pf or {}).get("crypto_plan", {})
        if plan.get("accion") == "mantener_salida_tendencia":
            avg = ((pf or {}).get("holdings_usd", {}).get(sig.symbol) or {}).get("avg_price_usd")
            if avg and sig.price >= avg and not sig.state:
                return f"VENDER: ya pasó tu precio promedio (${avg:,.0f}) y la tendencia se rompió (cierre bajo ${sig.exit_level:,.2f}). Asegura la ganancia."
            if avg and sig.price >= avg:
                return f"MANTENER: está sobre tu precio promedio. Vende solo si cierra bajo ${sig.exit_level:,.2f} (−{1 - sig.exit_level / sig.price:.0%}); mientras tanto deja correr la subida."
            return (f"MANTENER, no añadir. Te faltan {((avg or sig.price) / sig.price - 1):+.0%} para recuperar tu precio promedio. "
                    f"Sales solo cuando ya lo hayas recuperado Y la tendencia se rompa; no vendes por estar en pérdida.")
        if sig.action == "VENDER":
            return f"Regla técnica: salir. Reentrada si supera {money(sig.symbol, sig.entry_level)}."
        return "Mantén; sin señal de salida."
    if sig.action == "VENDER":
        return "Alerta de tendencia débil, pero en acciones y ETFs comprar y mantener rindió más que salir: sigue con tus aportes periódicos, sin vender."
    return "Mantén y sigue con tus aportes periódicos."


# ---------- calidad de datos ----------
def quality_lines(symbols: list[str]) -> list[str]:
    problems = []
    for s in symbols:
        for i in data.quality(s):
            problems.append(f"{s}: {i}")
    problems += data.cross_checks()
    if not problems:
        return [f"✅ Datos verificados: {len(symbols)} activos sin problemas; dólar contrastado con la TRM oficial ({data.official_trm() or 'n/d'})."]
    return ["⚠️ CALIDAD DE DATOS (revisa antes de decidir):"] + ["   - " + p for p in problems]


# ---------- Colombia ----------
def colombia_screen_cached():
    import colombia_screen
    f = data.CACHE / f"colombia_screen_{dt.date.today()}.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    df = colombia_screen.screen()
    f.write_bytes(pickle.dumps(df))
    return df


def colombia_lines(A: dict, pf: dict, short: bool) -> list[str]:
    cur, tot = A["cur"].get("colombia_acciones", 0), A["total_after"]
    share, target = cur / tot, A["targets"]["colombia_acciones"]
    out = ["🇨🇴 BOLSA COLOMBIANA: ¿AÑADIR ECOPETROL U OTRA ACCIÓN?"]
    try:
        df = colombia_screen_cached()
    except Exception as e:
        return out + [f"   (no se pudo calcular el filtro de acciones: {type(e).__name__})"]
    out.append(f"   Hoy tienes {share:.0%} en bolsa colombiana (Bancolombia preferencial + Grupo Sura; medido con todo tu USDC ya desplegado) y tu objetivo es {target:.0%}: ")
    over = share > target
    out[-1] += ("ya estás por ENCIMA, así que este mes no se compran más acciones colombianas." if over else "hay espacio para comprar.")
    out.append("   Ojo con la concentración: Bancolombia y Sura son del mismo grupo financiero (Sura es dueña de una parte de Bancolombia), así que tu bloque "
               "es básicamente un solo riesgo (el sector financiero colombiano). Una acción de otro sector diversifica más.")
    cands = df[~df.sym.isin(["GRUPOSURA.CL", "PFGRUPSURA.CL", "ICOLCAP.CL", "PFAVAL.CL", "PFDAVVNDA.CL", "BOGOTA.CL", "PFCORFICOL.CL"])].head(4 if short else 8)
    out.append("   Mejores candidatas por puntaje (tendencia + rendimiento 10 años + poca correlación con tu bloque + valoración + liquidez):")
    for _, r in cands.iterrows():
        out.append(f"      • {r['name']}: puntaje {r.puntaje}/9, {'tendencia alcista' if r.trend else 'tendencia bajista'} ({r.d200:+.0%} vs promedio 200d), "
                   f"rend. 10 años {r.cagr10:+.0%} anual, peor caída {r.dd10:.0%}, correlación {r['corr']:.2f}, P/E {r.pe or float('nan'):.1f}, "
                   f"dividendo {r.dy or float('nan'):.1f}%, liquidez COP {r.liq_mcop:,.0f}M al día.")
    pick = A.get("picks", {}).get("colombia_acciones")
    pick_name = df[df.sym == pick].iloc[0]["name"] if pick and (df.sym == pick).any() else (pick or "ETF COLCAP")
    names = pick_name
    thin = cands[(cands.liq_mcop < 1000) & (cands.puntaje >= cands.puntaje.max() - 1)]
    col_amt = A["per_asset"].get(pick, 0) + A.get("deferred", {}).get(pick, 0)
    mini = pf.get("min_order_cop", 2_000_000)
    if over:
        out.append(f"   Mi decisión: NO compres acciones colombianas este mes (estás sobre tu objetivo). Cuando baje de él, la compra específica es UNA sola: {names}, no más bancos.")
    else:
        out.append(f"   Mi decisión: la ÚNICA acción colombiana a comprar es {names} (la mejor del filtro con liquidez suficiente). "
                   + (f"Este mes te toca COP {col_amt:,.0f}: " + (f"compra {names} por ese monto." if col_amt >= mini else f"aún no llega al mínimo de COP {mini:,.0f}; guárdalos en tu bolsillo y compra {names} al juntar el mínimo.")))
    for _, r in thin.iterrows():
        out.append(f"   {r['name']} tiene buen puntaje pero poca liquidez (COP {r.liq_mcop:,.0f}M al día): si la quieres, máximo ~2% del portafolio y compra por partes.")
    eco = df[df.sym == "ECOPETROL.CL"]
    if len(eco):
        c = data.close("ECOPETROL.CL")
        def cg(y):
            x = c[c.index >= c.index[-1] - __import__("pandas").Timedelta(days=int(y * 365.25))]
            return (x.iloc[-1] / x.iloc[0]) ** (1 / ((x.index[-1] - x.index[0]).days / 365.25)) - 1
        e = eco.iloc[0]
        out.append(f"   Ecopetrol (solo existe ordinaria): P/E {e.pe:.1f}, dividendo {e.dy:.1f}%, tendencia {'alcista' if e.trend else 'bajista'}. Su retorno depende de la ventana: "
                   f"{cg(10):+.0%} anual en 10 años pero {cg(15):+.0%} en 15. Es una apuesta cíclica (petróleo y política): máximo ~5% del portafolio.")
    return out


# ---------- resumen de acciones de hoy ----------
def today_actions(A: dict, sigs: dict, pf: dict, short: bool = True) -> list[str]:
    out = ["✅ QUÉ HACER HOY"]
    budget, fx = A["budget"], A["fx"]
    parts = [f"{SHORT(advisor.NAMES.get(c, c))} COP {v:,.0f}" for c, v, _ in A["lines"] if v > 1000]
    head = f"COP {budget:,.0f}" + (f" = aporte mensual COP {A['monthly']:,.0f} + tramo de tu USDC COP {A['tranche']:,.0f}" if A.get("tranche") else "")
    out.append(f"   1) APORTE DEL MES ({head}): " + "; ".join(parts) + ".")
    if any(k.startswith("cdt") for k in A["per_asset"]) and pf.get("cdt_existente"):
        out.append(f"      Ojo: el CDT nuevo ábrelo en una entidad DISTINTA de {pf['cdt_existente']['entidad']} (ya tienes COP {pf['cdt_existente']['valor_cop']:,.0f} allí, cerca del límite de cobertura de Fogafín).")
    if A["usd_cop"] > 0:
        if A.get("tranche"):
            usd_assets = A["usd_cop"] / A["fx"]
            to_cop = max(budget - A["usd_cop"] - A["monthly"], 0)
            out.append(f"      Origen del dinero: tu aporte de COP {A['monthly']:,.0f} + un tramo de USDC (≈ US${A['tranche'] / A['fx']:,.0f}). De ese USDC, ≈ US${usd_assets:,.0f} se quedan en dólares para los ETFs (si tu bróker no acepta USDC, "
                       f"hay que pasarlo a pesos y volver a cambiarlo, con COP 15,000 por operación) y ≈ COP {to_cop:,.0f} se pasan a pesos para las compras en pesos (CDT, acciones colombianas o bolsillo; 1 retiro: COP 15,000). {A['fxnote']}")
        else:
            out.append(f"      Cambia COP {A['usd_cop']:,.0f} a dólares (≈ US${A['usd_net']:,.2f} después de ~COP {A['fx_cost_cop']:,.0f} de costo de cambio). {A['fxnote']}")
    for c, v, ps in A["lines"]:
        for p in ps:
            out.append(f"         - {p}")
    acts = []
    for sym in pf["holdings_usd"]:
        sg = sigs.get(sym)
        if sym in CRYPTO and sg:
            acts.append(f"{sym.replace('-USD', '').replace('32196', '')}: " + held_advice(sg, pf).split(".")[0])
    out.append("   2) CRIPTO (tu plan: mantener): " + " | ".join(acts))
    c, st = sentiment.crypto(), sentiment.stocks()
    msg = []
    if c and c["label"] in ("MIEDO EXTREMO", "MIEDO"):
        msg.append("cripto en pánico: no vendas por miedo (a 12 meses la historia fue favorable), pero tampoco compres de más por eso solo")
    if st and st["vix"] >= 30:
        msg.append("acciones en pánico (VIX>30): históricamente buen momento para seguir aportando al S&P 500")
    elif st:
        msg.append(f"acciones: VIX {st['vix']:.0f}, sin pánico: aporta normal")
    out.append("   3) ÁNIMO DEL MERCADO: " + "; ".join(msg) + ".")
    ev = events.upcoming(14)
    out.append("   4) ATENCIÓN: " + (ev[0] + " Evita mover montos grandes ese día." if ev else "no hay eventos grandes en los próximos 14 días."))
    return out


def decisions_block(A: dict, sigs: dict, pf: dict, short: bool) -> list[str]:
    out = ["🔎 POR QUÉ CADA DECISIÓN (razones, noticias y cuánto podría subir o bajar)"]
    cur, tg, done = A["cur"], A["targets"], set()
    for k, v in sorted(A["per_asset"].items(), key=lambda kv: -kv[1]):
        if v < 1000 or k in done:
            continue
        done.add(k)
        if k.startswith("bolsillo"):
            out.append(f"🟡 GUARDAR en tu bolsillo COP {v:,.0f}: aún no llega al mínimo de COP {pf.get('min_order_cop', 2_000_000):,.0f} para comprar {', '.join(A.get('deferred', {})) or 'la posición elegida'}. "
                       "Se queda líquido (no en el CDT, que es a un año cerrado) y se compra cuando junte el mínimo.")
            continue
        if k.startswith(("cdt", "cuenta")):
            out.append(rationale.fixed_income_block(A["rt"], v, "Rendimiento fijo; sin necesidad de liquidez (tienes fondo de emergencia aparte)."))
            continue
        sg = sigs.get(k)
        if not sg:
            continue
        c = advisor.CLASS_OF.get(k, "acciones_eeuu")
        why = f"tu portafolio tiene {cur.get(c, 0) / A['total_now']:.0%} en {SHORT(advisor.NAMES.get(c, c))} y tu objetivo es {tg.get(c, 0):.0%}."
        if short:
            out += rationale.compact(k, sg, why)
        else:
            out.append(rationale.block(k, sg, "comprar", [why[0].upper() + why[1:], "Los aportes mensuales reparten el riesgo de precio en el tiempo."]))
        out += val_line(A, k)
        if not is_cop(k):
            out += fxmod.effect_lines(k, sg, pf, A["rt"], A.get("model"))
    for sym in pf["holdings_usd"]:
        if sym in CRYPTO and sigs.get(sym):
            if short:
                out += rationale.compact(sym, sigs[sym], held_advice(sigs[sym], pf).split(".")[0] + ".")
            else:
                out.append(rationale.block(sym, sigs[sym], "mantener", [held_advice(sigs[sym], pf)]))
            out += val_line(A, "CRIPTO")
            out += crypto_fundamentals.lines(sym)
            out += fxmod.effect_lines(sym, sigs[sym], pf, A["rt"], A.get("model"))
    return out


def val_line(A: dict, k: str) -> list[str]:
    M = A.get("model")
    if not M or k not in M["ev"]:
        return []
    e = M["ev"][k]
    return [f"   📐 Valoración: {e['label']}. Retorno esperado a largo plazo ≈ {e['er']:.1%} anual en pesos (±{e['unc']:.0%}). {e['why']}"]


def valuation_lines(A: dict, pf: dict, rt: dict, short: bool) -> list[str]:
    M = A.get("model")
    if not M:
        return []
    import allocation_model as am
    import numpy as np
    names = M["names"]
    cdt = rt["cdt_360"] / 100
    tot = A["total_now"]
    cls = {"CRIPTO": "cripto", "VOO": "acciones_eeuu", "ICOLCAP.CL": "colombia_acciones", "RENTA_FIJA": "renta_fija_cop"}
    cur_w = np.array([A["cur"].get(cls.get(k, ""), 0) / tot if k in cls else 0.0 for k in names])
    port = lambda w: (float(w @ M["mu"]), float(np.sqrt(w @ M["cov"] @ w)))
    cr, cv = port(cur_w); mr, mv = port(M["robust"])
    out = ["📐 VALORACIÓN, RETORNO ESPERADO Y OBJETIVOS DEL MODELO",
           "   (Retorno esperado a largo plazo en pesos = 60% valoración de hoy + 40% promedio histórico, más deriva del dólar; es una estimación con mucha incertidumbre.)",
           f"   {'activo':12}{'veredicto':>16}{'retorno esp.':>14}{'volatilidad':>13}{'hoy':>7}{'modelo':>8}"]
    for i, k in enumerate(names):
        out.append(f"   {k:12}{M['ev'][k]['label']:>16}{M['mu'][i]:>14.1%}{M['vol'][i]:>13.0%}{cur_w[i]:>7.0%}{M['robust'][i]:>8.0%}")
    out.append(f"   Tu portafolio invertido de hoy (sin el USDC por desplegar): retorno esperado ≈ {cr:.1%}, volatilidad ≈ {cv:.0%}. Portafolio del modelo: ≈ {mr:.1%}, volatilidad ≈ {mv:.0%}. Tu meta: 15%.")
    out.append(f"   Lectura: el modelo deja el riesgo en {mv / cv:.0%} del actual a cambio de un retorno esperado más bajo ({mr:.1%} contra {cr:.1%}). Con CAPE de {M['ev']['_meta']['cape']:.0f} el S&P 500 está caro, "
               f"y con el CDT a {cdt:.0%} el dinero seguro compite muy bien. Ningún activo líquido supera ampliamente al CDT salvo cripto, que a cambio tiene volatilidad de {M['vol'][0]:.0%}.")
    over = [(k, cur_w[i], M["robust"][i]) for i, k in enumerate(names) if cur_w[i] > M["robust"][i] + 0.05]
    if over:
        out.append("   Rebalanceo: sobreponderadas frente al modelo: " + ", ".join(f"{k} {a:.0%} contra {b:.0%}" for k, a, b in over)
                   + ". Por tu decisión (cripto: mantener hasta recuperar; bolsa colombiana: sin ventas por señal) no se venden; los aportes nuevos irán a lo que falta.")
    if not short:
        out.append("   Qué sostiene cada estimación:")
        for k in names:
            out.append(f"      • {k}: {M['ev'][k]['why']}")
        m = M["ev"]["_meta"]
        out.append(f"   Supuestos: deriva del dólar {m['drift']:+.1%} al año (inflación Colombia 4% contra EE. UU. {m['infl_us']:.1%}); tasa real a 10 años en EE. UU. {m['real10']:.1%}.")
        out.append("   Sensibilidad al dólar (tu visión es la palanca más importante):")
        out += am.sensitivity(pf, rt)
        out.append("   Frontera: ¿cuánto riesgo exige cada retorno esperado?")
        out += am.frontier(M)
        out.append("   Límites del modelo: los retornos esperados por valoración son aproximados y la valoración falla como señal de corto plazo (el S&P 500 lleva años 'caro' y siguió subiendo); "
                   "no pude validarlo con una prueba histórica propia porque no tengo series de utilidades. Por eso uso límites por activo y promedio de 300 variaciones de los supuestos.")
    return out


def portfolio_lines(A: dict, pf: dict, sigs: dict, fx: float, short: bool) -> list[str]:
    out = ["🧳 TU PORTAFOLIO (valores en COP al dólar de hoy)"]
    tot = A["total_now"]
    for c, v in sorted(A["cur"].items(), key=lambda kv: -kv[1]):
        t = A["targets"].get(c)
        out.append(f"   {advisor.NAMES.get(c, c)}: COP {v:,.0f} ({v / tot:.0%})" + (f" | objetivo {t:.0%}" if t is not None else ""))
    out.append(f"   TOTAL conocido: COP {tot:,.0f}")
    crypto = {s: v for s, v in A["by_asset"].items() if s in CRYPTO}
    if crypto:
        ctot = sum(crypto.values())
        out.append(f"   ⚠️ Cripto = {ctot / tot:.0%} de tu total (objetivo {A['targets'].get('cripto', 0):.0%}): "
                   + ", ".join(f"{s.replace('-USD', '')} {v / ctot:.0%}" for s, v in sorted(crypto.items(), key=lambda kv: -kv[1])) + ".")
        if A["crypto_over"] > 0:
            out.append(f"   Con tus aportes nuevos (sin añadir cripto) llegarías al objetivo en ≈ {A['crypto_over_months']:.0f} meses si el precio no cambia.")
        if not short:
            avg, _ = advisor.correlation(list(crypto))
            if avg is not None:
                out.append(f"   Correlación media entre tus criptos (último año): {avg:.2f}" + (": se mueven casi juntas." if avg > 0.6 else "."))
    for w in A["warns"]:
        out.append("   ❓ " + w)
    col = pf["colombia_cop"]
    for k, w in (col.get("composicion") or {}).items():
        sg = sigs.get(k)
        out.append(f"   • {k} (COP {col['value'] * w:,.0f}): " + (f"{sg.action}, {sg.price / sg.sma200 - 1:+.0%} vs promedio 200d; mantén, sin vender por señal." if sg else "sin datos"))
    out.append("   Tus criptos frente a tu precio promedio:")
    for sym, h in pf["holdings_usd"].items():
        s, avg = sigs.get(sym), h.get("avg_price_usd")
        if s and avg and sym in CRYPTO:
            out.append(f"      • {sym.replace('-USD', '').replace('32196', '')}: ${s.price:,.2f} contra ${avg:,.0f} ({s.price / avg - 1:+.0%}); necesita {avg / s.price - 1:+.0%} para recuperar.")
    trm = pf.get("trm_compras_cripto_voo")
    if trm and A["fx"] < trm:
        out.append(f"   Además, el dólar bajó de ≈{trm:,.0f} a {A['fx']:,.0f} ({A['fx'] / trm - 1:+.0%}): en pesos tu resultado en cripto es peor que en dólares.")
    return out


def costs_lines(A: dict, pf: dict) -> list[str]:
    cs = pf.get("costos", {})
    if "cambio_cop_fijo" in cs:
        pct = A["fx_cost_cop"] / A["usd_cop"] if A["usd_cop"] else 0
        return [f"💸 COSTOS DE ESTE APORTE: un solo cambio a dólares = COP {A['fx_cost_cop']:,.0f} fijos ({pct:.2%} de lo que cambias). "
                f"Cada retiro cuesta COP {cs.get('retiro_cop_fijo', 0):,.0f}. Como el costo es fijo, haz un solo cambio al mes y, cuando vendas, retira en pocas veces y por montos grandes."]
    return [f"💸 COSTOS ESTIMADOS: cambio ≈ COP {A['fx_cost_cop']:,.0f} (supuesto)."]


def tes_lines(rt: dict) -> list[str]:
    c = rt.get("tes_curva", {})
    return ["🏦 TES Y BANCO DE LA REPÚBLICA",
            f"   TES a 10 años: {c.get('10y', rt['tes_10y'])}% (curva incompleta: {c.get('nota', '')}). CDT a 360 días: {rt['cdt_360']}%. Un TES fija la tasa por más años, pero su precio sube o baja si cambian las tasas; un CDT a 360 días no tiene riesgo de precio.",
            f"   Tasa del Banrep {rt['tasa_banrep']}%. Reuniones con decisión de tasa en 2027: " + ", ".join(rt.get("banrep_reuniones_2027", [])) + ". " + rt.get("banrep_nota", "")]


def _net_total(A: dict, pf: dict) -> float:
    inm = pf.get("inmuebles", {})
    return (A["total_now"] + A.get("usdc_cop", 0) + pf["bolsillos"]["value"] + (inm.get("valor_cop", 0) - (inm.get("deuda_cop") or 0))
            + pf.get("prestamos", {}).get("valor_cop", 0) + pf.get("ahorro_empresa", {}).get("valor_cop", 0)
            + sum(pf.get(k, {}).get("valor_cop", 0) for k in ("bancolombia_ahorro", "caja_compensacion", "efectivo_operativo")))


def _prep(sigs, pf, usd, fed):
    A = advisor.plan(sigs, pf, fed, usd)
    ledger.snapshot(A["total_now"], usd["rate"], A["cur"])
    signal_log.record(sigs)
    return A


def build_short(sigs: dict, fed: dict, usd: dict, pf: dict, symbols: list[str]) -> str:
    A = _prep(sigs, pf, usd, fed)
    out = [f"📊 INFORME {dt.date.today():%d-%m-%Y} (versión corta; pide 'informe completo' para más detalle)\n"]
    out += quality_lines(symbols) + [""]
    out += today_actions(A, sigs, pf) + [""]
    import fx_model
    out += fx_model.lines(pf, usd, A["rt"], True) + [""]
    out += decisions_block(A, sigs, pf, True) + [""]
    out += networth.lines(A, pf, A["rt"]) + [""]
    out += entities.lines(A, pf, _net_total(A, pf)) + [""]
    out += goal.lines(pf, A["rt"], True, A) + [""]
    out += goal.meta_lines(A, pf) + [""]
    out += opportunity.lines(pf, A["rt"], sigs) + [""]
    out += valuation_lines(A, pf, A["rt"], True) + [""]
    out += risk.lines(A, pf, True) + [""]
    out += macro_us.lines()[:1] + [""]
    out += income.lines(A, pf) + [""]
    out += portfolio_lines(A, pf, sigs, usd["rate"], True) + [""]
    out += colombia_lines(A, pf, True) + [""]
    out += costs_lines(A, pf) + [""]
    out += [l for l in ledger.results(usd["rate"]) if l.startswith(("📒", "   TOTAL", "   Desde"))] + [""]
    out.append("Más: --full (todo), --resultados, --detail TICKER, --news. " + DISCLAIMER)
    return "\n".join(out)


def build_full(sigs: dict, fed: dict, usd: dict, pf: dict, symbols: list[str]) -> str:
    A = _prep(sigs, pf, usd, fed)
    fx, rt = usd["rate"], A["rt"]
    out = [f"📊 INFORME COMPLETO {dt.date.today():%d-%m-%Y} (largo plazo, para Colombia)\n"]
    out += quality_lines(symbols) + [""]
    out += today_actions(A, sigs, pf) + [""]
    out.append("😨 SENTIMIENTO DEL MERCADO")
    out += ["   " + l for l in sentiment.crypto_lines() + sentiment.stock_lines()]
    out.append(f"\n🏦 FED: {fed['label']}")
    out += ["   " + l for l in fed["lines"]]
    infl = rt["inflacion_anual"]
    out.append(f"\n🇨🇴 TASAS EN COLOMBIA (actualizadas {rt['actualizado']})")
    out.append(f"   Banco de la República {rt['tasa_banrep']}% | inflación {infl}% | DTF {rt['dtf']}%")
    for k, n in [("cuenta_remunerada", "Cuenta remunerada"), ("cdt_180", "CDT 180 días"), ("cdt_360", "CDT 360 días"), ("tes_10y", "TES 10 años")]:
        out.append(f"   {n}: {rt[k]}% E.A. (real ≈ {advisor.real(rt[k], infl):+.1f}% sobre inflación)")
    out.append("\n💵 DÓLAR / PESO")
    out += ["   " + l for l in usd["lines"]]
    ev = events.upcoming(45)
    if ev:
        out.append("\n📅 PRÓXIMOS EVENTOS")
        out += ["   • " + e for e in ev]
    out.append("")
    import fx_model
    out += fx_model.lines(pf, usd, A["rt"], False) + [""]
    out += goal.lines(pf, A["rt"], False, A) + [""]
    out += valuation_lines(A, pf, A["rt"], False) + [""]
    out += risk.lines(A, pf, False) + [""]
    out += macro_us.lines() + [""]
    out += income.lines(A, pf) + [""]
    out += alerts.lines(A, sigs, pf, usd, A["rt"]) + [""]
    cal = events.holdings_calendar(["CIB", "PFGRUPSURA.CL", "VOO", "ECOPETROL.CL", "GEB.CL", "ISA.CL", "AAPL", "MSFT", "NVDA"], 90)
    out += (["📅 FECHAS DE TUS ACCIONES Y CANDIDATAS (próximos 90 días)"] + ["   • " + c for c in cal] + [""]) if cal else []
    out += factors.lines(["CIB", "PFGRUPSURA.CL"], False) + [""]
    out += benchmarks.lines(pf, A["rt"], False) + [""]
    out += networth.lines(A, pf, A["rt"]) + [""]
    out += goal.meta_lines(A, pf) + [""]
    out += goal.required_table(A, pf) + [""]
    out += opportunity.lines(pf, A["rt"], sigs) + [""]
    out += tes_lines(A["rt"]) + [""]
    out += portfolio_lines(A, pf, sigs, fx, False) + [""]
    out.append("📉 SEÑALES DE TUS POSICIONES")
    for sym in pf["holdings_usd"]:
        s = sigs.get(sym)
        if s:
            v = pf["holdings_usd"][sym].get("value_usd")
            out.append(f"• {sym}{f' (tienes US${v:,.0f})' if v else ''} {price(s, fx)}: {s.action}\n   {s.reasons[0]}\n   → {held_advice(s, pf)}")
    out.append(f"\n🗓️ DÓNDE METER LOS COP {A['budget']:,.0f} ESTE MES")
    out.append(f"   Clima de mercado: {A['climate']}  (" + "; ".join(A["climate_why"]) + ")")
    for c, v, parts in A["lines"]:
        out.append(f"   • {advisor.NAMES.get(c, c)}: COP {v:,.0f} ({v / A['budget']:.0%})")
        out += [f"       - {p}" for p in parts]
    if A["usd_cop"] > 0 and sigs.get("VOO"):
        out.append("   Tu bróker vende fracciones: compra VOO por el monto exacto en dólares.")
    out += ["   ℹ️ " + n for n in A["notes"]]
    out += [""] + costs_lines(A, pf) + [""]
    out += decisions_block(A, sigs, pf, False) + [""]
    out += colombia_lines(A, pf, False) + [""]
    out.append("🇨🇴 MERCADO COLOMBIANO (señales)")
    for sym in config.WATCHLIST["colombia"]:
        s = sigs.get(sym)
        if s:
            out.append(f"• {sym} {price(s, fx)}: {s.action} ({s.price / s.sma200 - 1:+.1%} vs promedio 200d)")
    out.append("\n📋 OTROS ACTIVOS DE LA LISTA")
    for grp in ("etf", "acciones", "diversificadores"):
        for sym in config.WATCHLIST[grp]:
            s = sigs.get(sym)
            if s and sym not in pf["holdings_usd"]:
                out.append(f"• {sym} {price(s, fx)}: {s.action} ({s.price / s.sma200 - 1:+.1%} vs promedio 200d)")
    out.append("")
    out += ledger.results(fx) + [""]
    out.append("💼 IMPUESTOS")
    out += ["   " + n for n in taxes.NOTES]
    out.append("\n" + DISCLAIMER)
    return "\n".join(x for x in out if x is not None)
