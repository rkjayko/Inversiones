"""¿El sentimiento (miedo/codicia) ayuda a anticipar retornos? Retornos futuros por nivel de sentimiento.
Cripto: Crypto Fear & Greed (alternative.me, desde feb-2018). Acciones: VIX (^VIX, desde 1990) sobre el S&P 500."""
import truststore; truststore.inject_into_ssl()
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import warnings
import numpy as np, pandas as pd, requests, yfinance as yf
warnings.filterwarnings("ignore")


def fng_hist() -> pd.Series:
    d = requests.get("https://api.alternative.me/fng/?limit=0", timeout=30).json()["data"]
    s = pd.Series({pd.to_datetime(int(x["timestamp"]), unit="s").normalize(): float(x["value"]) for x in d}).sort_index()
    return s


def px(sym):
    s = yf.Ticker(sym).history(period="max", auto_adjust=True)["Close"].dropna(); s.index = s.index.tz_localize(None).normalize(); return s


def table(sent, price, bins, labels, horizons):
    df = pd.DataFrame({"s": sent}).join(price.rename("p"), how="inner").dropna()
    df["b"] = pd.cut(df["s"], bins=bins, labels=labels)
    for h in horizons:
        df[f"f{h}"] = df["p"].shift(-h) / df["p"] - 1
    print(f"{'nivel':20}{'días':>6}" + "".join(f"{'+' + str(h) + 'd mediana / positivo':>26}" for h in horizons))
    for b in labels:
        g = df[df.b == b]
        row = f"{b:20}{len(g):>6}"
        for h in horizons:
            x = g[f"f{h}"].dropna()
            row += f"{(f'{x.median():+.1%} / {(x > 0).mean():.0%}' if len(x) > 20 else 'n/d'):>26}"
        print(row)
    return df


if __name__ == "__main__":
    f = fng_hist()
    print(f"Crypto Fear & Greed: {len(f)} días ({f.index[0]:%Y-%m-%d} a {f.index[-1]:%Y-%m-%d}). Hoy: {f.iloc[-1]:.0f}")
    for sym in ["BTC-USD", "ETH-USD"]:
        print(f"\n== {sym}: retorno futuro según Fear & Greed de cripto (mediana / % positivo) ==")
        table(f, px(sym), [-1, 24, 44, 55, 75, 101], ["Miedo extremo (≤24)", "Miedo (25-44)", "Neutral (45-55)", "Codicia (56-75)", "Codicia extrema (≥76)"], [30, 90, 365])
    v = px("^VIX"); spx = px("^GSPC")
    print("\n== S&P 500: retorno futuro según VIX (1990-hoy) ==")
    table(v, spx, [0, 15, 20, 30, 40, 200], ["VIX <15 (calma)", "15-20", "20-30 (miedo)", "30-40 (pánico)", "VIX >40 (pánico extremo)"], [30, 90, 365])
    # ¿Mejora la regla de tendencia? Entradas por miedo extremo cuando el S&P está bajo tendencia
    from indicators import trend_state
    st = trend_state(spx, .03).reindex(spx.index)
    df = pd.DataFrame({"vix": v, "st": st, "p": spx}).dropna()
    df["f90"] = df["p"].shift(-90) / df["p"] - 1
    df["f365"] = df["p"].shift(-365) / df["p"] - 1
    print("\n== S&P 500 con tendencia bajista, según VIX (¿conviene comprar con miedo aunque la tendencia sea bajista?) ==")
    for name, m in [("Tendencia bajista y VIX >30", (df.st == 0) & (df.vix > 30)), ("Tendencia bajista y VIX 20-30", (df.st == 0) & (df.vix.between(20, 30))),
                    ("Tendencia bajista y VIX <20", (df.st == 0) & (df.vix < 20)), ("Tendencia alcista (todas)", df.st == 1)]:
        g = df[m]
        print(f"{name:34}{len(g):>6} días  90d: {g.f90.median():+.1%} / {(g.f90.dropna() > 0).mean():.0%}   12m: {g.f365.median():+.1%} / {(g.f365.dropna() > 0).mean():.0%}")
    # cripto: tendencia bajista y miedo extremo
    b = px("BTC-USD"); stb = trend_state(b, .03).reindex(b.index)
    d2 = pd.DataFrame({"s": f, "st": stb, "p": b}).dropna()
    d2["f90"] = d2["p"].shift(-90) / d2["p"] - 1; d2["f365"] = d2["p"].shift(-365) / d2["p"] - 1
    print("\n== BTC con tendencia bajista, según Fear & Greed ==")
    for name, m in [("Tendencia bajista y miedo extremo", (d2.st == 0) & (d2.s <= 24)), ("Tendencia bajista y miedo (25-44)", (d2.st == 0) & d2.s.between(25, 44)),
                    ("Tendencia bajista y neutral+", (d2.st == 0) & (d2.s > 44)), ("Tendencia alcista y codicia extrema", (d2.st == 1) & (d2.s >= 76)), ("Tendencia alcista (todas)", d2.st == 1)]:
        g = d2[m]
        print(f"{name:38}{len(g):>6} días  90d: {g.f90.median():+.1%} / {(g.f90.dropna() > 0).mean():.0%}   12m: {g.f365.median():+.1%} / {(g.f365.dropna() > 0).mean():.0%}")
