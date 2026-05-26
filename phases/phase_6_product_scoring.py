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


def to_float(v):

    try:
        return float(v.replace(",", "."))
    except:
        return 0


def format_num(v):
    return f"{v:.2f}".replace(".", ",")


def score_margin(m):

    if m >= 12:
        return 40
    elif m >= 8:
        return 30
    elif m >= 5:
        return 20
    elif m >= 3:
        return 10
    else:
        return 0


def score_margin_pct(p):

    if p >= 35:
        return 30
    elif p >= 25:
        return 20
    elif p >= 15:
        return 10
    else:
        return 0


def score_price(p):

    if p < 10:
        return 5
    elif p < 25:
        return 10
    elif p < 60:
        return 15
    elif p < 120:
        return 10
    else:
        return 5


def main():

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    rows, delimiter, sep_line = open_csv(input_csv)

    headers = rows[0]

    margen_col = find_col(headers, "margen_estimado")
    pct_col = find_col(headers, "margen_pct")
    price_col = find_col(headers, "precio normal")

    if price_col is None:
        price_col = find_col(headers, "regular price")

    if price_col is None:
        print("No se encontró columna de precio")
        return

    headers.append("product_score")

    for i in range(1, len(rows)):

        row = rows[i]

        margen = to_float(row[margen_col])
        pct = to_float(row[pct_col])
        price = to_float(row[price_col])

        score = 0

        score += score_margin(margen)
        score += score_margin_pct(pct)
        score += score_price(price)

        row.append(format_num(score))

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:

        if sep_line:
            f.write(sep_line)

        writer = csv.writer(f, delimiter=delimiter)
        writer.writerows(rows)

    print("OK scoring terminado")


if __name__ == "__main__":
    main()