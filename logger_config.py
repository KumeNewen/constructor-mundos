import logging
import sys
from pathlib import Path

# Crear carpeta logs si no existe
LOG_DIR = Path(__file__).resolve().parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

# Configuración del logger
LOG_FILE = LOG_DIR / "pipeline.log"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

def setup_logger(name: str = "kume") -> logging.Logger:
    """Configura y devuelve un logger con salida a consola y archivo."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    # Evitar duplicados si ya tiene handlers
    if logger.handlers:
        return logger

    # Handler para archivo (rotación opcional: puedes añadir RotatingFileHandler después)
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_format = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
    file_handler.setFormatter(file_format)

    # Handler para consola
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_format = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
    console_handler.setFormatter(console_format)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger