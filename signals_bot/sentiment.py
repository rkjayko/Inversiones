"""Sentimiento del mercado (miedo/codicia) en tiempo real y qué dice la historia de cada nivel.
Cripto: Crypto Fear & Greed (alternative.me). Acciones: VIX (^VIX) y Fear & Greed de CNN (sentiment.json, lo actualiza el asistente)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yfinance as yf

import data
from indicators import trend_state

_C: dict = {}
ES = {"extreme fear": "MIEDO EXTREMO", "fear": "MIEDO", "neutral": "NEUTRAL", "greed": "CODICIA", "extreme greed": "CODICIA EXTREMA"}


def _px(sym):
    return data.close(sym, "max")


def _label_fng(v):
    return "MIEDO EXTREMO" if v <= 24 else "MIEDO" if v <= 44 else "NEUTRAL" if v <= 55 else "CODICIA" if v <= 75 else "CODICIA EXTREMA"


def _stats(sent: pd.Series, price: pd.Series, lo, hi, horizons=(90, 365)):
    df = pd.DataFrame({"s": sent}).join(price.rename("p"), how="inner").dropna()
    sel = df[(df.s >= lo) & (df.s <= hi)]
    out = {"n": len(sel)}
    for h in horizons:
        f = (df["p"].shift(-h) / df["p"] - 1).reindex(sel.index).dropna()
        out[h] = (float(f.median()), float((f > 0).mean())) if len(f) > 20 else None
    return out


def crypto() -> dict | None:
    if "c" in _C:
        return _C["c"]
    try:
        d = requests.get("https://api.alternative.me/fng/?limit=0", timeout=30).json()["data"]
        s = pd.Series({pd.to_datetime(int(x["timestamp"]), unit="s").normalize(): float(x["value"]) for x in d}).sort_index()
        v = float(s.iloc[-1])
        lo, hi = (0, 24) if v <= 24 else (25, 44) if v <= 44 else (45, 55) if v <= 55 else (56, 75) if v <= 75 else (76, 100)
        _C["c"] = {"value": v, "label": _label_fng(v), "w1": float(s.iloc[-8]), "m1": float(s.iloc[-31]),
                   "stats": _stats(s, _px("BTC-USD"), lo, hi), "date": s.index[-1]}
    except Exception as e:
        _C["c"] = None
    return _C["c"]


def stocks() -> dict | None:
    if "s" in _C:
        return _C["s"]
    try:
        v = _px("^VIX"); spx = _px("^GSPC")
        now = float(v.iloc[-1])
        lo, hi = (0, 15) if now < 15 else (15, 20) if now < 20 else (20, 30) if now < 30 else (30, 40) if now < 40 else (40, 200)
        st = trend_state(spx, .03).reindex(spx.index)
        panic = None
        if now > 30:
            df = pd.DataFrame({"vix": v, "st": st, "p": spx}).dropna()
            f = (df.p.shift(-365) / df.p - 1)[(df.st == 0) & (df.vix > 30)].dropna()
            panic = (float(f.median()), float((f > 0).mean()), len(f))
        lab = "CALMA/CODICIA" if now < 15 else "NORMAL" if now < 20 else "MIEDO" if now < 30 else "PÁNICO" if now < 40 else "PÁNICO EXTREMO"
        cnn = None
        p = Path(__file__).with_name("sentiment.json")
        if p.exists():
            cnn = json.loads(p.read_text()).get("cnn")
        _C["s"] = {"vix": now, "label": lab, "stats": _stats(v, spx, lo, hi), "panic": panic, "cnn": cnn, "vix_w1": float(v.iloc[-6])}
    except Exception:
        _C["s"] = None
    return _C["s"]


def _fmt(st):
    if not st:
        return ""
    a = st.get(90); b = st.get(365)
    t = []
    if a: t.append(f"a 90 días mediana {a[0]:+.0%} (positivo {a[1]:.0%})")
    if b: t.append(f"a 12 meses {b[0]:+.0%} (positivo {b[1]:.0%})")
    return "; ".join(t) + f" [{st['n']} días]"


def crypto_lines() -> list[str]:
    c = crypto()
    if not c:
        return ["😶 Sentimiento cripto: sin datos ahora (no se pudo leer alternative.me)."]
    out = [f"😨 Sentimiento cripto (Fear & Greed): {c['value']:.0f}/100 = {c['label']} (hace 1 semana {c['w1']:.0f}, hace 1 mes {c['m1']:.0f})."]
    out.append(f"   Historia de BTC cuando estuvo en este nivel: {_fmt(c['stats'])}.")
    if c["label"] in ("MIEDO EXTREMO", "MIEDO"):
        out.append("   Lectura: hay pánico. En cripto el miedo extremo NO fue una señal clara de rebote cercano (a 90 días fue positivo solo ≈ la mitad de las veces); "
                   "sí ayudó a 12 meses. Sirve para no vender por pánico y para aportar en partes, no para apostar fuerte de una vez.")
    elif c["label"] in ("CODICIA", "CODICIA EXTREMA"):
        out.append("   Lectura: euforia. En cripto la codicia extrema no marcó techos con fiabilidad; úsala como aviso de no comprar con prisa.")
    else:
        out.append("   Lectura: sin extremo; el sentimiento no aporta una señal clara.")
    return out


def stock_lines() -> list[str]:
    s = stocks()
    if not s:
        return ["😶 Sentimiento acciones: sin datos ahora."]
    out = [f"😨 Sentimiento acciones: VIX {s['vix']:.1f} = {s['label']} (hace 1 semana {s['vix_w1']:.1f})."]
    out.append(f"   Historia del S&P 500 con VIX en este rango: {_fmt(s['stats'])}.")
    if s["cnn"]:
        c = s["cnn"]
        out.append(f"   Fear & Greed de CNN: {c['score']:.0f}/100 = {ES.get(c['rating'], c['rating'])} (fecha {c['fecha']}; hace 1 semana {c['hace_1_semana']:.0f}, hace 1 mes {c['hace_1_mes']:.0f}).")
    if s["panic"]:
        m, p, n = s["panic"]
        out.append(f"   Con VIX >30 y tendencia bajista, el S&P 500 a 12 meses tuvo mediana {m:+.0%} y fue positivo {p:.0%} ({n} días, pocos episodios: 2008-09, 2020, 2022). "
                   "El pánico en acciones ha sido históricamente mejor momento de compra que de venta.")
    else:
        out.append("   Lectura: el VIX no está en pánico (>30), así que el sentimiento no da una señal de compra especial en acciones.")
    return out


def short(sym: str) -> str:
    if sym.endswith("-USD"):
        c = crypto()
        return f"😨 Sentimiento: cripto en {c['label']} ({c['value']:.0f}/100)." if c else "😶 Sentimiento cripto sin datos."
    s = stocks()
    if not s:
        return "😶 Sentimiento acciones sin datos."
    cnn = f"; CNN {s['cnn']['score']:.0f}/100 ({ES.get(s['cnn']['rating'], '')})" if s["cnn"] else ""
    return f"😨 Sentimiento: VIX {s['vix']:.1f} ({s['label']}){cnn}."
