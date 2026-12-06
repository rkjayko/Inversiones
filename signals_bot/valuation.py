"""Retorno esperado por activo, en pesos, basado en valoración + promedio histórico, y veredicto (caro, justo, barato).
Es una estimación con mucha incertidumbre: la valoración dice poco del próximo año y más de los próximos 10. Todos los supuestos están en valuation.json."""
import json
from pathlib import Path

import io
import requests
import yfinance as yf

import data

F = Path(__file__).with_name("valuation.json")


def _fred(sid: str) -> float | None:
    try:
        import pandas as pd
        d = pd.read_csv(io.StringIO(requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=20).text))
        return float(pd.to_numeric(d.iloc[:, 1], errors="coerce").dropna().iloc[-1]) / 100
    except Exception:
        return None


def _pe(sym: str) -> float | None:
    try:
        return yf.Ticker(sym).info.get("trailingPE")
    except Exception:
        return None


def assets(pf: dict, rt: dict) -> dict:
    """{activo: {er, lo, hi, label, why}} con retornos esperados nominales en COP a largo plazo."""
    cfg = json.loads(F.read_text())
    w = cfg["supuestos"]["peso_valoracion"]
    pri = cfg["previos_largo_plazo_usd"]
    infl_us = _fred("T10YIE") or 0.022
    real10 = _fred("DFII10") or 0.027
    infl_co = cfg["inflacion_largo_plazo_colombia"]
    dol = pf.get("dolar", {})
    import fx_model
    drift = fx_model.expected_change(pf)
    cape = cfg["cape_sp500"]["valor"]
    out = {}

    def usd_to_cop(r):
        return (1 + r) * (1 + drift) - 1

    pe_spy = _pe("SPY") or 23.0
    v_sp = 0.5 * (1 / cape + infl_us) + 0.5 * (1 / pe_spy + infl_us)
    er = w * v_sp + (1 - w) * pri["sp500"]
    out["VOO"] = {"er": usd_to_cop(er), "unc": 0.035, "label": "CARO" if cape > 28 else "JUSTO" if cape > 20 else "BARATO",
                  "why": f"CAPE de Shiller {cape:.0f} (promedio histórico ≈ 17.5) y P/E {pe_spy:.1f}: la valoración implica ≈ {v_sp:.1%} anual en USD a 10 años; mezclado con el promedio histórico ({pri['sp500']:.0%}) da {er:.1%}."}
    pe_x = _pe("VXUS") or 14.6
    er = w * (1 / pe_x + infl_us) + (1 - w) * pri["internacional"]
    out["VXUS"] = {"er": usd_to_cop(er), "unc": 0.035, "label": "JUSTO" if pe_x < 17 else "CARO",
                   "why": f"P/E {pe_x:.1f} (rendimiento por utilidades {1 / pe_x:.1%}); mercado internacional más barato que EE. UU."}
    pe_d = _pe("SCHD") or 19.0
    er = w * (1 / pe_d + infl_us) + (1 - w) * pri["dividendos"]
    out["SCHD"] = {"er": usd_to_cop(er), "unc": 0.03, "label": "JUSTO" if pe_d < 20 else "CARO",
                   "why": f"P/E {pe_d:.1f}, dividendo ~3%; empresas maduras con menor volatilidad."}
    er = w * (infl_us + 0.0) + (1 - w) * pri["oro"]
    out["GLD"] = {"er": usd_to_cop(er), "unc": 0.05, "label": "SIN VALORACIÓN",
                  "why": f"No genera flujos; su retorno de largo plazo ≈ inflación de EE. UU. ({infl_us:.1%}). Con tasa real a 10 años de {real10:.1%} es poco atractivo; sirve de cobertura, no de crecimiento."}
    try:
        import report
        df = report.colombia_screen_cached()
        liq = df[(df.liq_mcop >= 1000) & df.pe.notna() & (df.pe < 40) & (df.pe > 0)]
        pe_c = float(liq.pe.median()); dy_c = float(liq.dy.median())
    except Exception:
        pe_c, dy_c = 10.0, 4.0
    er = w * (1 / pe_c + infl_co) + (1 - w) * 0.10
    out["ICOLCAP.CL"] = {"er": er, "unc": 0.05, "label": "BARATO" if pe_c < 11 else "JUSTO",
                         "why": f"P/E mediano de las acciones líquidas {pe_c:.1f} (rendimiento por utilidades {1 / pe_c:.1%}) y dividendo mediano {dy_c:.1f}%; barato frente al TES a 10 años ({rt['tes_10y']}%), pero con utilidades cíclicas (petróleo, política, bancos)."}
    out["CRIPTO"] = {"er": usd_to_cop(pri["cripto"]) * (1 - 0.0), "unc": 0.12, "label": "SIN VALORACIÓN",
                     "why": "No hay flujos que descontar: se usa un supuesto prudente de largo plazo (15% en USD) con la mayor incertidumbre; su volatilidad es de 60% a 70%."}
    rf_long = 0.5 * rt["cdt_360"] / 100 + 0.5 * 0.09
    out["RENTA_FIJA"] = {"er": rf_long, "unc": 0.01, "label": "ATRACTIVO",
                         "why": f"El CDT paga {rt['cdt_360']}% hoy, pero a 10 años reinvertirías a tasas que pueden bajar; supuesto: promedio entre {rt['cdt_360']}% y 9%. Un TES a 10 años ({rt['tes_10y']}%) fija esa tasa hasta el vencimiento, con riesgo de precio si vendes antes."}
    out["_meta"] = {"drift": drift, "infl_us": infl_us, "real10": real10, "cape": cape, "peso_valoracion": w}
    return out
