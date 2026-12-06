"""¿Qué regla de venta maximiza el resultado para una cripto que hoy está bajo tu precio de compra?
Parte de días en que el precio está 25-45% bajo su máximo de 12 meses, supone un costo de compra 50% sobre el precio de ese día
(como tu BTC y ETH) y mira 3 años después. Efectivo/renta fija: 4% anual en USD. Costo 0.3% por salida o reentrada.
 A) Mantener 3 años            B) Vender al recuperar tu precio (y quedar en efectivo)
 C) Mantener; al recuperar tu precio, salir solo si se rompe la tendencia (SMA200 -3%)
 D) Regla de tendencia desde hoy (salir si está bajo tendencia, volver al recuperarla)"""
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import warnings
import numpy as np, pandas as pd
import plan_backtest as pb
from indicators import trend_state

warnings.filterwarnings("ignore")
N, CASH, COST = 756, 0.04, 0.003
cd = (1 + CASH) ** (1 / 365) - 1


def run(sym):
    c = pb.close(sym); hi = c.rolling(365, min_periods=200).max(); dd = c / hi - 1
    st = trend_state(c, .03).shift(1).fillna(0)
    rows = []
    idx = list(c.index)
    for k in range(0, len(c) - N, 15):
        if not (-0.45 <= dd.iloc[k] <= -0.25):
            continue
        p = c.iloc[k:k + N + 1]; cost = p.iloc[0] * 1.5; r = p.pct_change().fillna(0).values
        A = p.iloc[-1] / p.iloc[0]
        hit = np.where(p.values >= cost)[0]
        if len(hit):
            i = hit[0]
            B = (p.iloc[i] / p.iloc[0]) * (1 - COST) * (1 + CASH) ** ((N - i) / 365)
            s = st.iloc[k:k + N + 1].values
            j = next((x for x in range(i, len(p)) if s[x] == 0), None)
            C = A if j is None else (p.iloc[j] / p.iloc[0]) * (1 - COST) * (1 + CASH) ** ((N - j) / 365)
        else:
            B = C = A
        pos = st.iloc[k:k + N + 1].values
        v, prev = 1.0, pos[0]
        for x in range(1, len(p)):
            if pos[x] != prev:
                v *= 1 - COST; prev = pos[x]
            v *= 1 + (r[x] if pos[x] == 1 else cd)
        rows.append((A, B, C, v, len(hit) > 0))
    return pd.DataFrame(rows, columns=list("ABCD") + ["rec"])


if __name__ == "__main__":
    names = {"A": "A) Mantener 3 años", "B": "B) Vender al recuperar tu precio", "C": "C) Recuperar y luego salir solo si se rompe la tendencia", "D": "D) Regla de tendencia desde hoy"}
    for sym in ["BTC-USD", "ETH-USD", "SOL-USD"]:
        df = run(sym)
        print(f"\n== {sym}: {len(df)} puntos de partida (se solapan). Recuperó tu precio en 3 años: {df.rec.mean():.0%}. Resultado = valor final / valor de hoy ==")
        print(f"{'regla':56}{'mediana':>9}{'media':>8}{'peor 10%':>10}{'% que termina bajo hoy':>24}")
        for k, n in names.items():
            x = df[k]
            print(f"{n:56}{x.median():>9.2f}{x.mean():>8.2f}{np.percentile(x, 10):>10.2f}{(x < 1).mean():>24.0%}")
