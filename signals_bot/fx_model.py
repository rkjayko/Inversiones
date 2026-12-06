"""El dólar en Colombia: nivel actual, indicadores, pronósticos de analistas y un estimado central de cambio a 12 meses.
Las pruebas (research/fx_model_test.py) mostraron que ningún factor (valoración del peso, dólar global, petróleo, momentum, VIX, tasas) pronostica USD/COP de forma confiable
fuera de muestra, así que el estimado central combina la deriva por inflación (PPP) con el consenso de analistas, y se muestra con un rango amplio."""
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import data

F = Path(__file__).with_name("fx_view.json")
VAL = Path(__file__).with_name("valuation.json")


def _fred(sid: str) -> pd.Series | None:
    try:
        d = pd.read_csv(io.StringIO(requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=25).text))
        d.columns = ["date", sid]; d["date"] = pd.to_datetime(d["date"])
        return pd.to_numeric(d.set_index("date")[sid], errors="coerce").dropna()
    except Exception:
        return None


def ppp_drift() -> float:
    infl_co = json.loads(VAL.read_text())["inflacion_largo_plazo_colombia"]
    t = _fred("T10YIE")
    infl_us = float(t.iloc[-1]) / 100 if t is not None else 0.022
    return (1 + infl_co) / (1 + infl_us) - 1


def consensus(spot: float) -> dict | None:
    cfg = json.loads(F.read_text())
    items = [p for p in cfg["pronosticos"] if p.get("peso", 0) > 0]
    if not items:
        return None
    lvl = float(np.average([p["nivel"] for p in items], weights=[p["peso"] for p in items]))
    return {"nivel": lvl, "cambio": lvl / spot - 1, "n": len(items), "items": items, "actualizado": cfg["actualizado"], "contexto": cfg["contexto"]}


def expected_change(pf: dict, spot: float | None = None) -> float:
    """Cambio esperado del dólar a 12 meses: tu visión si no es neutral; si no, 50% deriva por inflación + 50% consenso de analistas."""
    v = pf.get("dolar", {})
    if v.get("vision", "neutral") != "neutral":
        return float(v.get("cambio_esperado_12m", 0.0))
    spot = spot or float(data.close("COP=X", "1mo").iloc[-1])
    c = consensus(spot)
    p = ppp_drift()
    return 0.5 * p + 0.5 * c["cambio"] if c else p


def indicators(spot: float) -> dict:
    fx = data.close("COP=X", "max")
    out = {"spot": spot, "trm": data.official_trm()}
    y1, y5 = fx.tail(252), fx.tail(1260)
    out["pct_1y"] = float((y1 < spot).mean()); out["pct_5y"] = float((y5 < spot).mean())
    out["min_1y"], out["max_1y"] = float(y1.min()), float(y1.max())
    out["mom12"] = float(fx.iloc[-1] / fx.iloc[-253] - 1) if len(fx) > 253 else None
    out["sma200"] = float(fx.tail(200).mean())
    h = (fx.shift(-252) / fx - 1).dropna()
    out["hist12"] = (float(h.quantile(.1)), float(h.median()), float(h.quantile(.9)))
    reer = _fred("RBCOBIS")
    if reer is not None and len(reer) > 130:
        out["reer"] = float(reer.iloc[-1]); out["reer_avg"] = float(reer.tail(120).mean()); out["reer_dev"] = float(np.log(reer.iloc[-1] / reer.tail(120).mean()))
    for k, sym in [("dxy", "DX-Y.NYB"), ("brent", "BZ=F")]:
        s = data.close(sym, "2y")
        out[k] = float(s.iloc[-1]); out[k + "6"] = float(s.iloc[-1] / s.iloc[-127] - 1)
    ff = _fred("DFF")
    out["fed"] = float(ff.iloc[-1]) if ff is not None else None
    return out


