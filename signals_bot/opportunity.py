"""Fondo de oportunidad: dinero de los bolsillos por encima del colchón, listo para moverse cuando aparezca una oportunidad (caída fuerte, pánico o tasa alta)."""
import data


def lines(pf: dict, rt: dict, sigs: dict) -> list[str]:
    g = pf.get("gastos_mensuales_cop") or 0
    b = pf["bolsillos"]
    reserve = max(b["value"] - b.get("colchon_meses", 6) * g, 0)
    if reserve <= 0:
        return []
    spx = data.close("^GSPC", "2y"); vix = float(data.close("^VIX", "1mo").iloc[-1])
    dd = float(spx.iloc[-1] / spx.tail(252).max() - 1)
    col = data.close("ICOLCAP.CL", "2y"); ddc = float(col.iloc[-1] / col.tail(252).max() - 1)
    t = reserve / 3
    on = lambda c: "ACTIVO" if c else "no activo"
    cdt = rt["cdt_360"]
    out = [f"🎯 FONDO DE OPORTUNIDAD: COP {reserve:,.0f} (de tus bolsillos, sobre el colchón de COP {b.get('colchon_meses', 6) * g:,.0f})",
           "   Reglas de despliegue en 3 tramos (cada uno ≈ COP " + f"{t:,.0f}" + "), en este orden:",
           f"   1) S&P 500 cae ≥15% desde su máximo de 52 semanas, o VIX sobre 30 → tramo a VOO. Hoy: caída {dd:.0%}, VIX {vix:.1f} → {on(dd <= -.15 or vix > 30)}.",
           f"   2) S&P 500 cae ≥25%, o VIX sobre 40 → segundo tramo a VOO/VXUS. Hoy: {on(dd <= -.25 or vix > 40)}.",
           f"   3) Bolsa colombiana cae ≥25% desde su máximo con acciones baratas (P/E < 10), o el CDT a 360 días sube a 14% o más → tercer tramo a Ecopetrol/GEB/ETF COLCAP o al CDT. "
           f"Hoy: bolsa colombiana {ddc:.0%}, CDT {cdt}% → {on(ddc <= -.25 or cdt >= 14)}.",
           "   Evidencia (research/opportunity_test.py, S&P 500 desde 1990): invertir el primer día de un pánico con VIX>30 dio a 12 meses una mediana de +15% (contra +12% de cualquier día), "
           "pero fue positivo solo 62% de las veces (contra 81%) y con un peor caso de −38% (2008). Con caídas de 15% la mediana fue +27% y positivo 75%. "
           "Más ganancia típica, pero más riesgo de entrar demasiado pronto: por eso se despliega en tramos y no todo de una vez.",
           f"   Costo de esperar: mantenerlo en bolsillos al {b['tasa_ea']}% en vez de un CDT al {cdt}% pierde ≈ COP {reserve * (cdt - b['tasa_ea']) / 100:,.0f} al año. "
           "Si pasan 12 meses sin ningún disparador, mi recomendación es mover la mitad de lo no usado al CDT o al aporte normal."]
    return out
