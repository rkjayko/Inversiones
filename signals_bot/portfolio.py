import datetime as dt
import json
from pathlib import Path

FILE = Path(__file__).with_name("portfolio.json")


def growth(pf: dict) -> float:
    """Alza anual del aporte (fracción). Con `aporte.indexar_inflacion` = true: inflación actual (rates.json) + `adicional_real_pct`.
    Si no, `incremento_pct_anual`; y como último recurso el antiguo monto fijo `incremento_anual_cop` convertido a % del aporte base."""
    a = pf.get("aporte", {})
    if a.get("indexar_inflacion"):
        try:
            infl = json.loads(Path(__file__).with_name("rates.json").read_text())["inflacion_anual"] / 100
        except (OSError, KeyError, ValueError):
            infl = 0.0
        return infl + a.get("adicional_real_pct", 0.0)
    if "incremento_pct_anual" in a:
        return a["incremento_pct_anual"]
    return a.get("incremento_anual_cop", 0) / a["base_cop"] if a.get("base_cop") else 0.0
def budget_for(pf: dict, on: dt.date | None = None) -> float:
    """Aporte mensual vigente: base + incremento anual por cada año cumplido desde la fecha de inicio (portfolio.json > aporte)."""
    a = pf.get("aporte")
    if not a:
        return pf["monthly_budget_cop"]
    on = on or dt.date.today()
    start = dt.date.fromisoformat(a["inicio"])
    years = max(0, int((on - start).days // 365.25))
    return a["base_cop"] * (1 + growth(pf)) ** years


def load() -> dict:
    pf = json.loads(FILE.read_text()) if FILE.exists() else {"holdings_usd": {}, "monthly_budget_cop": None}
    if pf.get("aporte"):
        pf["monthly_budget_cop"] = budget_for(pf)
    return pf
