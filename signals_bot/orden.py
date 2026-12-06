"""Orden de ejecución del aporte: qué comprar, cuánto en COP y USD, y cuánto cambiar a dólares. Lista para copiar, sin razonar."""
import advisor
from fmt import money
SHORT = {"cdt_360": "CDT 360 (entidad distinta de Pibank)", "bolsillo": "Bolsillo (acumula; no llega al mínimo)"}
def rows(A: dict) -> list[dict]:
    fx = A["fx"]
    out = []
    for k, v in sorted(A["per_asset"].items(), key=lambda kv: -kv[1]):
        if v < 1000:
            continue
        usd = advisor.CLASS_OF.get(k) in advisor.USD_CLASSES
        out.append({"activo": SHORT.get(k, k.replace(".CL", "")), "cop": float(v), "usd": float(v / fx) if usd else None, "en_usd": usd})
    return out
def lines(A: dict) -> list[str]:
    fx, R = A["fx"], rows(A)
    usd_total = sum(r["usd"] for r in R if r["en_usd"])
    usdc_usd = A.get("tranche", 0) / fx
    cambiar = max(usd_total - usdc_usd, 0)
    out = [f"🧾 ORDEN DEL MES (aporte COP {A['budget'] / 1e6:,.2f}M; USD/COP {fx:,.0f})"]
    out.append(f"   {'Activo':<38}{'COP':>14}{'USD':>10}")
    for r in R:
        out.append(f"   {r['activo']:<38}{r['cop']:>14,.0f}{('%.0f' % r['usd']) if r['usd'] else '—':>10}")
    steps = []
    if cambiar > 0:
        steps.append(f"1) Cambia COP {cambiar * fx:,.0f} a dólares en UNA sola operación (≈ US${cambiar:,.0f}; costo fijo COP {A.get('fx_cost_cop', 0):,.0f}).")
    if usdc_usd > 0:
        steps.append(f"{len(steps) + 1}) Usa US${usdc_usd:,.0f} de tu USDC para parte de las compras en dólares (tramo del mes).")
    if usd_total:
        steps.append(f"{len(steps) + 1}) Compra en el bróker los montos en USD (hay fracciones).")
    steps.append(f"{len(steps) + 1}) Registra: main.py --aporte {A['monthly']:.0f} y --compra TICKER USD por cada compra (nota 'usdc' si salió del USDC).")
    return out + ["   " + s for s in steps]