def lines(pf: dict, usd: dict, rt: dict, short: bool) -> list[str]:
    spot = usd["rate"]
    try:
        ind = indicators(spot)
    except Exception as e:
        return [f"💵 DÓLAR: no se pudo calcular el análisis ({type(e).__name__})."]
    v = pf.get("dolar", {"vision": "neutral"})
    cons, ppp = consensus(spot), ppp_drift()
    exp = expected_change(pf, spot)
    lo, med, hi = ind["hist12"]
    out = [f"💵 EL DÓLAR HOY: USD/COP {spot:,.0f} (TRM oficial {ind['trm']:,.0f})" if ind["trm"] else f"💵 EL DÓLAR HOY: USD/COP {spot:,.0f}"]
    out.append(f"   Nivel: percentil {ind['pct_1y']:.0%} del último año (rango {ind['min_1y']:,.0f} a {ind['max_1y']:,.0f}) y {ind['pct_5y']:.0%} de los últimos 5 años. "
               f"Cambio en 12 meses: {ind['mom12']:+.0%}; promedio de 200 días {ind['sma200']:,.0f} ({'bajo' if spot < ind['sma200'] else 'sobre'} él).")
    if "reer_dev" in ind:
        out.append(f"   Valoración del peso: tipo de cambio real efectivo {ind['reer']:.0f} contra {ind['reer_avg']:.0f} de promedio de 10 años ({ind['reer_dev']:+.0%}): "
                   + ("el peso está FUERTE (caro) en términos reales, lo que históricamente invita a una corrección, aunque esa señal no fue confiable en las pruebas." if ind["reer_dev"] > 0.05
                      else "el peso está DÉBIL en términos reales." if ind["reer_dev"] < -0.05 else "el peso está en su rango normal."))
    out.append(f"   Contexto: dólar global (DXY) {ind['dxy']:.1f} ({ind['dxy6']:+.1%} en 6 meses); petróleo Brent ${ind['brent']:.0f} ({ind['brent6']:+.1%} en 6 meses); "
               f"diferencial de tasas Banrep {rt['tasa_banrep']}% contra Fed {ind['fed']:.2f}% (a favor del peso).")
    if cons:
        out.append(f"   Analistas (actualizado {cons['actualizado']}): " + "; ".join(f"{p['fuente'].split(' (')[0]} {p['nivel']:,.0f} a {p['horizonte']}" for p in cons["items"])
                   + f" → consenso ≈ {cons['nivel']:,.0f} ({cons['cambio']:+.1%} contra hoy).")
    out.append(f"   Estimado central a 12 meses: {exp:+.1%} " + ("(tu visión)" if v.get("vision", "neutral") != "neutral" else f"= mitad deriva por inflación ({ppp:+.1%}) y mitad consenso ({cons['cambio']:+.1%})" if cons else f"(deriva por inflación {ppp:+.1%})")
               + f". Rango histórico de movimientos a 12 meses (80% de los casos): {lo:+.0%} a {hi:+.0%}, mediana {med:+.0%}.")
    out.append("   Confiabilidad: probé factores (valoración del peso, dólar global, petróleo, tendencia, VIX, tasas Fed) fuera de muestra desde 2012 y NINGUNO pronostica el dólar de forma confiable "
               "(R² negativo en casi todos; el petróleo fue el único con un R² pequeño positivo, 5% a 9%). Trata el estimado como un punto de partida, no una predicción: el dólar puede moverse ±15% en un año.")
    if not short:
        out.append(f"   Lo que dice tu visión: usted cree que el dólar va a subir; el consenso lo ve plano ({cons['cambio']:+.1%}) y la deriva por inflación ({ppp:+.1%}) apunta a una subida lenta. "
                   "Si subiera más rápido, favorece a tus activos en dólares (ver sensibilidad al dólar más abajo)." if cons else "")
        out.append(f"   Contexto de analistas: {cons['contexto']}" if cons else "")
    return [l for l in out if l]
