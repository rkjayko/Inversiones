"""Panel web interactivo y LOCAL (solo 127.0.0.1): python main.py --web
Muestra gráficos de todo lo que hace el asistente, con controles para simular, y formularios para registrar aportes y compras.
Sin dependencias nuevas (biblioteca estándar) y sin internet para la página; los datos de mercado vienen de los mismos módulos del asistente."""
import datetime as dt
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd

HTML = Path(__file__).with_name("dashboard.html")
TOKEN = secrets.token_urlsafe(16)
LOCK = threading.Lock()
CACHE: dict = {"t": 0.0, "ctx": None}
TTL = 600          # segundos que se reutilizan los datos de mercado


def context(force: bool = False) -> dict:
    """Descarga datos y arma el plan una vez cada TTL segundos (es lo lento)."""
    import time
    with LOCK:
        if not force and CACHE["ctx"] and time.time() - CACHE["t"] < TTL:
            return CACHE["ctx"]
        import analysis, macro, main, portfolio, report
        from concurrent.futures import ThreadPoolExecutor
        pf = portfolio.load()
        syms = main.symbols_for(pf)
        with ThreadPoolExecutor(6) as ex:
            res = list(ex.map(lambda s: (s, analysis.analyze(s, with_context=False)), syms))
        sigs = {s: g for s, g in res if g}
        usd, fed = macro.usdcop(), macro.fed()
        A = report._prep(sigs, pf, usd, fed)
        CACHE.update(t=time.time(), ctx={"A": A, "pf": pf, "sigs": sigs, "usd": usd, "fed": fed, "net": report._net_total(A, pf)})
        return CACHE["ctx"]


def _f(x):
    return float(x) if x is not None else None


def estado() -> dict:
    import advisor, entities, estado as est, exposicion, goal, orden, performance, rebalance, tareas, ledger, refresh
    c = context()
    A, pf, net = c["A"], c["pf"], c["net"]
    hist = []
    if ledger.NETFILE.exists():
        h = pd.read_csv(ledger.NETFILE).sort_values("fecha")
        hist = json.loads(h.to_json(orient="records"))
    liq = pd.read_csv(ledger.HIST).to_dict("records") if ledger.HIST.exists() else []
    rows = rebalance.drift(A, pf)
    g = goal.quick(A, pf)
    ex = exposicion.data(A, pf)
    d = None
    if ledger.HIST.exists():
        d = performance.dietz(pd.read_csv(ledger.HIST, parse_dates=["fecha"]))
    mp = pf.get("meta_patrimonio", {})
    return {
        "fecha": dt.date.today().isoformat(), "net": net, "liquido": sum(A["cur"].values()), "usdc": A.get("usdc_cop", 0), "fx": A["fx"],
        "aporte": A["budget"], "mensual": A["monthly"], "tramo": A["tranche"], "cdt": A["rt"]["cdt_360"], "inflacion": A["rt"]["inflacion_anual"],
        "meta": g, "meta_cop": mp.get("cop"), "meta_anios": mp.get("anios"),
        "rebalanceo": [{**r, "nombre": rebalance.NAMES.get(r["clase"], r["clase"])} for r in rows],
        "orden": [{"activo": r["activo"], "cop": r["cop"], "usd": r["usd"]} for r in orden.rows(A)],
        "contrapartes": [{"nombre": n, "valor": v, "tipo": k, "nota": nt} for n, v, k, nt in entities.exposure(A, pf)],
        "alertas": est.filter_alerts(entities.alerts(A, pf, net)),
        "exposicion": ex,
        "tareas": [{"id": k, "texto": t, "atraso": l} for k, t, l in tareas.due(within=30, pf=pf)],
        "historial": hist, "historial_liquido": liq,
        "rendimiento": {k: (str(v) if k in ("d0", "d1") else v) for k, v in d.items()} if d else None,
        "cur": A["cur"], "targets": {k: float(v) for k, v in A["targets"].items()},
        "caida_defecto": {**__import__("analisis_extra").CRASH, **pf.get("caida", {})},
        "sim_base": {"aporte": pf["monthly_budget_cop"], "anios": mp.get("anios", 7), "casas": pf["inmuebles"].get("valorizacion_anual", 0.10),
                     "meta": mp.get("cop", 2e9), "incremento": __import__("portfolio").growth(pf)},
        "pendientes": [x["item"] for x in refresh.stale()],
        "cripto": [{"sym": s.replace("-USD", "").replace("32196", ""), "valor_usd": h["value_usd"], "avg": h.get("avg_price_usd"),
                    "precio": _f(c["sigs"][s].price) if s in c["sigs"] else None} for s, h in pf["holdings_usd"].items() if s.endswith("-USD")],
    }


