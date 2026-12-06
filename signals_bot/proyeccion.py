"""Proyección mes a mes hasta fin de 2027 (o el horizonte que pidas): qué debería pasar con tus aportes, tu reparto y tu patrimonio.
Simula 3 escenarios con bloques de historia real desde 2018 (cripto, S&P, COLCAP, diversificadores, dólar) y reglas de tu plan:
aporte mensual con alza anual, USDC en 3 tramos, nada va a cripto, el aporte llena la brecha frente al objetivo por clase."""
import datetime as dt
import numpy as np
import pandas as pd
import allocation_model
import goal
import portfolio

CLASSES = ["cripto", "acciones_eeuu", "colombia_acciones", "diversificadores", "renta_fija_cop"]
PRUDENT = {"cripto": .15, "acciones_eeuu": .12, "colombia_acciones": .10, "diversificadores": .08, "renta_fija_cop": .12}


def _scenarios(pf: dict, rt: dict, rf: float) -> dict[str, pd.DataFrame]:
    base = goal._returns(rf)
    ev = allocation_model.compute(pf, rt)["ev"]
    er = {"cripto": ev["CRIPTO"]["er"], "acciones_eeuu": ev["VOO"]["er"], "colombia_acciones": ev["ICOLCAP.CL"]["er"],
          "diversificadores": 0.4 * ev["GLD"]["er"] + 0.4 * ev["VXUS"]["er"] + 0.2 * ev["SCHD"]["er"], "renta_fija_cop": rf}

    def shifted(target: dict) -> pd.DataFrame:
        r = base.copy()
        for c, t in target.items():
            if c == "renta_fija_cop":
                r[c] = (1 + t) ** (1 / 365) - 1
            else:
                lg = np.log1p(r[c])
                r[c] = np.expm1(lg - lg.mean() + np.log(1 + t) / 365)
        return r
    return {"historia desde 2018": base, "valoración actual (modelo)": shifted(er), "prudente": shifted({**PRUDENT, "renta_fija_cop": rf})}


def _fixed(pf: dict, years: float, casas: float) -> float:
    """Patrimonio no líquido a `years` años: casas, préstamos, cesantías, ahorro de empresa, bolsillos y ahorros pequeños."""
    g = lambda v, r: v * (1 + r) ** years
    ces = pf["cesantias"]["value"]
    small = sum(pf.get(k, {}).get("valor_cop", 0) for k in ("caja_compensacion", "efectivo_operativo"))
    return (g(pf["inmuebles"]["valor_cop"], casas) + g(pf["prestamos"]["valor_cop"], pf["prestamos"].get("rendimiento_supuesto", .10))
            + g(ces, .09) + g(pf.get("ahorro_empresa", {}).get("valor_cop", 0), pf.get("ahorro_empresa", {}).get("rendimiento_supuesto", .09))
            + g(pf["bolsillos"]["value"], pf["bolsillos"]["tasa_ea"] / 100) + g(pf.get("bancolombia_ahorro", {}).get("valor_cop", 0), .07) + small)


