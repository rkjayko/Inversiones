"""Prueba para un horizonte de ~13 meses (dic-2026 -> dic-2027/ene-2028): ¿cómo conviene salir del mercado en la fecha objetivo?
Parte de la mezcla de hoy con aportes mensuales (sin añadir cripto) y simula ventanas de 13 meses que empiezan cada mes desde 2020-05.
Estrategias: vender todo al final, o ir pasando activos de riesgo a renta fija durante los últimos 3, 6 o 12 meses, con o sin regla de tendencia.
Renta fija: 12% E.A. (supuesto algo conservador frente al 13% actual). Costos: 0.3% cripto, 0.1% resto. Sin impuestos."""
import _path  # noqa: F401  (agrega la carpeta del proyecto al path)
import warnings
import numpy as np, pandas as pd
import allocation_lab as al
import plan_backtest as pb
from indicators import trend_state

warnings.filterwarnings("ignore")
al.RF = 0.12
MONTHS, CAP0, CONTRIB = 13, 48.7, 5.0
RISKY = ["cripto", "acciones_eeuu", "colombia_acciones", "diversificadores"]
COST = {"cripto": 0.003, "acciones_eeuu": 0.001, "colombia_acciones": 0.002, "diversificadores": 0.001}


def sim(rets, start, glide, rule, tb):
    end = start + pd.DateOffset(months=MONTHS)
    r = rets[(rets.index >= start) & (rets.index < end)]
    names = list(pb.TARGET)
    V = {n: CAP0 * pb.START_MIX[n] for n in names}
    rfd = (1 + al.RF) ** (1 / 365) - 1
    fc, last_m, mi, contributed = 1.0, None, -1, CAP0
    for d, row in r.iterrows():
        if rule:
            w = 1.0 if tb.get(d, 1) == 1 else 0.0
            if w != fc:
                V["cripto"] -= V["cripto"] * abs(w - fc) * COST["cripto"]; fc = w
        for n in names:
            x = fc if n == "cripto" else 1.0
            V[n] *= 1 + (x * row[n] + (1 - x) * rfd)
        if d.month != last_m:
            last_m = d.month; mi += 1
            if mi == 0:
                continue
            if glide and mi >= MONTHS - glide:        # tramo de salida: 1/L de lo que queda en riesgo pasa a renta fija
                L = MONTHS - mi
                for n in RISKY:
                    mv = V[n] / L if L > 0 else V[n]
                    V[n] -= mv; V["renta_fija_cop"] += mv * (1 - COST[n])
                V["renta_fija_cop"] += CONTRIB; contributed += CONTRIB
            elif mi < MONTHS:
                tot = sum(V.values()) + CONTRIB
                gaps = {n: max(0.0, pb.TARGET[n] * tot - V[n]) for n in names}; gaps["cripto"] = 0.0
                s = sum(gaps.values())
                put = {n: (gaps[n] * CONTRIB / s if s > CONTRIB else gaps[n]) for n in names}
                for n in names: V[n] += put[n]
                V["renta_fija_cop"] += CONTRIB - sum(put.values()); contributed += CONTRIB
    final = V["renta_fija_cop"] + sum(V[n] * (1 - COST[n]) for n in RISKY)   # liquidación final
    return final, contributed


if __name__ == "__main__":
    rets = al.build({"BTC-USD": .6, "ETH-USD": .3, "SOL-USD": .1}, "2020-04-01")
    btc = pb.close("BTC-USD"); tb = trend_state(btc, .03).shift(1)
    starts = pd.date_range("2020-05-01", rets.index[-1] - pd.DateOffset(months=MONTHS), freq="MS")
    strategies = [("Mantener todo y vender al final", 0, False), ("Salida gradual últimos 3 meses", 3, False),
                  ("Salida gradual últimos 6 meses", 6, False), ("Salida gradual últimos 12 meses", 12, False),
                  ("Regla de tendencia en cripto + vender al final", 0, True), ("Regla de tendencia + salida gradual 6 meses", 6, True)]
    print(f"{len(starts)} ventanas de {MONTHS} meses (se solapan), desde {starts[0]:%m-%Y} hasta {starts[-1]:%m-%Y}. Resultado = valor final / aportado.")
    print(f"{'estrategia':50}{'mediana':>9}{'peor 10%':>10}{'peor':>7}{'mejor':>8}{'% con pérdida':>15}{'caída vs final de tramo':>0}")
    base = None
    for name, g, rule in strategies:
        res = [sim(rets, s, g, rule, tb) for s in starts]
        m = np.array([f / c for f, c in res])
        if base is None: base = m
        print(f"{name:50}{np.median(m):>9.2f}{np.percentile(m, 10):>10.2f}{m.min():>7.2f}{m.max():>8.2f}{(m < 1).mean():>15.0%}")
    print("\n¿Cuántas ventanas terminan por debajo de lo aportado, por fecha de inicio? (mantener todo)")
    res = [(s, sim(rets, s, 0, False, tb)) for s in starts]
    bad = [f"{s:%m-%Y}" for s, (f, c) in res if f < c]
    print("  inicios con pérdida:", ", ".join(bad) if bad else "ninguno")

    print("\n== Probabilidad histórica de recuperar el máximo de 12 meses en ≤13 meses, partiendo de días con caída ≥30% ==")
    for sym in ["BTC-USD", "ETH-USD", "SOL-USD"]:
        c = pb.close(sym); hi = c.rolling(365, min_periods=200).max(); dd = c / hi - 1
        ok = tot = 0
        for d in c.index[(dd <= -0.30) & (c.index <= c.index[-1] - pd.Timedelta(days=400))]:
            fut = c[(c.index > d) & (c.index <= d + pd.Timedelta(days=396))]
            tot += 1; ok += int((fut >= hi[d]).any())
        print(f"  {sym}: {ok / tot:.0%} de {tot} días recuperaron dentro de 13 meses")
