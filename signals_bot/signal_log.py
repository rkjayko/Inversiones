"""Registro de señales para medir después si acertaron. Uso: python main.py --review"""
import csv
import datetime as dt
from pathlib import Path

import pandas as pd
import yfinance as yf

FILE = Path(__file__).with_name("signals_log.csv")


def record(sigs: dict) -> None:
    today = dt.date.today().isoformat()
    new = not FILE.exists()
    rows = list(csv.reader(FILE.open())) if not new else []
    if any(r and r[0] == today for r in rows):
        return  # ya registrado hoy
    with FILE.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["fecha", "simbolo", "accion", "precio", "score"])
        for s in sigs.values():
            w.writerow([today, s.symbol, s.action, f"{s.price:.4f}", s.score])


def review(horizon_days: int = 30) -> str:
    if not FILE.exists():
        return "Aún no hay señales registradas."
    df = pd.read_csv(FILE, parse_dates=["fecha"])
    out, today = [], pd.Timestamp.today().normalize()
    old = df[df["fecha"] <= today - pd.Timedelta(days=horizon_days)]
    if old.empty:
        return f"Todavía no hay señales con más de {horizon_days} días para evaluar (el registro empezó el {df['fecha'].min():%d-%m-%Y})."
    res = {}
    for sym, g in old.groupby("simbolo"):
        h = yf.Ticker(sym).history(period="2y")["Close"]
        h.index = h.index.tz_localize(None)
        for _, r in g.iterrows():
            later = h[h.index >= r["fecha"] + pd.Timedelta(days=horizon_days)]
            if later.empty:
                continue
            res.setdefault(r["accion"], []).append(later.iloc[0] / r["precio"] - 1)
    for a, v in res.items():
        out.append(f"{a:9} n={len(v):4}  retorno medio a {horizon_days} días: {sum(v) / len(v):+.1%}   % positivos: {sum(x > 0 for x in v) / len(v):.0%}")
    return "Revisión de señales pasadas:\n" + "\n".join(out)
