import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

METRICS_DIR = Path(__file__).resolve().parent / "metrics"
METRICS_DIR.mkdir(exist_ok=True)

HISTORY_FILE = METRICS_DIR / "history.json"


def load_history() -> Dict[str, Any]:
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"runs": []}


def save_history(history: Dict[str, Any]):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def add_run_metrics(metrics: Dict[str, Any]):
    """
    Añade una nueva ejecución al historial con timestamp.
    """
    history = load_history()

    # Añadir timestamp y fecha legible
    metrics["timestamp"] = time.time()
    metrics["fecha"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    history["runs"].append(metrics)

    # Limitar historial a las últimas 100 ejecuciones (opcional)
    if len(history["runs"]) > 100:
        history["runs"] = history["runs"][-100:]

    save_history(history)


def get_summary() -> Dict[str, Any]:
    """
    Devuelve un resumen agregado de todas las ejecuciones.
    """
    history = load_history()
    runs = history.get("runs", [])

    if not runs:
        return {"total_runs": 0}

    total_productos = sum(r.get("productos_procesados", 0) for r in runs)
    total_packs = sum(r.get("packs_generados", 0) for r in runs)
    total_imagenes = sum(r.get("imagenes_subidas", 0) for r in runs)
    total_errores = sum(r.get("errores", 0) for r in runs)

    return {
        "total_runs": len(runs),
        "total_productos": total_productos,
        "total_packs": total_packs,
        "total_imagenes": total_imagenes,
        "total_errores": total_errores,
        "ultima_ejecucion": runs[-1].get("fecha", "N/A"),
        "promedio_productos": total_productos // len(runs) if runs else 0,
    }