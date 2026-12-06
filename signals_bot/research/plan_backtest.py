"""Backtest de TU PLAN en pesos (COP). Parte de la mezcla actual (65% cripto / 31% bolsa Colombia / 4% S&P) con aportes mensuales,
y compara estrategias. Supuestos: renta fija 8% E.A. sin volatilidad; bolsa Colombia = ETF ICOLCAP (solo precio, sin dividendos);
costos 0.3% cripto, 0.1% EE.UU. por cambio de posición; sin impuestos. Pruebas desde varias fechas de inicio hasta hoy."""
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import warnings
import data
import numpy as np, pandas as pd, yfinance as yf
from allocation_lab import build
from indicators import trend_state

warnings.filterwarnings("ignore")
TARGET = {"cripto": .25, "acciones_eeuu": .35, "colombia_acciones": .20, "diversificadores": .05, "renta_fija_cop": .15}
START_MIX = {"cripto": .65, "acciones_eeuu": .04, "colombia_acciones": .31, "diversificadores": 0, "renta_fija_cop": 0}
CAP0, CONTRIB = 48.7, 5.0   # millones de COP
RF = 0.08


def close(sym):
    return data.close(sym, "max")


def irr(flows):  # flows: lista (mes, monto) con aportes negativos y valor final positivo; devuelve TIR anual
    lo, hi = -0.5, 1.0
    for _ in range(100):
        r = (lo + hi) / 2
        npv = sum(a / (1 + r) ** (m / 12) for m, a in flows)
        lo, hi = (r, hi) if npv > 0 else (lo, r)
    return r


def simulate(rets, start, strat, trend_btc, trend_voo):
    r = rets[rets.index >= start]
    names = list(TARGET)
    V = {n: CAP0 * START_MIX[n] for n in names}
    f = {"cripto": 1.0, "acciones_eeuu": 1.0}
    rfd = (1 + RF) ** (1 / 365) - 1
    unit, units, flows, month, curve = 1.0, [], [(0, -CAP0)], -1, []
    first_month = r.index[0].to_period("M")
    if strat == "vender_cripto_ya":   # rebalanceo inicial a los objetivos (vende cripto, compra el resto)
        tot0 = sum(V.values()); sold = max(0.0, V["cripto"] - TARGET["cripto"] * tot0)
        V = {n: TARGET[n] * tot0 for n in names}; V["cripto"] = V["cripto"]; tot1 = sum(V.values())
        V["renta_fija_cop"] -= sold * 0.003 + 0.001 * (tot0 - sold - sum(CAP0 * START_MIX[n] for n in names if n != "cripto")) * 0
    for d, row in r.iterrows():
        # exposición (señal del día anterior)
        if strat in ("regla_cripto", "regla_cripto_y_sp"):
            want = {"cripto": 1.0 if trend_btc.get(d, 1) == 1 else 0.0}
            if strat == "regla_cripto_y_sp":
                want["acciones_eeuu"] = 1.0 if trend_voo.get(d, 1) == 1 else 0.5
            for n, w in want.items():
                if w != f[n]:
                    V[n] -= V[n] * abs(w - f[n]) * (0.003 if n == "cripto" else 0.001)
                    f[n] = w
        pre = sum(V.values())
        for n in names:
            x = f.get(n, 1.0)
            V[n] *= 1 + (x * row[n] + (1 - x) * rfd) if n in f else 1 + row[n]
        post = sum(V.values())
        unit *= post / pre if pre else 1
        # aporte mensual (primer día hábil de cada mes nuevo)
        ym = d.to_period("M")
        if ym != first_month and d.month != month:
            month = d.month
            m_idx = (d.year - r.index[0].year) * 12 + d.month - r.index[0].month
            flows.append((m_idx, -CONTRIB))
            total = sum(V.values()) + CONTRIB
            if strat == "solo_renta_fija":
                V["renta_fija_cop"] += CONTRIB
            elif strat == "solo_sp500":
                V["acciones_eeuu"] += CONTRIB
            else:
                gaps = {n: max(0.0, TARGET[n] * total - V[n]) for n in names}
                if strat != "vender_cripto_ya":
                    gaps["cripto"] = 0.0   # tu plan: no añadir cripto
                s = sum(gaps.values())
                for n in names:
                    V[n] += (gaps[n] * CONTRIB / s) if s > CONTRIB else gaps[n]
                V["renta_fija_cop"] += max(0, CONTRIB - sum(gaps[n] * CONTRIB / s if s > CONTRIB else gaps[n] for n in names))
        curve.append(unit)
    final = sum(V.values())
    m_end = (r.index[-1].year - r.index[0].year) * 12 + r.index[-1].month - r.index[0].month
    flows.append((m_end, final))
    c = pd.Series(curve, index=r.index)
    return irr(flows), float((c / c.cummax() - 1).min()), final, CAP0 + CONTRIB * (len(flows) - 2), V["cripto"] / final


