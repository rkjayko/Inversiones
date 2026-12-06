"""Informe de inversiones (se ejecuta a mano, al abrir el chat).
  python main.py                       RESUMEN compacto (≈20 líneas, el que menos tokens gasta; es el predeterminado)
  python main.py --pendientes          qué datos necesitan búsqueda web (si no hay, no busques nada)
  python main.py --hecho a,b           marca esos datos como actualizados
  python main.py --corto               informe corto (una página con lo accionable)
  python main.py --full                informe completo
  python main.py --detail TICKER       análisis de un activo (razones, rangos, noticias)
  python main.py --news                titulares recientes de tus posiciones
  python main.py --resultados          tus resultados reales (libro de movimientos)
  python main.py --compra TICKER USD [TRM] [AAAA-MM-DD]   registra una compra en dólares
  python main.py --aporte COP [AAAA-MM-DD]                registra un aporte mensual en pesos
  python main.py --review              ¿acertaron las señales pasadas?
  python main.py --calidad             revisa la calidad de los datos
  python main.py --pdf                 lo mismo y además un PDF
  python main.py --rebalanceo          desvío de cada clase frente a su objetivo (bandas)
  python main.py --rendimiento         rentabilidad real contra CDT, inflación y meta
  python main.py --plan                plan por escenarios (también se guarda en PLAN.md)
  python main.py --contrapartes        concentración por entidad/plataforma
  python main.py --simular [k=v ...]   simulador de la meta (aporte=, anios=, casas=, meta=, incremento=)
  python main.py --anual               revisión anual
  python main.py --web [PUERTO]        PANEL WEB interactivo en http://127.0.0.1:8765 (gráficos, simuladores, registro)
  python main.py --semana              REVISIÓN SEMANAL: solo lo que cambió (3-6 líneas); úsala cada semana
  python main.py --orden               orden de ejecución del aporte (qué comprar, cuánto, cuánto cambiar)
  python main.py --json                lo esencial en JSON compacto
  python main.py --tareas | --tarea-hecha ID | --visto "ALERTA" | --backup
  python main.py --exposicion | --atribucion | --lotes | --dividendos | --efectivo | --caida | --costos
  python main.py --html                informe HTML (semana, mes, año, riesgo, meta y consejos) en reports/"""
import argparse
import datetime as dt
import warnings
from concurrent.futures import ThreadPoolExecutor

import data  # configura el certificado SSL del sistema antes de cualquier descarga
from dotenv import load_dotenv

import analysis
import config
import ledger
import macro
import portfolio
import report
from explain import detail

warnings.filterwarnings("ignore")


def symbols_for(pf: dict) -> list[str]:
    return sorted({s for v in config.WATCHLIST.values() for s in v} | set(pf.get("holdings_usd", {}))
                  | {k for sp in pf.get("class_split", {}).values() for k in sp if "." in k or k.isupper()})


