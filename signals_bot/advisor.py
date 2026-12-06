"""Asesor del aporte mensual: compara tu portafolio actual con tus porcentajes objetivo y reparte el aporte.
Usa el cambio a dólar, las tasas de renta fija en Colombia y los costos que configuraste en portfolio.json."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import analysis
import config

CLASS_OF = {"VOO": "acciones_eeuu", "QQQ": "acciones_eeuu", "ICOLCAP.CL": "colombia_acciones",
            "ECOPETROL.CL": "colombia_acciones", "GEB.CL": "colombia_acciones", "ISA.CL": "colombia_acciones",
            "GLD": "diversificadores", "VXUS": "diversificadores", "SCHD": "diversificadores", "VWO": "diversificadores"}
for c in config.CRYPTO:
    CLASS_OF[c] = "cripto"
NAMES = {"cripto": "Cripto", "acciones_eeuu": "Acciones/ETF EE.UU. (S&P 500)", "colombia_acciones": "Bolsa Colombia (Bancolombia pref., Sura y más)",
         "diversificadores": "Diversificadores (oro, internacional, dividendos)", "renta_fija_cop": "Renta fija en pesos (CDT/TES/cuenta)",
         "sin_clasificar": "Colombia sin clasificar", "liquidez": "Bolsillo (acumulando para comprar)"}
USD_CLASSES = {"cripto", "acciones_eeuu", "diversificadores"}
RATES = Path(__file__).with_name("rates.json")


def rates() -> dict:
    return json.loads(RATES.read_text())


def real(r: float, infl: float) -> float:
    return ((1 + r / 100) / (1 + infl / 100) - 1) * 100


def fx_fraction(pf: dict, usd_cop: float) -> float:
    """Costo de cambiar pesos a dólares como fracción del monto. Con costo fijo (COP por cambio) se divide entre lo que se cambia."""
    cs = pf.get("costos", {})
    if "cambio_cop_fijo" in cs:
        return cs["cambio_cop_fijo"] / usd_cop if usd_cop > 0 else 0.0
    return cs.get("cambio_cop_usd_pct", 0.8) / 100


def current(pf: dict, fx: float) -> tuple[dict, dict, list[str]]:
    """Valor actual en COP por clase y por activo. Devuelve (por_clase, por_activo, avisos)."""
    by_class, by_asset, warns = {}, {}, []
    for sym, h in pf["holdings_usd"].items():
        v = h.get("value_usd")
        if v is None:
            warns.append(f"Falta el valor de {sym} en portfolio.json: el cálculo asume 0.")
            v = 0
        by_asset[sym] = v * fx
        c = CLASS_OF.get(sym, "acciones_eeuu")
        by_class[c] = by_class.get(c, 0) + v * fx
    col = pf["colombia_cop"]
    k = col.get("class", "sin_clasificar")
    by_class[k] = by_class.get(k, 0) + col["value"]
    if k == "sin_clasificar":
        warns.append("Tus COP 15M en Colombia están 'sin clasificar': dime qué son.")
    cdt0 = pf.get("cdt_existente")
    if cdt0 and cdt0.get("contar_en_asignacion"):
        by_class["renta_fija_cop"] = by_class.get("renta_fija_cop", 0) + cdt0["valor_cop"]
        by_asset["cdt_existente"] = cdt0["valor_cop"]
    ces = pf.get("cesantias")
    if ces and ces.get("contar_como_renta_fija"):
        by_class["renta_fija_cop"] = by_class.get("renta_fija_cop", 0) + ces["value"] * (1 - ces.get("renta_variable_pct", 0.0))
        eq = ces["value"] * ces.get("renta_variable_pct", 0.0)
        by_class["colombia_acciones"] = by_class.get("colombia_acciones", 0) + eq * 0.5      # mitad acciones locales
        by_class["acciones_eeuu"] = by_class.get("acciones_eeuu", 0) + eq * 0.5              # mitad internacionales
        if "por confirmar" in ces.get("portafolio", ""):
            warns.append("Cesantías Porvenir: dime si es el portafolio de corto o de largo plazo (el de largo plazo tiene una parte en acciones).")
    if col.get("composicion_supuesta"):
        warns.append("La proporción entre Bancolombia preferencial y Grupo Sura es un supuesto (50/50): dime cuánto tienes en cada una.")
    return by_class, by_asset, warns


def correlation(symbols: list[str]) -> tuple[float | None, list[str]]:
    rets = {}
    for s in symbols:
        df = analysis.download(s)
        if df is not None:
            rets[s] = df["Close"].squeeze().pct_change().tail(250)
    if len(rets) < 2:
        return None, []
    cm = pd.DataFrame(rets).dropna().corr()
    vals = cm.values[np.triu_indices(len(cm), 1)]
    hi = [f"{a}-{b} {cm.loc[a, b]:.2f}" for i, a in enumerate(cm.index) for b in cm.index[i + 1:] if cm.loc[a, b] > 0.7]
    return float(vals.mean()), hi


def climate(sigs: dict, fed: dict) -> tuple[str, list[str], int]:
    pts, why = 0, []
    for sym, label in [("VOO", "S&P 500"), ("ICOLCAP.CL", "COLCAP"), ("BTC-USD", "Bitcoin")]:
        s = sigs.get(sym)
        if s:
            pts += 1 if s.state else -1
            why.append(f"{'✅' if s.state else '❌'} {label} {'en tendencia alcista' if s.state else 'en tendencia bajista'}")
    g = fed.get("gap")
    if g is not None:
        pts += -1 if g > .25 else 1 if g < -.25 else 0
        why.append(f"{'❌' if g > .25 else '✅' if g < -.25 else 'ℹ️'} Fed {'restrictiva' if g > .25 else 'flexible' if g < -.25 else 'neutral'}")
    label = "DESFAVORABLE" if pts <= -2 else "FAVORABLE" if pts >= 2 else "MIXTO"
    return label, why, pts


def pick_one(c: str, pf: dict, model: dict | None, by_asset: dict, total_after: float) -> str | None:
    """Una sola posición específica por clase (regla del usuario): la que más falta frente al modelo; en bolsa colombiana, la mejor del filtro con liquidez suficiente."""
    members = list(pf["class_split"].get(c, {}))
    if len(members) <= 1:
        return members[0] if members else None
    if c == "colombia_acciones":
        try:
            import report
            df = report.colombia_screen_cached()
            df = df[df.sym.isin([m for m in members if m != "ICOLCAP.CL"]) & (df.liq_mcop >= 1000)].sort_values(["puntaje", "liq_mcop"], ascending=False)
            if len(df):
                return str(df.iloc[0].sym)
        except Exception:
            pass
        return "ICOLCAP.CL"
    if model:
        w = dict(zip(model["names"], model["robust"]))
        gaps = {k: w.get(k, 0) * total_after - by_asset.get(k, 0) for k in members}
        return max(gaps, key=gaps.get)
    return members[0]


def advisor_is_usd(sym: str) -> bool:
    return CLASS_OF.get(sym, "acciones_eeuu") in USD_CLASSES and not sym.startswith(("cdt", "cuenta"))


def _distribute(alloc: dict, pf: dict, fx: float, cc: float) -> tuple[dict, list[str], dict]:
    """Reparte cada clase en activos y aplica la regla de mínimo por compra (portfolio.json > min_order_cop, hoy COP 2,000,000):
    una compra pequeña se suma a otra del mismo grupo (dólares o pesos) que sí supere el mínimo; si no hay dónde sumarla, se acumula en el CDT."""
    minimo = pf.get("min_order_cop", 2_000_000)
    per_asset, notes = {}, []
    for c, v in alloc.items():
        if v < 1000:
            continue
        for k, w in pf["class_split"].get(c, {}).items():
            per_asset[k] = per_asset.get(k, 0) + v * w / 100

    pre = dict(per_asset)

    def group(k):
        if k.startswith(("cdt", "cuenta", "bolsillo")):
            return "rf"
        return "usd" if CLASS_OF.get(k) in USD_CLASSES else "cop"
    moved, deferred = [], []
    for _ in range(10):
        small = sorted([k for k, v in per_asset.items() if group(k) != "rf" and v < minimo], key=lambda k: per_asset[k])
        if not small:
            break
        k = small[0]
        same = [j for j, v in per_asset.items() if j != k and group(j) == group(k) and v >= minimo]
        if not same:
            # junta las compras pequeñas del mismo grupo; si juntas llegan al mínimo, se compra una sola posición
            peers = [j for j in per_asset if j != k and group(j) == group(k)]
            total = per_asset[k] + sum(per_asset[j] for j in peers)
            if peers and total >= minimo:
                target = max(peers + [k], key=lambda j: per_asset[j])
                for j in peers + [k]:
                    if j != target:
                        per_asset[target] += per_asset.pop(j); moved.append((j, target))
                continue
            moved.append((k, "bolsillo")); per_asset["bolsillo"] = per_asset.get("bolsillo", 0) + per_asset.pop(k); deferred.append(k)
        else:
            sink = max(same, key=lambda j: per_asset[j])
            if group(k) == "usd" and "VOO" in same:
                sink = "VOO"
            per_asset[sink] += per_asset.pop(k); moved.append((k, sink))
    if moved:
        notes.append(f"Regla de mínimo (COP {minimo:,.0f} por posición, por las comisiones de entrada y salida): " +
                     "; ".join((f"{k} se suma a {t}" if t != "bolsillo" else f"COP {pre.get(k, 0):,.0f} de {k} se quedan en tu bolsillo (no en el CDT, que es a un año cerrado) hasta juntar el mínimo") for k, t in moved) + ".")
    per_asset_deferred = {k: pre.get(k, 0) for k in deferred}
    notes_extra = per_asset_deferred
    return per_asset, notes, notes_extra


def plan(sigs: dict, pf: dict, fed: dict, usd: dict) -> dict:
    fx, rt = usd["rate"], rates()
    model = None
    if pf.get("modo_objetivos") == "valoracion":
        import allocation_model
        pf, model = allocation_model.apply(pf, rt)
    monthly = pf["monthly_budget_cop"]
    cur, by_asset, warns = current(pf, fx)
    total_now = sum(cur.values())
    usdc = pf.get("usdc")
    lit = pf.get("littio", {}).get("usd", 0)
    usdc_cop = (usdc["usd"] + lit) * fx if usdc else 0.0
    tranche = usdc_cop / max(usdc["tramos"] - usdc["tramos_hechos"], 1) if usdc else 0.0
    budget = monthly + tranche                                         # lo que se invierte este mes
    total_after = total_now + monthly + usdc_cop                       # portafolio una vez desplegado todo el USDC
    targets = pf["targets"]
    pf = json.loads(json.dumps(pf))
    picks = {}
    for c in ("acciones_eeuu", "diversificadores", "colombia_acciones"):
        k = pick_one(c, pf, model, by_asset, total_after)
        if k:
            pf["class_split"][c] = {k: 100}; picks[c] = k
    clim, clim_why, pts = climate(sigs, fed)

    gaps = {c: max(0.0, t * total_after - cur.get(c, 0)) for c, t in targets.items()}
    notes = []
    if pf.get("crypto_plan", {}).get("anadir_cripto") is False:
        gaps["cripto"] = 0
        notes.append("Cripto: no se añade este mes (tu plan: mantener sin añadir).")
    s = sum(gaps.values())
    alloc = {c: (g * budget / s if s > budget else g) for c, g in gaps.items()}
    alloc["renta_fija_cop"] = alloc.get("renta_fija_cop", 0) + max(0, budget - sum(alloc.values()))
    notes.append(f"Clima de mercado {clim} (informativo): en las pruebas, filtrar los aportes por clima no mejoró el rendimiento, así que el reparto no se ajusta por él.")

    usd_alloc = sum(v for c, v in alloc.items() if c in USD_CLASSES and v >= 1000)
    cc = fx_fraction(pf, usd_alloc)
    per_asset, n2, deferred = _distribute(alloc, pf, fx, cc)
    notes += n2
    # visión del dólar: si, con ella, un activo en dólares no supera al CDT, ese monto va al CDT
    import fx as fxmod
    if model is None and fxmod.view(pf).get("vision", "neutral") != "neutral":   # con el modelo de valoración ya se decide por retorno esperado y riesgo
        for k in [k for k in list(per_asset) if advisor_is_usd(k) and sigs.get(k)]:
            if fxmod.beats_cdt(k, sigs[k], pf, rt) is False:
                per_asset["cdt_360"] = per_asset.get("cdt_360", 0) + per_asset.pop(k)
                notes.append(f"Con tu visión del dólar, {k} no supera al CDT: su monto va al CDT a 360 días.")
    # totales por clase tras el ajuste
    class_tot = {}
    for k, v in per_asset.items():
        c = "liquidez" if k.startswith("bolsillo") else "renta_fija_cop" if k in rt or k.startswith(("cdt", "cuenta")) else CLASS_OF.get(k, "acciones_eeuu")
        class_tot[c] = class_tot.get(c, 0) + v
    usd_cop = sum(v for c, v in class_tot.items() if c in USD_CLASSES)
    usd_net = usd_cop / fx * (1 - cc)
    lines = []
    for c, v in sorted(class_tot.items(), key=lambda kv: -kv[1]):
        parts = []
        for k, share in per_asset.items():
            kc = "liquidez" if k.startswith("bolsillo") else "renta_fija_cop" if (k in rt or k.startswith(("cdt", "cuenta"))) else CLASS_OF.get(k, "acciones_eeuu")
            if kc != c:
                continue
            if c in USD_CLASSES:
                parts.append(f"{k}: COP {share:,.0f} (≈ US${share / fx * (1 - cc):,.2f})")
            elif c == "liquidez":
                parts.append(f"bolsillo: COP {share:,.0f} acumulando para " + ", ".join(deferred) + f" (se compra al juntar COP {pf.get('min_order_cop', 2_000_000):,.0f})")
            elif c == "renta_fija_cop":
                parts.append(f"{k.replace('_', ' ')}: COP {share:,.0f} ({rt.get(k, rt.get('cuenta_remunerada'))}% E.A.)")
            else:
                parts.append(f"{k}: COP {share:,.0f}")
        lines.append((c, v, parts))
    pct = usd.get("pct")
    fxnote = ""
    if pct is not None:
        fxnote = ("Dólar caro frente al último año: divide la compra en dos mitades, una ahora y otra en 2 semanas." if pct > .8 else
                  "Dólar barato frente al último año: buen mes para convertir todo de una vez." if pct < .2 else
                  "Dólar en rango medio: convierte todo de una vez.")
    cripto_now = cur.get("cripto", 0)
    t = targets.get("cripto", 0) or 1
    cripto_now = cur.get("cripto", 0)
    return {"alloc": alloc, "lines": lines, "notes": notes, "warns": warns, "cur": cur, "total_now": total_now, "total_after": total_after,
            "climate": clim, "climate_why": clim_why, "usd_cop": usd_cop, "usd_net": usd_net, "fxnote": fxnote,
            "crypto_over": cripto_now - t * total_after, "crypto_over_months": max(0.0, (cripto_now / t - total_now - usdc_cop) / monthly) if monthly else 0.0,
            "monthly": monthly, "tranche": tranche, "usdc_cop": usdc_cop,
            "by_asset": by_asset, "rt": rt, "budget": budget, "fx": fx, "fx_cost_cop": usd_cop * cc, "per_asset": per_asset, "model": model, "targets": targets, "picks": picks, "deferred": deferred}
