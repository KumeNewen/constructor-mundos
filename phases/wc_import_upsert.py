import csv
import requests
import time
import sys

# =========================
# CONFIG
# =========================
WC_URL = "https://www.kume-newen.com"
CK = "ck_2276132c0015ae7c606ec2558024885be9169ea8"
CS = "cs_0e0852dab2f116075a8518eef9d9b7b5ec817835"

API_PRODUCTS = f"{WC_URL}/wp-json/wc/v3/products"
API_CATEGORIES = f"{WC_URL}/wp-json/wc/v3/products/categories"

DELAY = 0.1

# =========================
# SESSION
# =========================
session = requests.Session()
session.auth = (CK, CS)

# =========================
# CACHE
# =========================
product_cache = {}
category_cache = {}

def preload_products():
    page = 1
    while True:
        r = session.get(API_PRODUCTS, params={"per_page": 100, "page": page}, timeout=30)
        if r.status_code != 200:
            break
        data = r.json()
        if not data:
            break
        for p in data:
            if p.get("sku"):
                product_cache[p["sku"]] = p["id"]
        page += 1

def preload_categories():
    page = 1
    while True:
        r = session.get(API_CATEGORIES, params={"per_page": 100, "page": page}, timeout=30)
        if r.status_code != 200:
            break
        data = r.json()
        if not data:
            break
        for c in data:
            category_cache[c["name"].lower()] = c["id"]
        page += 1

# =========================
# BUILDERS
# =========================
def clean_sku(s):
    return str(s or "").replace(",", "").replace("'", "").strip()

def build_images(images_str):
    valid_images = []
    for url in (images_str or "").split(","):
        url = url.strip()
        if not url:
            continue
        try:
            r = requests.head(url, timeout=5)
            if r.status_code == 200:
                valid_images.append({"src": url})
        except:
            pass
    return valid_images

def get_or_create_category(name):
    name = (name or "").strip()
    if not name:
        return None

    key = name.lower()

    if key in category_cache:
        return category_cache[key]

    r = session.post(API_CATEGORIES, json={"name": name}, timeout=30)

    if r.status_code in (200, 201):
        cid = r.json()["id"]
        category_cache[key] = cid
        return cid

    return None

def build_categories(cats_str):
    out = []
    for c in (cats_str or "").split(","):
        name = c.strip().split(">")[-1].strip()
        cid = get_or_create_category(name)
        if cid:
            out.append({"id": cid})
    return out

def build_tags(tags_str):
    return [
        {"name": t.strip()}
        for t in (tags_str or "").split(",")
        if t.strip()
    ]

def parse_stock(row):
    stock_flag = str(row.get("¿Existencias?", "")).strip()
    if stock_flag == "1":
        return {"stock_status": "instock", "manage_stock": False}
    return {"stock_status": "outofstock", "manage_stock": False}

def build_meta(row):
    meta = []

    for k, v in row.items():
        if k.startswith("Meta:") and v:
            meta.append({
                "key": k.replace("Meta: ", ""),
                "value": v
            })

    gtin = row.get("GTIN, UPC, EAN o ISBN", "").strip()
    if gtin:
        meta.append({
            "key": "_global_unique_id",
            "value": gtin
        })

    availability = row.get("Meta: kume_gmc_availability", "").strip()
    availability_date = row.get("Meta: kume_gmc_availability_date", "").strip()

    if availability == "preorder":
        meta.append({
            "key": "kume_type",
            "value": "preventa"
        })

    if availability_date:
        meta.append({
            "key": "kume_date",
            "value": availability_date[:10]
        })

    return meta

# =========================
# UPSERT
# =========================
def upsert_product(row, index):

    sku = clean_sku(row.get("SKU"))

    if not sku:
        print(f"❌ Fila {index} sin SKU")
        return

    existing_id = product_cache.get(sku)

    payload = {
        "name": row.get("Nombre", ""),
        "type": "external",  # ← necesario para que funcione la URL externa
        "sku": sku,

        "external_url": (row.get("URL externa") or "").strip(),
        "button_text": "Comprar",

        "regular_price": str(row.get("Precio normal", "")).replace(",", "."),
        "sale_price": str(row.get("Precio rebajado", "")).replace(",", "."),
        "description": row.get("Descripción", ""),
        "short_description": row.get("Descripción corta", ""),
        "catalog_visibility": "visible",
        "status": "publish",
        "images": build_images(row.get("Imágenes", "")),
        "categories": build_categories(row.get("Categorías", "")),
        "tags": build_tags(row.get("Etiquetas", "")),
        **parse_stock(row),
        "meta_data": build_meta(row)
    }

    try:
        if existing_id:
            r = session.put(f"{API_PRODUCTS}/{existing_id}", json=payload, timeout=30)
            print(f"🔄 UPDATE [{index}] {sku} → {r.status_code}")
        else:
            r = session.post(API_PRODUCTS, json=payload, timeout=30)
            print(f"🆕 CREATE [{index}] {sku} → {r.status_code}")

    except Exception as e:
        print(f"❌ ERROR [{index}] {e}")

# =========================
# MAIN
# =========================
def run(csv_file):

    print("🚀 INICIO")

    preload_products()
    preload_categories()

    with open(csv_file, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=",")

        for i, row in enumerate(reader, start=1):
            upsert_product(row, i)
            time.sleep(DELAY)

    print("🏁 FIN")

# =========================
if __name__ == "__main__":

    if len(sys.argv) < 2:
        print("❌ Falta CSV")
        sys.exit(1)

    csv_file = sys.argv[1]
    run(csv_file)