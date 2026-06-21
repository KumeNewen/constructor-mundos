import csv
import sys
from pathlib import Path

# =========================================================
# 🔥 IMPORTACIÓN DE LOGGER_CONFIG
# =========================================================
RAIZ_PROYECTO = Path(__file__).resolve().parents[1]
if str(RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROYECTO))

try:
    from logger_config import setup_logger
except ImportError as e:
    print(f"❌ Error importando logger_config. Ruta buscada: {RAIZ_PROYECTO}")
    sys.exit(1)

# =========================
# LOGGER
# =========================
logger = setup_logger("phase_7_catalog_filter")


def open_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    sep_line = None
    if lines and lines[0].lower().startswith("sep="):
        sep_line = lines[0]
        lines = lines[1:]

    delimiter = ";" if lines and lines[0].count(";") > lines[0].count(",") else ","

    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter, sep_line


def normalize(s):
    return s.strip().lower().replace(" ", "_")


def find_col(headers, name):
    name = normalize(name)

    for i, h in enumerate(headers):
        if normalize(h) == name:
            return i

    return None


def to_float(v):
    try:
        return float(v.replace(",", "."))
    except:
        return None


def main():
    logger.info("🚀 INICIO FASE 7 (FILTRO DE CATÁLOGO POR SCORE)")

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    rows, delimiter, sep_line = open_csv(input_csv)

    if not rows:
        logger.error("CSV vacío")
        return

    headers = rows[0]
    score_col = find_col(headers, "product_score")

    if score_col is None:
        logger.error("No se encontró la columna 'product_score'")
        return

    clean_rows = [headers]

    originales = 0
    mantenidos = 0
    eliminados = 0

    for i in range(1, len(rows)):
        row = rows[i]

        if not row:
            continue

        originales += 1

        if len(row) <= score_col:
            eliminados += 1
            continue

        score = to_float(row[score_col])

        if score is None:
            eliminados += 1
            continue

        if score >= 20:
            clean_rows.append(row)
            mantenidos += 1
        else:
            eliminados += 1

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        if sep_line:
            f.write(sep_line)

        writer = csv.writer(f, delimiter=delimiter)
        writer.writerows(clean_rows)

    logger.info(f"✅ FASE 7 COMPLETADA")
    logger.info(f"   - Productos evaluados: {originales}")
    logger.info(f"   - Productos mantenidos (score >= 20): {mantenidos}")
    logger.info(f"   - Productos eliminados: {eliminados}")
    logger.info(f"📁 Salida: {output_csv}")


if __name__ == "__main__":
    main()