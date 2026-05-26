import csv
import sys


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

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    rows, delimiter, sep_line = open_csv(input_csv)

    headers = rows[0]

    sku_col = find_col(headers, "sku")
    name_col = find_col(headers, "name")

    seen = set()
    clean_rows = [headers]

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
            continue

        seen.add(key)
        clean_rows.append(row)

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:

        if sep_line:
            f.write(sep_line)

        writer = csv.writer(f, delimiter=delimiter)
        writer.writerows(clean_rows)

    print("OK duplicate cleaner terminado")
    print("filas originales:", len(rows))
    print("filas limpias:", len(clean_rows))


if __name__ == "__main__":
    main()