import re
from functools import lru_cache

import data
import yfinance as yf

import config
import context
import news as newsmod
from indicators import sma
from signals import Signal, evaluate

ALIASES = {"BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD", "HYPE": "HYPE32196-USD"}
CRYPTO = config.CRYPTO


def normalize(text: str) -> str | None:
    t = text.strip().upper().lstrip("$")
    t = ALIASES.get(t, t)
    return t if re.fullmatch(r"[A-Z0-9.\-^]{1,20}", t) else None


def market_ok(symbol: str = "SPY") -> bool | None:
    return _market_ok(config.MARKET_PROXY_COP if symbol.endswith(".CL") else config.MARKET_PROXY)


@lru_cache(maxsize=4)
def _market_ok(proxy: str) -> bool | None:
    try:
        c = data.close(proxy, "2y")
        return bool(c.iloc[-1] > sma(c, 200).iloc[-1])
    except Exception:
        return None


def download(symbol: str):
    df = data.load(symbol, config.PERIOD)
    if df.empty or len(df) < config.MIN_BARS:
        return None
    return df


def analyze(symbol: str, with_context: bool = True) -> Signal | None:
    """Descarga datos y evalúa. None si no hay datos suficientes."""
    df = download(symbol)
    if df is None:
        return None
    close = df["Close"].squeeze()
    sig = evaluate(symbol, close, None if symbol in CRYPTO else market_ok(symbol))
    if with_context:
        sig.extras = context.build(symbol, close.dropna())
        sig.news = [n for n in newsmod.fetch(symbol, hours=48) if n["catalyst"] or n["tone"] != "neutral"][:3]
    return sig
