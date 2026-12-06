"""Pruebas de mejoras sobre la regla de tendencia:
 (a) salida parcial: al salir queda una fracción f invertida (f=0 salida total, f=1 comprar y mantener)
 (b) efectivo con rendimiento (T-bill de EE.UU. en FRED para activos en USD; 6% anual supuesto para activos en COP)
 (c) reglas alternativas para acciones colombianas (SMA100, momentum de 6 y 12 meses)
Incluye costos y un impuesto de 15% sobre ganancias realizadas (con compensación de pérdidas)."""
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import io, warnings
import numpy as np, pandas as pd, requests, yfinance as yf
import config
from backtest import cost_of, get
from fmt import is_cop
from indicators import sma, trend_state

warnings.filterwarnings("ignore")
TAX = 0.15


def tbill() -> pd.Series:
    d = pd.read_csv(io.StringIO(requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3", timeout=30).text))
    d.columns = ["date", "r"]; d["date"] = pd.to_datetime(d["date"])
    return pd.to_numeric(d.set_index("date")["r"], errors="coerce").ffill() / 100


TB = tbill()


def states(close, kind):
    if kind == "sma200_3":
        return trend_state(close, .03)
    if kind == "sma100_3":
        s = sma(close, 100); out, st = [], 0
        for p, m in zip(close.values, s.values):
            if np.isnan(m): out.append(np.nan); continue
            st = 1 if p > m * 1.03 else 0 if p < m * .97 else st; out.append(st)
        return pd.Series(out, index=close.index)
    n = 126 if kind == "mom126" else 252
    m = close.pct_change(n)
    return (m > 0).astype(float).where(m.notna())


def sim(close, st, f, sym, tax=TAX):
    cost = cost_of(sym)
    idx = close.index.tz_localize(None) if close.index.tz is not None else close.index
    if is_cop(sym):
        rate = pd.Series(0.06, index=idx)
    else:
        rate = TB.reindex(idx, method="ffill").bfill()
    days = np.r_[1, np.diff(idx.values).astype("timedelta64[D]").astype(float)]
    cashf = (1 + rate.values) ** (days / 365)
    ret = close.pct_change().fillna(0).values
    tgt = st.shift(1).values
    first = int(np.argmax(~np.isnan(tgt)))
    V = K = 0.0; B = 0.0; carry = 0.0; K = 1.0
    curve = np.full(len(close), np.nan)
    trades = 0

    def rebalance(frac):
        nonlocal V, K, B, carry, trades
        total = V + K
        want = total * frac
        if want > V:  # comprar
            a = min(K, want - V)
            V += a * (1 - cost); B += a; K -= a; trades += 1
        elif want < V:  # vender
            s_amt = V - want; s = s_amt / V if V else 0
            proceeds = s_amt * (1 - cost); gain = proceeds - B * s
            t = 0.0
            if gain > 0:
                net = max(0.0, gain - carry); carry = max(0.0, carry - gain); t = tax * net
            else:
                carry += -gain
            B *= (1 - s); V -= s_amt; K += proceeds - t; trades += 1

    for i in range(first, len(close)):
        frac = 1.0 if tgt[i] == 1 else f
        cur = V / (V + K) if (V + K) else 0
        if i == first or abs(frac - cur) > 0.02 and (i > first and tgt[i] != tgt[i - 1]):
            rebalance(frac)
        V *= 1 + ret[i]; K *= cashf[i]
        curve[i] = V + K
    final = V * (1 - cost) + K
    g = V * (1 - cost) - B
    if g > 0:
        final -= tax * max(0.0, g - carry)
    c = pd.Series(curve, index=close.index).dropna()
    y = (c.index[-1] - c.index[0]).days / 365.25
    return final ** (1 / y) - 1, float((c / c.cummax() - 1).min()), trades, c


GROUPS = {
    "Cripto (BTC,ETH,SOL)": ["BTC-USD", "ETH-USD", "SOL-USD"],
    "Acciones/ETF EE.UU.": ["VOO", "QQQ", "AAPL", "MSFT", "GOOGL", "NVDA", "AMZN"],
    "Colombia (BVC)": ["ICOLCAP.CL", "ECOPETROL.CL", "ISA.CL", "GRUPOSURA.CL", "PFDAVVNDA.CL", "CEMARGOS.CL", "NUTRESA.CL", "GRUPOARGOS.CL", "CELSIA.CL"],
    "Diversificadores": ["GLD", "VXUS", "SCHD", "VWO"],
}

if __name__ == "__main__":
    data = {s: get(s) for g in GROUPS.values() for s in g}
    print("== (a)+(b) SALIDA PARCIAL con efectivo rentable (SMA200 3%). Promedio del grupo: rendimiento anual neto / caída máxima ==")
    print(f"{'grupo':24}" + "".join(f"{'f='+str(f):>16}" for f in [0, .33, .5, .67, 1]))
    for g, syms in GROUPS.items():
        row = f"{g:24}"
        for f in [0, .33, .5, .67, 1]:
            r = [sim(data[s], states(data[s], "sma200_3"), f, s)[:2] for s in syms if len(data[s]) > 600]
            row += f"{np.mean([x[0] for x in r]):>9.1%}/{np.mean([x[1] for x in r]):>4.0%}  "
        print(row)
    print("   (f=0 salida total, f=1 comprar y mantener)")

    print("\n== (c) REGLAS ALTERNATIVAS en Colombia (salida total, promedio del grupo) ==")
    for kind in ["sma200_3", "sma100_3", "mom126", "mom252"]:
        for g in ["Colombia (BVC)", "Acciones/ETF EE.UU."]:
            r = [sim(data[s], states(data[s], kind), 0, s)[:3] for s in GROUPS[g] if len(data[s]) > 600]
            bh = [sim(data[s], states(data[s], kind), 1, s)[:2] for s in GROUPS[g] if len(data[s]) > 600]
            print(f"{kind:10}{g:24} regla {np.mean([x[0] for x in r]):>6.1%}/{np.mean([x[1] for x in r]):>4.0%} ({np.mean([x[2] for x in r]):.0f} op.)   B&H {np.mean([x[0] for x in bh]):>6.1%}/{np.mean([x[1] for x in bh]):>4.0%}")

    print("\n== Segunda mitad del historial (datos no usados para elegir): regla SMA200 f=0 vs f=.5 vs B&H, promedio por grupo ==")
    for g, syms in GROUPS.items():
        row = f"{g:24}"
        for f in [0, .5, 1]:
            r = []
            for s in syms:
                c = data[s]
                if len(c) < 1200: continue
                c2 = c.iloc[len(c) // 2 - 220:]
                r.append(sim(c2, states(c2, "sma200_3"), f, s)[:2])
            row += f"{np.mean([x[0] for x in r]):>9.1%}/{np.mean([x[1] for x in r]):>4.0%}  "
        print(row)
