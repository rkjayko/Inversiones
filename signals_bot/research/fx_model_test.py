"""¿Qué anticipa el dólar en Colombia? Prueba fuera de muestra (el modelo solo ve el pasado) de factores sobre el cambio de USD/COP a 6 y 12 meses:
 - tipo de cambio real efectivo (BIS, FRED RBCOBIS): peso 'fuerte' o 'débil' frente a su promedio de 10 años (valoración)
 - dólar global (DXY) y petróleo (Brent) a 6 meses, momentum de USD/COP a 12 meses, VIX, tasa de la Fed
Se reporta correlación, R² fuera de muestra (frente a pronosticar el promedio histórico) y acierto de dirección."""
import _path  # noqa: F401
import io
import warnings
import numpy as np
import pandas as pd
import requests
import data

warnings.filterwarnings("ignore")


def fred(sid):
    d = pd.read_csv(io.StringIO(requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=30).text))
    d.columns = ["date", sid]; d["date"] = pd.to_datetime(d["date"])
    return pd.to_numeric(d.set_index("date")[sid], errors="coerce").dropna()


def monthly(s):
    return s.resample("ME").last()


def build():
    fx = monthly(data.close("COP=X", "max")); fx = fx[fx.index >= "2003-06-30"]
    reer = fred("RBCOBIS"); reer.index = reer.index + pd.offsets.MonthEnd(0)
    dxy = monthly(data.close("DX-Y.NYB", "max")); oil = monthly(data.close("BZ=F", "max")); vix = monthly(data.close("^VIX", "max"))
    ff = fred("DFF").resample("ME").last()
    df = pd.DataFrame({"fx": fx})
    df["reer_dev"] = np.log(reer / reer.rolling(120, min_periods=100).mean()).reindex(df.index)
    df["dxy6"] = np.log(dxy / dxy.shift(6)).reindex(df.index)
    df["oil6"] = np.log(oil / oil.shift(6)).reindex(df.index)
    df["fx12"] = np.log(df.fx / df.fx.shift(12))
    df["vix"] = vix.reindex(df.index)
    df["ff12"] = (ff - ff.shift(12)).reindex(df.index)
    for h in (6, 12):
        df[f"y{h}"] = np.log(df.fx.shift(-h) / df.fx)
    return df


def oos(df, feats, h, start=96):
    y = df[f"y{h}"]; X = df[feats]
    ok = X.notna().all(axis=1) & y.notna()
    d = df[ok]; preds, base, act = [], [], []
    for i in range(start, len(d)):
        tr = d.iloc[: i - h]                     # solo lo que se conocía (sin traslape con el futuro)
        if len(tr) < 48:
            continue
        mu, sd = tr[feats].mean(), tr[feats].std().replace(0, 1)
        Xt = ((tr[feats] - mu) / sd).values; yt = tr[f"y{h}"].values
        lam = 10.0
        beta = np.linalg.solve(Xt.T @ Xt + lam * np.eye(len(feats)), Xt.T @ (yt - yt.mean()))
        x = ((d.iloc[i][feats] - mu) / sd).values.astype(float)
        preds.append(float(yt.mean() + x @ beta)); base.append(float(yt.mean())); act.append(float(d.iloc[i][f"y{h}"]))
    p, b, a = map(np.array, (preds, base, act))
    r2 = 1 - ((a - p) ** 2).sum() / ((a - b) ** 2).sum()
    hit = np.mean(np.sign(p - b) == np.sign(a - b))
    return r2, hit, len(a), np.corrcoef(p, a)[0, 1]


if __name__ == "__main__":
    df = build()
    print(f"Datos mensuales {df.index[0]:%Y-%m} a {df.index[-1]:%Y-%m}. R² fuera de muestra > 0 = el modelo mejora al pronóstico 'promedio histórico'.")
    groups = {"tipo de cambio real (valoración)": ["reer_dev"], "dólar global DXY 6m": ["dxy6"], "petróleo 6m": ["oil6"], "momentum USD/COP 12m": ["fx12"],
              "VIX": ["vix"], "cambio de tasa Fed 12m": ["ff12"], "TODOS": ["reer_dev", "dxy6", "oil6", "fx12", "vix", "ff12"], "valoración + DXY + petróleo": ["reer_dev", "dxy6", "oil6"]}
    for h in (6, 12):
        print(f"\n== Horizonte {h} meses ==")
        print(f"{'factor':34}{'R² fuera de muestra':>21}{'acierto de dirección':>22}{'correlación':>13}{'meses':>7}")
        for name, f in groups.items():
            r2, hit, n, c = oos(df, f, h)
            print(f"{name:34}{r2:>21.1%}{hit:>22.0%}{c:>13.2f}{n:>7}")
    # estado actual
    last = df.iloc[-1]
    print("\nHoy:", {k: round(float(last[k]), 3) for k in ["reer_dev", "dxy6", "oil6", "fx12", "vix", "ff12"]})
    d = df.dropna(subset=["reer_dev", "y12"])
    low = d[d.reer_dev < -0.0]  # placeholder
    q = pd.qcut(d.reer_dev, 5, labels=["peso MUY débil", "débil", "medio", "fuerte", "peso MUY fuerte"])
    print("\nCambio del dólar a 12 meses según qué tan fuerte esté el peso (tipo de cambio real vs promedio de 10 años):")
    print(d.groupby(q).apply(lambda g: pd.Series({"meses": len(g), "mediana": np.expm1(g.y12.median()), "% sube": (g.y12 > 0).mean(), "rango_bajo": np.expm1(g.y12.quantile(.1)), "rango_alto": np.expm1(g.y12.quantile(.9))})).round(3).to_string())
    print("\nPeso hoy en el quintil:", q.iloc[-1] if pd.notna(df.reer_dev.iloc[-1]) else "n/d", "(reer_dev actual", round(float(df.reer_dev.iloc[-1]), 3), ")")
