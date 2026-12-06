"""Contexto macro: expectativas de la Fed (datos FRED, gratis) y dólar/peso (Yahoo)."""
import datetime as dt
import io

import pandas as pd
import requests
import yfinance as yf


def _fred(sid: str, days: int = 500) -> pd.Series:
    start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}", timeout=30)
    r.raise_for_status()
    d = pd.read_csv(io.StringIO(r.text))
    d.columns = ["date", sid]
    return pd.to_numeric(d.set_index("date")[sid], errors="coerce").dropna()


def fed() -> dict:
    """Sentimiento de tasas: compara el rendimiento del bono a 2 años con la tasa efectiva de la Fed."""
    try:
        ff, y2, y3m, y10 = _fred("DFF"), _fred("DGS2"), _fred("DGS3MO"), _fred("DGS10")
    except Exception as e:
        return {"label": "SIN DATOS", "lines": [f"No pude leer datos de la Fed ({e})."]}
    f, f6 = ff.iloc[-1], ff.iloc[-126] if len(ff) > 126 else ff.iloc[0]
    gap = y2.iloc[-1] - f
    gap3 = y3m.iloc[-1] - f
    d10 = y10.iloc[-1] - (y10.iloc[-63] if len(y10) > 63 else y10.iloc[0])
    curve = y10.iloc[-1] - y2.iloc[-1]
    if gap > 0.25:
        label, read = "RESTRICTIVO (el mercado espera tasas más altas)", "presión sobre tecnológicas, cripto y emergentes (incluido Colombia por el dólar)"
    elif gap < -0.25:
        label, read = "FLEXIBLE (el mercado espera recortes)", "viento a favor para activos de riesgo"
    else:
        label, read = "NEUTRAL (sin cambios esperados)", "sin viento macro claro"
    cycle = "subiendo" if f - f6 > 0.4 else "bajando" if f - f6 < -0.4 else "estable"
    lines = [f"Tasa de la Fed: {f:.2f}% ({cycle} en los últimos 6 meses; hace 6 meses {f6:.2f}%).",
             f"Bono a 2 años: {y2.iloc[-1]:.2f}% ({gap:+.2f} pts vs la tasa); a 3 meses: {y3m.iloc[-1]:.2f}% ({gap3:+.2f}). "
             f"El mercado descuenta {'alzas' if gap > 0.25 else 'recortes' if gap < -0.25 else 'tasas sin cambios'}.",
             f"Bono a 10 años: {y10.iloc[-1]:.2f}% ({d10:+.2f} pts en 3 meses). Curva 10a-2a: {curve:+.2f} ({'invertida' if curve < 0 else 'normal'}).",
             f"Lectura: {read}.",
             "ℹ️ Validado desde 1976: esta señal tuvo poco poder predictivo sobre el S&P 500 (a 3 meses: +1.9% con régimen restrictivo vs +3.6% neutral). "
             "Es contexto, no cambia las señales."]
    return {"label": label, "lines": lines, "gap": float(gap)}


def usdcop() -> dict:
    try:
        import data
        c = data.close("COP=X", "2y")
    except Exception:
        return {"rate": None, "lines": []}
    last, year = float(c.iloc[-1]), c.iloc[-252:]
    pct = float((year < last).mean())
    avg200 = float(c.rolling(200).mean().iloc[-1])
    view = "caro (comprar activos en dólares cuesta más pesos)" if pct > 0.8 else "barato (buen momento relativo para comprar dólares)" if pct < 0.2 else "en rango medio"
    return {"rate": last, "pct": pct, "lines": [f"Dólar: COP {last:,.0f}. Está en el percentil {pct:.0%} del último año, {view}. "
                                    f"Promedio de 200 días: COP {avg200:,.0f}.",
                                    "Repartir las compras en el tiempo (aportes mensuales) reduce el riesgo de comprar dólares en el momento más caro."]}
