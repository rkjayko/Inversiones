from dataclasses import dataclass, field

import pandas as pd

import config
from fmt import money
from indicators import sma, rsi, macd_hist, drawdown_from_high, trend_state


@dataclass
class Signal:
    symbol: str
    action: str  # COMPRAR / MANTENER / ESPERAR / VENDER
    score: int
    price: float
    sma50: float
    sma200: float
    rsi: float
    drawdown: float
    macd_up: bool
    state: int = 0
    days_in_state: int = 0
    entry_level: float = 0.0
    exit_level: float = 0.0
    vol_annual: float = 0.0
    size_pct: float = 0.0
    market_ok: bool | None = None
    reasons: list[str] = field(default_factory=list)
    extras: list[str] = field(default_factory=list)   # contexto: fundamentales / cripto / resultados
    news: list[dict] = field(default_factory=list)


def evaluate(symbol: str, close: pd.Series, market_ok: bool | None = None) -> Signal:
    close = close.dropna()
    price = float(close.iloc[-1])
    s50, s200 = float(sma(close, 50).iloc[-1]), float(sma(close, 200).iloc[-1])
    r = float(rsi(close).iloc[-1])
    weekly = close.resample("W").last().dropna()
    hist = macd_hist(weekly)
    dd = float(drawdown_from_high(close).iloc[-1])
    macd_up = bool(hist.iloc[-1] > 0 and hist.iloc[-1] > hist.iloc[-2])
    dist = price / s200 - 1
    entry, exit_ = s200 * (1 + config.BAND), s200 * (1 - config.BAND)

    states = trend_state(close, config.BAND).dropna()
    state = int(states.iloc[-1])
    days = int((states != states.iloc[-1])[::-1].cumsum().eq(0).sum())  # días seguidos en el estado actual
    vol = float(close.pct_change().tail(90).std() * (365 if symbol in config.CRYPTO else 252) ** 0.5)

    score, why = 0, []
    if state:
        score += 2
        why.append(f"✅ Tendencia alcista confirmada: el precio está {dist:.1%} sobre su promedio de 200 días ({money(symbol, s200)}). "
                   f"Llevamos {days} días así. La señal solo se invierte si cae bajo {money(symbol, exit_)}.")
    else:
        score -= 2
        why.append(f"❌ Tendencia bajista: el precio está {dist:+.1%} respecto a su promedio de 200 días ({money(symbol, s200)}). "
                   f"Llevamos {days} días fuera. Para volver a entrar debe superar {money(symbol, entry)}.")
    if s50 > s200:
        score += 1
        why.append("✅ El promedio de 50 días está sobre el de 200: el impulso de mediano plazo es positivo.")
    else:
        why.append("⚠️ El promedio de 50 días está bajo el de 200: el impulso de mediano plazo es débil.")
    if state and r < config.RSI_PULLBACK:
        score += 1
        why.append(f"✅ Ha retrocedido un poco (RSI {r:.0f}, zona baja): suele ser mejor momento de entrada que en máximos.")
    elif r > config.RSI_OVERHEATED:
        score -= 2
        why.append(f"⚠️ Sobrecalentado (RSI {r:.0f}): subió demasiado rápido, riesgo de corrección.")
    elif r < 30:
        why.append(f"⚠️ RSI {r:.0f}: muy vendido. Puede rebotar, pero caer con tanta fuerza no es señal de compra por sí sola.")
    else:
        why.append(f"ℹ️ RSI {r:.0f}: ni sobrecomprado ni barato.")
    if macd_up:
        score += 1
        why.append("✅ El impulso semanal (MACD) es positivo y va en aumento.")
    if state and -0.30 <= dd <= -0.10:
        score += 1
        why.append(f"✅ Está {abs(dd):.0%} bajo su máximo del último año: un descuento razonable dentro de una tendencia sana.")
    elif dd > -0.10:
        why.append(f"ℹ️ Está cerca de su máximo anual ({dd:.0%}): comprar aquí es pagar precio alto.")
    elif dd < -0.30:
        why.append(f"⚠️ Está {abs(dd):.0%} bajo su máximo anual: caída profunda, no necesariamente una ganga.")

    if not state:
        action = "VENDER"
    elif market_ok is False and score >= config.BUY_SCORE:
        action = "ESPERAR"
        why.append(f"⚠️ El mercado general ({config.MARKET_PROXY}) está bajo su promedio de 200 días: aunque este activo esté fuerte, "
                   "es mejor no abrir posiciones nuevas hasta que el mercado se recupere.")
    elif score >= config.BUY_SCORE:
        action = "COMPRAR"
    elif r > config.RSI_OVERHEATED:
        action = "ESPERAR"
    else:
        action = "MANTENER"

    # Tamaño sugerido: arriesgar RISK_PER_POSITION del portafolio si el precio llega al nivel de salida
    size = 0.0
    if state:
        risk = max((price - exit_) / price, 0.03)
        cap = config.MAX_WEIGHT["crypto" if symbol in config.CRYPTO else "normal"]
        size = min(cap, config.RISK_PER_POSITION / risk)
    return Signal(symbol, action, score, price, s50, s200, r, dd, macd_up, state, days,
                  entry, exit_, vol, size, market_ok, why)


def score_series(close: pd.Series) -> pd.Series:
    """Puntuación histórica (versión anterior, sin margen). Se conserva para comparar en el backtest."""
    close = close.dropna()
    s50, s200 = sma(close, 50), sma(close, 200)
    r = rsi(close)
    dd = drawdown_from_high(close)
    wh = macd_hist(close.resample("W").last().dropna())
    rising = ((wh > 0) & (wh > wh.shift(1))).shift(1)
    rising = rising.reindex(close.index, method="ffill").fillna(False).astype(bool)
    up = close > s200
    score = (up * 2 - (~up) * 2) + (s50 > s200) * 1
    score = score + (up & (r < config.RSI_PULLBACK)) * 1 - (r > config.RSI_OVERHEATED) * 2
    score = score + rising * 1 + (up & (dd <= -0.10) & (dd >= -0.30)) * 1
    return score.where(s200.notna())
