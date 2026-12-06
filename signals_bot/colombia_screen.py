"""Filtro de acciones colombianas: ¿en cuál añadir además de Bancolombia preferencial (ADR CIB) y Grupo Sura?
Criterios (todos medidos con datos, en COP): tendencia, rendimiento y caída 10 años, correlación con tus acciones actuales,
valoración (P/E, dividendo) y liquidez (volumen en COP). Un puntaje transparente ordena las candidatas."""
import truststore; truststore.inject_into_ssl()
import warnings
import numpy as np, pandas as pd, yfinance as yf
import data
from indicators import trend_state

warnings.filterwarnings("ignore")
CANDS = {"ECOPETROL.CL": "Ecopetrol (ordinaria)", "ISA.CL": "ISA (ordinaria)", "GEB.CL": "Grupo Energía Bogotá", "CELSIA.CL": "Celsia",
         "PFGRUPOARG.CL": "Grupo Argos (preferencial)", "GRUPOARGOS.CL": "Grupo Argos (ordinaria)", "PFAVAL.CL": "Grupo Aval (preferencial)",
         "PFDAVVNDA.CL": "Davivienda (preferencial)", "BOGOTA.CL": "Banco de Bogotá", "PROMIGAS.CL": "Promigas", "TERPEL.CL": "Terpel",
         "PFCEMARGOS.CL": "Cementos Argos (preferencial)", "NUTRESA.CL": "Nutresa", "PFCORFICOL.CL": "Corficolombiana (preferencial)",
         "PFGRUPSURA.CL": "Grupo Sura (preferencial)", "GRUPOSURA.CL": "Grupo Sura (ordinaria)", "ICOLCAP.CL": "ETF COLCAP"}
HOLD = ["PFGRUPSURA.CL"]   # Sura preferencial y CIB (Bancolombia pref.) convertido a COP


def hist(sym):
    h = data.load(sym, "max")
    return h["Close"].dropna(), (h["Raw"] * h["Volume"]).dropna()


def screen():
    fx = hist("COP=X")[0]
    cib = hist("CIB")[0]
    cib_cop = (cib * fx.reindex(cib.index).ffill()).dropna()
    own = [cib_cop.pct_change()] + [hist(h)[0].pct_change() for h in HOLD]
    base = pd.concat(own, axis=1).dropna().mean(axis=1).tail(756)
    rows = []
    for sym, name in CANDS.items():
        try:
            c, vol = hist(sym)
            info = yf.Ticker(sym).info
        except Exception:
            continue
        if len(c) < 1000:
            continue
        st = int(trend_state(c, .03).dropna().iloc[-1]); d200 = c.iloc[-1] / c.rolling(200).mean().iloc[-1] - 1
        y10 = c[c.index >= c.index[-1] - pd.Timedelta(days=3652)]
        cagr10 = (y10.iloc[-1] / y10.iloc[0]) ** (365.25 / (y10.index[-1] - y10.index[0]).days) - 1
        dd10 = float((y10 / y10.cummax() - 1).min())
        corr = float(c.pct_change().tail(756).corr(base))
        liq = float(vol.tail(60).median()) / 1e6
        rows.append({"sym": sym, "name": name, "trend": st, "d200": d200, "cagr10": cagr10, "dd10": dd10, "corr": corr,
                     "pe": info.get("trailingPE"), "dy": info.get("dividendYield"), "liq_mcop": liq})
    df = pd.DataFrame(rows)
    # puntaje: tendencia(2) + rendimiento 10a(0-2) + baja correlación(0-2) + valoración(0-2) + liquidez(0-1)
    def score(r):
        s = 2 if r.trend else 0
        s += 2 if r.cagr10 > .08 else 1 if r.cagr10 > .04 else 0
        s += 2 if r["corr"] < .45 else 1 if r["corr"] < .65 else 0
        v = 0
        if r.pe and r.pe < 12: v += 1
        if r.dy and r.dy > 4: v += 1
        s += v
        s += 1 if r.liq_mcop > 500 else 0
        return s
    df["puntaje"] = df.apply(score, axis=1)
    return df.sort_values("puntaje", ascending=False)


if __name__ == "__main__":
    df = screen()
    print(f"{'acción':34}{'tend.':>6}{'vs SMA200':>10}{'rend.10a':>9}{'caída 10a':>10}{'correl.':>8}{'P/E':>6}{'div%':>6}{'liquidez':>10}{'punt.':>6}")
    for _, r in df.iterrows():
        print(f"{r['name']:34}{'alza' if r.trend else 'baja':>6}{r.d200:>10.1%}{r.cagr10:>9.1%}{r.dd10:>10.0%}{r['corr']:>8.2f}{(r.pe or float('nan')):>6.1f}{(r.dy or float('nan')):>6.1f}{r.liq_mcop:>8.0f}M{r.puntaje:>6}")
