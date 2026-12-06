"""Meta de >15% anual en pesos y efecto del dólar.
A) Retornos en COP por clase desde 2018 y ventanas móviles de 3 y 5 años: ¿qué tan seguido se superó el 15%?
B) Proyección por simulación (remuestreo en bloques) con aportes de COP 5M al mes: con la historia desde 2018 y con supuestos prudentes.
C) ¿Predice el dólar? Tendencia de USD/COP, petróleo y DXY frente a movimientos futuros del dólar.
D) ¿Sirve diferir compras de activos en dólares cuando el dólar está en tendencia bajista?"""
import _path  # noqa: F401
import warnings
import numpy as np
import pandas as pd
import data
from indicators import trend_state

warnings.filterwarnings("ignore")
START = "2018-01-01"
RF_HIST = 0.08


def daily_cop():
    fx = data.close("COP=X", "max")
    idx = pd.date_range(START, pd.Timestamp.today().normalize(), freq="D")
    f = fx.reindex(idx).ffill()

    def cop(sym, usd=True):
        s = data.close(sym, "max").reindex(idx).ffill()
        return (s * f if usd else s).pct_change().fillna(0)
    r = pd.DataFrame({
        "cripto": 0.6 * cop("BTC-USD") + 0.4 * cop("ETH-USD"),
        "acciones_eeuu": cop("VOO"),
        "colombia_acciones": cop("ICOLCAP.CL", usd=False),
        "diversificadores": 0.4 * cop("GLD") + 0.4 * cop("VXUS") + 0.2 * cop("SCHD"),
    })
    r["renta_fija_cop"] = (1 + RF_HIST) ** (1 / 365) - 1
    return r


MIXES = {"Tu objetivo (25/35/20/5/15)": {"cripto": .25, "acciones_eeuu": .35, "colombia_acciones": .20, "diversificadores": .05, "renta_fija_cop": .15},
         "Tu mezcla de hoy (65/4/31/0/0)": {"cripto": .65, "acciones_eeuu": .04, "colombia_acciones": .31, "diversificadores": 0, "renta_fija_cop": 0},
         "Solo S&P 500 en pesos": {"acciones_eeuu": 1.0}, "Solo cripto (60 BTC/40 ETH)": {"cripto": 1.0},
         "Solo bolsa colombiana (ICOLCAP)": {"colombia_acciones": 1.0}}


def mix_curve(r, w):
    cols = list(w)
    wt = np.array([w[c] for c in cols]); v = wt.copy(); out, yr = [], None
    for d, row in zip(r.index, r[cols].values):
        if yr is not None and d.year != yr:
            v = v.sum() * wt
        yr = d.year; v = v * (1 + row); out.append(v.sum())
    return pd.Series(out, index=r.index)


def part_a(r):
    print(f"== A) Retorno anual en PESOS desde {START} (renta fija al 8% constante, supuesto) ==")
    yrs = (r.index[-1] - r.index[0]).days / 365.25
    print(f"{'mezcla':36}{'CAGR total':>11}{'peor caída':>11}{'ventanas 3a >15%':>18}{'ventanas 5a >15%':>18}{'peor ventana 3a':>17}")
    for name, w in MIXES.items():
        c = mix_curve(r, w)
        row = f"{name:36}{c.iloc[-1] ** (1 / yrs) - 1:>11.1%}{(c / c.cummax() - 1).min():>11.0%}"
        for y in (3, 5):
            n = int(y * 365.25)
            g = (c.shift(-n) / c) ** (1 / y) - 1
            g = g.dropna().iloc[::7]
            row += f"{(g > .15).mean():>18.0%}"
            if y == 3:
                worst = g.min()
        print(row + f"{worst:>17.1%}")
    print("   Por clase (CAGR en COP desde 2018): " + ", ".join(f"{c} {((1 + r[c]).prod()) ** (1 / yrs) - 1:.1%}" for c in r.columns))


