import csv
import sys
import re


def open_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    if lines and lines[0].lower().startswith("sep="):
        lines = lines[1:]

    delimiter = ";" if lines and lines[0].count(";") > lines[0].count(",") else ","

    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter


# 🔴 NUEVA FUNCIÓN CORRECTA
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

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    rows, delimiter = open_csv(input_csv)

    if not rows or len(rows) < 2:
        print("❌ CSV vacío o inválido")
        sys.exit()

    headers = rows[0]

    # 🔴 USO CORRECTO
    price_col = find_price_column(headers)

    if price_col is None:
        print("❌ columna precio no encontrada")
        sys.exit()

    total = 0

    for i in range(1, len(rows)):

        row = rows[i]

        if len(row) <= price_col:
            continue

        pvp = clean_price(row[price_col])

        if pvp is None:
            continue

        if pvp < 25:
            factor = 0.85
        elif pvp < 60:
            factor = 0.85
        elif pvp < 120:
            factor = 0.83
        elif pvp < 200:
            factor = 0.90
        else:
            factor = 0.92

        final = pvp * factor
        final = int(final) + 0.99

        row[price_col] = format_price(final)
        total += 1

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=delimiter)
        writer.writerows(rows)

    print(f"OK terminado - precios actualizados: {total}")


if __name__ == "__main__":
    main()