"""Control de qué datos necesitan una búsqueda web (cuestan tokens) y cuáles siguen vigentes."""
import datetime as dt
import json
from pathlib import Path

F = Path(__file__).with_name("refresh.json")


def stale(today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    cfg = json.loads(F.read_text())["items"]
    out = []
    for k, v in cfg.items():
        age = (today - dt.date.fromisoformat(v["fecha"])).days
        if age <= v["ttl"]:
            continue
        if "solo_si_evento_en_dias" in v:
            import events
            if not events.upcoming(v["solo_si_evento_en_dias"]):
                continue
        out.append({"item": k, "dias": age, **v})
    return out


def mark(items: list[str], today: dt.date | None = None) -> None:
    today = today or dt.date.today()
    cfg = json.loads(F.read_text())
    for k in items:
        if k in cfg["items"]:
            cfg["items"][k]["fecha"] = today.isoformat()
    F.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))


def lines() -> list[str]:
    s = stale()
    if not s:
        return ["Pendientes web: ninguno (todo vigente; no busques nada)."]
    out = ["Pendientes web (solo estos; después ejecuta main.py --hecho item1,item2):"]
    for x in s:
        out.append(f"  - {x['item']} ({x['dias']} días): buscar «{x['buscar']}» → actualizar {x['archivo']} [{x['campos']}]")
    return out
