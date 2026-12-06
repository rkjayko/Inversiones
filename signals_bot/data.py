"""Carga central de precios, con validación y caché diaria.
Para acciones de la BVC (.CL) Yahoo ajusta los dividendos de forma incorrecta (infla el pasado), así que se
reconstruye el retorno total desde el precio sin ajustar + dividendos pagados. Para el resto se usa el ajuste de Yahoo."""
import datetime as dt
import pickle
from pathlib import Path

import truststore
truststore.inject_into_ssl()
import numpy as np
import pandas as pd
import yfinance as yf

CACHE = Path(__file__).with_name(".cache")
CACHE.mkdir(exist_ok=True)
_MEM: dict = {}


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.index = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
    return df[~df.index.duplicated(keep="last")]


def _fetch(sym: str, period: str) -> pd.DataFrame:
    if sym.endswith(".CL"):
        h = yf.Ticker(sym).history(period=period, interval="1d", auto_adjust=False)
        h = _clean(h.dropna(subset=["Close"]))
        div = h["Dividends"].fillna(0) if "Dividends" in h else pd.Series(0, index=h.index)
        ret = h["Close"].pct_change().fillna(0) + (div / h["Close"].shift(1)).fillna(0)
        tr = (1 + ret).cumprod()
        tr = tr * (h["Close"].iloc[-1] / tr.iloc[-1])      # el último valor coincide con el precio actual
        out = pd.DataFrame({"Close": tr, "Raw": h["Close"], "Volume": h["Volume"]})
        out.attrs["dividends"] = float(div.sum())
        return out
    h = _clean(yf.Ticker(sym).history(period=period, interval="1d", auto_adjust=True).dropna(subset=["Close"]))
    return pd.DataFrame({"Close": h["Close"], "Raw": h["Close"], "Volume": h.get("Volume", 0)})


def load(sym: str, period: str = "max") -> pd.DataFrame:
    """DataFrame con Close (retorno total), Raw (sin ajustar) y Volume. Vacío si no hay datos."""
    key = (sym, period)
    if key in _MEM:
        return _MEM[key]
    f = CACHE / f"{sym.replace('^', '_').replace('=', '_')}_{period}_{dt.date.today()}.pkl"
    if f.exists():
        df = pickle.loads(f.read_bytes())
    else:
        try:
            df = _fetch(sym, period)
        except Exception:
            df = pd.DataFrame(columns=["Close", "Raw", "Volume"])
        if len(df):
            f.write_bytes(pickle.dumps(df))
            for old in CACHE.glob(f"{f.name.rsplit('_', 1)[0]}_*.pkl"):
                if old != f:
                    old.unlink(missing_ok=True)
    _MEM[key] = df
    return df


def close(sym: str, period: str = "max") -> pd.Series:
    return load(sym, period)["Close"].dropna()


def quality(sym: str, df: pd.DataFrame | None = None) -> list[str]:
    """Problemas detectados en los datos de un símbolo (lista vacía = sin problemas)."""
    df = load(sym, "5y") if df is None else df
    issues = []
    if df.empty:
        return ["sin datos"]
    c, today = df["Raw"].dropna(), pd.Timestamp.today().normalize()
    age = (today - c.index[-1]).days
    limit = 3 if sym.endswith("-USD") or sym == "COP=X" else 6
    if age > limit:
        issues.append(f"último dato hace {age} días (posible dato atrasado)")
    if (c <= 0).any():
        issues.append("precios en cero o negativos")
    jumps = c.pct_change().abs()
    j = jumps[jumps > (0.6 if sym.endswith("-USD") else 0.35)]
    j = j[j.index >= today - pd.Timedelta(days=365)]
    if len(j):
        issues.append(f"saltos de precio >35% en un día ({len(j)} veces en el último año; posible split o error)")
    tr, raw = df["Close"].dropna(), df["Raw"].dropna()
    if sym.endswith(".CL") and len(tr) > 500:
        a, b = tr.iloc[-500], raw.iloc[-500]
        if b and tr.iloc[-1] / a > 4 * raw.iloc[-1] / b:
            issues.append("retorno total muy distinto del precio (revisar dividendos)")
    return issues


def official_trm() -> float | None:
    """TRM oficial (Banco de la República vía datos.gov.co)."""
    try:
        import requests
        r = requests.get("https://www.datos.gov.co/resource/32sa-8pi3.json?$limit=1&$order=vigenciadesde DESC", timeout=20).json()
        return float(r[0]["valor"])
    except Exception:
        return None


PAIRS = {"ECOPETROL.CL": "EC"}   # acción local vs su ADR (en pesos): deben dar un retorno parecido


def cross_checks() -> list[str]:
    """Contrastes entre fuentes independientes. Devuelve advertencias."""
    out = []
    t = official_trm()
    fx = close("COP=X", "1mo")
    if t and len(fx) and abs(fx.iloc[-1] / t - 1) > 0.015:
        out.append(f"Dólar de Yahoo ({fx.iloc[-1]:,.0f}) difiere {abs(fx.iloc[-1] / t - 1):.1%} de la TRM oficial ({t:,.0f}).")
    fxs = close("COP=X", "5y")
    for loc, adr in PAIRS.items():
        a, b = close(loc, "5y"), close(adr, "5y")
        if len(a) < 300 or len(b) < 300:
            continue
        bc = (b * fxs.reindex(b.index).ffill()).dropna()
        n = min(len(a), len(bc), 1000)
        ya, yb = a.iloc[-1] / a.iloc[-n] - 1, bc.iloc[-1] / bc.iloc[-n] - 1
        if abs(ya - yb) > 0.35:
            out.append(f"{loc} y su ADR {adr} difieren mucho en retorno ({ya:+.0%} contra {yb:+.0%}): revisar datos.")
    return out
