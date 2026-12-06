"""Notas y estimación simple de impuestos en Colombia. NO es asesoría tributaria: confirma con un contador."""
import datetime as dt

NOTES = [
    "Impuestos (Colombia, resumen; confirma con tu contador): vender con ganancia un activo tenido 2 años o más puede tributar como ganancia ocasional al 15%; "
    "si lo tuviste menos de 2 años, la ganancia suma a tu renta ordinaria y puede pagar hasta ~39% marginal.",
    "Para activos del exterior (VOO, cripto) la ganancia se calcula en pesos con la TRM de compra y de venta: la variación del dólar también cuenta como ganancia o pérdida. "
    "Guarda comprobantes de cada compra (fecha, monto, TRM). Hay que declarar los activos en el exterior y las criptomonedas como patrimonio.",
    "Cada venta de la regla de tendencia puede generar un hecho gravable; por eso el backtest incluye impuestos y por eso conviene vender en menos operaciones.",
]


def estimate(value_usd: float, cost_usd: float | None, bought: str | None) -> str:
    if not cost_usd or not bought:
        return "impuesto no estimable (faltan costo y fecha de compra)"
    gain = value_usd - cost_usd
    if gain <= 0:
        return f"pérdida de US${-gain:,.0f}: no genera impuesto y puede compensar otras ganancias del mismo tipo"
    months = (dt.date.today() - dt.date.fromisoformat(bought)).days / 30.4
    if months >= 24:
        return f"ganancia US${gain:,.0f}; ≥2 años: ganancia ocasional 15% ≈ US${gain * .15:,.0f} (sin contar diferencia en cambio)"
    return (f"ganancia US${gain:,.0f}; <2 años ({months:.0f} meses): renta ordinaria, entre ~19% y 39% marginal ≈ "
            f"US${gain * .19:,.0f}-{gain * .39:,.0f}. Si esperas {24 - months:.0f} meses más baja a 15%")
