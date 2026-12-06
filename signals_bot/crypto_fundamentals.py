"""Fundamentos de cripto con datos públicos de DefiLlama: ingresos y comisiones del protocolo y su relación con el valor de mercado."""
import requests
import yfinance as yf

SLUG = {"HYPE32196-USD": ("hyperliquid", "dailyRevenue", "los ingresos del protocolo"), "SOL-USD": ("solana", "dailyFees", "las comisiones de la red"),
        "ETH-USD": ("ethereum", "dailyFees", "las comisiones de la red")}


def lines(sym: str) -> list[str]:
    if sym not in SLUG:
        return []
    slug, kind, label = SLUG[sym]
    try:
        j = requests.get(f"https://api.llama.fi/summary/fees/{slug}?dataType={kind}", timeout=25).json()
        t30, t60 = float(j["total30d"]), j.get("total60dto30d")
        mc = yf.Ticker(sym).info.get("marketCap")
    except Exception as e:
        return [f"   📊 Fundamentos on-chain: sin datos ({type(e).__name__})."]
    out = f"   📊 Fundamentos on-chain (DefiLlama): {label.split(' ', 1)[1]} de los últimos 30 días ≈ US${t30 / 1e6:,.1f} M (≈ US${t30 * 12.17 / 1e6:,.0f} M al año)"
    if t60:
        out += f", {t30 / float(t60) - 1:+.0%} frente a los 30 días previos"
    if mc:
        out += f"; valor de mercado US${mc / 1e9:,.1f} mil M → {mc / (t30 * 12.17):.0f} veces {label} anualizados"
    out += ". " + ("Estas comisiones no son un ingreso directo para quien tiene el token, así que la relación no es comparable con HYPE (donde el protocolo sí usa sus ingresos para recomprar el token)." if sym != "HYPE32196-USD"
                    else "Si esa relación baja con el tiempo, el activo se abarata frente a lo que produce.")
    return [out]