def main() -> None:
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--corto", action="store_true")
    ap.add_argument("--pendientes", action="store_true")
    ap.add_argument("--hecho", metavar="ITEMS")
    ap.add_argument("--news", action="store_true")
    ap.add_argument("--review", action="store_true")
    ap.add_argument("--resultados", action="store_true")
    ap.add_argument("--calidad", action="store_true")
    ap.add_argument("--html", action="store_true")
    ap.add_argument("--pdf", action="store_true")
    ap.add_argument("--rebalanceo", action="store_true")
    ap.add_argument("--rendimiento", action="store_true")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--contrapartes", action="store_true")
    ap.add_argument("--anual", action="store_true")
    ap.add_argument("--simular", nargs="*", metavar="K=V")
    ap.add_argument("--proyeccion", nargs="?", const="2027-12-31", metavar="AAAA-MM-DD")
    ap.add_argument("--web", nargs="?", const=8765, type=int, metavar="PUERTO")
    ap.add_argument("--semana", action="store_true")
    ap.add_argument("--orden", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tareas", action="store_true")
    ap.add_argument("--tarea-hecha", metavar="ID")
    ap.add_argument("--visto", metavar="ALERTA")
    ap.add_argument("--backup", action="store_true")
    ap.add_argument("--exposicion", action="store_true")
    ap.add_argument("--atribucion", action="store_true")
    ap.add_argument("--lotes", action="store_true")
    ap.add_argument("--dividendos", action="store_true")
    ap.add_argument("--efectivo", action="store_true")
    ap.add_argument("--caida", action="store_true")
    ap.add_argument("--costos", action="store_true")
    ap.add_argument("--nota", default="")
    ap.add_argument("--detail", metavar="TICKER")
    ap.add_argument("--compra", nargs="+", metavar=("TICKER", "USD"))
    ap.add_argument("--aporte", nargs="+", metavar="COP")
    args = ap.parse_args()
    pf = portfolio.load()

    if args.pendientes:
        import refresh
        print("\n".join(refresh.lines())); return
    if args.hecho:
        import refresh
        refresh.mark([x.strip() for x in args.hecho.split(",")]); print("Marcado como actualizado: " + args.hecho); return
    if args.web:
        import dashboard
        dashboard.serve(args.web); return
    if args.tareas:
        import tareas
        print("\n".join(tareas.lines(pf, within=30) or ["Sin tareas."])); return
    if args.tarea_hecha:
        import tareas
        print(tareas.done(args.tarea_hecha)); return
    if args.visto:
        import estado
        print(estado.mute(args.visto)); return
    if args.backup:
        import backup, tareas
        print(backup.run()); tareas.mark_quiet("backup"); return
    if args.compra:
        sym = analysis.normalize(args.compra[0])
        usd = float(args.compra[1])
        trm = float(args.compra[2]) if len(args.compra) > 2 else None
        print(ledger.buy_usd(sym, usd, trm, args.compra[3] if len(args.compra) > 3 else None, args.nota)); return
    if args.aporte:
        ledger.add("aporte", monto_cop=float(args.aporte[0]), fecha=args.aporte[1] if len(args.aporte) > 1 else None)
        import tareas
        tareas.mark_quiet("aporte_mensual")
        print(f"Registrado: aporte de COP {float(args.aporte[0]):,.0f}."); return
    if args.resultados:
        print("\n".join(ledger.results(macro.usdcop()["rate"]))); return
    if args.review:
        import signal_log
        print(signal_log.review(30)); return
    if args.calidad:
        print("\n".join(report.quality_lines(symbols_for(pf)))); return
    if args.detail:
        sym = analysis.normalize(args.detail)
        sig = analysis.analyze(sym) if sym else None
        print(detail(sig) if sig else f"Sin datos suficientes para {args.detail}.")
        if sig:
            import rationale
            print("\n" + "\n".join(rationale.outlook(sym, sig)) + "\n" + "\n".join(rationale.news_lines(sym)))
        return
    if args.news:
        import news
        for sym in pf["holdings_usd"]:
            print(f"\n== {sym} ==")
            for n in news.fetch(sym, hours=72)[:5]:
                print(f"[{n['tone']}] {n['title']} ({n['provider']}, hace {n['age_h']:.0f} h) {n['url']}")
        return

    syms = symbols_for(pf)
    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(lambda s: (s, analysis.analyze(s, with_context=False)), syms))
    sigs = {s: sig for s, sig in results if sig}
    omitted = [s for s, sig in results if not sig]
    if args.html or args.pdf:
        import html_report
        path = html_report.build(sigs, macro.fed(), macro.usdcop(), pf)
        import tareas
        tareas.mark_quiet("foto_html")
        print(f"Informe HTML: {path}")
        if args.pdf:
            pdf = html_report.export_pdf(path.resolve())
            print(f"Informe PDF: {pdf}" if pdf else "No pude crear el PDF (necesita Google Chrome).")
        return
    EXTRA = ("rebalanceo", "rendimiento", "plan", "contrapartes", "anual", "semana", "orden", "json", "exposicion", "atribucion", "lotes",
             "dividendos", "efectivo", "caida", "costos")
    if any(getattr(args, k) for k in EXTRA) or args.simular is not None or args.proyeccion:
        import entities, estado, performance, playbook, rebalance, simular, anual, tareas
        usd, fed = macro.usdcop(), macro.fed()
        A = report._prep(sigs, pf, usd, fed)
        total = report._net_total(A, pf)
        out = []
        if args.proyeccion:
            import proyeccion
            out += proyeccion.lines(A, pf, dt.date.fromisoformat(args.proyeccion))
        if args.semana:
            import semana, data
            vix = float(data.close("^VIX", "1mo").iloc[-1])
            out += semana.build(A, sigs, pf, usd, vix, total)
        if args.orden:
            import orden
            out += orden.lines(A)
        if args.json:
            import json, orden
            out.append(json.dumps({"fecha": dt.date.today().isoformat(), "patrimonio_cop": round(total), "aporte_cop": round(A["budget"]), "usd_cop": round(A["fx"]),
                                   "orden": [{"activo": r["activo"], "cop": round(r["cop"]), "usd": round(r["usd"]) if r["usd"] else None} for r in orden.rows(A)],
                                   "fuera_de_banda": [r["clase"] for r in rebalance.drift(A, pf) if r["fuera"]],
                                   "alertas": estado.filter_alerts(entities.alerts(A, pf, total)),
                                   "tareas": [t[0] for t in tareas.due(pf=pf)]}, ensure_ascii=False, separators=(",", ":")))
        if args.rebalanceo:
            out += rebalance.lines(A, pf)
        if args.rendimiento:
            out += performance.lines(A["rt"], pf.get("meta", {}).get("rentabilidad_anual_cop", 0.15)) + [performance.net_worth_change() or ""]
        if args.plan:
            pl = playbook.build(A, pf, A["rt"]); out += pl + [f"(guardado en {playbook.save(pl)})"]
        if args.contrapartes:
            out += entities.lines(A, pf, total)
        if args.simular is not None:
            out += simular.lines(A, pf, simular.parse(args.simular) or None)
        if args.anual:
            out += anual.lines(A, pf, total)
        if args.exposicion:
            import exposicion
            out += exposicion.lines(A, pf)
        if args.atribucion or args.lotes:
            import lotes
            if args.atribucion:
                out += lotes.attribution(A["fx"])
            if args.lotes:
                out += lotes.lines(A["fx"])
        if args.dividendos:
            import dividendos
            out += dividendos.lines(A, pf)
        if args.efectivo or args.caida or args.costos:
            import analisis_extra as ax
            if args.efectivo:
                out += ax.cash_drag(A, pf) + ax.buckets(A, pf)
            if args.caida:
                out += ax.crash(A, pf)
            if args.costos:
                out += ax.costs(A, pf)
        print("\n".join(out))
        return
    if not args.full and not args.corto:
        import resumen
        print(resumen.build(sigs, macro.fed(), macro.usdcop(), pf, [s for s in syms if s in sigs]))
        return
    build = report.build_full if args.full else report.build_short
    text = build(sigs, macro.fed(), macro.usdcop(), pf, [s for s in syms if s in sigs])
    if omitted:
        text += "\n(Omitidos por poco historial: " + ", ".join(omitted) + ")"
    print(text)


if __name__ == "__main__":
    main()
