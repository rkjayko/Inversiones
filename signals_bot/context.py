"""Contexto adicional por tipo de activo. Todo es informativo y no cambia la señal."""
import datetime as dt

import pandas as pd
import yfinance as yf

import config
from indicators import sma


def crypto_context(close: pd.Series) -> list[str]:
    out = []
    mayer = close.iloc[-1] / sma(close, 200).iloc[-1]
    if mayer < 0.8:
        txt = "zona históricamente barata (pero puede seguir bajando)"
    elif mayer < 1.5:
        txt = "rango normal"
    elif mayer < 2.4:
        txt = "calentándose"
    else:
        txt = "muy sobrecalentado; históricamente cerca de techos"
    out.append(f"📐 Múltiplo de Mayer (precio / promedio 200 días): {mayer:.2f}, {txt}.")
    if len(close) >= 1400:
        w200 = close.rolling(1400).mean().iloc[-1]
        d = close.iloc[-1] / w200 - 1
        out.append(f"📐 Promedio de 200 semanas: ${w200:,.2f}. El precio está {d:+.0%} respecto a él; "
                   "tocarlo ha sido históricamente una zona de acumulación en BTC.")
    out.append("ℹ️ Estos indicadores de cripto han perdido precisión en cada ciclo; úsalos como contexto, no como regla.")
    return out


def fundamentals(symbol: str) -> list[str]:
    out = []
    try:
        t = yf.Ticker(symbol)
        info = t.info
    except Exception:
        return out
    if info.get("quoteType") != "EQUITY":
        return out
    pe, fpe = info.get("trailingPE"), info.get("forwardPE")
    if pe:
        view = "caro" if pe > 35 else "barato" if pe < 15 else "valoración media"
        extra = f"; esperado {fpe:.1f} a futuro" if fpe else ""
        out.append(f"💰 P/E (precio / utilidades): {pe:.1f}{extra}, {view} frente a un rango típico de 15 a 35.")
    fcf, mc = info.get("freeCashflow"), info.get("marketCap")
    if fcf and mc:
        y = fcf / mc
        view = "atractivo" if y > 0.04 else "exigente (se paga caro por el flujo de caja)" if y < 0.02 else "normal"
        if y < 0.005 or y > 0.25:
            out.append(f"💰 Rendimiento de flujo de caja libre: {y:.1%} (dato dudoso de Yahoo, ignóralo).")
        else:
            out.append(f"💰 Rendimiento de flujo de caja libre: {y:.1%}, {view}.")
    try:
        inc, bs = t.income_stmt, t.balance_sheet
        ebit, tax = inc.loc["EBIT"].iloc[0], inc.loc["Tax Rate For Calcs"].iloc[0]
        ic = bs.loc["Invested Capital"].iloc[0]
        roic = ebit * (1 - tax) / ic
        view = "excelente" if roic > 0.20 else "buena" if roic > 0.12 else "baja"
        out.append(f"🏭 ROIC (retorno sobre el capital invertido): {roic:.0%}, rentabilidad {view}.")
    except Exception:
        pass
    try:
        ed = t.calendar.get("Earnings Date")
        if ed:
            days = (ed[0] - dt.date.today()).days
            if 0 <= days <= 14:
                out.append(f"📅 Presenta resultados en {days} días ({ed[0]}): suele haber movimientos bruscos; evita comprar todo antes de esa fecha.")
    except Exception:
        pass
    return out


def build(symbol: str, close: pd.Series) -> list[str]:
    return crypto_context(close) if symbol in config.CRYPTO else fundamentals(symbol)
