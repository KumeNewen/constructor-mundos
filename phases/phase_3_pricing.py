import csv
import sys
import re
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
logger = setup_logger("phase_3_pricing")


def open_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    if lines and lines[0].lower().startswith("sep="):
        lines = lines[1:]

    delimiter = ";" if lines and lines[0].count(";") > lines[0].count(",") else ","

    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter


def find_price_column(headers):
    # 1. coincidencia EXACTA
    for i, h in enumerate(headers):
        if h and h.strip().lower() == "precio normal":
            return i

    # 2. fallback controlado
    for i, h in enumerate(headers):
        if h:
            h_low = h.lower()
            if "precio normal" in h_low:
                return i

    return None


def clean_price(value):
    if value is None:
        return None

    v = str(value)

    v = v.replace("€", "")
    v = v.replace("\xa0", "")
    v = v.replace(" ", "")
    v = v.replace("\n", "")
    v = v.replace("\r", "")
    v = v.strip()

    v = re.sub(r"[^\d,\.]", "", v)

    if not v:
        return None

    if "," in v:
        v = v.replace(",", ".")
    elif v.count(".") > 1:
        v = v.replace(".", "")

    try:
        return float(v)
    except:
        return None


def format_price(p):
    return f"{p:.2f}".replace(".", ",")


def main():
    logger.info("🚀 INICIO FASE 3 (PRICING)")

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    # Asegurar que el directorio de salida existe
    Path(output_csv).parent.mkdir(parents=True, exist_ok=True)

    rows, delimiter = open_csv(input_csv)

    if not rows or len(rows) < 2:
        logger.error("CSV vacío o inválido")
        sys.exit(1)

    headers = rows[0]
    price_col = find_price_column(headers)

    if price_col is None:
        logger.error("Columna 'Precio normal' no encontrada")
        sys.exit(1)

    total_actualizados = 0

    for i in range(1, len(rows)):
        row = rows[i]

        if len(row) <= price_col:
            continue

        pvp = clean_price(row[price_col])

        if pvp is None:
            continue

        # Aplicar factor según tramo
        if pvp < 25:
            factor = 0.83
        elif pvp < 60:
            factor = 0.83
        elif pvp < 120:
            factor = 0.83
        elif pvp < 200:
            factor = 0.90
        else:
            factor = 0.92

        final = pvp * factor
        final = int(final) + 0.99

        row[price_col] = format_price(final)
        total_actualizados += 1

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=delimiter)
        writer.writerows(rows)

    logger.info(f"✅ FASE 3 COMPLETADA - Precios actualizados: {total_actualizados}")
    logger.info(f"📁 Salida: {output_csv}")


if __name__ == "__main__":
    main()