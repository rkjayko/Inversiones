"""El dólar en la evaluación de compra y venta. Las pruebas mostraron que la tendencia del dólar NO predice su rumbo (ver research/goal_fx_test.py),
así que la visión del dólar la defines tú (o yo con evidencia nueva) en portfolio.json > dolar; aquí se calcula su efecto sobre cada decisión."""
import rationale


def view(pf: dict) -> dict:
    return pf.get("dolar", {"vision": "neutral", "cambio_esperado_12m": 0.0})


def effect_lines(sym: str, sig, pf: dict, rt: dict, M: dict | None = None) -> list[str]:
    """Cuánto puede caer el dólar antes de que este activo deje de superar al CDT y a tu meta."""
    goal = pf.get("meta", {}).get("rentabilidad_anual_cop", 0.15)
    cdt = rt["cdt_360"] / 100
    key = "CRIPTO" if sym.endswith("-USD") else sym
    if M and key in M["ev"] and key != "ICOLCAP.CL":
        import fx_model
        e = fx_model.expected_change(pf)
        er_cop = M["ev"][key]["er"]
        er_usd = (1 + er_cop) / (1 + e) - 1
        need = (1 + cdt) / (1 + er_usd) - 1
        need_goal = (1 + goal) / (1 + er_usd) - 1
        return [f"   💵 Efecto dólar: su retorno esperado es ≈ {er_usd:.1%} en dólares; con el dólar esperado ({e:+.1%}) ≈ {er_cop:.1%} en pesos "
                + ("(no supera al CDT)" if er_cop < cdt else "(supera al CDT)") + ". Para igualar al CDT el dólar tendría que "
                + (f"subir al menos {need:.0%}" if need > 0 else f"no bajar más de {abs(need):.0%}") + "; para tu meta de "
                + f"{goal:.0%}: " + (f"subir al menos {need_goal:.0%}." if need_goal > 0 else f"no bajar más de {abs(need_goal):.0%}.")]
    r = rationale.range12(sym, sig)
    if not r:
        return []
    med = r["med"]
    need_cdt, need_goal = (1 + cdt) / (1 + med) - 1, (1 + goal) / (1 + med) - 1
    import fx_model
    v = view(pf)
    e = fx_model.expected_change(pf)
    out = [f"   💵 Efecto dólar: con su rendimiento mediano histórico de {med:+.0%} en USD, el dólar puede "
           + (f"bajar hasta {abs(need_cdt):.0%}" if need_cdt < 0 else f"necesita subir al menos {need_cdt:.0%}")
           + " y aún igualar al CDT; "
           + (f"hasta {abs(need_goal):.0%}" if need_goal < 0 else f"al menos +{need_goal:.0%}")
           + f" para alcanzar tu meta de {goal:.0%}."]
    res = (1 + med) * (1 + e) - 1
    out.append(f"   Con el dólar esperado ({e:+.1%} en 12 meses) su rendimiento mediano en pesos sería ≈ {res:+.0%}: "
               + ("supera al CDT" if res > cdt else "NO supera al CDT") + ("; alcanza tu meta." if res > goal else "; no alcanza tu meta."))
    return out


def beats_cdt(sym: str, sig, pf: dict, rt: dict) -> bool | None:
    """Con la visión del dólar vigente, ¿el rendimiento mediano del activo en pesos supera al CDT? None si no hay datos."""
    r = rationale.range12(sym, sig)
    if not r:
        return None
    import fx_model
    e = fx_model.expected_change(pf)
    return (1 + r["med"]) * (1 + e) - 1 > rt["cdt_360"] / 100


def lines(pf: dict, usd: dict) -> list[str]:
    v = view(pf)
    out = [f"💵 VISIÓN DEL DÓLAR: {v['vision'].upper()}" + (f" ({v.get('cambio_esperado_12m', 0):+.0%} esperado a 12 meses)" if v["vision"] != "neutral" else "")]
    out.append("   Las pruebas desde 2003 indican que la tendencia del dólar no predice su rumbo, y que diferir compras cuando el dólar baja no mejoró el resultado "
               "(18.1% anual aportando siempre, contra 17.6% difiriendo). Por eso la visión se cambia solo con evidencia nueva, y se refleja en el cálculo de cada compra.")
    return out