def part_b(r, n_sims=2000):
    print("\n== B) Proyección con aportes de COP 5M/mes desde COP 48.7M (tu objetivo 25/35/20/5/15) ==")
    w = MIXES["Tu objetivo (25/35/20/5/15)"]
    scen = {"Historia desde 2018 (incluye el auge de cripto)": r,
            "Supuestos prudentes (cripto 15%, S&P 12%, colombia 10%, diversif. 8%, renta fija 12% anual en COP; misma volatilidad)": None}
    cons = {"cripto": .15, "acciones_eeuu": .12, "colombia_acciones": .10, "diversificadores": .08, "renta_fija_cop": .12}
    rng = np.random.default_rng(11)
    for name, base in scen.items():
        rr = r.copy()
        if base is None:
            for c, t in cons.items():
                if c == "renta_fija_cop":
                    rr[c] = (1 + t) ** (1 / 365) - 1
                else:
                    lg = np.log1p(rr[c]); lg = lg - lg.mean() + np.log(1 + t) / 365
                    rr[c] = np.expm1(lg)
        arr = rr[list(w)].values; N = len(arr); wt = np.array(list(w.values()))
        for years in (5, 10):
            days = int(years * 365); blk = 30; outs, tirs = [], []
            for _ in range(n_sims):
                idx = np.concatenate([np.arange(s, s + blk) % N for s in rng.integers(0, N, days // blk + 1)])[:days]
                v = 48.7 * wt; flows = [(0, -48.7)]
                for d in range(days):
                    v = v * (1 + arr[idx[d]])
                    if d % 30 == 29:
                        v = v + 5.0 * wt; flows.append(((d + 1) / 365, -5.0))
                final = v.sum(); outs.append(final); flows.append((days / 365, final))
                lo, hi = -0.5, 2.0
                for _ in range(40):
                    m = (lo + hi) / 2
                    npv = sum(a / (1 + m) ** t for t, a in flows)
                    lo, hi = (m, hi) if npv > 0 else (lo, m)
                tirs.append(m)
            o, t = np.array(outs), np.array(tirs)
            print(f"   {name[:60]} | {years} años: patrimonio final (millones COP) percentil 10 / mediana / 90 = {np.percentile(o, 10):,.0f} / {np.median(o):,.0f} / {np.percentile(o, 90):,.0f}; "
                  f"rentabilidad anual: {np.percentile(t, 10):.1%} / {np.median(t):.1%} / {np.percentile(t, 90):.1%}; probabilidad de superar 15%: {(t > .15).mean():.0%}")


def part_c():
    print("\n== C) ¿Se puede anticipar el dólar? USD/COP desde 2003: cambio futuro según la tendencia actual ==")
    fx = data.close("COP=X", "max"); fx = fx[fx.index >= "2004-01-01"]
    st = trend_state(fx, .03)
    for h in (63, 126, 252):
        f = (fx.shift(-h) / fx - 1)
        a, b = f[st == 1].dropna(), f[st == 0].dropna()
        print(f"   a {h} días: con dólar en tendencia ALCISTA mediana {a.median():+.1%} (sube {(a > 0).mean():.0%} de las veces, {len(a)} días); "
              f"con tendencia BAJISTA mediana {b.median():+.1%} (sube {(b > 0).mean():.0%}, {len(b)} días); sin condicionar: {f.dropna().median():+.1%}")
    for name, sym in [("petróleo Brent", "BZ=F"), ("índice dólar DXY", "DX-Y.NYB")]:
        s = data.close(sym, "max"); s = s[s.index >= "2004-01-01"]
        m = s.pct_change(126).reindex(fx.index, method="ffill")
        f = (fx.shift(-126) / fx - 1)
        up, dn = f[m > 0.1].dropna(), f[m < -0.1].dropna()
        print(f"   {name}: tras subir >10% en 6 meses, el USD/COP a 6 meses sube en mediana {up.median():+.1%} ({len(up)} días); tras caer >10%: {dn.median():+.1%} ({len(dn)} días)")


def part_d():
    print("\n== D) Aportes mensuales al S&P 500 (VOO) en pesos: ¿conviene diferir cuando el dólar está en tendencia bajista? ==")
    voo = data.close("VOO", "max"); fx = data.close("COP=X", "max")
    idx = voo.index.intersection(fx.index); idx = idx[idx >= "2011-01-01"]
    px = (voo.reindex(idx) * fx.reindex(idx)); st = trend_state(fx.reindex(idx), .03).fillna(1)
    months = pd.Series(idx, index=idx).groupby([idx.year, idx.month]).first().values
    cash_daily = (1.06) ** (1 / 365) - 1
    for name, rule in [("A) Aportar siempre", "A"), ("B) Si el dólar baja, guardar en CDT y comprar cuando se recupere", "B"), ("C) Si el dólar baja, comprar la mitad y guardar la otra", "C")]:
        units, cash, flows, prev = 0.0, 0.0, [], idx[0]
        for d in idx:
            if d != prev:
                cash *= (1 + cash_daily) ** ((d - prev).days)
            prev = d
            if d in set(months):
                cash += 1.0; flows.append(((d - idx[0]).days / 365, -1.0))
                put = cash if (rule == "A" or st[d] == 1) else (0.5 if rule == "C" else 0.0)
                put = min(put, cash); units += put * 0.998 / px[d]; cash -= put
            elif rule != "A" and st[d] == 1 and cash > 0:
                units += cash * 0.998 / px[d]; cash = 0.0
        final = units * px.iloc[-1] + cash; T = (idx[-1] - idx[0]).days / 365
        lo, hi = -0.5, 1.0
        for _ in range(60):
            m = (lo + hi) / 2
            npv = sum(a / (1 + m) ** t for t, a in flows) + final / (1 + m) ** T
            lo, hi = (m, hi) if npv > 0 else (lo, m)
        print(f"   {name}: rentabilidad anual en COP {m:.1%}; valor final por cada $1 aportado ≈ {final / len(flows):.2f}")


if __name__ == "__main__":
    r = daily_cop()
    part_a(r); part_b(r, 800); part_c(); part_d()
