import os
import re
import csv
import sys
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

SUPPLIER = "OcioStock"
USER_DATA_DIR = os.path.abspath("ociostock_profile")

WAIT_AFTER_GOTO_MS = 2500
WAIT_AFTER_SCROLL_MS = 2000
WAIT_AFTER_PRODUCT_OPEN_MS = 1800

# 🔧 categorías
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from config.providers.ocio_stock_config import ALLOWED_CATEGORIES

HEADER_COLS = [
    "ID","Tipo","SKU","GTIN, UPC, EAN o ISBN","Nombre","Publicado","Visibilidad en el catálogo",
    "Precio normal","Imágenes","URL externa","Nota de compra"
]

CSV_DELIM = ";"

# -------------------------
# HELPERS
# -------------------------
def extract_price(txt):
    if not txt: return ""
    m = re.search(r"(\d{1,4}[,\.]\d{2})", txt)
    return m.group(1).replace(".", ",") if m else ""

def first_ean(text):
    m = re.search(r"\b(\d{12,14})\b", text or "")
    return m.group(1) if m else ""

def dedupe(seq):
    return list(dict.fromkeys(seq))

def normalize_url(u):
    if not u: return ""
    if u.startswith("/"):
        return "https://www.ociostock.com" + u
    return u

# -------------------------
# CATEGORY
# -------------------------
def collect_products(page, url):

    print("Cargando categoría...")

    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(WAIT_AFTER_GOTO_MS)

    for _ in range(8):
        page.mouse.wheel(0, 2500)
        page.wait_for_timeout(WAIT_AFTER_SCROLL_MS)

    urls = page.evaluate("""
    () => Array.from(document.querySelectorAll('a[href*="-p-"]')).map(a=>a.href)
    """)

    return dedupe(urls or [])

# -------------------------
# PRODUCT
# -------------------------
def extract_product(page, url):

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(WAIT_AFTER_PRODUCT_OPEN_MS)
    except:
        print("Error cargando producto:", url)
        return None

    try:
        name = page.locator("h1").first.inner_text()
    except:
        name = ""

    body = page.locator("body").inner_text()

    price = extract_price(body)
    ean = first_ean(body)

    images = page.evaluate("""
    () => Array.from(document.querySelectorAll("img"))
    .map(i=>i.src)
    .filter(src=>src.includes("productos/imagenes"))
    """)

    return {
        "name": name,
        "price": price,
        "ean": ean,
        "images": ",".join(dedupe(images)),
        "url": url
    }

# -------------------------
# ROW
# -------------------------
def build_row(cat, data):

    row = {h:"" for h in HEADER_COLS}

    row["Tipo"] = "simple"

    # 🔥 FIX SKU (TEXTO)
    row["SKU"] = f"'{data['ean']}" if data["ean"] else ""
    row["GTIN, UPC, EAN o ISBN"] = f"'{data['ean']}" if data["ean"] else ""

    row["Nombre"] = data["name"]
    row["Publicado"] = "0"
    row["Visibilidad en el catálogo"] = "visible"
    row["Precio normal"] = data["price"]
    row["Imágenes"] = data["images"]
    row["URL externa"] = data["url"]
    row["Nota de compra"] = f"{SUPPLIER} | {cat}"

    return row

# -------------------------
# RUN
# -------------------------
def run(output_csv):

    with sync_playwright() as p:

        browser = p.chromium.launch(headless=False)

        context = browser.new_context()
        page = context.new_page()

        # LOGIN
        page.goto("https://www.ociostock.com/")
        print("\nHaz login en la web")
        input("Pulsa ENTER cuando estés dentro...")

        rows = []
        seen = set()

        for cat in ALLOWED_CATEGORIES:

            print(f"\n===== {cat} =====")

            urls = collect_products(page, cat)

            print(f"Productos detectados: {len(urls)}")

            # 🔥 SOLO 10 POR CATEGORÍA
            for u in urls[:10]:

                if u in seen:
                    continue

                seen.add(u)

                data = extract_product(page, u)

                if not data:
                    continue

                rows.append(build_row(cat, data))

                print("✔", data["name"])

        with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:

            f.write("sep=;\n")

            w = csv.DictWriter(f, fieldnames=HEADER_COLS, delimiter=";")
            w.writeheader()

            for r in rows:
                w.writerow(r)

        print("\nCSV generado:", output_csv)

        browser.close()

# -------------------------
# MAIN
# -------------------------
if __name__ == "__main__":

    if len(sys.argv) < 2:
        print("uso: python ocio_stock.py output.csv")
        sys.exit()

    run(sys.argv[1])