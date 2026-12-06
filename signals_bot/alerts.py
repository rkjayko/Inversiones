"""Qué vigilar: niveles y condiciones que cambiarían una decisión (sin tareas automáticas: se revisan al abrir el chat)."""
import advisor
from fmt import money


def lines(A: dict, sigs: dict, pf: dict, usd: dict, rt: dict) -> list[str]:
    out = ["⏰ QUÉ VIGILAR (condiciones que cambiarían una decisión)"]
    for sym, h in pf["holdings_usd"].items():
        s, avg = sigs.get(sym), h.get("avg_price_usd")
        if s and avg and sym.endswith("-USD"):
            out.append(f"   • {sym.replace('-USD', '').replace('32196', '')}: vender solo si recupera ${avg:,.0f} (hoy {s.price / avg - 1:+.0%}) Y luego cierra bajo ${s.exit_level:,.2f}. "
                       f"Vuelve su tendencia alcista sobre ${s.entry_level:,.2f} ({s.entry_level / s.price - 1:+.0%}).")
    v = sigs.get("VOO")
    if v:
        out.append(f"   • VOO: la tendencia alcista vuelve sobre ${v.entry_level:,.2f} ({v.entry_level / v.price - 1:+.0%}); se rompe bajo ${v.exit_level:,.2f} ({v.exit_level / v.price - 1:+.0%}).")
    spot = usd["rate"]
    out.append(f"   • Dólar: sobre {spot * 1.07:,.0f} (+7%) o bajo {spot * 0.93:,.0f} (−7%) reviso la visión del dólar y el reparto.")
    out.append("   • VIX sobre 30: pánico en acciones; históricamente buen momento para aportar al S&P 500. Fed 9-dic: ver calendario.")
    out.append(f"   • CDT: si la tasa a 360 días baja de {max(rt['cdt_360'] - 1.5, 0):.1f}% (hoy {rt['cdt_360']}%), el modelo vuelve a repartir menos a renta fija.")
    tg = A["targets"]
    col, tot = A["cur"].get("colombia_acciones", 0), A["total_now"]
    if col / tot > tg["colombia_acciones"]:
        out.append(f"   • Bolsa colombiana: sobre su objetivo ({col / tot:.0%} contra {tg['colombia_acciones']:.0%}). Cuando baje de él, el aporte va a Ecopetrol, GEB y el ETF COLCAP.")
    drift = [(advisor.NAMES.get(c, c).split(" (")[0], A["cur"].get(c, 0) / tot, t) for c, t in tg.items() if abs(A["cur"].get(c, 0) / tot - t) > 0.05]
    if drift:
        out.append("   • Desvíos de más de 5 puntos frente a tu objetivo: " + ", ".join(f"{n} {a:.0%} contra {t:.0%}" for n, a, t in drift) + ".")
    return out
