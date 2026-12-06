"""Patrimonio total: inversiones, cesantías y bolsillos. Liquidez, exposición al dólar y el costo de oportunidad de los bolsillos."""


def lines(A: dict, pf: dict, rt: dict) -> list[str]:
    ces = pf.get("cesantias", {}).get("value", 0)
    pock = pf.get("bolsillos", {}).get("value", 0)
    cdtx = pf.get("cdt_existente", {}).get("valor_cop", 0)
    inv = A["total_now"] - ces - cdtx
    inm = pf.get("inmuebles", {})
    casas = inm.get("valor_cop", 0) - (inm.get("deuda_cop") or 0)
    pr = pf.get("prestamos", {})
    prest = pr.get("valor_cop", 0)
    us = pf.get("usdc", {})
    usdc_cop = A.get("usdc_cop", 0.0)
    emp = pf.get("ahorro_empresa", {}).get("valor_cop", 0)
    banc = pf.get("bancolombia_ahorro", {}).get("valor_cop", 0)
    caja = pf.get("caja_compensacion", {}).get("valor_cop", 0)
    oper = pf.get("efectivo_operativo", {}).get("valor_cop", 0)
    total = inv + ces + pock + casas + prest + usdc_cop + emp + cdtx + banc + caja + oper
    cur = A["cur"]
    cripto = cur.get("cripto", 0)
    usd_linked = cur.get("cripto", 0) + cur.get("acciones_eeuu", 0) + cur.get("diversificadores", 0) + A.get("usdc_cop", 0.0)
    out = [f"🏠 PATRIMONIO TOTAL: COP {total:,.0f}",
           f"   • Inversiones (cripto, bolsa colombiana, S&P 500): COP {inv:,.0f} ({inv / total:.0%}). Cripto sola: COP {cripto:,.0f} = {cripto / total:.0%} de todo tu patrimonio (y {cripto / inv:.0%} de tus inversiones).",
           f"   • Cesantías en {pf['cesantias']['administradora']}: COP {ces:,.0f} ({ces / total:.0%}); restringidas (vivienda, educación o fin de contrato). Portafolio: {pf['cesantias']['portafolio']}.",
           f"   • CDT en {pf.get('cdt_existente', {}).get('entidad', '')} (término cerrado): COP {cdtx:,.0f} ({cdtx / total:.0%}); renta fija; no se toca hasta que venza.",
           f"   • Bolsillos en {pf['bolsillos'].get('entidad', '')} al {pf['bolsillos']['tasa_ea']}%: COP {pock:,.0f} ({pock / total:.0%}); disponibles al instante.",
           f"   • Dólares esperando para invertir (USDC ≈ US${us.get('usd', 0):,.0f} y Littio ≈ US${pf.get('littio', {}).get('usd', 0):,.0f}): COP {usdc_cop:,.0f} ({usdc_cop / total:.0%}); con tu cripto, la cuenta cripto vale ≈ COP {cripto + usdc_cop:,.0f}.",
           f"   • Ahorro de la empresa en {pf.get('ahorro_empresa', {}).get('administradora', 'Protección')}: COP {emp:,.0f} ({emp / total:.0%}); restringido; no se toca.",
           f"   • Ahorros pequeños: Bancolombia al 7% COP {banc:,.0f}; caja de compensación COP {caja:,.0f}; efectivo del día a día sin rentar COP {oper:,.0f} (≈ {oper / (pf.get('gastos_mensuales_cop') or 1):.1f} meses de gastos). "
           f"Total COP {banc + caja + oper:,.0f} ({(banc + caja + oper) / total:.0%}).",
           f"   • Préstamos a otras personas: COP {prest:,.0f} ({prest / total:.0%}); ilíquidos y con riesgo de crédito (que el deudor no pague).",
           f"   • Casas ({inm.get('cantidad', 0)}): COP {casas:,.0f} ({casas / total:.0%}); suben ≈{inm.get('valorizacion_anual', 0):.0%} al año (dato tuyo); ilíquidas. "
           + ("Sin hipoteca ni arriendo (confirmado)." if inm.get("deuda_cop") == 0 else "Falta confirmar si hay hipoteca." if inm.get("deuda_cop") is None else f"Descontada deuda de COP {inm['deuda_cop']:,.0f}."),
           f"   Dólar: {usd_linked / total:.0%} de tu patrimonio total está en activos en dólares o ligados a él (contra {usd_linked / (inv + usdc_cop):.0%} de tus inversiones y USDC). "
           f"Un dólar 10% más barato resta ≈ {0.1 * usd_linked / total:.1%} a tu patrimonio total (≈ COP {0.1 * usd_linked:,.0f}).",
           f"   Lectura: cerca de {(casas + ces + pock + prest + emp + cdtx + banc + caja + oper) / total:.0%} de tu patrimonio está en pesos (casas, préstamos, cesantías, ahorro de la empresa, bolsillos), así que tus activos en dólares y la cripto sirven también para diversificar moneda. "
           f"Tus inversiones de mayor riesgo son {inv / total:.0%} del patrimonio: un mal mes (−16%) equivale a ≈ {0.16 * inv / total:.1%} de tu patrimonio total."]
    cdt, b = rt["cdt_360"], pf["bolsillos"]["tasa_ea"]
    g = pf.get("gastos_mensuales_cop")
    if g:
        meses = pf["bolsillos"].get("colchon_meses", 6)
        colchon = meses * g
        exceso = max(pock - colchon, 0)
        out.append(f"   Bolsillos: tus gastos son COP {g:,.0f} al mes, así que {meses} meses de colchón son COP {colchon:,.0f} (no se tocan). "
                   f"Los otros COP {exceso:,.0f} son tu FONDO DE OPORTUNIDAD: se mueven cuando aparece una oportunidad (ver sección de oportunidades). "
                   f"Mantenerlos líquidos al {b}% en vez de un CDT al {cdt}% cuesta ≈ COP {exceso * (cdt - b) / 100:,.0f} al año: ese es el precio de tener el dinero listo.")
    else:
        out.append(f"   Bolsillos: rinden {b}% y un CDT paga {cdt}%. Dime tus gastos mensuales para separar colchón y excedente.")
    if prest:
        out.append(f"   Riesgo de los préstamos: si el 10% no se pagara perderías COP {prest * 0.10:,.0f}; si fuera el 20%, COP {prest * 0.20:,.0f} ({prest * 0.2 / total:.1%} de tu patrimonio). "
                   "Entre ilíquidez (no puedes cobrarlos cuando quieras) y concentración en pocos deudores, es una de las piezas con más riesgo de tu patrimonio aunque no se mueva en pantalla; "
                   f"cuenta como renta fija solo si cobras a tiempo. No entran a la asignación: si los contara como renta fija, hoy no iría nada de tu aporte al CDT.")
    out.append(f"   Cesantías: se cuentan como renta fija local en tu asignación ({pf['cesantias'].get('renta_variable_pct', 0):.0%} en acciones, supuesto). Esto reduce cuánto va hoy a CDT: ya tienes COP {ces:,.0f} en renta fija.")
    return out
