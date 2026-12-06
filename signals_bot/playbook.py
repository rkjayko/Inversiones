"""Plan por escenarios: qué haces de antemano si pasa X. Reduce decisiones emocionales. Se imprime con --plan y se guarda en PLAN.md."""
import datetime as dt
from pathlib import Path
FILE = Path(__file__).with_name("PLAN.md")
def build(A: dict, pf: dict, rt: dict) -> list[str]:
    g = pf.get("gastos_mensuales_cop") or 0
    b = pf["bolsillos"]
    colchon = b.get("colchon_meses", 6) * g
    reserva = max(b["value"] - colchon, 0)
    mn = pf.get("min_order_cop", 2_000_000)
    cdt = rt["cdt_360"]
    fx = A["fx"]
    avg = {k.replace("32196", "").replace("-USD", ""): h.get("avg_price_usd") for k, h in pf["holdings_usd"].items() if k.endswith("-USD") and h.get("avg_price_usd")}
    avgs = ", ".join(f"{k} US${v:,.0f}" for k, v in avg.items())
    out = [f"# PLAN POR ESCENARIOS (generado {dt.date.today():%d-%m-%Y})",
           "Reglas acordadas de antemano. Si algo pasa, ejecuta la fila; no improvises. Si quieres cambiar una regla, hazlo cuando el mercado esté tranquilo, no durante el pánico.",
           "",
           "## Mercado de acciones",
           f"- S&P 500 cae ≥15% desde el máximo o VIX > 30 → usa el tramo 1 del fondo de oportunidad (COP {reserva / 3 / 1e6:,.1f}M) en VOO. No vendas nada.",
           "- S&P 500 cae ≥25% o VIX > 40 → tramo 2 a VOO/VXUS. Sigue con el aporte mensual completo.",
           "- S&P 500 sube y está caro (CAPE alto) → no vendas por calendario; el aporte sigue su reparto por valoración.",
           f"- Bolsa colombiana cae ≥25% con P/E < 10, o el CDT 360 llega a 14% → tramo 3 (acciones o CDT, lo que rinda más; ahora CDT {cdt}%).",
           "",
           "## Cripto",
           f"- Regla base: mantener, no añadir, nunca vender por pánico. Precios promedio de compra: {avgs}.",
           "- Una cripto recupera su precio promedio → no vendas aún; solo vende si después cierra bajo su salida de tendencia (SMA200 −3%).",
           "- Cripto sube ≥100% y pesa más de lo que indica el objetivo → no añadas; evalúa vender por tramos de al menos COP "
           f"{mn / 1e6:,.0f}M solo si ya cumple la regla de tendencia.",
           "- Cripto cae otro 50% → no hagas nada; el aporte no va a cripto mientras supere su objetivo.",
           "- Hackeo o quiebra de una plataforma → mueve lo que quede a billetera propia; no recompres en la misma plataforma.",
           "",
           "## Dólar",
           f"- Dólar hoy {fx:,.0f}. El dólar no se puede predecir: un solo cambio a dólares al mes (costo fijo COP {pf['costos']['cambio_cop_fijo']:,.0f}).",
           "- Dólar cae ≥10% en un trimestre → no cambies todo de golpe; sigue los 3 tramos de USDC y vuelve a leer el efecto dólar del informe.",
           "- Dólar sube ≥10% → no corras a comprar; el aporte mensual ya reparte el riesgo. Si la Fed decide en <10 días, compra en dólares al día siguiente.",
           "",
           "## Tasas y renta fija",
           f"- CDT 360 baja de 11% → renueva a plazo más corto o compara TES; con CDT sobre {cdt}% abre el CDT nuevo en una entidad distinta de Pibank.",
           "- CDT cerca del límite de Fogafín (COP 50M) → usa otra entidad vigilada.",
           "",
           "## Tu vida (no el mercado)",
           f"- Pierdes ingresos o hay una emergencia → primero el colchón de COP {colchon / 1e6:,.0f}M ({b.get('colchon_meses', 6)} meses de gastos). Luego pausa el aporte; no vendas cripto con pérdida para cubrir gastos.",
           f"- Un préstamo a un tercero deja de pagarse → no prestes más a esa persona; registra el valor en cero en portfolio.json y no cuentes con ese dinero para la meta.",
           f"- Recibes dinero extra (prima, bono) → entra al reparto del aporte; mínimo COP {mn / 1e6:,.0f}M por posición.",
           "",
           "## Disciplina",
           "- Revisa el informe una vez al mes; no mires precios todos los días.",
           "- Una sola decisión de venta por mes, nunca el mismo día de una caída fuerte.",
           "- Los rangos son históricos, no predicciones. Esto es una guía técnica, no asesoría financiera."]
    return out
def save(lines: list[str]) -> Path:
    FILE.write_text("\n".join(lines) + "\n")
    return FILE
