import csv
import sys
import random
import time

def open_csv(path):

    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    sep_line = None
    if lines[0].lower().startswith("sep="):
        sep_line = lines[0]
        lines = lines[1:]

    counts = {
        "\t": lines[0].count("\t"),
        ";": lines[0].count(";"),
        ",": lines[0].count(",")
    }
    delimiter = max(counts, key=counts.get)

    reader = csv.DictReader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter, sep_line

from openai import OpenAI

# =========================
# CONFIG
# =========================
INPUT_FILE = sys.argv[1]
OUTPUT_FILE = sys.argv[2]

DELAY = 0.5

# 🔑 API
client = OpenAI(api_key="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")

# =========================
# IA FUNCTION
# =========================
def mejorar_producto(nombre, categoria, descripcion):

    prompt = f"""
Tienes este producto de ecommerce:

Nombre: {nombre}
Categoría: {categoria}
Descripción: {descripcion}

Mejora el SEO y la conversión SIN cambiar el producto.

Devuelve:
- Nombre optimizado (máx 60 caracteres)
- Descripción mejorada (persuasiva, clara)

NO cambiar:
- marca
- personaje
- tipo de producto

Formato:
NOMBRE:
DESCRIPCION:
"""

    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7
        )

        txt = response.choices[0].message.content

        if "DESCRIPCION:" not in txt:
            return None, None

        partes = txt.split("DESCRIPCION:")

        nuevo_nombre = partes[0].replace("NOMBRE:", "").strip()
        nueva_desc = partes[1].strip()

        return nuevo_nombre, nueva_desc

    except Exception as e:
        print(f"❌ ERROR IA: {e}")
        return None, None

# =========================
# MAIN
# =========================
def run():

    rows, delimiter, sep_line = open_csv(INPUT_FILE)
    fieldnames = list(rows[0].keys()) 

    print(f"📦 Filas leídas: {len(rows)}")

    new_rows = []

    for i, row in enumerate(rows, start=1):

        try:
            score = float(str(row.get("product_score", 0)).replace(",", "."))
        except:
            score = 0

        # 🔥 FILTRO
        if score >= 40 and random.random() < 0.3:

            print(f"✨ IA aplicada [{i}] {row.get('Nombre')}")

            nombre = row.get("Nombre", "")
            categoria = row.get("Categorías", "")
            descripcion = row.get("Descripción", "")

            nuevo_nombre, nueva_desc = mejorar_producto(nombre, categoria, descripcion)

            if nuevo_nombre and nueva_desc:
                row["Nombre"] = nuevo_nombre
                row["Descripción"] = nueva_desc

        new_rows.append(row)

        time.sleep(DELAY)

    # =========================
    # WRITE CSV EXACTO
    # =========================
    with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as f:

        if sep_line:
            f.write(sep_line)

        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(new_rows)

    print("🏁 FASE 6.5 COMPLETADA")


# =========================
if __name__ == "__main__":
    run()