"""¿Sirve la señal de expectativas de la Fed (rendimiento a 2 años vs tasa efectiva) para predecir el S&P 500?"""
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import io, warnings
import pandas as pd, requests, yfinance as yf
warnings.filterwarnings("ignore")

def fred(sid):
    d = pd.read_csv(io.StringIO(requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=30).text))
    d.columns = ["date", sid]; d["date"] = pd.to_datetime(d["date"])
    return pd.to_numeric(d.set_index("date")[sid], errors="coerce")

ff, y2 = fred("DFF"), fred("DGS2")
df = pd.concat([ff, y2], axis=1).dropna(); df["gap"] = df["DGS2"] - df["DFF"]
spx = yf.Ticker("^GSPC").history(period="max")["Close"]; spx.index = spx.index.tz_localize(None)
df["fwd"] = spx.reindex(df.index, method="ffill").pct_change(63).shift(-63)
df["ff6"] = df["DFF"] - df["DFF"].shift(126)
df = df.dropna()
def lab(g): return "halcón (2a > tasa +0.25)" if g > .25 else "paloma (2a < tasa -0.25)" if g < -.25 else "neutral"
df["reg"] = df["gap"].apply(lab)
print("Retorno futuro del S&P 500 a 3 meses según expectativas de la Fed (desde", df.index[0].date(), ")")
print(df.groupby("reg")["fwd"].agg(["count", "mean", "median", lambda x: (x < -0.10).mean()]).rename(columns={"<lambda_0>": "% caídas >10%"}).round(3))
df["cyc"] = df["ff6"].apply(lambda x: "subiendo" if x > .5 else "bajando" if x < -.5 else "estable")
print(df.groupby("cyc")["fwd"].agg(["count", "mean", "median"]).round(3))
