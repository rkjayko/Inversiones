"""Ingreso estimado por dividendos de tus posiciones (como Sharesight y Empower)."""
import yfinance as yf


def lines(A: dict, pf: dict) -> list[str]:
    rows, total = [], 0.0
    col = pf["colombia_cop"]
    items = [(k, col["value"] * w) for k, w in (col.get("composicion") or {}).items()]
    items += [(s, A["by_asset"].get(s, 0)) for s in pf["holdings_usd"] if not s.endswith("-USD")]
    for k, v in items:
        try:
            dy = yf.Ticker(k).info.get("dividendYield")
        except Exception:
            dy = None
        if dy and v:
            total += v * dy / 100
            rows.append(f"{k} {dy:.1f}% (≈ COP {v * dy / 100:,.0f} al año)")
    if not rows:
        return []
    return [f"💰 DIVIDENDOS ESTIMADOS: " + "; ".join(rows) + f". Total ≈ COP {total:,.0f} al año (≈ COP {total / 12:,.0f} al mes), solo de estas posiciones. "
            "Las criptos no pagan dividendos."]
