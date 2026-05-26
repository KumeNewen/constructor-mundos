import csv
import sys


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
    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    rows, delimiter, sep_line = open_csv(input_csv)

    if not rows:
        print("CSV vacío")
        return

    headers = rows[0]
    score_col = find_col(headers, "product_score")

    if score_col is None:
        print("No se encontró product_score")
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

    print("OK catalog filter terminado")
    print("productos evaluados:", originales)
    print("productos mantenidos:", mantenidos)
    print("productos eliminados:", eliminados)


if __name__ == "__main__":
    main()