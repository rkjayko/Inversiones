"""¿Mejora el sentimiento a la regla de tendencia? Compara, con costo 0.3% (cripto) / 0.1% (S&P) por cambio y efectivo al 4%:
 Regla: posición según tendencia SMA200±3%.
 +Contrario: además, entra (o se queda) cuando hay miedo extremo aunque la tendencia sea bajista (cripto: Fear&Greed ≤15; S&P: VIX ≥30).
 +Prudente: además, sale cuando hay codicia extrema aunque la tendencia sea alcista (cripto: F&G ≥85; S&P: VIX ≤12).
 Comprar y mantener como referencia."""
import truststore; truststore.inject_into_ssl()
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import warnings
import numpy as np, pandas as pd
from sentiment_test import fng_hist, px
from indicators import trend_state
warnings.filterwarnings("ignore")
CASH = 0.04


def run(price, st, sent, mode, fear_cond, greed_cond, cost):
    df = pd.DataFrame({"p": price, "st": st, "s": sent}).dropna()
    pos = df.st.copy()
    if mode in ("contrario", "ambos"):
        pos[fear_cond(df.s)] = 1
    if mode in ("prudente", "ambos"):
        pos[greed_cond(df.s)] = 0
    pos = pos.shift(1).fillna(0)
    r = df.p.pct_change().fillna(0)
    cd = (1 + CASH) ** (1 / 365) - 1
    sw = (pos.diff().abs() > 0).astype(float) * cost
    ret = pos * r + (1 - pos) * cd - sw
    eq = (1 + ret).cumprod()
    y = (eq.index[-1] - eq.index[0]).days / 365.25
    return eq.iloc[-1] ** (1 / y) - 1, float((eq / eq.cummax() - 1).min()), int(sw.gt(0).sum())


def report(name, price, sent, fear, greed, cost, start):
    price, sent = price[price.index >= start], sent[sent.index >= start]
    st = trend_state(px_all[name], .03).reindex(price.index)
    st = st[price.index >= start] if len(st) != len(price) else st
    r = price.pct_change().fillna(0); y = (price.index[-1] - price.index[0]).days / 365.25
    eq = (1 + r).cumprod()
    print(f"\n== {name} desde {start} ==")
    print(f"{'regla':26}{'rend. anual':>12}{'peor caída':>12}{'cambios':>9}")
    print(f"{'Comprar y mantener':26}{eq.iloc[-1] ** (1 / y) - 1:>12.1%}{(eq / eq.cummax() - 1).min():>12.0%}{'-':>9}")
    for mode, lab in [("regla", "Regla de tendencia"), ("contrario", "Regla + contrario (miedo)"), ("prudente", "Regla + prudente (codicia)"), ("ambos", "Regla + ambos")]:
        c, d, n = run(price, st, sent, mode, fear, greed, cost)
        print(f"{lab:26}{c:>12.1%}{d:>12.0%}{n:>9}")


if __name__ == "__main__":
    btc, spx, vix, fng = px("BTC-USD"), px("^GSPC"), px("^VIX"), fng_hist()
    px_all = {"BTC-USD": btc, "S&P 500": spx}
    report("BTC-USD", btc, fng, lambda s: s <= 15, lambda s: s >= 85, 0.003, "2018-02-01")
    report("S&P 500", spx, vix, lambda s: s >= 30, lambda s: s <= 12, 0.001, "1990-01-01")
    report("S&P 500", spx, vix, lambda s: s >= 30, lambda s: s <= 12, 0.001, "2010-01-01")
