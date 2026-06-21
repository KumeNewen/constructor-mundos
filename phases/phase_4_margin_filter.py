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
logger = setup_logger("phase_4_margin")


def open_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    if lines[0].lower().startswith("sep="):
        lines = lines[1:]

    delimiter = ";" if lines[0].count(";") > lines[0].count(",") else ","

    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter


def find_col(headers, name):
    for i, h in enumerate(headers):
        if h and name.lower() in h.lower():
            return i
    return None


def to_float(v):
    try:
        return float(v.replace(",", "."))
    except:
        return None


def format_price(p):
    return f"{p:.2f}".replace(".", ",")


def get_ratio(price):
    if price < 10:
        return 1.45
    elif price < 25:
        return 1.42
    elif price < 60:
        return 1.38
    elif price < 120:
        return 1.34
    else:
        return 1.30


def main():
    logger.info("🚀 INICIO FASE 4 (MARGEN ESTIMADO)")

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    rows, delimiter = open_csv(input_csv)

    headers = rows[0]

    price_col = find_col(headers, "precio normal")
    if price_col is None:
        price_col = find_col(headers, "regular price")

    if price_col is None:
        logger.error("No se encontró columna de precio")
        return

    insert_pos = price_col + 1

    headers.insert(insert_pos, "coste_estimado")
    headers.insert(insert_pos + 1, "margen_estimado")
    headers.insert(insert_pos + 2, "margen_pct")
    headers.insert(insert_pos + 3, "ratio_coste")

    productos_procesados = 0

    for i in range(1, len(rows)):
        row = rows[i]

        if len(row) <= price_col:
            row.insert(insert_pos, "")
            row.insert(insert_pos + 1, "")
            row.insert(insert_pos + 2, "")
            row.insert(insert_pos + 3, "")
            continue

        pvp = to_float(row[price_col])

        if pvp is None:
            row.insert(insert_pos, "")
            row.insert(insert_pos + 1, "")
            row.insert(insert_pos + 2, "")
            row.insert(insert_pos + 3, "")
            continue

        ratio = get_ratio(pvp)
        coste = pvp / ratio
        precio_final = pvp
        margen = precio_final - coste

        if precio_final > 0:
            margen_pct = (margen / precio_final) * 100
        else:
            margen_pct = 0

        row.insert(insert_pos, format_price(coste))
        row.insert(insert_pos + 1, format_price(margen))
        row.insert(insert_pos + 2, format_price(margen_pct))
        row.insert(insert_pos + 3, format_price(ratio))
        productos_procesados += 1

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=delimiter)
        writer.writerows(rows)

    logger.info(f"✅ FASE 4 COMPLETADA - Productos procesados: {productos_procesados}")
    logger.info(f"📁 Salida: {output_csv}")


if __name__ == "__main__":
    main()