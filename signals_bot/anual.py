"""Revisión anual (--anual): ¿cumpliste el plan?, rentabilidad, deriva, contrapartes, meta y tareas del año que viene."""
import datetime as dt
import pandas as pd
import entities
import goal
import ledger
import performance
import portfolio
import rebalance
def _year_flows(year: int) -> tuple[int, float, int]:
    df = ledger._read()
    if df.empty:
        return 0, 0.0, 0
    df = df[pd.to_datetime(df.fecha).dt.year == year]
    ap = df[df.tipo == "aporte"]
    return len(ap), float(ap.monto_cop.sum()), int(df.tipo.isin(["compra", "venta"]).sum())
def lines(A: dict, pf: dict, net_total: float) -> list[str]:
    today = dt.date.today()
    n, total, ops = _year_flows(today.year)
    plan = pf["monthly_budget_cop"]
    meses = today.month
    out = [f"🗓️ REVISIÓN ANUAL {today.year}", ""]
    out.append("1) ¿Cumpliste el plan de aportes?")
    out.append(f"   Aportes registrados en {today.year}: {n} por COP {total / 1e6:,.1f}M; compras/ventas: {ops}. Plan vigente: COP {plan / 1e6:,.1f}M al mes (≈ COP {plan * 12 / 1e6:,.0f}M al año).")
    if n < meses - 1:
        out.append(f"   ⚠️ Hay menos aportes registrados ({n}) que meses transcurridos ({meses}). Si aportaste y no lo anotaste, usa --aporte; el historial real depende de eso.")
    out.append("")
    out.append("2) Rentabilidad")
    import json
    from pathlib import Path
    rt = json.loads((Path(__file__).with_name("rates.json")).read_text())
    out += performance.lines(rt, pf.get("meta", {}).get("rentabilidad_anual_cop", 0.15))
    nw = performance.net_worth_change()
    if nw:
        out.append("   " + nw)
    out.append("")
    out += rebalance.lines(A, pf)
    out.append("")
    out.append("3) Contrapartes")
    al = entities.alerts(A, pf, net_total)
    out += ["   " + a for a in al] or ["   Sin concentraciones sobre tus topes."]
    out.append("")
    g = goal.quick(A, pf)
    if g:
        out.append("4) Meta")
        out.append(f"   Avance {g['avance']:.0%} de COP {g['meta']:,.0f}M. Retorno anual necesario ≈{g['necesario']:.0%}; a 13% llegas en {g['anios13']:.1f} años.")
        out.append("")
    nxt = portfolio.budget_for(pf, today.replace(year=today.year + 1))
    out += ["5) Tareas del año que viene",
            f"   • Aporte mensual desde enero: COP {nxt / 1e6:,.1f}M (sube {portfolio.growth(pf):.1%}: inflación + extra).",
            "   • Actualiza rates.json, valuation.json y fx_view.json (el resumen te dice cuáles están vencidos).",
            "   • Pide la ficha técnica de Protección (% real en acciones de las cesantías) y reemplaza los costos supuestos por los reales en portfolio.json > costos.",
            "   • Revisa si el CDT de Pibank vence este año y dónde abrir el nuevo (otra entidad; Fogafín ≈ COP 50M por entidad).",
            "   • Anota en el libro (--compra/--aporte) todo lo que falte y corre --html para guardar la foto del patrimonio.",
            "   • Lee --plan y cambia reglas solo ahora, con calma, no en una caída.",
            "   • Impuestos: confirma con un contador la declaración de renta y de activos en el exterior (tienes activos fuera por encima del umbral de la DIAN)."]
    return out