def run():
    rets = build({"BTC-USD": .6, "ETH-USD": .3, "SOL-USD": .1}, "2020-04-01")
    btc, voo = close("BTC-USD"), close("VOO")
    tb = trend_state(btc, .03).shift(1); tv = trend_state(voo, .03).shift(1)
    labels = {"plan_tuyo": "Tu plan: mantener cripto, aportar a lo que falta",
              "regla_cripto": "Tu plan + regla (salir de cripto bajo tendencia)",
              "regla_cripto_y_sp": "Tu plan + regla en cripto y S&P a la mitad",
              "vender_cripto_ya": "Vender cripto hasta 25% al inicio y aportar a objetivos",
              "solo_sp500": "Mezcla actual; aportes todos al S&P 500",
              "solo_renta_fija": "Mezcla actual; aportes todos a renta fija"}
    for start, why in [("2020-05-01", "inicio con la mezcla de hoy en mayo 2020 (antes del auge)"),
                       ("2021-11-01", "inicio en el pico de cripto (nov 2021)"),
                       ("2022-12-01", "inicio en el fondo de cripto (dic 2022)"),
                       ("2024-01-01", "inicio en enero 2024")]:
        print(f"\n== {why}: hasta hoy, aportes de COP {CONTRIB:.0f}M al mes ==")
        print(f"{'estrategia':58}{'TIR anual':>10}{'peor caída':>11}{'valor final':>13}{'aportado':>10}{'% cripto final':>16}")
        for k, lab in labels.items():
            tir, dd, fin, put, cr = simulate(rets, start, k, tb, tv)
            print(f"{lab:58}{tir:>10.1%}{dd:>11.0%}{'COP ' + format(fin, '.0f') + 'M':>13}{'COP ' + format(put, '.0f') + 'M':>10}{cr:>16.0%}")


def recovery():
    print("\n== ¿Se recupera una caída fuerte de cripto? Días en que el precio está ≥30% bajo su máximo de 12 meses ==")
    print("Mide: % de esos días en que el precio volvió a ese máximo; meses mediana que tardó; % que aún no vuelve; y cuánto más cayó antes de tocar fondo.")
    print(f"{'activo':10}{'días':>6}{'volvió':>9}{'meses (mediana)':>17}{'aún no':>8}{'caída adicional mediana':>26}{'peor':>7}")
    for sym in ["BTC-USD", "ETH-USD", "SOL-USD"]:
        c = close(sym)
        hi = c.rolling(365, min_periods=200).max()
        dd = c / hi - 1
        rows = []
        for d in c.index[dd <= -0.30]:
            tgt, fut = hi[d], c[c.index > d]
            hit = fut[fut >= tgt]
            low = fut[:hit.index[0]].min() if len(hit) else fut.min()
            rows.append((len(hit) > 0, (hit.index[0] - d).days / 30.4 if len(hit) else np.nan, low / c[d] - 1 if len(fut) else 0))
        r = pd.DataFrame(rows, columns=["vol", "m", "extra"])
        print(f"{sym:10}{len(r):>6}{r.vol.mean():>9.0%}{r.m.median():>17.0f}{1 - r.vol.mean():>8.0%}{r.extra.median():>26.0%}{r.extra.min():>7.0%}")
    print("   (los días recientes no han tenido tiempo de recuperarse y cuentan como 'aún no')")


if __name__ == "__main__":
    run()
    recovery()
