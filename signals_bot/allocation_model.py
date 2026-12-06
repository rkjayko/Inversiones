"""Objetivos dinámicos por retorno esperado y riesgo (media-varianza con límites). Resultado = pesos que maximizan retorno esperado menos una penalización por varianza,
promediados sobre 300 variaciones plausibles de los retornos esperados (para no depender de una sola estimación)."""
import json
import pickle
import datetime as dt

import numpy as np
import pandas as pd
from scipy.optimize import minimize

import data
import goal
import valuation

NAMES = ["CRIPTO", "VOO", "VXUS", "SCHD", "GLD", "ICOLCAP.CL", "RENTA_FIJA"]
BOUNDS = {"CRIPTO": (0.0, 0.25), "VOO": (0.05, 0.40), "VXUS": (0.0, 0.20), "SCHD": (0.0, 0.15), "GLD": (0.0, 0.10), "ICOLCAP.CL": (0.05, 0.25), "RENTA_FIJA": (0.10, 0.45)}
LAMBDA = 2.5   # aversión al riesgo (perfil arriesgado)


def _cov() -> tuple[pd.DataFrame, pd.Series]:
    fx = data.close("COP=X", "max")
    idx = pd.date_range("2018-01-01", pd.Timestamp.today().normalize(), freq="D")
    f = fx.reindex(idx).ffill()

    def cop(sym, usd=True):
        s = data.close(sym, "max").reindex(idx).ffill()
        return (s * f if usd else s).pct_change().fillna(0)
    r = pd.DataFrame({"CRIPTO": 0.6 * cop("BTC-USD") + 0.4 * cop("ETH-USD"), "VOO": cop("VOO"), "VXUS": cop("VXUS"), "SCHD": cop("SCHD"),
                      "GLD": cop("GLD"), "ICOLCAP.CL": cop("ICOLCAP.CL", usd=False)})
    w = r.rolling(7).sum().dropna().iloc[::7]          # retornos semanales (reducen ruido de husos horarios)
    cov = w.cov() * 52
    cov.loc["RENTA_FIJA", :] = 0.0; cov["RENTA_FIJA"] = 0.0
    cov.loc["RENTA_FIJA", "RENTA_FIJA"] = 0.02 ** 2    # riesgo de reinversión aproximado
    return cov.loc[NAMES, NAMES], np.sqrt(np.diag(cov.loc[NAMES, NAMES].values))


def _opt(mu: np.ndarray, cov: np.ndarray, bounds: list) -> np.ndarray:
    n = len(mu)
    x0 = np.array([(b[0] + b[1]) / 2 for b in bounds]); x0 = x0 / x0.sum()
    res = minimize(lambda w: -(w @ mu - LAMBDA / 2 * w @ cov @ w), x0, bounds=bounds,
                   constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}], method="SLSQP")
    return res.x if res.success else x0


def compute(pf: dict, rt: dict) -> dict:
    f = data.CACHE / f"model_{dt.date.today()}.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    ev = valuation.assets(pf, rt)
    cov_df, vol = _cov()
    cov = cov_df.values
    mu = np.array([ev[k]["er"] for k in NAMES])
    unc = np.array([ev[k]["unc"] for k in NAMES])
    bounds = [BOUNDS[k] for k in NAMES]
    base = _opt(mu, cov, bounds)
    rng = np.random.default_rng(5)
    ws = np.array([_opt(mu + rng.normal(0, unc), cov, bounds) for _ in range(300)])
    robust = ws.mean(axis=0)
    out = {"names": NAMES, "mu": mu, "vol": vol, "unc": unc, "base": base, "robust": robust, "spread": ws.std(axis=0),
           "ret": float(robust @ mu), "risk": float(np.sqrt(robust @ cov @ robust)), "ev": ev, "cov": cov}
    f.write_bytes(pickle.dumps(out))
    return out


