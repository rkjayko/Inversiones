"""Rebalanceo por bandas: avisa cuando una clase se aleja de su objetivo y dice cómo corregirlo (primero con aportes, sin vender)."""
NAMES = {"cripto": "Cripto", "acciones_eeuu": "Acciones EE. UU.", "colombia_acciones": "Bolsa colombiana",
         "diversificadores": "Diversificadores", "renta_fija_cop": "Renta fija COP"}
def drift(A: dict, pf: dict) -> list[dict]:
    """Una fila por clase: peso actual, objetivo, desvío, si está fuera de banda y cuánto falta/sobra en COP."""
    cfg = pf.get("rebalanceo", {})
    band, rel = cfg.get("banda_pp", 5) / 100, cfg.get("banda_relativa", 0.25)
    total, budget = A["total_now"], A["budget"]
    rows = []
    for k in sorted(set(A["cur"]) | set(A["targets"])):
        cur, t = A["cur"].get(k, 0.0), float(A["targets"].get(k, 0.0))
        w = cur / total if total else 0.0
        dev = w - t
        out = abs(dev) > band or (t > 0 and abs(dev) / t > rel and abs(dev) > band / 2)
        gap = t * (total + budget) - cur                      # >0: falta; <0: sobra
        rows.append({"clase": k, "peso": w, "objetivo": t, "desvio": dev, "fuera": out, "gap": gap,
                     "meses": (-gap / A["monthly"]) if gap < 0 and A["monthly"] else 0.0})
    return sorted(rows, key=lambda r: -abs(r["desvio"]))
def _action(r: dict, pf: dict) -> str:
    sobre = r["desvio"] > 0
    if r["clase"] == "cripto":
        return "no añadir; por tu regla solo se vende si recupera su precio promedio y rompe la tendencia"
    if sobre:
        return f"no añadir; con el aporte actual se diluye en ≈ {max(r['meses'], 1):.0f} mes(es). Vender solo si no hay otra salida y supera COP {pf.get('min_order_cop', 2_000_000) / 1e6:,.0f}M"
    return f"dirigir aporte: faltan ≈ COP {r['gap'] / 1e6:,.1f}M"
def lines(A: dict, pf: dict) -> list[str]:
    cfg = pf.get("rebalanceo", {})
    out = [f"⚖️ REBALANCEO (banda ±{cfg.get('banda_pp', 5)} puntos o {cfg.get('banda_relativa', 0.25):.0%} del objetivo)"]
    rows = drift(A, pf)
    for r in rows:
        mark = "🔴 FUERA" if r["fuera"] else "🟢 dentro"
        out.append(f"   • {NAMES.get(r['clase'], r['clase'])}: {r['peso']:.0%} vs objetivo {r['objetivo']:.0%} ({r['desvio'] * 100:+.0f} pp) {mark}"
                   + (f" → {_action(r, pf)}" if r["fuera"] else ""))
    if not any(r["fuera"] for r in rows):
        out.append("   Todo dentro de banda: no hay que corregir nada, sigue con el aporte normal.")
    out.append("   Nota: los objetivos vienen del modelo por valoración y pueden moverse; la desviación mide la distancia a ese objetivo de hoy, no un error tuyo. La cripto no se vende por rebalanceo (decisión tuya).")
    return out
def summary(A: dict, pf: dict) -> str:
    out = [r for r in drift(A, pf) if r["fuera"]]
    if not out:
        return "Rebalanceo: todo dentro de banda."
    return "Rebalanceo: " + "; ".join(f"{NAMES.get(r['clase'], r['clase'])} {r['peso']:.0%} vs {r['objetivo']:.0%}" for r in out[:3]) + " (fuera de banda; detalle: --rebalanceo)"
