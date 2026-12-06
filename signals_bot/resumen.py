"""Resumen compacto (≈20 líneas) para ahorrar tokens: lo accionable de hoy y qué cambió desde la última vez."""
import datetime as dt
import json
from pathlib import Path

import advisor
import data
import events
import fx_model
import goal
import html_report
import refresh
import report
import entities
import estado
import tareas
import rebalance
import risk
import sentiment
from fmt import money

LAST = Path(__file__).with_name("last_resumen.json")
SHORT = {"cdt_360": "CDT nuevo (otra entidad, no Pibank)", "bolsillo": "bolsillo acumulando"}


def build(sigs, fed, usd, pf, symbols) -> str:
    A = report._prep(sigs, pf, usd, fed)
    fx = usd["rate"]
    q = report.quality_lines(symbols)[0]
    df = html_report.estimated_series(pf, A)
    wk, mo = df["Total"].iloc[-1] / df["Total"].iloc[-8] - 1, df["Total"].iloc[-1] / df["Total"].iloc[-31] - 1
    inm = pf["inmuebles"]
    net = report._net_total(A, pf)
    parts = [f"{SHORT.get(k, k.replace('.CL', ''))} {v / 1e6:,.2f}M" + (f" (US${v / fx:,.0f})" if advisor.CLASS_OF.get(k) in advisor.USD_CLASSES else "")
             for k, v in sorted(A["per_asset"].items(), key=lambda kv: -kv[1]) if v > 1000]
    c, s = sentiment.crypto(), sentiment.stocks()
    ind = fx_model.indicators(fx)
    R = risk.analyze(A, pf)
    top = max(zip(R["cols"], R["rc"]), key=lambda x: x[1])
    cr = []
    for sym, h in pf["holdings_usd"].items():
        sg, avg = sigs.get(sym), h.get("avg_price_usd")
        if sym.endswith("-USD") and sg and avg:
            cr.append(f"{sym.replace('-USD', '').replace('32196', '')} {sg.price / avg - 1:+.0%}")
    spx = data.close("^GSPC", "2y"); dd = float(spx.iloc[-1] / spx.tail(252).max() - 1)
    vix = s["vix"] if s else 0
    trig = "ninguno activo" if not (dd <= -.15 or vix > 30) else "ACTIVO: revisar fondo de oportunidad"
    ev = events.upcoming(14)
    g = goal.quick(A, pf)
    out = [f"INFORME {dt.date.today():%d-%m-%Y} | {q.replace('✅ ', '').split(';')[0]}",
           f"Patrimonio COP {net / 1e6:,.1f}M | semana {wk:+.1%} | mes {mo:+.1%} (estimado)" + (f" | meta {g['avance']:.0%}" if g else ""),
           f"APORTE COP {A['budget'] / 1e6:,.1f}M (mes {A['monthly'] / 1e6:,.1f}M + USDC {A['tranche'] / 1e6:,.1f}M): " + " | ".join(parts),
           f"Cripto: mantener, no añadir (vs precio promedio: {', '.join(cr)}). Vender solo si recupera y rompe tendencia.",
           f"Mercado: cripto {c['label'].lower()} {c['value']:.0f}/100 | VIX {vix:.1f} | USD/COP {fx:,.0f} (est. 12m {fx_model.expected_change(pf):+.1%}) | {fed['label'].split(' (')[0].lower()}",
           f"Riesgo: {top[0].replace('-USD', '').replace('32196', '')} aporta {top[1]:.0%} del riesgo; mal mes {R['var95']:.0%} (COP {abs(R['var95']) * R['total'] / 1e6:,.1f}M)",
           f"Oportunidad (fondo COP 13M): {trig} (S&P {dd:.0%} del máximo, VIX {vix:.1f})"]
    if g:
        out.append(f"Meta COP {g['meta']:,.0f}M: tus inversiones deben rendir ≈{g['necesario']:.0%} anual; a 13% llegas en {g['anios13']:.1f} años")
    out.append(rebalance.summary(A, pf))
    al = estado.filter_alerts(entities.alerts(A, pf, net))
    if al:
        out.append(al[0] + (f" (+{len(al) - 1} más: --contrapartes)" if len(al) > 1 else ""))
    out += tareas.lines(pf)
    out.append("Evento: " + (ev[0] if ev else "ninguno en 14 días"))
    out += refresh.lines()
    cur = {"fecha": dt.date.today().isoformat(), "net": net, "fx": fx, "vix": vix, "fng": c["value"] if c else None, "aporte": round(A["budget"]),
           "per_asset": {k: round(v) for k, v in A["per_asset"].items() if v > 1000}}
    if LAST.exists():
        old = json.loads(LAST.read_text())
        if old["fecha"] != cur["fecha"]:
            ch = [f"patrimonio {cur['net'] / old['net'] - 1:+.1%}", f"USD/COP {cur['fx'] / old['fx'] - 1:+.1%}", f"VIX {old['vix']:.1f}→{cur['vix']:.1f}"]
            if old.get("per_asset") != cur["per_asset"]:
                ch.append("el reparto del aporte CAMBIÓ")
            out.append(f"Cambios desde {old['fecha']}: " + ", ".join(ch))
    if not LAST.exists() or json.loads(LAST.read_text())["fecha"] != cur["fecha"]:
        LAST.write_text(json.dumps(cur))
    return "\n".join(out)
