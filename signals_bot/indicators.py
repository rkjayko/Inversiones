import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    d = s.diff()
    gain = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss)


def macd_hist(s: pd.Series, fast=12, slow=26, signal=9) -> pd.Series:
    line = ema(s, fast) - ema(s, slow)
    return line - ema(line, signal)


def drawdown_from_high(s: pd.Series, window: int = 252) -> pd.Series:
    return s / s.rolling(window, min_periods=1).max() - 1


def trend_state(close: pd.Series, band: float = 0.03) -> pd.Series:
    """1 = en tendencia alcista, 0 = fuera. Entra sobre SMA200*(1+band), sale bajo SMA200*(1-band).
    Entre ambos umbrales mantiene el estado anterior (evita señales falsas). NaN hasta tener SMA200."""
    s200 = sma(close, 200)
    out, st = [], 0
    for p, m in zip(close.values, s200.values):
        if pd.isna(m):
            out.append(float("nan")); continue
        if p > m * (1 + band):
            st = 1
        elif p < m * (1 - band):
            st = 0
        out.append(st)
    return pd.Series(out, index=close.index)
