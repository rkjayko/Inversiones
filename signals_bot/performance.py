"""Rentabilidad real del portafolio invertido (Dietz modificado con los flujos del libro) contra CDT, inflación y la meta."""
import datetime as dt
import pandas as pd
import ledger
def _flows(start: pd.Timestamp, end: pd.Timestamp) -> list[tuple[pd.Timestamp, float]]:
    """Dinero externo que entró (+) o salió (−) del portafolio invertido después de `start`.
    Cuentan los aportes en COP y las compras cuya nota diga 'usdc' (dinero que venía de fuera del portafolio invertido); el resto de compras se pagan con los aportes y no se cuentan dos veces.
    Las ventas restan."""
    df = ledger._read()
    out = []
    for _, r in df.iterrows():
        d = pd.Timestamp(r.fecha)
        if not (start < d <= end):
            continue
        note = str(r.nota).lower() if pd.notna(r.nota) else ""
        if r.tipo == "aporte":
            out.append((d, float(r.monto_cop)))
        elif r.tipo == "compra" and "usdc" in note:
            out.append((d, float(r.monto_usd) * float(r.trm or 0)))
        elif r.tipo == "venta":
            out.append((d, -float(r.monto_usd) * float(r.trm or 0)))
    return out
def dietz(h: pd.DataFrame) -> dict | None:
    """Rentabilidad del periodo con Dietz modificado. Devuelve None si hay menos de 2 fotos."""
    if len(h) < 2:
        return None
    h = h.sort_values("fecha")
    v0, v1, d0, d1 = float(h.total_cop.iloc[0]), float(h.total_cop.iloc[-1]), h.fecha.iloc[0], h.fecha.iloc[-1]
    days = max((d1 - d0).days, 1)
    fl = _flows(d0, d1)
    F = sum(a for _, a in fl)
    weighted = sum(a * (d1 - d).days / days for d, a in fl)
    base = v0 + weighted
    r = (v1 - v0 - F) / base if base else 0.0
    return {"r": r, "days": days, "v0": v0, "v1": v1, "flujos": F, "d0": d0, "d1": d1,
            "anual": (1 + r) ** (365 / days) - 1 if days >= 90 else None}
def lines(rt: dict, meta: float = 0.15) -> list[str]:
    out = ["📈 RENTABILIDAD REAL (portafolio invertido; descuenta tus aportes y compras)"]
    if not ledger.HIST.exists():
        return out + ["   Sin historial todavía (history.csv)."]
    h = pd.read_csv(ledger.HIST, parse_dates=["fecha"])
    d = dietz(h)
    if not d:
        return out + ["   Solo hay una foto (hoy). La rentabilidad real se calcula cuando haya al menos dos días; con menos de 90 días no se anualiza para no exagerar."]
    cdt, infl = rt["cdt_360"] / 100, rt["inflacion_anual"] / 100
    f = lambda a: (1 + a) ** (d["days"] / 365) - 1
    out.append(f"   {d['d0']:%d-%m-%Y} → {d['d1']:%d-%m-%Y} ({d['days']} días): COP {d['v0'] / 1e6:,.1f}M → {d['v1'] / 1e6:,.1f}M, flujos netos COP {d['flujos'] / 1e6:,.1f}M")
    out.append(f"   Rentabilidad del periodo: {d['r']:+.1%}  |  CDT {f(cdt):+.1%}  |  inflación {f(infl):+.1%}  |  meta 15% {f(meta):+.1%}")
    if d["anual"] is not None:
        out.append(f"   Anualizada: {d['anual']:+.1%} (meta {meta:.0%}, CDT {cdt:.0%})")
    else:
        out.append("   Aún no se anualiza (menos de 90 días): un mes de cripto no dice nada sobre el año.")
    out.append("   Limitación: es una aproximación (Dietz modificado); no incluye casas, préstamos, cesantías ni bolsillos.")
    return out
def net_worth_change() -> str | None:
    """Cambio del patrimonio total entre la primera y la última foto de history_patrimonio.csv."""
    if not ledger.NETFILE.exists():
        return None
    n = pd.read_csv(ledger.NETFILE, parse_dates=["fecha"]).sort_values("fecha")
    if len(n) < 2:
        return None
    a, b = n.iloc[0], n.iloc[-1]
    return f"Patrimonio total: COP {a.Total / 1e6:,.1f}M ({a.fecha:%d-%m-%Y}) → COP {b.Total / 1e6:,.1f}M ({b.fecha:%d-%m-%Y}), {b.Total / a.Total - 1:+.1%}"
