"""Régimen macro de EE. UU. con indicadores públicos de recesión y estrés financiero (FRED): diferencial de curva, spread de bonos de alto riesgo, regla de Sahm, condiciones financieras."""
import io

import numpy as np
import pandas as pd
import requests


def _s(sid: str) -> pd.Series:
    d = pd.read_csv(io.StringIO(requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=25).text))
    d.columns = ["date", sid]; d["date"] = pd.to_datetime(d["date"])
    return pd.to_numeric(d.set_index("date")[sid], errors="coerce").dropna()


def lines() -> list[str]:
    try:
        hy, c3m, c2y, un, nf, cl = _s("BAMLH0A0HYM2"), _s("T10Y3M"), _s("T10Y2Y"), _s("UNRATE"), _s("NFCI"), _s("ICSA")
    except Exception as e:
        return [f"🌎 Régimen macro EE. UU.: sin datos ({type(e).__name__})."]
    u3 = un.rolling(3).mean()
    sahm = float(u3.iloc[-1] - u3.rolling(12).min().iloc[-1])
    pct_hy = float((hy < hy.iloc[-1]).mean())
    hy3 = float(hy.iloc[-1] - hy.iloc[-64]) if len(hy) > 64 else 0.0
    sig = {"curva invertida (10 años − 3 meses < 0)": float(c3m.iloc[-1]) < 0, "spread de bonos de alto riesgo > 5 puntos": float(hy.iloc[-1]) > 5,
           "regla de Sahm ≥ 0.5 (desempleo subiendo)": sahm >= 0.5, "condiciones financieras restrictivas (NFCI > 0)": float(nf.iloc[-1]) > 0}
    n = sum(sig.values())
    lab = "BAJO" if n == 0 else "MEDIO" if n == 1 else "ALTO"
    out = [f"🌎 RÉGIMEN MACRO DE EE. UU.: riesgo de recesión {lab} ({n} de 4 señales activas)",
           f"   Curva 10a−3m {float(c3m.iloc[-1]):+.2f}; 10a−2a {float(c2y.iloc[-1]):+.2f}. Spread de bonos de alto riesgo {float(hy.iloc[-1]):.2f} puntos (percentil {pct_hy:.0%} de los últimos {len(hy) / 252:.0f} años que publica FRED; cambió {hy3:+.2f} en 3 meses; sube cuando hay estrés). "
           f"Desempleo {float(un.iloc[-1]):.1f}% (regla de Sahm {sahm:.2f}, se activa en 0.5). Condiciones financieras {float(nf.iloc[-1]):+.2f} ({'holgadas' if float(nf.iloc[-1]) < 0 else 'apretadas'}). "
           f"Solicitudes de desempleo {float(cl.iloc[-1]) / 1000:.0f} mil por semana."]
    active = [k for k, v in sig.items() if v]
    out.append("   Señales activas: " + (", ".join(active) if active else "ninguna") + ". Estos indicadores han acompañado bien a las recesiones pasadas, pero su momento exacto es incierto: son un semáforo, no una predicción.")
    return out
