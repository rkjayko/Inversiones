"""¿Qué tan buenas fueron las 'oportunidades' (caídas fuertes o pánico) para invertir dinero guardado?
Para cada disparador: veces que ocurrió (episodios separados por 60+ días), retorno posterior a 12 meses (mediana, % positivo, peor 10%) y cuántos años hay entre episodios."""
import _path  # noqa: F401
import warnings
import numpy as np
import pandas as pd
import data

warnings.filterwarnings("ignore")


def episodes(mask: pd.Series, gap=60):
    idx = mask[mask].index
    ep, last = [], None
    for d in idx:
        if last is None or (d - last).days > gap:
            ep.append(d)
        last = d
    return ep


def stats(price: pd.Series, mask: pd.Series, name: str, years: float):
    fwd = (price.shift(-252) / price - 1).dropna()
    sel = fwd[mask.reindex(fwd.index).fillna(False)]
    eps = [e for e in episodes(mask) if e in fwd.index]
    first = fwd.reindex(eps).dropna()          # retorno desde el primer día de cada episodio
    if len(sel) < 20:
        print(f"   {name:46} muestra insuficiente"); return
    print(f"   {name:46} {len(eps):>3} episodios (1 cada {years / max(len(eps), 1):.1f} años) | desde el 1er día de cada episodio a 12m: mediana {first.median():+.0%}, positivo {(first > 0).mean():.0%}, "
          f"peor {first.min():+.0%} | todos los días del disparador: mediana {sel.median():+.0%}, positivo {(sel > 0).mean():.0%}, peor 10% {sel.quantile(.1):+.0%}")


if __name__ == "__main__":
    spx = data.close("^GSPC", "max"); spx = spx[spx.index >= "1990-01-01"]
    vix = data.close("^VIX", "max").reindex(spx.index).ffill()
    dd = spx / spx.rolling(252, min_periods=100).max() - 1
    yrs = (spx.index[-1] - spx.index[0]).days / 365.25
    print(f"== S&P 500 desde 1990 ({yrs:.0f} años), retorno a 12 meses después del disparador ==")
    for name, m in [("VIX por encima de 30", vix > 30), ("VIX por encima de 40", vix > 40), ("Caída ≥10% desde el máximo de 52 semanas", dd <= -.10),
                    ("Caída ≥15%", dd <= -.15), ("Caída ≥20%", dd <= -.20), ("Caída ≥30%", dd <= -.30), ("Caída ≥15% y VIX >30", (dd <= -.15) & (vix > 30))]:
        stats(spx, m, name, yrs)
    col = data.close("ICOLCAP.CL", "max"); ddc = col / col.rolling(252, min_periods=100).max() - 1
    print(f"\n== Bolsa colombiana (ICOLCAP, desde 2013) ==")
    for name, m in [("Caída ≥15%", ddc <= -.15), ("Caída ≥20%", ddc <= -.20), ("Caída ≥30%", ddc <= -.30)]:
        stats(col, m, name, (col.index[-1] - col.index[0]).days / 365.25)
    btc = data.close("BTC-USD", "max"); ddb = btc / btc.rolling(365, min_periods=200).max() - 1
    print(f"\n== Bitcoin (desde 2014) ==")
    for name, m in [("Caída ≥40% desde el máximo de 12 meses", ddb <= -.40), ("Caída ≥50%", ddb <= -.50), ("Caída ≥60%", ddb <= -.60)]:
        stats(btc, m, name, (btc.index[-1] - btc.index[0]).days / 365.25)
    print("\nAhora: S&P 500 a", f"{dd.iloc[-1]:.0%}", "de su máximo de 52 semanas, VIX", f"{vix.iloc[-1]:.1f}", "| ICOLCAP", f"{ddc.iloc[-1]:.0%}", "| BTC", f"{ddb.iloc[-1]:.0%}")
