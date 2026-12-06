"""Efectivo ocioso, metas por bolsillo, prueba de caída y costo total anual."""
import goal

CRASH = {"cripto": -0.60, "acciones_eeuu": -0.35, "colombia_acciones": -0.35, "diversificadores": -0.25, "renta_fija_cop": 0.0}
EXPENSE = {"VOO": 0.0003, "VXUS": 0.0005, "SCHD": 0.0006, "GLD": 0.0040, "QQQ": 0.0020, "VWO": 0.0007}   # aproximados: verifica en la ficha del emisor


def cash_drag(A: dict, pf: dict) -> list[str]:
    fx, cdt = A["fx"], A["rt"]["cdt_360"] / 100
    g, b = pf.get("gastos_mensuales_cop") or 0, pf["bolsillos"]
    reserva = max(b["value"] - b.get("colchon_meses", 6) * g, 0)
    rows = [("USDC", pf["usdc"]["usd"] * fx, pf["usdc"].get("rendimiento_supuesto", 0.03), "se despliega en tramos; es costo transitorio"),
            ("Littio (USD)", pf.get("littio", {}).get("usd", 0) * fx, 0.0, "súmalo al próximo tramo"),
            ("Bolsillos sobre el colchón", reserva, b["tasa_ea"] / 100, "es el fondo de oportunidad; si no hay disparador en 12 meses, mueve la mitad al CDT"),
            ("Ahorro Bancolombia", pf.get("bancolombia_ahorro", {}).get("valor_cop", 0), pf.get("bancolombia_ahorro", {}).get("tasa_ea", 0.07), "monto pequeño")]
    out = [f"💤 EFECTIVO OCIOSO (frente al CDT a {cdt:.1%})"]
    tot = 0.0
    for n, v, r, note in rows:
        if v <= 0:
            continue
        loss = v * (cdt - r)
        tot += max(loss, 0)
        out.append(f"   • {n}: COP {v / 1e6:,.1f}M a {r:.1%} → deja de ganar ≈ COP {loss / 1e6:,.2f}M al año (COP {loss / 12 / 1e3:,.0f}k al mes). {note}.")
    out.append(f"   Total ≈ COP {tot / 1e6:,.2f}M al año si todo se quedara quieto. El USDC no es comparable 1 a 1 con el CDT (riesgo cambiario).")
    return out


def buckets(A: dict, pf: dict) -> list[str]:
    g, b = pf.get("gastos_mensuales_cop") or 0, pf["bolsillos"]
    col = b.get("colchon_meses", 6) * g
    reserva = max(b["value"] - col, 0)
    q = goal.quick(A, pf)
    out = ["🪣 METAS POR BOLSILLO"]
    if g:
        out.append(f"   • Colchón de emergencia: COP {min(b['value'], col) / 1e6:,.1f}M de {col / 1e6:,.1f}M ({min(b['value'] / col, 1):.0%}); tu bolsillo cubre {b['value'] / g:.1f} meses de gastos")
    else:
        out.append("   • Colchón: falta gastos_mensuales_cop en portfolio.json")
    out.append(f"   • Fondo de oportunidad: COP {reserva / 1e6:,.1f}M listo (3 tramos; ver --plan)")
    if q:
        mp = pf["meta_patrimonio"]
        out.append(f"   • Meta de patrimonio: COP {q['total']:,.0f}M de {q['meta']:,.0f}M ({q['avance']:.0%}); faltan {mp['anios']} años; tus inversiones líquidas necesitan ≈{q['necesario']:.0%} anual")
    return out


def crash(A: dict, pf: dict, shocks: dict | None = None) -> list[str]:
    sh = {**CRASH, **pf.get("caida", {}), **(shocks or {})}
    cur, monthly = A["cur"], A["monthly"]
    liquid = sum(cur.values()) or 1
    loss = sum(v * sh.get(k, 0) for k, v in cur.items())
    out = ["🌪️ PRUEBA DE CAÍDA (¿aguantas?) con choques: " + ", ".join(f"{k.replace('_', ' ')} {v:+.0%}" for k, v in sh.items())]
    out.append(f"   Pérdida ≈ COP {abs(loss) / 1e6:,.1f}M ({abs(loss) / liquid:.0%} de tus inversiones líquidas de COP {liquid / 1e6:,.1f}M). Equivale a {abs(loss) / monthly:,.0f} aportes mensuales.")
    worst = max(((k, abs(v * sh.get(k, 0))) for k, v in cur.items()), key=lambda x: x[1])
    out.append(f"   La mayor parte viene de {worst[0].replace('_', ' ')} (COP {worst[1] / 1e6:,.1f}M). El USDC, las casas, los préstamos y los bolsillos no entran en esta prueba.")
    out.append("   Pregunta clave: si ves esa cifra en tu saldo, ¿mantienes el aporte y no vendes? Si no, reduce el riesgo con el mercado tranquilo, no durante la caída.")
    return out


def costs(A: dict, pf: dict) -> list[str]:
    c = pf["costos"]
    fees = sum(v * EXPENSE[k] for k, v in A["by_asset"].items() if k in EXPENSE)
    fees += sum(v * 12 * EXPENSE[k] / 2 for k, v in A["per_asset"].items() if k in EXPENSE)
    fxc = 12 * (c["cambio_cop_fijo"] + c["retiro_cop_fijo"])
    liquid = sum(A["cur"].values()) or 1
    miss = ["comisión del bróker de EE. UU.", "comisión del comisionista colombiano", "administración de Protección (cesantías y ahorro)", "comisiones del exchange cripto"]
    return ["💸 COSTO TOTAL ANUAL ESTIMADO (solo lo informado)",
            f"   • Cambio y retiros: 12 × COP {(c['cambio_cop_fijo'] + c['retiro_cop_fijo']):,.0f} = COP {fxc:,.0f}",
            f"   • Gastos de los ETF (aproximados: VOO 0.03%, VXUS 0.05%, SCHD 0.06%, GLD 0.40%; verifica en la ficha): ≈ COP {fees:,.0f}",
            f"   Total ≈ COP {fees + fxc:,.0f} (≈ {(fees + fxc) / liquid:.2%} de tus inversiones líquidas).",
            "   Faltan (no informados, el costo real es mayor): " + "; ".join(miss) + ". Pásame los reales y los dejo en portfolio.json > costos."]
