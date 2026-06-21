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
logger = setup_logger("phase_5_duplicate")


def open_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    sep_line = None
    if lines[0].lower().startswith("sep="):
        sep_line = lines[0]
        lines = lines[1:]

    delimiter = ";" if lines[0].count(";") > lines[0].count(",") else ","

    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter, sep_line


def find_col(headers, name):
    for i, h in enumerate(headers):
        if h and name.lower() in h.lower():
            return i
    return None


def main():
    logger.info("🚀 INICIO FASE 5 (ELIMINACIÓN DE DUPLICADOS)")

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    rows, delimiter, sep_line = open_csv(input_csv)

    headers = rows[0]

    sku_col = find_col(headers, "sku")
    name_col = find_col(headers, "name")

    seen = set()
    clean_rows = [headers]

    duplicados_eliminados = 0

    for i in range(1, len(rows)):
        row = rows[i]

        key = None

        if sku_col is not None and row[sku_col].strip():
            key = "SKU_" + row[sku_col].strip().lower()
        elif name_col is not None:
            key = "NAME_" + row[name_col].strip().lower()

        if key is None:
            clean_rows.append(row)
            continue

        if key in seen:
            duplicados_eliminados += 1
            continue

        seen.add(key)
        clean_rows.append(row)

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        if sep_line:
            f.write(sep_line)

        writer = csv.writer(f, delimiter=delimiter)
        writer.writerows(clean_rows)

    logger.info(f"✅ FASE 5 COMPLETADA")
    logger.info(f"   - Filas originales: {len(rows)}")
    logger.info(f"   - Filas limpias: {len(clean_rows)}")
    logger.info(f"   - Duplicados eliminados: {duplicados_eliminados}")
    logger.info(f"📁 Salida: {output_csv}")


if __name__ == "__main__":
    main()