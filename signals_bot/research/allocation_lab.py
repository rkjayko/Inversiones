"""Compara perfiles de asignación en PESOS (los activos en USD se convierten con el dólar histórico), con rebalanceo anual.
Renta fija: supuesto de 8% E.A. constante y sin volatilidad (aprox. de CDT/fondos conservadores).
Ventana corta (2020 en adelante) porque SOL no existe antes; incluye la caída de cripto 2022 y la de 2026."""
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import warnings
import data
import numpy as np, pandas as pd, yfinance as yf
import json
from pathlib import Path

warnings.filterwarnings("ignore")
RF = 0.08


def px(sym):
    return data.close(sym, "max")


def build(crypto_mix, start):
    fx = px("COP=X")
    idx = pd.date_range(start, pd.Timestamp.today().normalize(), freq="D")
    cols = {}
    def cop(sym, usd=True):
        s = px(sym).reindex(idx).ffill()
        return s * fx.reindex(idx).ffill() if usd else s
    cr = sum(w * cop(k).pct_change().fillna(0) for k, w in crypto_mix.items())
    cols["cripto"] = cr
    cols["acciones_eeuu"] = cop("VOO").pct_change().fillna(0)
    cols["colombia_acciones"] = cop("ICOLCAP.CL", usd=False).pct_change().fillna(0)
    cols["diversificadores"] = 0.4 * cop("GLD").pct_change().fillna(0) + 0.4 * cop("VXUS").pct_change().fillna(0) + 0.2 * cop("SCHD").pct_change().fillna(0)
    cols["renta_fija_cop"] = pd.Series((1 + RF) ** (1 / 365) - 1, index=idx)
    return pd.DataFrame(cols)


def run(rets, w):
    names = list(rets.columns)
    wt = np.array([w.get(n, 0) for n in names]); wt = wt / wt.sum()
    v = wt.copy(); curve, yr = [], None
    for d, r in zip(rets.index, rets.values):
        if yr is not None and d.year != yr:
            v = v.sum() * wt                 # rebalanceo anual
        yr = d.year
        v = v * (1 + r)
        curve.append(v.sum())
    c = pd.Series(curve, index=rets.index)
    y = (c.index[-1] - c.index[0]).days / 365.25
    cagr = c.iloc[-1] ** (1 / y) - 1
    dd = (c / c.cummax() - 1).min()
    vol = c.pct_change().std() * np.sqrt(365)
    yearly = c.groupby(c.index.year).apply(lambda x: x.iloc[-1] / x.iloc[0] - 1)
    worst_year = yearly.min()
    return cagr, dd, vol, worst_year


PROFILES = {
    "Hoy (sin cambios)":      {"cripto": 65, "acciones_eeuu": 4, "colombia_acciones": 0, "diversificadores": 0, "renta_fija_cop": 31},
    "A. Conservador":         {"cripto": 5, "acciones_eeuu": 25, "colombia_acciones": 10, "diversificadores": 10, "renta_fija_cop": 50},
    "B. Moderado":            {"cripto": 10, "acciones_eeuu": 35, "colombia_acciones": 10, "diversificadores": 10, "renta_fija_cop": 35},
    "C. Crecimiento":         {"cripto": 15, "acciones_eeuu": 45, "colombia_acciones": 10, "diversificadores": 10, "renta_fija_cop": 20},
    "D ajustado (elegido)":    {"cripto": 25, "acciones_eeuu": 35, "colombia_acciones": 20, "diversificadores": 5, "renta_fija_cop": 15},
    "D. Cripto con convicción": {"cripto": 25, "acciones_eeuu": 35, "colombia_acciones": 5, "diversificadores": 5, "renta_fija_cop": 30},
}

if __name__ == "__main__":
    pf = json.loads((Path(__file__).resolve().parent.parent / "portfolio.json").read_text())
    for title, mix, start in [("2020-04 → hoy (cripto = 60% BTC, 30% ETH, 10% SOL)", {"BTC-USD": .6, "ETH-USD": .3, "SOL-USD": .1}, "2020-05-01"),
                              ("2018-01 → hoy (cripto = 70% BTC, 30% ETH; incluye el invierno cripto 2018)", {"BTC-USD": .7, "ETH-USD": .3}, "2018-01-01")]:
        rets = build(mix, start)
        print(f"\n== {title} ==")
        print(f"{'perfil':26}{'rend. anual':>12}{'peor caída':>12}{'volatilidad':>13}{'peor año':>10}   Sobre COP 48.7M, la peor caída histórica sería ≈")
        for n, w in PROFILES.items():
            c, d, v, wy = run(rets, w)
            print(f"{n:26}{c:>12.1%}{d:>12.0%}{v:>13.0%}{wy:>10.0%}   COP {abs(d) * 48.7:,.1f}M")
    print("\n== ¿Cuánto tardarías en llegar al % objetivo en cripto SIN vender, aportando COP 5M/mes fuera de cripto? ==")
    crypto = 31.6e6; total = 48.7e6
    for t in [.05, .10, .15, .25, .35]:
        n = max(0, (crypto / t - total) / 5e6)
        print(f"  objetivo {t:.0%}: {n:.0f} meses ({n / 12:.1f} años) si el precio de cripto no cambia")
