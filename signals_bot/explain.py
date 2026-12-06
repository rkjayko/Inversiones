"""Convierte una Signal en texto simple para Telegram."""
from fmt import money
from signals import Signal

DISCLAIMER = "Esto es una guía técnica, no asesoría financiera. Decide con tu propio criterio y no inviertas dinero que necesites pronto."

HEAD = {"COMPRAR": "🟢 COMPRAR", "MANTENER": "🔵 MANTENER", "ESPERAR": "🟡 ESPERAR", "VENDER": "🔴 VENDER / NO ENTRAR"}
TONE = {"positiva": "🟢", "negativa": "🔴", "neutral": "⚪"}


def advice(s: Signal) -> str:
    if s.action == "COMPRAR":
        return ("Si no lo tienes: es una buena zona para empezar a entrar, en 3 compras repartidas (por ejemplo una por semana) y no todo de una vez.\n"
                "Si ya lo tienes: mantén.")
    if s.action == "MANTENER":
        return ("Si ya lo tienes: mantén, la tendencia sigue a favor.\n"
                "Si no lo tienes: no hay prisa; es mejor esperar un retroceso para entrar.")
    if s.action == "ESPERAR":
        return ("No abras posiciones nuevas por ahora (ver motivos arriba).\n"
                "Si ya lo tienes: mantén, la tendencia de fondo sigue vigente.")
    crypto = s.symbol in __import__("config").CRYPTO
    return ("Si lo tienes: " + ("sal por completo (en cripto la salida total fue lo mejor en las pruebas)." if crypto else
            "reduce a la mitad (en las pruebas, salir de a mitades rindió más que salir del todo).") + "\n"
            "Si no lo tienes: no entres de golpe; en aportes periódicos sigue comprando ETFs diversificados.")


def trigger(s: Signal) -> str:
    if s.state:
        return f"Nivel de salida: la señal pasaría a VENDER si el precio cierra bajo {money(s.symbol, s.exit_level)}."
    return f"Nivel de entrada: la señal mejoraría si el precio cierra sobre {money(s.symbol, s.entry_level)}."


def sizing(s: Signal) -> str:
    if not s.state or s.size_pct <= 0:
        return ""
    risk = (s.price - s.exit_level) / s.price
    return (f"\n\n📏 Tamaño de posición: si sales en {money(s.symbol, s.exit_level)} pierdes ~{risk:.0%} de lo invertido. "
            f"Para arriesgar solo 1% de tu portafolio, la posición máxima sería ~{s.size_pct:.0%} del portafolio. "
            f"(Volatilidad anual del activo: {s.vol_annual:.0%}.)")


def detail(s: Signal, with_news: bool = True) -> str:
    warn = ""
    if s.symbol in __import__("config").CRYPTO:
        warn = "\n⚠️ Cripto: se mueve mucho más que las acciones; usa montos que puedas ver caer 50% sin problema."
    if s.symbol.startswith("HYPE"):
        warn += "\n⚠️ HYPE tiene poco historial (~2 años), la señal es poco fiable."
    txt = (f"{HEAD[s.action]}: {s.symbol}  ({money(s.symbol, s.price)})\n\nPor qué:\n" + "\n".join(s.reasons))
    if s.extras:
        txt += "\n\nContexto (informativo):\n" + "\n".join(s.extras)
    if with_news and s.news:
        txt += "\n\nNoticias recientes:\n" + "\n".join(
            f"{TONE[n['tone']]} {n['title']} ({n['provider']}, hace {n['age_h']:.0f} h)" for n in s.news)
    txt += f"\n\nQué hacer:\n{advice(s)}\n\n{trigger(s)}" + sizing(s) + warn
    return txt


def one_line(s: Signal) -> str:
    return f"{s.symbol} {money(s.symbol, s.price)}"


def daily_report(signals: list[Signal], changed: set[str]) -> str:
    groups = {k: [s for s in signals if s.action == k] for k in HEAD}
    out = ["📊 Informe diario (largo plazo)\n"]
    if any(s.market_ok is False for s in signals):
        out.append("⚠️ El mercado general (S&P 500) está bajo su promedio de 200 días: se frenan las compras nuevas de acciones y ETFs.\n")
    for k, title in [("COMPRAR", "🟢 Para COMPRAR"), ("VENDER", "🔴 Para VENDER / NO ENTRAR"),
                     ("MANTENER", "🔵 Para MANTENER"), ("ESPERAR", "🟡 Para ESPERAR")]:
        if groups[k]:
            out.append(f"{title}: " + ", ".join(one_line(s) for s in groups[k]))
    focus = [s for s in signals if s.action == "COMPRAR" or s.symbol in changed]
    if focus:
        out.append("\n— Detalle de lo importante —")
        for s in focus:
            mark = "🔔 CAMBIÓ DE SEÑAL\n" if s.symbol in changed else ""
            out.append("\n" + mark + detail(s))
    out.append("\nPara analizar otro activo, escríbeme su ticker (ej: TSLA, BTC). Para ver noticias: /noticias TICKER.\n" + DISCLAIMER)
    return "\n".join(out)
