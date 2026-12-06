"""Bot interactivo: escribe un ticker en Telegram y responde con el análisis.
Solo responde al chat definido en TELEGRAM_CHAT_ID."""
import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from analysis import analyze, normalize
import news
from explain import DISCLAIMER, TONE, daily_report, detail
import config
from notifier import send_telegram

OFFSET = Path(__file__).with_name("bot_offset.json")
HELP = ("Escríbeme un ticker y te digo si conviene comprar, mantener o vender.\n"
        "Ejemplos: AAPL, TSLA, VOO, BTC, ETH\n"
        "/resumen  → informe de toda la lista\n"
        "/noticias TICKER → titulares recientes y cómo leerlos\n"
        "/ayuda    → este mensaje")


def handle(text: str, chat: str) -> None:
    t = text.strip()
    if t.lower() in ("/start", "/ayuda", "/help"):
        send_telegram(HELP, chat); return
    if t.lower() == "/resumen":
        send_telegram("Calculando, dame un momento…", chat)
        sigs = [s for syms in config.WATCHLIST.values() for x in syms if (s := analyze(x))]
        send_telegram(daily_report(sigs, set()), chat); return
    if t.lower().startswith("/noticias"):
        sym = normalize(t[9:])
        if not sym:
            send_telegram("Uso: /noticias TICKER (ej: /noticias NVDA)", chat); return
        items = news.fetch(sym, hours=72)[:6]
        if not items:
            send_telegram(f"No encontré noticias de las últimas 72 h para {sym}.", chat); return
        send_telegram(f"📰 Noticias de {sym}\n\n" + "\n\n".join(
            f"{TONE[n['tone']]} {n['title']}\n({n['provider']}, hace {n['age_h']:.0f} h) "
            f"{'[' + ', '.join(n['catalyst']) + ']' if n['catalyst'] else ''}\n{n['url']}" for n in items)
            + "\n\n🟢 positiva / 🔴 negativa / ⚪ neutral según palabras clave del titular: es una guía, léelas antes de decidir.", chat)
        return
    sym = normalize(t.removeprefix("/analizar"))
    if not sym:
        send_telegram("No entendí ese ticker. " + HELP, chat); return
    sig = analyze(sym)
    if sig is None:
        send_telegram(f"No encontré datos suficientes para {sym} (necesito ~1 año de historial). "
                      "Revisa el ticker (en cripto usa BTC-USD, o BTC).", chat); return
    send_telegram(detail(sig) + "\n\n" + DISCLAIMER, chat)


def main() -> None:
    load_dotenv()
    token, allowed = os.environ["TELEGRAM_BOT_TOKEN"], str(os.environ["TELEGRAM_CHAT_ID"])
    offset = json.loads(OFFSET.read_text()) if OFFSET.exists() else 0
    while True:
        try:
            r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates",
                             params={"timeout": 50, "offset": offset}, timeout=60).json()
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                OFFSET.write_text(json.dumps(offset))
                m = u.get("message") or {}
                if str(m.get("chat", {}).get("id")) != allowed or "text" not in m:
                    continue  # ignora a cualquier otro usuario
                try:
                    handle(m["text"], allowed)
                except Exception as e:
                    send_telegram(f"Error analizando: {e}", allowed)
        except requests.RequestException:
            time.sleep(10)


if __name__ == "__main__":
    main()
