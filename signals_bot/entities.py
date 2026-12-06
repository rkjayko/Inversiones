"""Riesgo por entidad (contraparte): cuánto de tu patrimonio depende de cada institución y qué cubre Fogafín."""


def exposure(A: dict, pf: dict) -> list[tuple[str, float, str, str]]:
    """[(entidad, valor COP, tipo, nota)] ordenado de mayor a menor."""
    fx = A["fx"]
    cur = A["cur"]
    ces = pf["cesantias"]["value"]
    emp = pf.get("ahorro_empresa", {}).get("valor_cop", 0)
    cdt = pf.get("cdt_existente", {}).get("valor_cop", 0)
    pock = pf["bolsillos"]["value"]
    crypto = cur.get("cripto", 0)
    usdc = pf.get("usdc", {}).get("usd", 0) * fx
    lit = pf.get("littio", {}).get("usd", 0) * fx
    voo = sum(h.get("value_usd") or 0 for s, h in pf["holdings_usd"].items() if not s.endswith("-USD")) * fx
    col = pf["colombia_cop"]["value"]
    rows = [
        ("Exchange cripto (cripto + USDC)", crypto + usdc, "plataforma cripto", "No tiene seguro de depósitos como un banco; el riesgo es de la plataforma y de seguridad."),
        (pf["cdt_existente"].get("entidad", "CDT") + " (CDT)", cdt, "depósito", "Cubierto por Fogafín hasta el límite, si la entidad es vigilada."),
        ("Protección (cesantías + ahorro de la empresa)", ces + emp, "fondo administrado", "Fondos vigilados; no son depósitos, el valor sube y baja con el portafolio."),
        (pf["bolsillos"].get("entidad", "Bolsillos") + " (bolsillos)", pock, "depósito", "Cubierto por Fogafín hasta el límite si el producto es un depósito de una entidad cubierta; verifícalo."),
        ("Comisionista (Bancolombia pref. y Sura)", col, "acciones", "Las acciones son tuyas; el riesgo es el del mercado, no el de la casa de bolsa."),
        ("Préstamos a personas (deudores)", pf.get("prestamos", {}).get("valor_cop", 0), "crédito", "Sin seguro: depende de que cada deudor pague."),
        ("Bróker de EE. UU. (VOO)", voo, "acciones/ETF", "Los valores están separados del bróker; revisa la protección que ofrece."),
        (pf.get("littio", {}).get("entidad", "Littio") + " (dólares)", lit, "cuenta en dólares", "Verifica cobertura y reglas de la plataforma."),
        ("Bancolombia (ahorro)", pf.get("bancolombia_ahorro", {}).get("valor_cop", 0), "depósito", "Cubierto por Fogafín si es depósito; muy por debajo del límite."),
        ("Caja de compensación", pf.get("caja_compensacion", {}).get("valor_cop", 0), "ahorro restringido", "Sin datos de cobertura; monto pequeño."),
        ("Efectivo del día a día", pf.get("efectivo_operativo", {}).get("valor_cop", 0), "efectivo", "Para gastos; no se invierte."),
    ]
    return sorted([r for r in rows if r[1] > 0], key=lambda r: -r[1])


def lines(A: dict, pf: dict, total: float) -> list[str]:
    lim = pf.get("fogafin", {}).get("limite_cop", 50_000_000)
    out = ["🏦 DÓNDE ESTÁ TU DINERO (por entidad, sin contar las casas)"]
    rows = exposure(A, pf)
    for name, v, kind, note in rows:
        flag = ""
        if kind == "depósito":
            flag = f" ← cerca del límite de Fogafín (≈ COP {lim / 1e6:,.0f} M)" if v > 0.85 * lim else ""
        out.append(f"   • {name}: COP {v:,.0f} ({v / total:.0%} del patrimonio) — {note}{flag}")
    cdt = pf.get("cdt_existente", {})
    if cdt:
        proj = cdt["valor_cop"] * (1 + cdt.get("rendimiento_supuesto", 0.13))
        out.append(f"   Con COP {cdt['valor_cop'] / 1e6:,.1f} M en {cdt['entidad']}, tu CDT ya está casi en el límite de cobertura de Fogafín; al vencimiento, con intereses, pasaría de COP {lim / 1e6:,.0f} M "
                   f"(≈ COP {proj / 1e6:,.1f} M al 13%). Por eso el CDT nuevo conviene abrirlo en OTRA entidad vigilada por la Superfinanciera. {pf['fogafin']['nota']}")
    crypto_ex = next((r for r in rows if r[0].startswith("Exchange")), None)
    if crypto_ex and crypto_ex[1] / total > 0.10:
        out.append(f"   El exchange cripto concentra {crypto_ex[1] / total:.0%} de tu patrimonio sin seguro de depósitos: considera una billetera propia para parte de BTC/ETH, y no tener todo el USDC en el mismo lugar mientras lo despliegas.")
    return out + alerts(A, pf, total)
LIMITS = {"plataforma cripto": 0.15, "crédito": 0.10, "cuenta en dólares": 0.10, "fondo administrado": 0.30, "acciones/ETF": 0.30}
def alerts(A: dict, pf: dict, total: float) -> list[str]:
    """Alertas de concentración por contraparte. Topes (% del patrimonio sin casas) editables en portfolio.json > limites_contraparte."""
    lim = {**LIMITS, **pf.get("limites_contraparte", {})}
    fog = pf.get("fogafin", {}).get("limite_cop", 50_000_000)
    out = []
    total = total - pf.get("inmuebles", {}).get("valor_cop", 0)      # `total` incluye casas; los topes se miden sin ellas
    for name, v, kind, _ in exposure(A, pf):
        share = v / total if total else 0
        cap = lim.get(kind)
        if cap is not None and share > cap:
            extra = {"plataforma cripto": "reparte en otra plataforma o billetera propia",
                     "crédito": "no prestes más y pide garantías o pagarés firmados; son ilíquidos y sin seguro",
                     "cuenta en dólares": "mueve el excedente a tu bróker",
                     "fondo administrado": "es restringido; no lo aumentes con dinero nuevo",
                     "acciones/ETF": "revisa la protección del bróker (SIPC en EE. UU.)"}.get(kind, "diversifica")
            out.append(f"⚠️ {name}: {share:.0%} del patrimonio sin casas (tope {cap:.0%}) → {extra}.")
        if kind == "depósito" and v > fog:
            out.append(f"⚠️ {name}: COP {v / 1e6:,.1f}M supera el límite de Fogafín (COP {fog / 1e6:,.0f}M): la parte excedente no está cubierta.")
    return out
