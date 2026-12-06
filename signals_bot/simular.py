"""Simulador "¿qué pasa si?": cambia aporte, plazo, valorización de las casas, retorno o meta y mira cómo se mueve la meta de patrimonio."""
import copy
import goal
def _run(A: dict, pf: dict, aporte=None, anios=None, casas=None, meta=None, step=None) -> dict:
    p = copy.deepcopy(pf)
    if aporte is not None:
        p["monthly_budget_cop"] = aporte
    if anios is not None:
        p["meta_patrimonio"]["anios"] = int(anios)
    if casas is not None:
        p["inmuebles"]["valorizacion_anual"] = casas
    if meta is not None:
        p["meta_patrimonio"]["cop"] = meta
    if step is not None:
        a = p.setdefault("aporte", {}); a["indexar_inflacion"] = False; a["incremento_pct_anual"] = step
    return goal.quick(A, p)
def parse(args: list[str]) -> dict:
    """Acepta clave=valor: aporte=8000000 anios=10 casas=0.07 meta=2500000000 incremento=0.09 (alza anual del aporte, fracción). Los montos en COP; casas como fracción."""
    keys = {"aporte": "aporte", "anios": "anios", "casas": "casas", "meta": "meta", "incremento": "step"}
    out = {}
    for a in args:
        k, _, v = a.partition("=")
        if k not in keys or not v:
            raise SystemExit(f"Parámetro no válido: {a}. Usa {', '.join(k + '=…' for k in keys)}.")
        out[keys[k]] = float(v.replace(",", "").replace("_", ""))
    return out
def _row(label: str, r: dict, base: dict) -> str:
    y = r["anios13"]
    return f"   {label:<42} necesitas {('≤0%' if r['necesario'] < 0.001 else f"{r['necesario']:.1%}"):>5}   a 13%: {f'{y:.1f} años' if y else '>60':>9}   avance {r['avance']:.0%}"
def lines(A: dict, pf: dict, custom: dict | None = None) -> list[str]:
    base = _run(A, pf)
    ap, yrs = pf["monthly_budget_cop"], pf["meta_patrimonio"]["anios"]
    out = [f"🧪 SIMULADOR (meta COP {base['meta']:,.0f}M en {yrs} años; 'necesitas' = retorno anual de tus inversiones para llegar; ≤0% = llegas aunque no rindan)",
           _row(f"Base (aporte {ap / 1e6:.1f}M, casas 10%)", base, base)]
    if custom:
        r = _run(A, pf, **custom)
        out.append(_row("Tu escenario: " + ", ".join((f"{k}={v:,.0f}" if v > 100 else f"{k}={v:g}") for k, v in custom.items()), r, base))
        return out
    for lab, kw in [("Aporte +2M al mes", {"aporte": ap + 2e6}), ("Aporte +5M al mes", {"aporte": ap + 5e6}),
                    ("Aporte +8M al mes", {"aporte": ap + 8e6}), ("Casas suben solo 7% al año", {"casas": 0.07}),
                    ("Casas suben solo 4% (cercano a inflación)", {"casas": 0.04}), (f"Plazo {yrs + 3} años", {"anios": yrs + 3}),
                    (f"Plazo {yrs + 5} años", {"anios": yrs + 5}), ("Aporte +5M y casas 7%", {"aporte": ap + 5e6, "casas": 0.07}),
                    ("Aporte +5M y plazo +3 años", {"aporte": ap + 5e6, "anios": yrs + 3})]:
        out.append(_row(lab, _run(A, pf, **kw), base))
    out.append("   Lectura: el retorno 'necesario' compara contra tu CDT (13%) y tu meta (15%). Más aporte y más plazo bajan lo que le exiges al mercado; "
               "la valorización de las casas es la parte menos controlable. Prueba el tuyo: --simular aporte=8000000 anios=10 casas=0.07")
    return out
