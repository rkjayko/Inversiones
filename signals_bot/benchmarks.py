"""¿Qué habría rendido cada alternativa en pesos? Referencias para saber si le ganas al CDT, a la inflación y a tus bolsillos."""
import pandas as pd

import data


def _ret(sym: str, days: int, usd: bool = True):
    fx = data.close("COP=X", "max")
    s = data.close(sym, "max")
    s = (s * fx.reindex(s.index).ffill()).dropna() if usd else s
    if len(s) <= days:
        return None
    return float(s.iloc[-1] / s.iloc[-1 - days] - 1)


def lines(pf: dict, rt: dict, short: bool) -> list[str]:
    rows = []
    periods = [("3 meses", 63, 0.25), ("12 meses", 252, 1.0), ("3 años", 756, 3.0)]
    assets = [("Cripto (60% BTC, 40% ETH)", None), ("S&P 500 (VOO) en pesos", "VOO"), ("Bolsa colombiana (ICOLCAP)", "ICOLCAP.CL"), ("Oro (GLD) en pesos", "GLD")]
    out = ["📏 REFERENCIAS: ¿QUÉ HABRÍA RENDIDO CADA ALTERNATIVA EN PESOS? (retorno total acumulado)",
           f"   {'':32}" + "".join(f"{n:>12}" for n, _, _ in periods)]
    for name, sym in assets:
        vals = []
        for n, d, y in periods:
            if sym is None:
                b, e = _ret("BTC-USD", d), _ret("ETH-USD", d)
                v = None if b is None or e is None else 0.6 * b + 0.4 * e
            else:
                v = _ret(sym, d, usd=sym != "ICOLCAP.CL")
            vals.append(v)
        out.append(f"   {name:32}" + "".join(f"{(f'{v:+.0%}' if v is not None else 'n/d'):>12}" for v in vals))
    for name, r in [("CDT al 13% (referencia)", rt["cdt_360"] / 100), (f"Tus bolsillos al {pf.get('bolsillos', {}).get('tasa_ea', 9.5)}%", pf.get("bolsillos", {}).get("tasa_ea", 9.5) / 100),
                    (f"Inflación {rt['inflacion_anual']}%", rt["inflacion_anual"] / 100)]:
        out.append(f"   {name:32}" + "".join(f"{(1 + r) ** y - 1:>+12.0%}" for _, _, y in periods))
    out.append("   Lectura: lo que está arriba del CDT en cada período fue 'ganarle' a la renta fija. Tu rendimiento real se medirá contra estas referencias en cuanto el libro de movimientos tenga historial.")
    return out
