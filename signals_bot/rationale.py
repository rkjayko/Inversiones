"""Fundamento de cada decisión: razones, noticias y cuánto podría subir o bajar (con base en la historia del propio activo).
Los rangos son históricos y NO son una predicción."""
import numpy as np
import pandas as pd
import yfinance as yf

import data
import news as newsmod
import sentiment
from fmt import money
from indicators import trend_state

_CACHE: dict = {}


def hist(sym: str) -> pd.Series:
    if sym not in _CACHE:
        _CACHE[sym] = data.close(sym, "15y" if sym == "EC" else "max")
    return _CACHE[sym]


def _q(x: np.ndarray):
    return float(np.percentile(x, 10)), float(np.median(x)), float(np.percentile(x, 90)), float((x > 0).mean()), len(x)


def outlook(sym: str, sig) -> list[str]:
    c = hist(sym)
    if len(c) < 800:
        return [f"📈 Historia insuficiente de {sym} para estimar rangos (menos de ~3 años)."]
    since = c.index[0].year
    tr = trend_state(c, 0.03)
    lines = [f"📈 Cuánto podría subir o bajar (historia de {sym} desde {since}; NO es una predicción):"]
    vol = c.pct_change().tail(90).std() * (365 if sym.endswith("-USD") else 252) ** 0.5
    lines.append(f"   • Volatilidad anual reciente: {vol:.0%} (≈ ±{vol / 2:.0%} en 3 meses y ±{vol:.0%} en 12 meses, 1 desviación).")
    for name, n in [("3 meses", 63), ("12 meses", 252)]:
        fwd = c.pct_change(n).shift(-n).dropna()
        p10, med, p90, pos, k = _q(fwd.values)
        lines.append(f"   • A {name}, en cualquier momento: rango típico {p10:+.0%} a {p90:+.0%} (80% de los casos), mediana {med:+.0%}, positivo {pos:.0%} de las veces.")
        sel = fwd[tr.reindex(fwd.index) == sig.state]
        if len(sel) > 100:
            p10, med, p90, pos, k = _q(sel.values)
            est = "tendencia alcista" if sig.state else "tendencia bajista"
            lines.append(f"     Cuando estaba en {est} como hoy ({k} días): {p10:+.0%} a {p90:+.0%}, mediana {med:+.0%}, positivo {pos:.0%}.")
    fmin = c[::-1].rolling(252, min_periods=60).min()[::-1]
    adv = (fmin / c - 1).dropna()
    mdd = float((c / c.cummax() - 1).min())
    lines.append(f"   • Caída adicional típica dentro de los 12 meses siguientes: mediana {adv.median():.0%}; en el 10% de los casos peor que {np.percentile(adv, 10):.0%}. "
                 f"Peor caída histórica: {mdd:.0%}.")
    hi = float(c.tail(252).max())
    if sig.state:
        lvl = f"Si cierra bajo {money(sym, sig.exit_level)} ({sig.exit_level / sig.price - 1:+.1%}) la tendencia alcista se rompe."
    else:
        lvl = f"Para volver a tendencia alcista debe cerrar sobre {money(sym, sig.entry_level)} ({sig.entry_level / sig.price - 1:+.1%})."
    lines.append(f"   • Niveles: precio {money(sym, sig.price)}. {lvl} Máximo de 52 semanas {money(sym, hi)} ({hi / sig.price - 1:+.1%} para volver a él).")
    if (c.pct_change(252).shift(-252).dropna().quantile(.9)) > 3:
        lines.append("   • Aviso: el extremo alto del rango viene del auge inicial de este activo (historia corta); no lo tomes como expectativa realista.")
    return lines


