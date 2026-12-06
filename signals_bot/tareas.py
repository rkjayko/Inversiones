"""Lista de tareas con vencimiento (tareas.json): el resumen muestra solo las vencidas o próximas, sin buscar nada en la web."""
import datetime as dt
import json
from pathlib import Path
F = Path(__file__).with_name("tareas.json")
DEFAULT = {
    "aporte_mensual": {"texto": "Hacer el aporte del mes y registrarlo (--aporte / --compra)", "cada_dias": 30, "ultima": None},
    "tramo_usdc": {"texto": "Desplegar el siguiente tramo de USDC (y actualizar usdc.usd y tramos_hechos)", "cada_dias": 30, "ultima": None, "hasta_tramos": 3},
    "foto_html": {"texto": "Correr --html para guardar la foto del patrimonio", "cada_dias": 7, "ultima": None},
    "backup": {"texto": "Copia de seguridad de tus datos (--backup)", "cada_dias": 7, "ultima": None},
    "revisar_contrapartes": {"texto": "Revisar concentración por entidad (--contrapartes)", "cada_dias": 30, "ultima": None},
    "revision_anual": {"texto": "Revisión anual (--anual)", "cada_dias": 365, "ultima": None},
}
def load() -> dict:
    if not F.exists():
        today = dt.date.today().isoformat()      # las tareas periódicas arrancan "al día"; aporte y tramo USDC vencen de inmediato
        init = {k: {**v, "ultima": today if k in ("foto_html", "backup", "revisar_contrapartes", "revision_anual") else None} for k, v in DEFAULT.items()}
        F.write_text(json.dumps(init, indent=1, ensure_ascii=False))
    return json.loads(F.read_text())
def due(today: dt.date | None = None, within: int = 3, pf: dict | None = None) -> list[tuple[str, str, int]]:
    """[(id, texto, días de atraso; negativo = faltan)] de las tareas vencidas o que vencen en `within` días."""
    today = today or dt.date.today()
    out = []
    for k, t in load().items():
        if k == "tramo_usdc" and pf and pf.get("usdc", {}).get("tramos_hechos", 0) >= t.get("hasta_tramos", 3):
            continue
        last = t.get("ultima")
        late = (today - (dt.date.fromisoformat(last) + dt.timedelta(days=t["cada_dias"]))).days if last else 0
        if late >= -within:
            out.append((k, t["texto"], late))
    return sorted(out, key=lambda x: -x[2])
def done(task_id: str, today: dt.date | None = None) -> str:
    t = load()
    if task_id not in t:
        return f"Tarea desconocida: {task_id}. Opciones: {', '.join(t)}"
    t[task_id]["ultima"] = (today or dt.date.today()).isoformat()
    F.write_text(json.dumps(t, indent=1, ensure_ascii=False))
    return f"Tarea hecha: {task_id}"
def mark_quiet(task_id: str) -> None:
    load(); done(task_id)
def lines(pf: dict | None = None, within: int = 3) -> list[str]:
    d = due(within=within, pf=pf)
    return [f"Tareas ({len(d)}): " + "; ".join(f"{k} ({'vencida ' + str(l) + 'd' if l > 0 else 'hoy' if l == 0 else 'en ' + str(-l) + 'd'})" for k, _, l in d)] if d else []
