"""Pruebas automáticas de las piezas críticas (sin internet). Ejecutar: .venv/bin/python -m pytest -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

import advisor
import data
import fmt
import ledger
import portfolio
from indicators import trend_state


def _series(values):
    return pd.Series(values, index=pd.date_range("2024-01-01", periods=len(values), freq="D"))


def test_trend_state_hysteresis():
    s = _series([100.0] * 300 + [104.0] * 10 + [101.0] * 10 + [90.0] * 5)
    st = trend_state(s, 0.03)
    assert st.iloc[309] == 1          # cruzó +3%: entra
    assert st.iloc[319] == 1          # dentro de la banda: mantiene
    assert st.iloc[-1] == 0           # rompió -3%: sale
    assert st.iloc[:199].isna().all()  # sin promedio de 200 días no hay señal


def test_money_format():
    assert fmt.money("ECOPETROL.CL", 2385) == "COP 2,385"
    assert fmt.money("VOO", 669.5) == "$669.50"


def test_quality_flags_stale_and_bad_prices():
    idx = pd.date_range(end=pd.Timestamp.today().normalize() - pd.Timedelta(days=20), periods=50, freq="D")
    df = pd.DataFrame({"Close": 10.0, "Raw": 10.0, "Volume": 1}, index=idx)
    assert any("atrasado" in i for i in data.quality("VOO", df))
    df2 = df.copy(); df2.iloc[-1, df2.columns.get_loc("Raw")] = 0
    assert any("cero" in i for i in data.quality("VOO", df2))
    ok = pd.DataFrame({"Close": 10.0, "Raw": 10.0, "Volume": 1}, index=pd.date_range(end=pd.Timestamp.today().normalize(), periods=50, freq="D"))
    assert data.quality("VOO", ok) == []


def test_advisor_plan_sums_to_budget_and_respects_crypto_plan():
    pf = portfolio.load()
    pf["modo_objetivos"] = "fijo"                                   # la prueba no usa internet
    A = advisor.plan({}, pf, {"gap": 0.5}, {"rate": 3500.0, "pct": 0.5})
    assert abs(sum(A["per_asset"].values()) - A["budget"]) < 1
    assert not any(k.endswith("-USD") for k in A["per_asset"])      # no se añade cripto
    for k, v in A["per_asset"].items():
        if not k.startswith(("cdt", "cuenta", "bolsillo")):
            assert v >= pf["min_order_cop"] - 1                    # ninguna compra por debajo del mínimo


def test_ledger_cost_basis(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "LEDGER", tmp_path / "l.csv")
    monkeypatch.setattr(ledger, "HIST", tmp_path / "h.csv")
    ledger.add("compra", "X", 1, 100, 100)
    ledger.add("compra", "X", 1, 200, 200)
    p = ledger.positions()["X"]
    assert p["units"] == 2 and p["cost_usd"] == 300
    ledger.add("venta", "X", 1, 250, 250)
    p = ledger.positions()["X"]
    assert p["units"] == 1 and abs(p["cost_usd"] - 150) < 1e-9


def test_optimizer_respects_bounds_and_sums_to_one():
    import allocation_model as am
    mu = np.array([0.17, 0.09, 0.10, 0.10, 0.05, 0.11, 0.11])
    vol = np.array([0.67, 0.20, 0.18, 0.19, 0.19, 0.22, 0.02])
    cov = np.diag(vol ** 2)
    b = [am.BOUNDS[k] for k in am.NAMES]
    w = am._opt(mu, cov, b)
    assert abs(w.sum() - 1) < 1e-6
    for x, (lo, hi) in zip(w, b):
        assert lo - 1e-6 <= x <= hi + 1e-6


def test_risk_contribution_sums_to_one():
    import risk
    w = np.array([0.5, 0.3, 0.2])
    cov = np.array([[0.04, 0.01, 0.0], [0.01, 0.09, 0.02], [0.0, 0.02, 0.01]])
    rc = risk.risk_contrib(w, cov)
    assert abs(rc.sum() - 1) < 1e-9 and (rc >= 0).all()


def test_budget_grows_each_year():
    import datetime as dt
    pf = {"monthly_budget_cop": 5_000_000, "aporte": {"base_cop": 5_000_000, "inicio": "2026-12-01", "incremento_pct_anual": 0.10}}
    assert portfolio.budget_for(pf, dt.date(2027, 6, 1)) == 5_000_000
    assert round(portfolio.budget_for(pf, dt.date(2027, 12, 2))) == 5_500_000
    assert round(portfolio.budget_for(pf, dt.date(2029, 12, 2))) == 6_655_000      # compuesto: 5M × 1.1³


def test_budget_indexed_to_inflation(tmp_path, monkeypatch):
    pf = {"aporte": {"base_cop": 5_000_000, "indexar_inflacion": True, "adicional_real_pct": 0.03}}
    g = portfolio.growth(pf)
    import json
    infl = json.loads((Path(portfolio.__file__).with_name("rates.json")).read_text())["inflacion_anual"] / 100
    assert abs(g - (infl + 0.03)) < 1e-12
    assert portfolio.growth({"aporte": {"base_cop": 5_000_000, "incremento_anual_cop": 500_000}}) == 0.1     # compatibilidad con el monto fijo antiguo


def test_refresh_flags_stale_items():
    import datetime as dt
    import refresh
    far = dt.date.today() + dt.timedelta(days=400)
    items = [x["item"] for x in refresh.stale(far)]
    assert "tasas_colombia" in items and "cape_sp500" in items
    assert refresh.stale(dt.date.fromisoformat("2026-11-30")) == [] or all(x["dias"] > x["ttl"] for x in refresh.stale(dt.date.fromisoformat("2026-11-30")))
def test_rebalance_bands_and_gap():
    import rebalance
    A = {"cur": {"a": 70.0, "b": 30.0}, "targets": {"a": 0.5, "b": 0.5}, "total_now": 100.0, "budget": 20.0, "monthly": 10.0}
    rows = {r["clase"]: r for r in rebalance.drift(A, {})}
    assert rows["a"]["fuera"] and rows["b"]["fuera"]
    assert abs(rows["a"]["desvio"] - 0.2) < 1e-9
    assert rows["b"]["gap"] > 0 > rows["a"]["gap"]          # falta b, sobra a
    ok = rebalance.drift({**A, "cur": {"a": 52.0, "b": 48.0}}, {})
    assert not any(r["fuera"] for r in ok)
def test_performance_dietz_removes_contributions(tmp_path, monkeypatch):
    import performance
    h = pd.DataFrame({"fecha": pd.to_datetime(["2026-01-01", "2026-04-01"]), "total_cop": [100.0, 120.0]})
    monkeypatch.setattr(performance, "_flows", lambda a, b: [(pd.Timestamp("2026-02-15"), 10.0)])
    d = performance.dietz(h)
    assert 0.09 < d["r"] < 0.11                     # 10 de ganancia sobre ≈100 de base, no 20%
    assert d["anual"] is not None
    assert performance.dietz(h.iloc[:1]) is None
def test_entities_alert_over_cap():
    import entities
    A = {"fx": 4000.0, "cur": {"cripto": 0}}
    pf = {"cesantias": {"value": 0}, "bolsillos": {"value": 0}, "colombia_cop": {"value": 0}, "holdings_usd": {},
          "cdt_existente": {"valor_cop": 60_000_000, "entidad": "X"}, "prestamos": {"valor_cop": 50_000_000}, "inmuebles": {"valor_cop": 0}}
    msgs = entities.alerts(A, pf, 200_000_000)
    assert any("Fogafín" in m for m in msgs)
    assert any("Préstamos" in m for m in msgs)
def test_tareas_due_and_done(tmp_path, monkeypatch):
    import datetime as dt, tareas
    monkeypatch.setattr(tareas, "F", tmp_path / "t.json")
    tareas.load()
    today = dt.date.today()
    assert any(k == "aporte_mensual" for k, _, _ in tareas.due(today))          # nunca hecha: vence ya
    tareas.done("aporte_mensual", today)
    assert not any(k == "aporte_mensual" for k, _, _ in tareas.due(today, within=3))
    assert any(k == "aporte_mensual" for k, _, _ in tareas.due(today + dt.timedelta(days=29), within=3))
    assert "desconocida" in tareas.done("nada")
def test_estado_mute(tmp_path, monkeypatch):
    import estado
    monkeypatch.setattr(estado, "F", tmp_path / "e.json")
    msg = "⚠️ Préstamos: 30% del patrimonio"
    assert estado.filter_alerts([msg]) == [msg]
    estado.mute(estado.key_of(msg), 30)
    assert estado.filter_alerts([msg]) == []
def test_fifo_lots(tmp_path, monkeypatch):
    import lotes
    df = pd.DataFrame([["2026-01-01", "compra", "X", 10, 1, 10, 4000, 40000, ""], ["2026-02-01", "compra", "X", 10, 2, 20, 4000, 80000, ""],
                       ["2026-03-01", "venta", "X", 15, 3, 45, 4000, 180000, ""]], columns=ledger.COLS)
    monkeypatch.setattr(ledger, "_read", lambda: df)
    L = lotes.fifo()["X"]
    assert len(L) == 1 and abs(L[0]["units"] - 5) < 1e-9 and abs(L[0]["cost_usd"] - 10) < 1e-9     # el lote viejo se vendió primero
def test_backup_keeps_last_8(tmp_path, monkeypatch):
    import backup
    monkeypatch.setattr(backup, "DIR", tmp_path)
    (tmp_path / "portfolio.json").write_text("{}")
    for i in range(10):
        (tmp_path / "backups" / f"2026-01-{i + 1:02d}").mkdir(parents=True)
    msg = backup.run()
    assert "1 archivos" in msg and len([p for p in (tmp_path / "backups").iterdir()]) == 8
def test_crash_math():
    import analisis_extra as ax
    A = {"cur": {"cripto": 100.0, "renta_fija_cop": 100.0}, "monthly": 10.0}
    out = ax.crash(A, {})
    assert "30%" in out[1] and "6 aportes" in out[1]      # −60% de 100 = 60 de pérdida sobre 200 → 30%; 60/10 = 6 aportes
