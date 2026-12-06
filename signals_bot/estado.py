"""Estado liviano entre ejecuciones (estado.json): alertas silenciadas y foto de la última revisión semanal."""
import datetime as dt
import json
from pathlib import Path
F = Path(__file__).with_name("estado.json")
def load() -> dict:
    return json.loads(F.read_text()) if F.exists() else {"silenciadas": {}, "semana": {}}
def save(s: dict) -> None:
    F.write_text(json.dumps(s, indent=1, ensure_ascii=False))
def key_of(msg: str) -> str:
    """Clave estable de una alerta: el texto hasta los dos puntos (nombre de la entidad/regla)."""
    return msg.replace("⚠️", "").replace("⚠", "").strip().split(":")[0][:60]
def muted(key: str, today: dt.date | None = None) -> bool:
    until = load()["silenciadas"].get(key)
    return bool(until) and dt.date.fromisoformat(until) >= (today or dt.date.today())
def mute(key: str, days: int = 30) -> str:
    s = load()
    until = (dt.date.today() + dt.timedelta(days=days)).isoformat()
    s["silenciadas"][key] = until
    save(s)
    return f"Silenciada hasta {until}: {key}"
def filter_alerts(msgs: list[str]) -> list[str]:
    return [m for m in msgs if not muted(key_of(m))]