def texto(nombre: str) -> list[str]:
    import advisor, anual, analisis_extra as ax, dividendos, entities, exposicion, ledger, lotes, performance, playbook, rebalance, refresh, orden, simular, tareas
    c = context()
    A, pf, net = c["A"], c["pf"], c["net"]
    fns = {
        "rebalanceo": lambda: rebalance.lines(A, pf),
        "orden": lambda: orden.lines(A),
        "contrapartes": lambda: entities.lines(A, pf, net),
        "exposicion": lambda: exposicion.lines(A, pf),
        "efectivo": lambda: ax.cash_drag(A, pf) + ax.buckets(A, pf),
        "caida": lambda: ax.crash(A, pf),
        "costos": lambda: ax.costs(A, pf),
        "lotes": lambda: lotes.lines(A["fx"]),
        "atribucion": lambda: lotes.attribution(A["fx"]),
        "dividendos": lambda: dividendos.lines(A, pf),
        "rendimiento": lambda: performance.lines(A["rt"], pf.get("meta", {}).get("rentabilidad_anual_cop", 0.15)) + [performance.net_worth_change() or ""],
        "plan": lambda: playbook.build(A, pf, A["rt"]),
        "anual": lambda: anual.lines(A, pf, net),
        "simular": lambda: simular.lines(A, pf),
        "resultados": lambda: ledger.results(A["fx"]),
        "pendientes": lambda: refresh.lines(),
        "tareas": lambda: tareas.lines(pf, within=30) or ["Sin tareas."],
    }
    if nombre not in fns:
        raise ValueError("informe desconocido")
    return [l for l in fns[nombre]() if l is not None]


def simular_api(q: dict) -> dict:
    import goal, simular
    c = context()
    A, pf = c["A"], c["pf"]
    kw = {k: float(q[k]) for k in ("aporte", "anios", "casas", "meta", "incremento") if k in q and q[k] not in ("", None)}
    kw = {("step" if k == "incremento" else k): v for k, v in kw.items()}
    r = simular._run(A, pf, **kw)
    base = simular._run(A, pf)
    ap0 = kw.get("aporte", pf["monthly_budget_cop"])
    curve = []
    for extra in range(0, 12_000_001, 1_000_000):
        k2 = {**kw, "aporte": ap0 + extra}
        rr = simular._run(A, pf, **k2)
        curve.append({"aporte": ap0 + extra, "necesario": max(rr["necesario"], 0.0), "anios13": rr["anios13"]})
    return {"base": base, "r": r, "curva": curve}


def proyeccion_api(q: dict) -> dict:
    import proyeccion
    c = context()
    A, pf = c["A"], c["pf"]
    fin = dt.date.fromisoformat(q.get("fin") or "2027-12-31")
    if not (dt.date.today() < fin <= dt.date.today().replace(year=dt.date.today().year + 15)):
        raise ValueError("fecha fuera de rango (máximo 15 años)")
    ap = float(q["aporte"]) if q.get("aporte") not in (None, "") else None
    casas_over = float(q["casas"]) if q.get("casas") not in (None, "") else None
    days = (fin - dt.date.today()).days
    R = proyeccion.run(A, pf, fin, sims=500, aporte=ap, step=30 if days <= 800 else 91)
    ini = R["inicio"]
    rf = R["rf"]
    base0 = R["ley"]["inicial"]
    out = {"inicio": ini.isoformat(), "fin": fin.isoformat(), "escenarios": {}, "cdt_ref": R["ley"]["cdt_ref"], "aportes": R["ley"]["aportes"], "inicial": base0, "usdc": R["ley"]["usdc"]}
    flows = R["flows"]
    for name, s in R["res"].items():
        casas = casas_over if casas_over is not None else s["casas"]
        pts = []
        for d, v in s["path"]:
            fixed = proyeccion._fixed(pf, (d + (ini - dt.date.today()).days) / 365, casas)
            p = np.percentile(v, [10, 50, 90])
            cdt = base0 * (1 + rf) ** (d / 365) + sum(a * (1 + rf) ** ((d - d0) / 365) for d0, a in flows if d0 <= d)
            pts.append({"d": d, "fecha": (ini + dt.timedelta(days=d)).isoformat(), "p10": p[0], "p50": p[1], "p90": p[2], "fijo": fixed, "cdt": cdt})
        out["escenarios"][name] = {"puntos": pts, "casas": casas, "final": [float(x) for x in np.percentile(s["final"], [10, 50, 90])],
                                   "prob_cdt": float((s["final"] > R["ley"]["cdt_ref"]).mean()), "prob_perdida": float((s["final"] < base0 + R["ley"]["aportes"]).mean()),
                                   "reparto": {k: float(w) for k, w in zip(proyeccion.CLASSES, s["w"])}}
    return out


def accion_api(q: dict) -> dict:
    import analysis, backup, estado as est, ledger, tareas
    t = q.get("tipo")
    if t == "aporte":
        m = float(q["monto"])
        if not (0 < m < 1e11):
            raise ValueError("monto fuera de rango")
        ledger.add("aporte", monto_cop=m, fecha=q.get("fecha") or None)
        tareas.mark_quiet("aporte_mensual")
        msg = f"Registrado: aporte de COP {m:,.0f}."
    elif t == "compra":
        sym = analysis.normalize(str(q["ticker"]).strip().upper())
        usd = float(q["usd"])
        if not sym or not (0 < usd < 1e8):
            raise ValueError("ticker o monto no válidos")
        trm = float(q["trm"]) if q.get("trm") else None
        msg = ledger.buy_usd(sym, usd, trm, q.get("fecha") or None, str(q.get("nota", ""))[:80])
    elif t == "tarea":
        msg = tareas.done(str(q["id"]))
    elif t == "visto":
        msg = est.mute(str(q["clave"])[:80])
    elif t == "backup":
        msg = backup.run(); tareas.mark_quiet("backup")
    elif t == "actualizar":
        context(force=True); msg = "Datos actualizados."
    else:
        raise ValueError("acción desconocida")
    CACHE["ctx"] = None if t in ("aporte", "compra") else CACHE["ctx"]
    return {"ok": True, "msg": msg}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _json(self, fn, q):
        try:
            self._send(200, json.dumps(fn(q), default=str, ensure_ascii=False).encode())
        except Exception as e:                                  # el mensaje es local; no incluye datos sensibles
            self._send(400, json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False).encode())

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"{}")
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            return self._send(200, HTML.read_text(encoding="utf-8").replace("__TOKEN__", TOKEN).encode(), "text/html; charset=utf-8")
        if q.get("t") != TOKEN:
            return self._send(403, b"{}")
        if u.path == "/api/estado":
            return self._json(lambda _: estado(), q)
        if u.path == "/api/texto":
            return self._json(lambda x: {"lineas": texto(x.get("n", ""))}, q)
        if u.path == "/api/simular":
            return self._json(simular_api, q)
        if u.path == "/api/proyeccion":
            return self._json(proyeccion_api, q)
        self._send(404, b"{}")

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-Token") != TOKEN:
            return self._send(403, b"{}")
        n = int(self.headers.get("Content-Length") or 0)
        if n > 10_000:
            return self._send(413, b"{}")
        try:
            q = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, b"{}")
        if urlparse(self.path).path == "/api/accion":
            return self._json(accion_api, q)
        self._send(404, b"{}")


def serve(port: int = 8765, open_browser: bool = True) -> None:
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    url = f"http://127.0.0.1:{port}/"
    print(f"Panel en {url}  (solo en este computador; Ctrl+C para cerrar)")
    threading.Thread(target=context, daemon=True).start()          # precalienta los datos
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
