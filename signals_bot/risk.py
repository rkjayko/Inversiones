"""Riesgo del portafolio (al estilo de los análisis de riesgo de Portfolio Visualizer, Bloomberg PORT y Morningstar X-Ray):
contribución de cada posición al riesgo, pérdida esperada en un mal mes (VaR/CVaR), pruebas de estrés con crisis pasadas, exposición al dólar y concentración."""
import numpy as np
import pandas as pd

import data


def risk_contrib(w: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Porcentaje de la varianza total que aporta cada posición (suma 1)."""
    var = w @ cov @ w
    return w * (cov @ w) / var if var > 0 else np.zeros_like(w)


def _cop_series(sym: str, fx: pd.Series, usd: bool) -> pd.Series:
    s = data.close(sym, "5y" if sym == "HYPE32196-USD" else "max")
    return (s * fx.reindex(s.index).ffill() if usd else s).dropna()


def positions(A: dict, pf: dict) -> dict:
    """{símbolo: (valor COP, en USD?)} con las posiciones reales."""
    out = {}
    for sym, h in pf["holdings_usd"].items():
        v = A["by_asset"].get(sym, 0)
        if v:
            out[sym] = (v, True)
    col = pf["colombia_cop"]
    for k, w in (col.get("composicion") or {}).items():
        out[k] = (col["value"] * w, k == "CIB")
    return out


def analyze(A: dict, pf: dict, years: int = 2) -> dict:
    pos = positions(A, pf)
    fx = data.close("COP=X", "max")
    series = {k: _cop_series(k, fx, u) for k, (v, u) in pos.items()}
    df = pd.DataFrame({k: s.pct_change() for k, s in series.items()}).dropna()
    df = df[df.index >= df.index[-1] - pd.Timedelta(days=int(365.25 * years))]
    tot = sum(v for v, _ in pos.values())
    w = np.array([pos[k][0] / tot for k in df.columns])
    wk = (1 + df).resample("W").prod() - 1
    cov = wk.cov().values * 52
    rc = risk_contrib(w, cov)
    port = (df.values @ w)
    m = pd.Series(port, index=df.index).rolling(21).apply(lambda x: np.prod(1 + x) - 1).dropna()
    var95 = float(np.percentile(m, 5)); cvar = float(m[m <= var95].mean())
    vol = float(np.sqrt(w @ cov @ w))
    return {"cols": list(df.columns), "w": w, "rc": rc, "vol": vol, "var95": var95, "cvar95": cvar, "total": tot, "n_days": len(df),
            "start": df.index[0], "worst_month": float(m.min()), "positions": pos}


SCENARIOS = [("Invierno cripto 2018", "2018-01-06", "2018-12-15"), ("Pánico COVID 2020", "2020-02-19", "2020-03-23"),
             ("Mercado bajista 2021-2022 (cripto)", "2021-11-09", "2022-12-28"), ("Alza de tasas 2022 (acciones)", "2022-01-03", "2022-10-12")]


def stress(A: dict, pf: dict) -> list[str]:
    fx = data.close("COP=X", "max")
    cur = A["cur"]; tot = A["total_now"]
    w = {"cripto": cur.get("cripto", 0) / tot, "VOO": cur.get("acciones_eeuu", 0) / tot, "COL": cur.get("colombia_acciones", 0) / tot}

    def ret(sym, a, b, usd=True):
        s = data.close(sym, "max")
        s = s * fx.reindex(s.index).ffill() if usd else s
        s = s.dropna(); x = s[(s.index >= a) & (s.index <= b)]
        return x.iloc[-1] / x.iloc[0] - 1 if len(x) > 5 else None
    out = []
    for name, a, b in SCENARIOS:
        btc, eth, voo, col = ret("BTC-USD", a, b), ret("ETH-USD", a, b), ret("VOO", a, b), ret("ICOLCAP.CL", a, b, False)
        cr = btc if eth is None else 0.6 * btc + 0.4 * eth
        parts = {"cripto": cr, "VOO": voo, "COL": col}
        if any(parts[k] is None for k in parts):
            continue
        p = sum(w[k] * parts[k] for k in parts)
        out.append(f"      • {name} ({a[:7]} a {b[:7]}): cripto {cr:+.0%}, S&P 500 {voo:+.0%}, bolsa colombiana {col:+.0%} → tu portafolio actual habría hecho {p:+.0%} "
                   f"(≈ COP {p * tot:+,.0f}).")
    return out


def lines(A: dict, pf: dict, short: bool) -> list[str]:
    R = analyze(A, pf)
    tot = R["total"]            # valor de las posiciones analizadas (sin cesantías)
    out = ["🛡️ RIESGO DEL PORTAFOLIO (mide lo que más pesa en tu riesgo)"]
    order = np.argsort(-R["rc"])
    out.append("   Qué aporta cada posición al riesgo total (últimos 2 años; no es lo mismo que cuánto pesa):")
    for i in order:
        k = R["cols"][i]
        out.append(f"      • {k.replace('-USD', '').replace('32196', ''):14} pesa {R['w'][i]:.0%} y aporta {R['rc'][i]:.0%} del riesgo")
    cr_share = sum(R["rc"][i] for i, k in enumerate(R["cols"]) if k.endswith("-USD"))
    out.append(f"   Tu cripto es {sum(R['w'][i] for i, k in enumerate(R['cols']) if k.endswith('-USD')):.0%} del portafolio pero aporta {cr_share:.0%} del riesgo.")
    out.append(f"   Volatilidad anual ≈ {R['vol']:.0%}. En un mal mes (1 de cada 20) pierdes ≥ {abs(R['var95']):.0%} (≈ COP {abs(R['var95']) * tot:,.0f}); en esos meses la pérdida promedio es {abs(R['cvar95']):.0%} "
               f"(≈ COP {abs(R['cvar95']) * tot:,.0f}). Peor mes de los últimos 2 años: {R['worst_month']:.0%}.")
    usd_w = (A["cur"].get("cripto", 0) + A["cur"].get("acciones_eeuu", 0) + A["cur"].get("diversificadores", 0)) / A["total_now"]
    out.append(f"   Exposición al dólar: {usd_w:.0%} de tu portafolio está en activos en dólares o ligados a él. Un dólar 10% más barato resta ≈ {0.1 * usd_w:.1%} a tu portafolio (≈ COP {0.1 * usd_w * A['total_now']:,.0f}).")
    if not short:
        out.append("   Pruebas de estrés (qué habría pasado con tu mezcla actual en crisis pasadas, en pesos):")
        out += stress(A, pf)
        out.append("   Concentración: tus dos acciones colombianas (Bancolombia y Sura) son un solo sector; tus cuatro criptos se mueven casi juntas.")
    else:
        s = stress(A, pf)
        if s:
            out.append("   Peor caso histórico replicado: " + s[0].split(": ", 1)[1] if len(s) else "")
    return [l for l in out if l]
