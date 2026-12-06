"""Exposición real (look-through aproximado por región y moneda), concentración en Colombia y traslape entre ETF. Pesos de los ETF = aproximaciones editables en lookthrough.json."""
import json
from pathlib import Path
F = Path(__file__).with_name("lookthrough.json")
DEFAULT = {
    "_nota": "Pesos APROXIMADOS por región de cada fondo (suman 1). No son datos en vivo: verifica en la ficha del emisor (Vanguard, Schwab, SPDR) y edita. Fecha de la estimación: 2026-11.",
    "VOO": {"EE. UU.": 1.0}, "SCHD": {"EE. UU.": 1.0}, "QQQ": {"EE. UU.": 1.0},
    "VXUS": {"Europa": 0.38, "Asia desarrollada": 0.22, "Emergentes": 0.28, "Canadá": 0.07, "Otros": 0.05},
    "VWO": {"Emergentes": 1.0}, "GLD": {"Oro": 1.0},
    "ICOLCAP.CL": {"Colombia": 1.0}, "ECOPETROL.CL": {"Colombia": 1.0}, "GEB.CL": {"Colombia": 1.0}, "ISA.CL": {"Colombia": 1.0},
    "CIB": {"Colombia": 1.0}, "PFGRUPSURA.CL": {"Colombia": 1.0}, "cdt_existente": {"Colombia": 1.0}, "cdt_360": {"Colombia": 1.0},
    "BTC-USD": {"Cripto": 1.0}, "ETH-USD": {"Cripto": 1.0}, "SOL-USD": {"Cripto": 1.0}, "HYPE32196-USD": {"Cripto": 1.0},
    "traslape": {"VOO+SCHD": "SCHD contiene grandes empresas de EE. UU. que también están en VOO; no es diversificación nueva dentro de EE. UU.",
                 "VOO+QQQ": "QQQ es casi todo un subconjunto de VOO (tecnología): duplica la apuesta.",
                 "VXUS+VWO": "VWO (emergentes) ya está dentro de VXUS: duplica emergentes."},
    "cesantias_colombia_pct": 0.85, "ahorro_empresa_colombia_pct": 0.85,
}
def load() -> dict:
    if not F.exists():
        F.write_text(json.dumps(DEFAULT, indent=1, ensure_ascii=False))
    return json.loads(F.read_text())
def data(A: dict, pf: dict) -> dict:
    """Exposición por región/moneda de lo líquido y peso de Colombia sobre el patrimonio total."""
    lt, fx = load(), A["fx"]
    pos = dict(A["by_asset"])
    col = pf["colombia_cop"]
    for k, w in (col.get("composicion") or {}).items():
        pos[k] = pos.get(k, 0) + col["value"] * w
    pos = {k: v for k, v in pos.items() if v > 0}
    reg: dict[str, float] = {}
    for k, v in pos.items():
        for r, w in lt.get(k, {"Sin clasificar": 1.0}).items():
            reg[r] = reg.get(r, 0) + v * w
    usdc = pf.get("usdc", {}).get("usd", 0) * fx + pf.get("littio", {}).get("usd", 0) * fx
    if usdc:
        reg["Dólares en efectivo (USDC/Littio)"] = usdc
    tot = sum(reg.values())
    inm = pf["inmuebles"]["valor_cop"]
    prest = pf.get("prestamos", {}).get("valor_cop", 0)
    ahorros = pf["bolsillos"]["value"] + sum(pf.get(k, {}).get("valor_cop", 0) for k in ("bancolombia_ahorro", "caja_compensacion", "efectivo_operativo"))
    ces_col = pf["cesantias"]["value"] * lt["cesantias_colombia_pct"]
    emp_col = pf.get("ahorro_empresa", {}).get("valor_cop", 0) * lt["ahorro_empresa_colombia_pct"]
    colombia_liq = reg.get("Colombia", 0)
    net = tot + inm + prest + ahorros + pf["cesantias"]["value"] + pf.get("ahorro_empresa", {}).get("valor_cop", 0)
    col_total = colombia_liq + inm + prest + ahorros + ces_col + emp_col
    return {"regiones": reg, "total_liquido": tot, "colombia_total": col_total, "net": net, "casas": inm, "prestamos": prest, "colombia_liq": colombia_liq}
def lines(A: dict, pf: dict) -> list[str]:
    lt = load()
    d = data(A, pf)
    reg, tot, net = d["regiones"], d["total_liquido"], d["net"]
    pos = dict(A["by_asset"])
    out = [f"🌍 EXPOSICIÓN REAL de tus inversiones líquidas (COP {tot / 1e6:,.1f}M; pesos de ETF aproximados)"]
    out.append("   " + " | ".join(f"{k} {v / tot:.0%}" for k, v in sorted(reg.items(), key=lambda kv: -kv[1])))
    out.append(f"   Exposición a Colombia sobre el patrimonio total: ≈ {d['colombia_total'] / net:.0%} (casas {d['casas'] / net:.0%}, préstamos {d['prestamos'] / net:.0%}, inversiones colombianas {d['colombia_liq'] / net:.0%}). "
               "Lo que está en dólares y en cripto es tu diversificación fuera del peso colombiano.")
    held = set(pos) | set(pf["holdings_usd"])
    for pair, msg in lt.get("traslape", {}).items():
        a, b = pair.split("+")
        if a in held and b in held:
            out.append(f"   Traslape {pair}: {msg}")
    return out
