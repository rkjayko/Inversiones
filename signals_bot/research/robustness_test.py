"""Robustez de la regla de tendencia: (1) sensibilidad a parámetros, (2) validación fuera de muestra (walk-forward) y
(3) bootstrap por bloques para saber si la ventaja sobre comprar y mantener podría ser suerte. Costos 0.3% cripto / 0.1% resto por cambio."""
import _path  # noqa: F401
import warnings
import numpy as np
import pandas as pd
import data

warnings.filterwarnings("ignore")
ASSETS = ["VOO", "QQQ", "BTC-USD", "ETH-USD", "ICOLCAP.CL", "ECOPETROL.CL"]
GRID_N, GRID_B = [100, 150, 200, 250], [0.0, 0.02, 0.03, 0.05]


def state(close: pd.Series, n: int, band: float) -> np.ndarray:
    m = close.rolling(n).mean().values
    p = close.values
    out, st = np.full(len(p), np.nan), 0
    for i in range(len(p)):
        if np.isnan(m[i]):
            continue
        if p[i] > m[i] * (1 + band): st = 1
        elif p[i] < m[i] * (1 - band): st = 0
        out[i] = st
    return out


def strat_ret(close: pd.Series, n: int, band: float, cost: float, cash=0.0001) -> pd.Series:
    st = pd.Series(state(close, n, band), index=close.index)
    pos = st.shift(1)
    ok = pos.notna()
    r = close.pct_change().fillna(0)
    sw = (pos.diff().abs() > 0).astype(float) * cost
    return (pos * r + (1 - pos) * cash - sw)[ok]


def stats(r: pd.Series, per_year: float) -> tuple[float, float]:
    eq = (1 + r).cumprod()
    y = len(r) / per_year
    return eq.iloc[-1] ** (1 / y) - 1, float((eq / eq.cummax() - 1).min())


def main():
    print("Formato: CAGR / peor caída. B&H = comprar y mantener; 'defecto' = SMA200 con margen 3%.")
    for sym in ASSETS:
        c = data.close(sym, "max")
        c = c[c.index >= c.index[-1] - pd.Timedelta(days=int(15 * 365.25))]
        crypto = sym.endswith("-USD")
        py, cost = (365 if crypto else 252), (0.003 if crypto else 0.001)
        bh = c.pct_change().dropna()
        b_c, b_d = stats(bh, py)
        print(f"\n=== {sym} ({len(c)} días, {c.index[0]:%Y-%m} a {c.index[-1]:%Y-%m}) | B&H {b_c:.1%} / {b_d:.0%} ===")
        cells = {}
        for n in GRID_N:
            for b in GRID_B:
                cells[(n, b)] = stats(strat_ret(c, n, b, cost), py)
        beat = np.mean([v[0] > b_c for v in cells.values()]); lessdd = np.mean([v[1] > b_d for v in cells.values()])
        cg = [v[0] for v in cells.values()]
        print(f"1) Sensibilidad ({len(cells)} combinaciones SMA×margen): CAGR de la regla entre {min(cg):.1%} y {max(cg):.1%} (mediana {np.median(cg):.1%}); "
              f"supera a B&H en {beat:.0%} de las combinaciones; menor caída máxima en {lessdd:.0%}. Defecto: {cells[(200, .03)][0]:.1%} / {cells[(200, .03)][1]:.0%}.")
        # walk-forward: elegir en la 1ª mitad, evaluar en la 2ª
        half = c.index[len(c) // 2]
        c1, c2 = c[c.index < half], c[c.index >= half - pd.Timedelta(days=400)]
        best = max(cells, key=lambda k: 0)  # placeholder
        calmar = {k: (lambda s: s[0] / abs(s[1]) if s[1] else -9)(stats(strat_ret(c1, k[0], k[1], cost), py)) for k in cells}
        best = max(calmar, key=calmar.get)
        r2 = strat_ret(c2, best[0], best[1], cost); r2 = r2[r2.index >= half]
        d2 = strat_ret(c2, 200, .03, cost); d2 = d2[d2.index >= half]
        h2 = c2.pct_change().dropna(); h2 = h2[h2.index >= half]
        s_best, s_def, s_bh = stats(r2, py), stats(d2, py), stats(h2, py)
        print(f"2) Fuera de muestra (2ª mitad desde {half:%Y-%m}): parámetros elegidos en la 1ª mitad SMA{best[0]}/{best[1]:.0%} → {s_best[0]:.1%} / {s_best[1]:.0%}; "
              f"defecto → {s_def[0]:.1%} / {s_def[1]:.0%}; B&H → {s_bh[0]:.1%} / {s_bh[1]:.0%}.")
        # bootstrap por bloques (bloques de 20 días) de la regla por defecto frente a B&H
        rs = strat_ret(c, 200, .03, cost); idx = rs.index.intersection(bh.index)
        a, bb = rs.loc[idx].values, bh.loc[idx].values
        rng = np.random.default_rng(7); blk, N = 20, len(a); wins = dd_wins = 0; diffs = []
        for _ in range(1000):
            starts = rng.integers(0, N - blk, N // blk + 1)
            ii = np.concatenate([np.arange(s, s + blk) for s in starts])[:N]
            ra, rb = pd.Series(a[ii]), pd.Series(bb[ii])
            ca, da = stats(ra, py); cb, db = stats(rb, py)
            diffs.append(ca - cb); wins += ca > cb; dd_wins += da > db
        print(f"3) Bootstrap (1000 remuestreos en bloques de 20 días): la regla supera a B&H en rendimiento el {wins / 10:.0f}% de las veces "
              f"(diferencia de CAGR entre {np.percentile(diffs, 5):+.1%} y {np.percentile(diffs, 95):+.1%}, 90% de los casos); "
              f"tiene menor caída máxima el {dd_wins / 10:.0f}% de las veces.")


if __name__ == "__main__":
    main()
