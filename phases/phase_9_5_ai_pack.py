import csv
import sys
import time
from openai import OpenAI

# =========================
# CONFIG
# =========================
PACKS_FILE = sys.argv[1]
PRODUCTS_FILE = sys.argv[2]
OUTPUT_FILE = sys.argv[3]

DELAY = 0.5

client = OpenAI(api_key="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")

# =========================
# CSV READER
# =========================
def open_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    sep_line = None
    if lines and lines[0].lower().startswith("sep="):
        sep_line = lines[0]
        lines = lines[1:]

    delimiter = max(
        {"\t": lines[0].count("\t"), ";": lines[0].count(";"), ",": lines[0].count(",")},
        key=lambda k: {"\t": lines[0].count("\t"), ";": lines[0].count(";"), ",": lines[0].count(",")}[k]
    )

    reader = csv.DictReader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter, sep_line

# =========================
# LIMPIAR IDS
# =========================
def clean_id(v):
    return str(v or "").replace("'", "").strip()
def parse_ids(raw):
    if not raw:
        return []
    return [clean_id(x) for x in raw.split(",") if clean_id(x)]

# =========================
# MAPA ID → NOMBRE
# =========================
def build_product_map(rows):
    product_map = {}

    for r in rows:
        sku = clean_id(r.get("SKU", ""))
        nombre = r.get("Nombre", "").strip()

        if sku and nombre:
            product_map[sku] = nombre

    return product_map

# =========================
# IA PACK
# =========================
def generar_pack(product_names, categoria):

    productos_txt = "\n".join([f"- {p}" for p in product_names])

    prompt = f"""
Tienes un pack de productos compuesto por:

{productos_txt}

Categoría: {categoria}

Crea:

NOMBRE:
DESCRIPCION:

Reglas:
- NO inventar productos
- Usar nombres reales
- Agrupar inteligentemente (saga, franquicia, tipo)
- Optimizar para SEO
- Descripción de 4-6 líneas
- Enfatizar valor del pack
"""

    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7
        )

        txt = response.choices[0].message.content.strip()

        txt = txt.replace("DESCRIPCIÓN:", "DESCRIPCION:")
        txt = txt.replace("Descripcion:", "DESCRIPCION:")
        txt = txt.replace("Descripción:", "DESCRIPCION:")
        txt = txt.replace("DESC:", "DESCRIPCION:")
        txt = txt.replace("Desc:", "DESCRIPCION:")
        txt = txt.replace("NOMBRE DEL PACK:", "NOMBRE:")
        txt = txt.replace("Nombre:", "NOMBRE:")

        print("🧠 RESPUESTA IA:")
        print(txt)
        print("------")

        nombre = None
        desc = None

        if "DESCRIPCION:" in txt:
            partes = txt.split("DESCRIPCION:")
            nombre = partes[0].replace("NOMBRE:", "").strip()
            desc = partes[1].strip()
        else:
            lineas = txt.split("\n")
            if len(lineas) >= 2:
                nombre = lineas[0].strip()
                desc = " ".join(lineas[1:]).strip()

        if not nombre or not desc:
            print("⚠️ No se pudo parsear bien")
            return None, None

        return nombre, desc

    except Exception as e:
        print(f"❌ ERROR IA: {e}")
        return None, None

# =========================
# MAIN
# =========================
def run():

    packs, delimiter, sep_line = open_csv(PACKS_FILE)
    products, _, _ = open_csv(PRODUCTS_FILE)

    if not packs:
        print("❌ CSV packs vacío")
        return

    print(f"📦 Packs: {len(packs)}")
    print(f"📚 Productos: {len(products)}")

    product_map = build_product_map(products)

    new_rows = []

    for i, row in enumerate(packs, start=1):

        raw_ids = row.get("Meta: woosb_products", "")
        ids = parse_ids(raw_ids)

        product_names = [product_map.get(i, "") for i in ids if product_map.get(i)]

        if len(product_names) < 2:
            print(f"⚠️ Pack {i} sin datos suficientes")
            new_rows.append(row)
            continue

        print(f"✨ PACK [{i}] → {product_names}")

        categoria = row.get("Categorías", "")

        nuevo_nombre, nueva_desc = generar_pack(product_names, categoria)

        if nuevo_nombre and nueva_desc:
            row["Nombre"] = nuevo_nombre
            row["Descripción"] = nueva_desc

        new_rows.append(row)

        time.sleep(DELAY)

    # =========================
    # WRITE
    # =========================
    with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as f:

        if sep_line:
            f.write(sep_line)

        writer = csv.DictWriter(f, fieldnames=list(packs[0].keys()), delimiter=delimiter)
        writer.writeheader()
        writer.writerows(new_rows)

    print("🏁 FASE 9.5 PRO COMPLETADA")


if __name__ == "__main__":
    run()