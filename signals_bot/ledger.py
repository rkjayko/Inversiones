"""Control de resultados reales: libro de movimientos (ledger.csv) e historial diario del portafolio (history.csv).
Tipos de movimiento: posicion_inicial, compra, venta (activo en USD) y aporte (dinero nuevo en COP)."""
import csv
import datetime as dt
from pathlib import Path

import pandas as pd

import data

DIR = Path(__file__).parent
LEDGER, HIST = DIR / "ledger.csv", DIR / "history.csv"
COLS = ["fecha", "tipo", "activo", "cantidad", "precio_usd", "monto_usd", "trm", "monto_cop", "nota"]


def _read() -> pd.DataFrame:
    return pd.read_csv(LEDGER) if LEDGER.exists() else pd.DataFrame(columns=COLS)


def add(tipo: str, activo: str = "", cantidad: float = 0, precio_usd: float = 0, monto_usd: float = 0,
        trm: float | None = None, monto_cop: float = 0, fecha: str | None = None, nota: str = "") -> None:
    new = LEDGER.exists()
    with LEDGER.open("a", newline="") as f:
        w = csv.writer(f)
        if not new:
            w.writerow(COLS)
        w.writerow([fecha or dt.date.today().isoformat(), tipo, activo, cantidad, precio_usd, monto_usd, trm or "", monto_cop, nota])


def buy_usd(activo: str, monto_usd: float, trm: float | None = None, fecha: str | None = None, nota: str = "") -> str:
    """Registra una compra por monto en USD al precio de cierre más reciente."""
    px = float(data.close(activo, "5d").iloc[-1])
    add("compra", activo, monto_usd / px, px, monto_usd, trm or data.official_trm(), monto_usd * (trm or data.official_trm() or 0), fecha, nota)
    return f"Registrado: compra de {activo} por US${monto_usd:,.2f} a ${px:,.2f} ({monto_usd / px:.6f} unidades)."


def positions() -> dict:
    df = _read()
    out = {}
    for sym, g in df[df.tipo.isin(["posicion_inicial", "compra", "venta"])].groupby("activo"):
        units = cost = 0.0
        cop_known = True
        cost_cop = 0.0
        for _, r in g.iterrows():
            if r.tipo == "venta":
                frac = r.cantidad / units if units else 0
                cost *= 1 - frac; cost_cop *= 1 - frac; units -= r.cantidad
            else:
                units += r.cantidad; cost += r.monto_usd
                if pd.isna(r.trm) or r.trm == "":
                    cop_known = False
                else:
                    cost_cop += r.monto_usd * float(r.trm)
        out[sym] = {"units": units, "cost_usd": cost, "cost_cop": cost_cop if cop_known else None}
    return out


def results(fx_now: float | None = None) -> list[str]:
    pos = positions()
    lines = ["📒 RESULTADOS REALES (según tu libro de movimientos)"]
    tc = tv = 0.0
    tcc = tvc = 0.0
    all_cop = True
    for sym, p in pos.items():
        if p["units"] <= 0:
            continue
        px = float(data.close(sym, "5d").iloc[-1])
        val = p["units"] * px
        pnl = val - p["cost_usd"]
        lines.append(f"   • {sym}: {p['units']:.6g} unidades; costo US${p['cost_usd']:,.0f} → valor US${val:,.0f}; resultado {pnl:+,.0f} US$ ({pnl / p['cost_usd']:+.1%})"
                     + (f"; en COP {val * (fx_now or 0) - p['cost_cop']:+,.0f}" if p["cost_cop"] and fx_now else ""))
        tc += p["cost_usd"]; tv += val
        if p["cost_cop"] and fx_now:
            tcc += p["cost_cop"]; tvc += val * fx_now
        else:
            all_cop = False
    if tc:
        lines.append(f"   TOTAL registrado: costo US${tc:,.0f}, valor US${tv:,.0f}, resultado {tv - tc:+,.0f} US$ ({tv / tc - 1:+.1%}).")
    if tcc:
        lines.append(f"   TOTAL en pesos (TRM de compra informada): costo COP {tcc:,.0f} → valor COP {tvc:,.0f}; resultado COP {tvc - tcc:+,.0f} ({tvc / tcc - 1:+.1%}). "
                     "La diferencia con el resultado en dólares es el efecto de la caída del dólar.")
    df = _read()
    ap = df[df.tipo == "aporte"]
    if len(ap):
        lines.append(f"   Aportes registrados: {len(ap)} por COP {ap.monto_cop.sum():,.0f} en total.")
    if HIST.exists():
        h = pd.read_csv(HIST, parse_dates=["fecha"])
        if len(h) >= 2:
            first, last = h.iloc[0], h.iloc[-1]
            flows = ap[pd.to_datetime(ap.fecha) > first.fecha].monto_cop.sum()
            gain = last.total_cop - first.total_cop - flows
            lines.append(f"   Desde {first.fecha:%d-%m-%Y}: portafolio de COP {first.total_cop:,.0f} a COP {last.total_cop:,.0f} con aportes de COP {flows:,.0f}; "
                         f"ganancia real ≈ COP {gain:+,.0f} ({gain / first.total_cop:+.1%}).")
        else:
            lines.append("   Historial: solo hay un registro (hoy). Cuando pase tiempo se calculará tu rentabilidad real.")
    if not all_cop:
        lines.append("   Nota: falta la TRM de compra de alguna posición; su resultado en pesos no se calcula.")
    lines.append("   Nota: el costo de VOO es el valor de hoy (no sé cuánto pagaste en dólares), así que su resultado en pesos solo refleja el cambio del dólar.")
    return lines


def snapshot(total_cop: float, fx: float, by_class: dict) -> None:
    """Guarda una fila diaria con el valor del portafolio (si no hay una de hoy)."""
    today = dt.date.today().isoformat()
    exists = HIST.exists()
    if exists and today in HIST.read_text():
        return
    with HIST.open("a", newline="") as f:
        w = csv.writer(f)
        if not exists:
            w.writerow(["fecha", "total_cop", "trm"] + sorted(by_class))
        w.writerow([today, round(total_cop), round(fx, 2)] + [round(by_class[k]) for k in sorted(by_class)])


NETFILE = DIR / "history_patrimonio.csv"


def snapshot_net(row: dict) -> bool:
    """Foto del patrimonio completo por bloque (una por día; si ya hay una de hoy, la reemplaza). Devuelve True si es la primera del día."""
    today = dt.date.today().isoformat()
    new = pd.DataFrame([{"fecha": today, **{k: round(float(v)) for k, v in row.items()}}])
    if NETFILE.exists():
        old = pd.read_csv(NETFILE)
        first = today not in set(old["fecha"].astype(str))
        out = pd.concat([old[old["fecha"].astype(str) != today], new], ignore_index=True)
    else:
        first, out = True, new
    out.sort_values("fecha").to_csv(NETFILE, index=False)
    return first


def net_history() -> pd.DataFrame:
    if not NETFILE.exists():
        return pd.DataFrame()
    h = pd.read_csv(NETFILE, parse_dates=["fecha"])
    return h.sort_values("fecha").reset_index(drop=True)


def contributions_between(a, b) -> float:
    df = _read()
    ap = df[df.tipo == "aporte"]
    if ap.empty:
        return 0.0
    d = pd.to_datetime(ap.fecha)
    return float(ap[(d > a) & (d <= b)].monto_cop.sum())
