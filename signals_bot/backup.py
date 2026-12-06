"""Copia de seguridad de tus datos (libro, portafolio, historiales y archivos de ajuste) en backups/AAAA-MM-DD/. Conserva las últimas 8."""
import datetime as dt
import shutil
from pathlib import Path
DIR = Path(__file__).parent
FILES = ["portfolio.json", "ledger.csv", "history.csv", "history_patrimonio.csv", "rates.json", "valuation.json", "fx_view.json",
         "sentiment.json", "events.json", "refresh.json", "tareas.json", "estado.json", "signals_log.csv", "PLAN.md"]
KEEP = 8
def run() -> str:
    dest = DIR / "backups" / dt.date.today().isoformat()
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in FILES:
        p = DIR / f
        if p.exists():
            shutil.copy2(p, dest / f); n += 1
    old = sorted(p for p in (DIR / "backups").iterdir() if p.is_dir())
    for p in old[:-KEEP]:
        shutil.rmtree(p)
    return f"Copia de seguridad: {n} archivos en {dest.relative_to(DIR)} (se conservan las últimas {KEEP}). Para restaurar, copia el archivo de vuelta a signals_bot/."
