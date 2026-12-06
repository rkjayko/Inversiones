"""Detección de noticias catalizadoras. Clasificación por palabras clave (no es un modelo de lenguaje:
sirve para priorizar qué leer, no para decidir)."""
import datetime as dt
import re

import pandas as pd
import yfinance as yf

POS = ["upgrade", "beats", "beat estimates", "record", "surge", "surges", "soars", "jumps", "approval", "approved",
       "partnership", "buyback", "raises guidance", "raises outlook", "wins", "breakthrough", "rally"]
NEG = ["downgrade", "misses", "miss estimates", "lawsuit", "investigation", "probe", "recall", "bankruptcy", "hack",
       "exploit", "plunge", "plunges", "fraud", "delisting", "cuts guidance", "layoffs", "ban", "sued", "crash",
       "tumbles", "sinks", "warning"]
CATALYST = ["earnings", "fda", "acquisition", "acquire", "merger", "halving", "rate cut", "rate hike",
            "tariff", "ipo", "stock split", "guidance", "antitrust", "sec charges", "etf approval", "delisting"]


def _has(text: str, words: list[str]) -> list[str]:
    t = text.lower()
    return [w.strip() for w in words if re.search(r"\b" + re.escape(w.strip()) + r"\b", t)]


def fetch(symbol: str, hours: int = 24) -> list[dict]:
    """Titulares recientes con etiquetas. Devuelve [] si falla la descarga."""
    try:
        raw = yf.Ticker(symbol).news or []
    except Exception:
        return []
    now, out = dt.datetime.now(dt.timezone.utc), []
    for n in raw:
        c = n.get("content", {})
        title, pub = c.get("title"), c.get("pubDate")
        if not title or not pub:
            continue
        when = dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))
        age_h = (now - when).total_seconds() / 3600
        if age_h > hours:
            continue
        text = f"{title}. {c.get('summary') or ''}"
        pos, neg, cat = _has(title, POS), _has(title, NEG), _has(text, CATALYST)
        tone = "positiva" if len(pos) > len(neg) else "negativa" if len(neg) > len(pos) else "neutral"
        out.append({"id": n.get("id") or title, "title": title, "age_h": age_h, "tone": tone,
                    "catalyst": cat, "provider": (c.get("provider") or {}).get("displayName", ""),
                    "url": ((c.get("canonicalUrl") or {}).get("url", ""))})
    return sorted(out, key=lambda x: x["age_h"])


def shock(close: pd.Series, volume: pd.Series | None) -> dict | None:
    """Movimiento anormal: retorno del último día > 3 desviaciones, o volumen > 2.5x su promedio."""
    r = close.pct_change().dropna()
    if len(r) < 61:
        return None
    last, sd = r.iloc[-1], r.iloc[-61:-1].std()
    z = last / sd if sd else 0
    vr = None
    if volume is not None and len(volume) > 21 and volume.iloc[-21:-1].mean() > 0:
        vr = float(volume.iloc[-1] / volume.iloc[-21:-1].mean())
    if abs(z) >= 3 or (vr and vr >= 2.5 and abs(last) >= 0.02):
        return {"ret": float(last), "z": float(z), "vol_ratio": vr}
    return None