def apply(pf: dict, rt: dict) -> tuple[dict, dict]:
    """Devuelve (pf con objetivos dinámicos, modelo). Los objetivos por clase salen de los pesos robustos del modelo."""
    M = compute(pf, rt)
    w = dict(zip(M["names"], M["robust"]))
    t = {"cripto": w["CRIPTO"], "acciones_eeuu": w["VOO"], "colombia_acciones": w["ICOLCAP.CL"],
         "diversificadores": w["VXUS"] + w["SCHD"] + w["GLD"], "renta_fija_cop": w["RENTA_FIJA"]}
    s = sum(t.values())
    pf2 = json.loads(json.dumps(pf))
    pf2["targets_fijos"] = pf["targets"]
    pf2["targets"] = {k: v / s for k, v in t.items()}
    div = w["VXUS"] + w["SCHD"] + w["GLD"]
    if div > 0:
        pf2["class_split"]["diversificadores"] = {"VXUS": round(100 * w["VXUS"] / div), "SCHD": round(100 * w["SCHD"] / div), "GLD": round(100 * w["GLD"] / div)}
    return pf2, M


def sensitivity(pf: dict, rt: dict, drifts=(0.0, 0.018, 0.04, 0.06)) -> list[str]:
    """¿Cómo cambia el reparto si el dólar sube más o menos? (tu visión del dólar es la palanca más importante)."""
    cov_df, vol = _cov()
    cov, bounds = cov_df.values, [BOUNDS[k] for k in NAMES]
    out = []
    for d in drifts:
        p = json.loads(json.dumps(pf)); p["dolar"] = {"vision": "alza", "cambio_esperado_12m": d}
        ev = valuation.assets(p, rt)
        mu = np.array([ev[k]["er"] for k in NAMES]); unc = np.array([ev[k]["unc"] for k in NAMES])
        rng = np.random.default_rng(3)
        w = np.mean([_opt(mu + rng.normal(0, unc), cov, bounds) for _ in range(40)], axis=0)
        i = {k: j for j, k in enumerate(NAMES)}
        out.append(f"   Dólar {d:+.1%} al año: S&P 500 rinde ≈ {mu[i['VOO']]:.1%} en pesos; reparto del modelo: renta fija {w[i['RENTA_FIJA']]:.0%}, S&P 500 {w[i['VOO']]:.0%}, "
                   f"internacional {w[i['VXUS']]:.0%}, bolsa colombiana {w[i['ICOLCAP.CL']]:.0%}, cripto {w[i['CRIPTO']]:.0%}; retorno esperado del portafolio {float(w @ mu):.1%}.")
    return out


def frontier(M: dict, goal_ret=(0.11, 0.12, 0.13, 0.14, 0.15)) -> list[str]:
    """Riesgo mínimo para cada retorno esperado, con el tope de cripto de tu perfil (25%) y sin tope (hasta 100%)."""
    mu, cov = M["mu"], M["cov"]
    out = []
    for label, capc in [("con tu tope de cripto (25%)", 0.25), ("SIN tope de cripto", 1.0)]:
        b = [(BOUNDS[k][0], capc if k == "CRIPTO" else BOUNDS[k][1]) for k in NAMES]
        for g in goal_ret:
            x0 = np.array([(a + c) / 2 for a, c in b]); x0 /= x0.sum()
            res = minimize(lambda w: w @ cov @ w, x0, bounds=b, method="SLSQP",
                           constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}, {"type": "ineq", "fun": lambda w, g=g: w @ mu - g}])
            if res.success and res.x @ mu >= g - 1e-4:
                w = res.x
                out.append(f"   {label}: para {g:.0%} esperado → volatilidad mínima {np.sqrt(w @ cov @ w):.0%}, cripto {w[0]:.0%}, renta fija {w[6]:.0%}, S&P 500 {w[1]:.0%}.")
            else:
                out.append(f"   {label}: {g:.0%} esperado NO es alcanzable con esos límites.")
    return out
