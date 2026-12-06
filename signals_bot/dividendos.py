"""Agenda de dividendos y resultados de lo que tienes: ingreso estimado + próximas fechas."""
import contextlib
import io
import events
import income


def lines(A: dict, pf: dict) -> list[str]:
    syms = [s for s in pf["holdings_usd"] if not s.endswith("-USD")] + list(pf["colombia_cop"].get("composicion") or {})
    syms += [k for k in A["per_asset"] if k not in syms and k not in ("cdt_360", "bolsillo")]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):     # yfinance imprime errores 404 de ETF
        out = income.lines(A, pf)
    cal = events.holdings_calendar(list(dict.fromkeys(syms)), 90)
    return out + (cal or ["📅 Sin dividendos ni resultados con fecha confirmada en 90 días."])