def run(A: dict, pf: dict, end: dt.date = dt.date(2027, 12, 31), sims: int = 1500, seed: int = 27, aporte: float | None = None, step: int = 91) -> dict:
    plan_start = dt.date.fromisoformat(pf.get("aporte", {}).get("inicio", dt.date.today().isoformat()))
    start = max(plan_start, dt.date.today().replace(day=1))
    days = (end - start).days
    months = max(int(days // 30.4) + 1, 1)
    targets = {c: float(A["targets"].get(c, 0)) for c in CLASSES}
    cur = {c: float(A["cur"].get(c, 0)) for c in CLASSES}
    usdc = float(A.get("usdc_cop", 0))
    tr_n = pf.get("usdc", {}).get("tramos", 3) - pf.get("usdc", {}).get("tramos_hechos", 0)
    tranche = usdc / tr_n if tr_n > 0 else 0.0
    rt = A["rt"]
    rf = rt["cdt_360"] / 100
    scen = _scenarios(pf, rt, rf)
    out = {"meses": months, "inicio": start, "fin": end, "res": {}, "flows": [], "rf": rf}
    inc = portfolio.growth(pf)
    base_budget = pf["monthly_budget_cop"]
    base_amt = aporte if aporte is not None else pf.get("aporte", {}).get("base_cop", base_budget)
    for name, r in scen.items():
        arr = r[CLASSES].values
        N, blk = len(arr), 30
        rng = np.random.default_rng(seed)
        idx = ((rng.integers(0, N, (sims, days // blk + 2))[:, :, None] + np.arange(blk)[None, None, :]) % N).reshape(sims, -1)[:, :days]
        v = np.tile(np.array([cur[c] for c in CLASSES]), (sims, 1))
        tg = np.array([targets[c] for c in CLASSES])
        noadd = np.array([c == "cripto" for c in CLASSES])
        path, total_in, flows = [], 0.0, []
        for d in range(days + 1):
            if d % 30 == 0 and d // 30 < months:
                m = d // 30
                # el aporte sube `inc` cada 12 meses desde el inicio del plan (aporte.inicio)
                when = (start.year * 12 + start.month - 1 + m)
                years_in = max(0, (when - (plan_start.year * 12 + plan_start.month - 1)) // 12)
                budget = base_amt * (1 + inc) ** years_in
                amt = budget + (tranche if m < tr_n else 0.0)
                total_in += amt
                flows.append((d, amt))
                gap = np.clip(tg[None, :] * (v.sum(axis=1, keepdims=True) + amt) - v, 0, None)
                gap[:, noadd] = 0
                s = gap.sum(axis=1, keepdims=True)
                fallback = np.where(noadd, 0, tg); fallback = fallback / fallback.sum()
                w = np.where(s > 0, gap / np.where(s == 0, 1, s), fallback[None, :])
                v = v + amt * w
            if d < days:
                v = v * (1 + arr[idx[:, d]])
            if d % step == 0 or d == days:
                path.append((d, v.sum(axis=1).copy()))
        final = v.sum(axis=1)
        years = days / 365
        cdt_alt = sum(cur.values()) * (1 + rf) ** years + sum(a * (1 + rf) ** ((days - d0) / 365) for d0, a in flows)   # mismos flujos, todo a CDT
        out["res"][name] = {"final": final, "w": (v / final[:, None]).mean(axis=0), "path": path, "total_in": total_in, "cdt_ref": cdt_alt,
                            "casas": 0.10 if name != "prudente" else 0.07, "crypto_share": None}
        out["flows"] = flows
        out["ley"] = {"inicial": sum(cur.values()), "usdc": usdc, "aportes": total_in, "cdt_ref": cdt_alt, "years": years}
    return out


def lines(A: dict, pf: dict, fin: dt.date = dt.date(2027, 12, 31)) -> list[str]:
    R = run(A, pf, fin)
    ini, years = R["ley"]["inicial"], R["ley"]["years"]
    rf = A["rt"]["cdt_360"] / 100
    meta = pf.get("meta_patrimonio", {})
    net0 = sum(A["cur"].values()) + A.get("usdc_cop", 0) + _fixed(pf, 0, 0.10)
    out = [f"🔮 PROYECCIÓN HASTA {fin:%d-%m-%Y} ({R['meses']} meses de aporte desde {R['inicio']:%m-%Y}; inversiones de hoy COP {ini / 1e6:,.1f}M + USDC COP {R['ley']['usdc'] / 1e6:,.1f}M por desplegar + aportes mensuales; total puesto ≈ COP {(ini + R['ley']['aportes']) / 1e6:,.1f}M)",
           "   Reglas simuladas: aporte mensual con su alza anual, USDC en 3 tramos, nada va a cripto, el aporte llena la brecha frente al objetivo por clase, sin ventas."]
    cdt_all = R['ley']['cdt_ref']
    out.append(f"   Referencia: llevar todo (hoy, USDC y aportes) a CDT al {rf:.0%} daría ≈ COP {cdt_all / 1e6:,.0f}M al final.")
    out.append(f"   {'Escenario':<30}{'P10':>9}{'Mediana':>10}{'P90':>9}   mejor que CDT   bajo lo aportado")
    for name, s in R["res"].items():
        f = s["final"]
        p = np.percentile(f, [10, 50, 90]) / 1e6
        out.append(f"   {name:<30}{p[0]:>8,.0f}M{p[1]:>9,.0f}M{p[2]:>8,.0f}M   {(f > cdt_all).mean():>10.0%}   {(f < ini + R['ley']['aportes']).mean():>12.0%}")
    out.append("   Reparto promedio al final (mediana de escenarios): " + " | ".join(
        f"{c.replace('_', ' ')} {np.mean([s['w'][i] for s in R['res'].values()]):.0%}" for i, c in enumerate(CLASSES)))
    out.append("   Evolución de la mediana (COP M): " + " → ".join(
        f"{(R['inicio'] + dt.timedelta(days=d)):%b-%y} {np.median(v) / 1e6:,.0f}" for d, v in R["res"]["valoración actual (modelo)"]["path"]) + "  (escenario valoración)")
    yrs = R["ley"]["years"]
    out.append("   Patrimonio TOTAL al final (con casas, préstamos, cesantías, bolsillos):")
    for name, s in R["res"].items():
        fixed = _fixed(pf, yrs, s["casas"])
        p = np.percentile(s["final"], [10, 50, 90]) / 1e6 + fixed / 1e6
        need = (meta.get("cop", 2e9) / net0) ** (1 / max(meta.get("anios", 7), 1)) - 1 if meta else 0
        out.append(f"   • {name:<30} P10 {p[0]:,.0f}M | mediana {p[1]:,.0f}M | P90 {p[2]:,.0f}M  (casas {s['casas']:.0%}; mediana = {p[1] * 1e6 / net0 - 1:+.0%} sobre hoy)")
    if meta:
        need_end = net0 * (meta["cop"] / net0) ** (yrs / meta["anios"])
        out.append(f"   Camino a COP {meta['cop'] / 1e6:,.0f}M en {meta['anios']} años: para ir en ritmo (crecimiento parejo) deberías estar en ≈ COP {need_end / 1e6:,.0f}M a esa fecha.")
    return out
