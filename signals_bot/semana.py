"""Modo semanal: imprime solo lo que cambió o cruzó un umbral desde la última revisión (≈3-6 líneas en una semana tranquila)."""
import datetime as dt
import entities
import estado
import rebalance
import refresh
import report
import tareas
import backup
DEFAULT = {"cripto_semana": 0.15, "activo_semana": 0.10, "dolar_semana": 0.04, "vix": 30.0, "patrimonio_semana": 0.05, "rebalanceo_cambio_pp": 2.0}
def _snap(A: dict, sigs: dict, pf: dict, usd: dict, vix: float, net: float) -> dict:
    return {"fecha": dt.date.today().isoformat(), "net": net, "fx": usd["rate"], "vix": vix,
            "precios": {s: float(g.price) for s, g in sigs.items() if s in pf["holdings_usd"]},
            "peso": {r["clase"]: round(r["peso"], 4) for r in rebalance.drift(A, pf)},
            "fuera": sorted(r["clase"] for r in rebalance.drift(A, pf) if r["fuera"]),
            "orden": {k: round(v / 1e5) for k, v in A["per_asset"].items() if v > 1000}}
def build(A: dict, sigs: dict, pf: dict, usd: dict, vix: float, net: float, force: bool = False) -> list[str]:
    th = {**DEFAULT, **pf.get("alertas", {})}
    st = estado.load()
    old = st.get("semana") or {}
    cur = _snap(A, sigs, pf, usd, vix, net)
    out, alerts = [], []
    if old:
        days = (dt.date.fromisoformat(cur["fecha"]) - dt.date.fromisoformat(old["fecha"])).days
        if days < 5 and not force:
            old = st.get("semana_previa") or old      # no reemplaza la base si se corre varias veces en la semana
        days = max((dt.date.fromisoformat(cur["fecha"]) - dt.date.fromisoformat(old["fecha"])).days, 1)
        dn = cur["net"] / old["net"] - 1
        if abs(dn) >= th["patrimonio_semana"]:
            alerts.append(f"Patrimonio {dn:+.1%} desde {old['fecha']}")
        dfx = cur["fx"] / old["fx"] - 1
        if abs(dfx) >= th["dolar_semana"]:
            alerts.append(f"Dólar {dfx:+.1%} (USD/COP {old['fx']:,.0f}→{cur['fx']:,.0f}); revisa el efecto dólar y no cambies todo de golpe")
        if cur["vix"] >= th["vix"] > old["vix"]:
            alerts.append(f"VIX cruzó {th['vix']:.0f} ({cur['vix']:.1f}): mira los disparadores del fondo de oportunidad (--plan)")
        for s, p in cur["precios"].items():
            if s in old.get("precios", {}):
                ch = p / old["precios"][s] - 1
                lim = th["cripto_semana"] if s.endswith("-USD") else th["activo_semana"]
                if abs(ch) >= lim:
                    alerts.append(f"{s.replace('-USD', '').replace('32196', '')} {ch:+.0%} en {days} días (no vendas por pánico; ver --plan)")
        new_out = sorted(set(cur["fuera"]) - set(old.get("fuera", [])))
        if new_out:
            alerts.append("Rebalanceo: salió de banda " + ", ".join(new_out) + " (--rebalanceo)")
        if abs(sum(abs(cur["orden"].get(k, 0) - old.get("orden", {}).get(k, 0)) for k in set(cur["orden"]) | set(old.get("orden", {})))) > 0 and \
                set(cur["orden"]) != set(old.get("orden", {})):
            alerts.append("El reparto del aporte cambió de activos (--orden)")
        head = f"SEMANA {cur['fecha']} (vs {old['fecha']}): patrimonio COP {net / 1e6:,.1f}M ({dn:+.1%})"
    else:
        head = f"SEMANA {cur['fecha']}: primera revisión, patrimonio COP {net / 1e6:,.1f}M (desde la próxima solo verás cambios)"
    out.append(head)
    out += ["⚠ " + a for a in alerts] or (["Sin cambios relevantes."] if old else [])
    cp = estado.filter_alerts(entities.alerts(A, pf, net))
    if cp:
        out.append(cp[0] + f" (silenciar 30 días: --visto \"{estado.key_of(cp[0])}\")")
    t = tareas.lines(pf)
    if t:
        out.append(t[0] + "  [marca con --tarea-hecha ID]")
    if any(d[0] == "backup" for d in tareas.due(within=0, pf=pf)):
        out.append(backup.run()); tareas.mark_quiet("backup")
    s = [x for x in refresh.stale()]
    if s:
        out += refresh.lines()
    if not old or (dt.date.today() - dt.date.fromisoformat(old["fecha"])).days >= 5:
        st["semana_previa"] = old or cur
        st["semana"] = cur
        estado.save(st)
    return out