def news_lines(sym: str) -> list[str]:
    items = [n for n in newsmod.fetch(sym, hours=96)][:3]
    if not items:
        return ["📰 Noticias: sin titulares relevantes en las últimas 96 horas."]
    tone = {"positiva": "🟢", "negativa": "🔴", "neutral": "⚪"}
    out = ["📰 Noticias recientes (tono por palabras clave, léelas antes de decidir):"]
    for n in items:
        tag = f" [{', '.join(n['catalyst'])}]" if n["catalyst"] else ""
        out.append(f"   {tone[n['tone']]} {n['title']} ({n['provider']}, hace {n['age_h']:.0f} h){tag}")
    return out


def block(sym: str, sig, role: str, why: list[str]) -> str:
    head = {"comprar": "🟢 COMPRAR", "vender": "🔴 VENDER (programado)", "mantener": "🔵 MANTENER"}[role]
    out = [f"{head} {sym} — razones:"]
    out += ["   • " + w for w in why]
    out += ["   • Lectura técnica hoy: " + sig.reasons[0].lstrip("✅❌⚠️ℹ️ ")]
    out += outlook(sym, sig)
    out.append("   • " + sentiment.short(sym))
    out += news_lines(sym)
    return "\n".join(out)


def fixed_income_block(rt: dict, amount: float, horizon_txt: str) -> str:
    infl = rt["inflacion_anual"]
    real = ((1 + rt["cdt_360"] / 100) / (1 + infl / 100) - 1) * 100
    return (f"🟢 COMPRAR renta fija (CDT/cuenta) — razones:\n"
            f"   • Pagan {rt['cdt_360']}% E.A. (CDT) frente a inflación de {infl}%: rendimiento real ≈ {real:+.1f}%.\n"
            f"   • Cuánto puede subir o bajar: el capital no cae de valor de mercado si mantienes el CDT al vencimiento; el riesgo es de reinversión "
            f"(si el Banco de la República baja tasas, al vencer reinviertes a menos) y de liquidez (retirar antes puede costar). Hoy la tasa del Banco de la República es {rt['tasa_banrep']}%.\n"
            f"   • {horizon_txt}")


def range12(sym: str, sig) -> dict | None:
    """Estadísticas históricas a 12 meses para el activo (mediana, rango 80%, % positivo, caída adicional típica)."""
    c = hist(sym)
    if len(c) < 800:
        return None
    fwd = c.pct_change(252).shift(-252).dropna()
    p10, med, p90, pos, k = _q(fwd.values)
    fmin = c[::-1].rolling(252, min_periods=60).min()[::-1]
    adv = (fmin / c - 1).dropna()
    return {"p10": p10, "med": med, "p90": p90, "pos": pos, "adv_med": float(adv.median()), "adv_p10": float(np.percentile(adv, 10)), "since": c.index[0].year}


def compact(sym: str, sig, why: str) -> list[str]:
    """Versión corta del fundamento: razón, rango a 12 meses, sentimiento y noticia principal."""
    out = [f"• {sym} ({money(sym, sig.price)}): {why}"]
    r = range12(sym, sig)
    if not r:
        out.append("   Podría subir/bajar: sin historia suficiente (menos de ~3 años) para estimar un rango; trátalo como el activo más incierto.")
    else:
        hi = f"{r['p90']:+.0%}" if r["p90"] < 3 else "más de +300% (viene del auge inicial del activo, no es realista)"
        out.append(f"   Podría subir/bajar (historia desde {r['since']}, no es predicción): a 12 meses rango típico {r['p10']:+.0%} a {hi}, "
                   f"mediana {r['med']:+.0%}, positivo {r['pos']:.0%}; caída adicional típica {r['adv_med']:.0%} (en el 10% de los casos peor que {r['adv_p10']:.0%}).")
    out.append("   " + sentiment.short(sym))
    items = newsmod.fetch(sym, hours=96)[:1]
    out.append("   📰 " + (f"{items[0]['title']} ({items[0]['provider']}, hace {items[0]['age_h']:.0f} h)" if items else "sin noticias relevantes en 96 h"))
    return out
