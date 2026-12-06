"""Lotes (FIFO) y atribución de resultados por posición. Base para decidir qué lote vender y para tus impuestos (confírmalo con un contador)."""
import datetime as dt
import pandas as pd
import data
import ledger


def fifo() -> dict[str, list[dict]]:
    """Lotes abiertos por activo, aplicando las ventas del libro por FIFO."""
    df = ledger._read()
    lots: dict[str, list[dict]] = {}
    for _, r in df[df.tipo.isin(["posicion_inicial", "compra", "venta"])].sort_values("fecha", kind="stable").iterrows():
        L = lots.setdefault(r.activo, [])
        if r.tipo == "venta":
            left = float(r.cantidad)
            while left > 1e-12 and L:
                take = min(L[0]["units"], left)
                frac = take / L[0]["units"]
                L[0]["cost_usd"] *= 1 - frac
                L[0]["units"] -= take
                left -= take
                if L[0]["units"] <= 1e-12:
                    L.pop(0)
        else:
            trm = float(r.trm) if pd.notna(r.trm) and r.trm != "" else None
            L.append({"fecha": str(r.fecha)[:10], "units": float(r.cantidad), "cost_usd": float(r.monto_usd), "trm": trm,
                      "inicial": r.tipo == "posicion_inicial"})
    return {k: v for k, v in lots.items() if v}


def lines(fx_now: float) -> list[str]:
    out = ["📚 LOTES ABIERTOS (FIFO). Ganancia ocasional (15%) desde 2 años de tenencia; antes suma a renta ordinaria."]
    any_initial = False
    for sym, L in fifo().items():
        px = float(data.close(sym, "5d").iloc[-1])
        for l in L:
            val = l["units"] * px
            d0 = dt.date.fromisoformat(l["fecha"])
            two = d0.replace(year=d0.year + 2) if not (d0.month == 2 and d0.day == 29) else d0.replace(year=d0.year + 2, day=28)
            days_left = (two - dt.date.today()).days
            gain_cop = (val * fx_now - l["cost_usd"] * l["trm"]) if l["trm"] else None
            any_initial |= l["inicial"]
            out.append(f"   • {sym.replace('-USD', '').replace('32196', '')} {l['fecha']}{'*' if l['inicial'] else ''}: {l['units']:.6g} u, costo US${l['cost_usd']:,.0f} → US${val:,.0f} ({val / l['cost_usd'] - 1:+.0%})"
                       + (f", en COP {gain_cop:+,.0f}" if gain_cop is not None else "")
                       + (f"; ≥2 años en {days_left} días ({two:%d-%m-%Y})" if days_left > 0 else "; ya ≥2 años"))
    if any_initial:
        out.append("   * Posición inicial: la fecha real de compra no se conoce (se usó la fecha de registro). Si compraste antes, corrígela en ledger.csv para que el reloj de 2 años sea real.")
    return out


def attribution(fx_now: float) -> list[str]:
    out = ["🔬 ATRIBUCIÓN: ¿tu resultado en pesos vino del activo o del dólar? (según el libro; TRM de compra)"]
    tot_a = tot_f = 0.0
    for sym, p in ledger.positions().items():
        if p["units"] <= 0 or not p["cost_cop"]:
            continue
        px = float(data.close(sym, "5d").iloc[-1])
        val = p["units"] * px
        trm = p["cost_cop"] / p["cost_usd"]
        a, f = (val - p["cost_usd"]) * trm, val * (fx_now - trm)
        tot_a += a
        tot_f += f
        out.append(f"   • {sym.replace('-USD', '').replace('32196', '')}: activo {val / p['cost_usd'] - 1:+.0%} ({a / 1e6:+,.2f}M) | dólar {fx_now / trm - 1:+.0%} ({f / 1e6:+,.2f}M) | total COP {(a + f) / 1e6:+,.2f}M")
    out.append(f"   TOTAL: efecto del activo COP {tot_a / 1e6:+,.2f}M, efecto del dólar COP {tot_f / 1e6:+,.2f}M. "
               "Nota: la TRM de compra de las posiciones iniciales es ≈4,000 (informada por ti); VOO no entra (costo desconocido).")
    return out
