import datetime as dt
import json
from pathlib import Path

import yfinance as yf


def upcoming(days: int = 45, symbols: list[str] | None = None) -> list[str]:
    today, out = dt.date.today(), []
    for e in json.loads((Path(__file__).with_name("events.json")).read_text())["eventos"]:
        d = dt.date.fromisoformat(e["fecha"])
        if 0 <= (d - today).days <= days:
            out.append(((d - today).days, f"{d:%d-%m-%Y} (en {(d - today).days} días): {e['texto']}"))
    for s in symbols or []:
        try:
            ed = yf.Ticker(s).calendar.get("Earnings Date")
            if ed and 0 <= (ed[0] - today).days <= days:
                out.append(((ed[0] - today).days, f"{ed[0]:%d-%m-%Y} (en {(ed[0] - today).days} días): resultados de {s}."))
        except Exception:
            pass
    return [t for _, t in sorted(out)]


def holdings_calendar(symbols: list[str], days: int = 90) -> list[str]:
    """Fechas de resultados y de dividendos de tus acciones y de las candidatas (Yahoo Finance)."""
    today, out = dt.date.today(), []
    for s in symbols:
        try:
            cal = yf.Ticker(s).calendar or {}
        except Exception:
            continue
        for key, label in [("Earnings Date", "resultados"), ("Ex-Dividend Date", "fecha ex-dividendo"), ("Dividend Date", "pago de dividendo")]:
            v = cal.get(key)
            v = v[0] if isinstance(v, list) and v else v
            if isinstance(v, dt.date) and 0 <= (v - today).days <= days:
                out.append(((v - today).days, f"{v:%d-%m-%Y} (en {(v - today).days} días): {label} de {s}"))
    return [t for _, t in sorted(set(out))]
