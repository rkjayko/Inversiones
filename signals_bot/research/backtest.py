"""Backtest realista de la regla de tendencia SMA200 con margen.
Incluye costos por operación e impuesto sobre ganancias realizadas (con compensación de pérdidas),
y compara contra comprar y mantener liquidado al final. También prueba crisis históricas en el S&P 500.
Los impuestos son un supuesto simple; confirma las tasas con un contador."""
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import warnings

import numpy as np
import pandas as pd
import data
import yfinance as yf

import config
from fmt import is_cop
from indicators import trend_state

warnings.filterwarnings("ignore")


def cost_of(sym):
    return config.COST_SIDE["crypto" if sym in config.CRYPTO else "cop" if is_cop(sym) else "normal"]


def simulate(close: pd.Series, band: float | None, cost: float, tax: float):
    """band=None -> comprar y mantener. Devuelve (curva de capital, valor final liquidado, operaciones)."""
    ret = close.pct_change().fillna(0).values
    st = trend_state(close, band if band is not None else 0.03)
    valid = st.notna().values
    pos = (np.ones(len(close)) if band is None else st.fillna(0).shift(1).fillna(0).values)
    first = np.argmax(valid)
    value, invested, basis, carry, trades = 1.0, False, 1.0, 0.0, 0
    curve = np.full(len(close), np.nan)
    for i in range(first, len(close)):
        want = pos[i] == 1 if i > first else (band is None)
        if want and not invested:
            value *= 1 - cost; basis = value; invested = True; trades += 1
        elif not want and invested:
            value *= 1 - cost
            gain = value - basis
            if gain > 0:
                net = max(0.0, gain - carry); carry = max(0.0, carry - gain); value -= tax * net
            else:
                carry += -gain
            invested = False
        if invested:
            value *= 1 + ret[i]
        curve[i] = value
    final = value
    if invested:  # liquidación teórica al final
        final *= 1 - cost
        gain = final - basis
        if gain > 0:
            final -= tax * max(0.0, gain - carry)
    return pd.Series(curve, index=close.index).dropna(), final, trades


def cagr(final: float, idx) -> float:
    y = (idx[-1] - idx[0]).days / 365.25
    return final ** (1 / y) - 1 if final > 0 else -1


def maxdd(curve: pd.Series) -> float:
    return float((curve / curve.cummax() - 1).min())


def get(sym, period="15y"):
    return data.close(sym, period)


def realism_table():
    print("== REALISMO (margen 3%, ~15 años): rendimiento anual NETO regla vs comprar y mantener (B&H), y caída máxima de la regla ==")
    names = list(config.TAX_SCENARIOS)
    print(f"{'activo':15}" + "".join(f"{n[:12]:>26}" for n in names))
    for syms in config.WATCHLIST.values():
        for sym in syms:
            c = get(sym)
            if len(c) < 600:
                continue
            cost, row = cost_of(sym), f"{sym:15}"
            for tax in config.TAX_SCENARIOS.values():
                cs, fs, t = simulate(c, .03, cost, tax)
                cb, fbn, _ = simulate(c, None, cost, tax)
                row += f"{cagr(fs, cs.index):>7.1%} vs {cagr(fbn, cb.index):>6.1%} dd{maxdd(cs):>4.0%}   "
            print(row + f" ({t} op.)")


def crises():
    print("\n== CRISIS en el S&P 500 (^GSPC, solo precio, costo 0.1%, sin impuestos) ==")
    c = get("^GSPC", "max")
    c = c[c.index >= "1950-01-01"]
    cs, fs, t = simulate(c, .03, .001, 0)
    cb, fb, _ = simulate(c, None, .001, 0)
    print(f"Desde {c.index[0].date()}: regla {cagr(fs, cs.index):.1%}/{maxdd(cs):.0%} ({t} operaciones) vs B&H {cagr(fb, cb.index):.1%}/{maxdd(cb):.0%}")
    for name, a, b in [("Estanflación 1973-74", "1973-01-01", "1974-12-31"), ("Crisis 1987", "1987-08-01", "1987-12-31"),
                       ("Burbuja punto-com 2000-02", "2000-03-01", "2002-10-31"), ("Crisis 2008-09", "2007-10-01", "2009-03-31"),
                       ("COVID 2020", "2020-02-01", "2020-04-30"), ("Alza de tasas 2022", "2022-01-01", "2022-10-31")]:
        rs = cs[a:b]; rb = cb[a:b]
        if len(rs) > 2:
            print(f"  {name:28} regla {rs.iloc[-1]/rs.iloc[0]-1:>7.1%} (peor caída {maxdd(rs):>5.0%})   B&H {rb.iloc[-1]/rb.iloc[0]-1:>7.1%} (peor caída {maxdd(rb):>5.0%})")


if __name__ == "__main__":
    realism_table()
    crises()
