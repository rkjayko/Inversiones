"""Tarjeta de factores por acción (valor, calidad, impulso, crecimiento, baja volatilidad), al estilo de Seeking Alpha y Simply Wall St.
Cada factor se califica de 0 a 100 frente a las demás acciones del mismo mercado. Es un ordenamiento relativo, no un precio justo."""
import pickle
import datetime as dt

import numpy as np
import pandas as pd
import yfinance as yf

import data

COL = {"CIB": "Bancolombia pref. (ADR)", "PFGRUPSURA.CL": "Grupo Sura pref.", "ECOPETROL.CL": "Ecopetrol", "ISA.CL": "ISA", "GEB.CL": "Grupo Energía Bogotá",
       "CELSIA.CL": "Celsia", "PFDAVVNDA.CL": "Davivienda pref.", "BOGOTA.CL": "Banco de Bogotá", "PROMIGAS.CL": "Promigas", "TERPEL.CL": "Terpel",
       "PFGRUPOARG.CL": "Grupo Argos pref.", "PFAVAL.CL": "Grupo Aval pref.", "NUTRESA.CL": "Nutresa"}
US = {"AAPL": "Apple", "MSFT": "Microsoft", "GOOGL": "Alphabet", "NVDA": "Nvidia", "AMZN": "Amazon"}


def _row(sym: str) -> dict:
    try:
        i = yf.Ticker(sym).info
    except Exception:
        i = {}
    c = data.close(sym, "5y")
    mom = float(c.iloc[-22] / c.iloc[-253] - 1) if len(c) > 260 else np.nan
    vol = float(c.pct_change().tail(252).std() * np.sqrt(252)) if len(c) > 260 else np.nan
    fcf = (i.get("freeCashflow") / i["marketCap"]) if i.get("freeCashflow") and i.get("marketCap") else np.nan
    pe = i.get("trailingPE")
    return {"sym": sym, "pe": pe if pe and 0 < pe < 80 else np.nan, "pb": i.get("priceToBook") or np.nan, "dy": (i.get("dividendYield") or np.nan),
            "fcf": fcf if fcf == fcf and 0 < fcf < 0.3 else np.nan, "roe": i.get("returnOnEquity") or np.nan, "margin": i.get("profitMargins") or np.nan,
            "debt": i.get("debtToEquity") or np.nan, "mom": mom, "growth": i.get("earningsGrowth") if i.get("earningsGrowth") is not None else (i.get("revenueGrowth") or np.nan),
            "vol": vol}


def _pct(s: pd.Series, higher_better: bool = True) -> pd.Series:
    r = s.rank(pct=True) * 100
    return r if higher_better else 100 - r + (100 / max(s.notna().sum(), 1))


def scorecard(group: dict) -> pd.DataFrame:
    f = data.CACHE / f"factors_{'_'.join(sorted(group))[:60]}_{dt.date.today()}.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    df = pd.DataFrame([_row(s) for s in group]).set_index("sym")
    sc = pd.DataFrame(index=df.index)
    sc["Valor"] = pd.concat([_pct(df.pe, False), _pct(df.pb, False), _pct(df.dy, True), _pct(df.fcf, True)], axis=1).mean(axis=1)
    sc["Calidad"] = pd.concat([_pct(df.roe, True), _pct(df.margin, True), _pct(df.debt, False)], axis=1).mean(axis=1)
    sc["Impulso"] = _pct(df.mom, True)
    sc["Crecimiento"] = _pct(df.growth, True)
    sc["Baja volatilidad"] = _pct(df.vol, False)
    sc["Total"] = sc.mean(axis=1)
    sc["nombre"] = [group[s] for s in sc.index]
    f.write_bytes(pickle.dumps((sc, df)))
    return sc, df


def lines(holdings: list[str], short: bool) -> list[str]:
    out = ["🧮 TARJETA DE FACTORES (0 a 100 frente a las demás acciones de su mercado; valor, calidad, impulso, crecimiento y baja volatilidad son los factores con más respaldo académico)"]
    for title, group in [("Colombia", COL), ("EE. UU.", US)]:
        try:
            sc, df = scorecard(group)
        except Exception as e:
            out.append(f"   ({title}: no se pudo calcular: {type(e).__name__})")
            continue
        sc = sc.sort_values("Total", ascending=False)
        out.append(f"   {title}:")
        shown = sc.head(3 if short else 6)
        keep = sc.loc[[h for h in holdings if h in sc.index]]
        for k, r in pd.concat([shown, keep]).drop_duplicates().iterrows():
            mark = " ← la tienes" if k in holdings else ""
            out.append(f"      • {r['nombre']:26} total {r.Total:>3.0f} | valor {r.Valor:>3.0f} calidad {r.Calidad:>3.0f} impulso {r.Impulso:>3.0f} crecim. {r.Crecimiento:>3.0f} baja vol. {r['Baja volatilidad']:>3.0f}{mark}")
    out.append("   Lectura: un total alto significa que la acción está bien calificada frente a las otras de su lista, no que esté barata en términos absolutos. Los datos de utilidades de Yahoo para acciones colombianas son incompletos.")
    return out
