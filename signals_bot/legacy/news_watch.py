"""Vigilante de noticias catalizadoras y movimientos anormales. Se ejecuta cada hora (launchd).
Envía alerta solo si hay un titular nuevo con palabra catalizadora/tono marcado, o un movimiento anormal del precio.
Las noticias NO cambian la señal por sí solas: la alerta explica cómo leerlas junto con la tendencia."""
import datetime as dt
import json
from pathlib import Path

from dotenv import load_dotenv

import analysis
import config
import news as newsmod
from explain import HEAD, TONE
from fmt import money
from notifier import send_telegram
from signals import evaluate

STATE = Path(__file__).with_name("news_state.json")
MAX_ALERTS = 6
QUIET = (23, 6)  # sin alertas entre 11 pm y 6 am (hora local)


def guidance(sig, tone: str) -> str:
    if sig.state and tone == "negativa":
        return (f"Tendencia de fondo aún alcista. No vendas por pánico: la señal de salida es un cierre bajo {money(sig.symbol, sig.exit_level)}. "
                "Si ya hay una caída fuerte, revisa que tu posición no supere el tamaño sugerido.")
    if sig.state and tone == "positiva":
        return ("Noticia a favor de la tendencia, pero los precios suelen reaccionar de inmediato: no persigas el alza. "
                "Si quieres entrar, hazlo en partes.")
    if not sig.state and tone == "positiva":
        return (f"La noticia es buena pero la tendencia sigue rota. Espera confirmación: cierre sobre {money(sig.symbol, sig.entry_level)}.")
    if not sig.state and tone == "negativa":
        return "Consistente con la señal actual: no entres mientras la tendencia siga rota."
    return "Noticia de tono mixto o neutral: léela y evalúa si cambia el negocio a largo plazo; el precio por sí solo no basta para actuar."


def main() -> None:
    load_dotenv()
    now = dt.datetime.now()
    if now.hour >= QUIET[0] or now.hour < QUIET[1]:
        return
    seen = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    alerts = []
    for syms in config.WATCHLIST.values():
        for sym in syms:
            df = analysis.download(sym)
            if df is None:
                continue
            close = df["Close"].squeeze()
            sig = evaluate(sym, close, None if sym in config.CRYPTO else analysis.market_ok(sym))
            items = [n for n in newsmod.fetch(sym, hours=3)
                     if n["id"] not in seen and (n["catalyst"] or n["tone"] != "neutral")]
            sk = newsmod.shock(close.dropna(), df["Volume"].squeeze() if "Volume" in df else None)
            sk_key = f"shock:{sym}:{now.date()}"
            if sk and sk_key in seen:
                sk = None
            if not items and not sk:
                continue
            lines = [f"🗞️ Posible catalizador: {sym} ({money(sym, sig.price)})"]
            if sk:
                vr = f", volumen {sk['vol_ratio']:.1f}x lo normal" if sk["vol_ratio"] else ""
                lines.append(f"Movimiento anormal hoy: {sk['ret']:+.1%} ({abs(sk['z']):.1f} veces lo habitual){vr}.")
                seen.add(sk_key)
            tone = "neutral"
            for n in items[:3]:
                tags = ", ".join(n["catalyst"]) or "sin etiqueta"
                lines.append(f"{TONE[n['tone']]} {n['title']} ({n['provider']}, hace {n['age_h']:.1f} h) [{tags}]\n{n['url']}")
                seen.add(n["id"])
            tones = [n["tone"] for n in items]
            tone = "negativa" if tones.count("negativa") > tones.count("positiva") else \
                   "positiva" if tones.count("positiva") > tones.count("negativa") else \
                   ("negativa" if sk and sk["ret"] < 0 else "positiva" if sk and sk["ret"] > 0 else "neutral")
            lines.append(f"\nSeñal actual: {HEAD[sig.action]}.\n{guidance(sig, tone)}")
            alerts.append("\n".join(lines))
    STATE.write_text(json.dumps(sorted(seen)[-800:]))
    for a in alerts[:MAX_ALERTS]:
        send_telegram(a)
    if len(alerts) > MAX_ALERTS:
        send_telegram(f"Hay {len(alerts) - MAX_ALERTS} alertas más; pídelas con /noticias TICKER.")
    print(f"{now:%F %H:%M} alertas: {len(alerts)}")


if __name__ == "__main__":
    main()
