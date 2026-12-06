"""Compras periódicas (aporte fijo mensual) con tres reglas:
 A) DCA simple: invertir todo cada mes.
 B) DCA con filtro: invertir solo si hay tendencia alcista; si no, guardar el aporte en efectivo y
    meterlo todo cuando vuelva la tendencia.
 C) DCA mitad: en tendencia bajista invierte 50% y guarda 50% (se libera al volver la tendencia).
Costo por compra incluido, sin impuestos, efectivo sin rendimiento (supuesto conservador).
Métrica: rendimiento anual equivalente de los aportes (TIR), múltiplo final y peor caída del valor del portafolio."""
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import warnings

import numpy as np
import pandas as pd
import yfinance as yf

import config
from backtest import cost_of, get
from indicators import trend_state

warnings.filterwarnings("ignore")


def irr_monthly(n, final):
    """TIR mensual de aportes de 1 durante n meses y valor final `final`."""
    lo, hi = -0.5, 1.0
    for _ in range(100):
        r = (lo + hi) / 2
        fv = sum((1 + r) ** (n - k) for k in range(n))  # valor futuro de aportes al final
        lo, hi = (r, hi) if fv < final else (lo, r)
    return (1 + r) ** 12 - 1


def run(close: pd.Series, mode: str, cost: float):
    st = trend_state(close, config.BAND)
    m_first = close.resample("MS").first().index
    months = [close.index[close.index >= d][0] for d in m_first if (close.index >= d).any()]
    months = [d for d in months if not np.isnan(st.get(d, np.nan))]
    units, cash, vals, n = 0.0, 0.0, [], 0
    month_set = set(months)
    for d, p in close.items():
        if d not in month_set and np.isnan(st.get(d, np.nan)):
            continue
        s = st.get(d, np.nan)
        if np.isnan(s):
            continue
        if d in month_set:
            n += 1; cash += 1.0
            frac = 1.0 if (mode == "A" or s == 1) else (0.0 if mode == "B" else 0.5)
            put = cash if s == 1 else min(cash, frac)  # con tendencia se libera todo el efectivo guardado
            units += put * (1 - cost) / p; cash -= put
        elif mode != "A" and s == 1 and cash > 0:
            units += cash * (1 - cost) / p; cash = 0.0   # vuelve la tendencia: invertir efectivo
        vals.append(units * p + cash)
    v = pd.Series(vals)
    final = vals[-1]
    dd = float((v / v.cummax() - 1).min())
    return irr_monthly(n, final), final / n, dd, n


if __name__ == "__main__":
    print("TIR anual de los aportes / múltiplo final por cada 1 aportado / peor caída del portafolio")
    print(f"{'activo':15}{'años':>5}  {'A: DCA simple':>24}{'B: DCA con filtro':>26}{'C: DCA mitad':>24}")
    assets = ["^GSPC", "VOO", "QQQ", "MSFT", "AAPL", "BTC-USD", "ETH-USD", "SOL-USD", "ICOLCAP.CL", "ECOPETROL.CL", "ISA.CL", "GLD", "SCHD"]
    for sym in assets:
        c = get(sym, "max" if sym == "^GSPC" else "15y")
        if sym == "^GSPC":
            c = c[c.index >= "1990-01-01"]
        if len(c) < 600:
            continue
        cost = 0.001 if sym == "^GSPC" else cost_of(sym)
        row = f"{sym:15}"
        for mode in "ABC":
            irr, mult, dd, n = run(c, mode, cost)
            row += f"{irr:>8.1%} x{mult:>5.2f} dd{dd:>5.0%}   "
            if mode == "A":
                years = n / 12; row = f"{sym:15}{years:>5.1f}  " + row[15:]
        print(row)
