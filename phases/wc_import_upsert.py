import csv
import requests
import time
import sys
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
import os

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
logger = setup_logger("wc_import")

# =========================================================
# CONFIGURACIÓN LOCAL (SIN DEPENDENCIA DE CONFIG.PY)
# =========================================================
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 2
DELAY_BETWEEN_REQUESTS = 0.5

# =========================
# CONFIG (desde .env)
# =========================
WC_URL = os.getenv("WC_URL")
CK = os.getenv("WC_CONSUMER_KEY")
CS = os.getenv("WC_CONSUMER_SECRET")

API_PRODUCTS = f"{WC_URL}/wp-json/wc/v3/products"
API_CATEGORIES = f"{WC_URL}/wp-json/wc/v3/products/categories"

DELAY = DELAY_BETWEEN_REQUESTS

# =========================
# SESSION
# =========================
session = requests.Session()
session.auth = (CK, CS)

# =========================
# FUNCIÓN DE REINTENTOS
# =========================
def request_with_retry(method, url, payload=None, max_retries=MAX_RETRIES, timeout=REQUEST_TIMEOUT):
    for intento in range(1, max_retries + 1):
        try:
            if method == "post":
                r = session.post(url, json=payload, timeout=timeout)
            elif method == "put":
                r = session.put(url, json=payload, timeout=timeout)
            elif method == "get":
                r = session.get(url, params=payload, timeout=timeout)
            else:
                raise ValueError(f"Método no soportado: {method}")

            if r.status_code in [200, 201]:
                return r

            if 500 <= r.status_code < 600:
                logger.warning(f"Error {r.status_code} en intento {intento}/{max_retries}, reintentando...")
                time.sleep(RETRY_BACKOFF ** intento)
                continue

            return r

        except requests.exceptions.Timeout:
            logger.warning(f"Timeout en intento {intento}/{max_retries}, reintentando...")
            time.sleep(RETRY_BACKOFF ** intento)
            continue
        except Exception as e:
            logger.error(f"Error inesperado en intento {intento}/{max_retries}: {e}")
            time.sleep(RETRY_BACKOFF ** intento)
            continue

    logger.error(f"Fallo después de {max_retries} intentos")
    return None

# =========================
# CACHE
# =========================
product_cache = {}
category_cache = {}

def preload_products():
    logger.info("Precargando productos existentes de WooCommerce...")
    page = 1
    total = 0
    while True:
        r = request_with_retry("get", API_PRODUCTS, {"per_page": 100, "page": page})
        if r is None or r.status_code != 200:
            break
        data = r.json()
        if not data:
            break
        for p in data:
            if p.get("sku"):
                product_cache[p["sku"]] = p["id"]
                total += 1
        page += 1
    logger.info(f"✅ {total} productos precargados en caché")

def preload_categories():
    logger.info("Precargando categorías de WooCommerce...")
    page = 1
    total = 0
    while True:
        r = request_with_retry("get", API_CATEGORIES, {"per_page": 100, "page": page})
        if r is None or r.status_code != 200:
            break
        data = r.json()
        if not data:
            break
        for c in data:
            category_cache[c["name"].lower()] = c["id"]
            total += 1
        page += 1
    logger.info(f"✅ {total} categorías precargadas en caché")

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

    r = request_with_retry("post", API_CATEGORIES, {"name": name})
    if r is None:
        return None

    if r.status_code in (200, 201):
        cid = r.json()["id"]
        category_cache[key] = cid
        logger.info(f"✅ Categoría creada: {name} (ID: {cid})")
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
# UPSERT CON REINTENTOS Y LOGGING
# =========================
def upsert_product(row, index):
    sku = clean_sku(row.get("SKU"))

    if not sku:
        logger.warning(f"Fila {index} sin SKU, omitiendo")
        return

    existing_id = product_cache.get(sku)

    payload = {
        "name": row.get("Nombre", ""),
        "type": "external",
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

    if existing_id:
        method = "put"
        url = f"{API_PRODUCTS}/{existing_id}"
        action = "UPDATE"
    else:
        method = "post"
        url = API_PRODUCTS
        action = "CREATE"

    r = request_with_retry(method, url, payload)

    if r is None:
        logger.error(f"❌ ERROR DEFINITIVO [{index}] {sku} después de reintentos")
        return

    if r.status_code in [200, 201]:
        logger.info(f"✅ {action} [{index}] {sku} → {r.status_code}")
        if action == "CREATE":
            # Actualizar caché para futuras ejecuciones
            product_cache[sku] = r.json().get("id")
    else:
        logger.error(f"❌ ERROR [{index}] {sku} → {r.status_code} - {r.text[:200]}")

# =========================
# MAIN
# =========================
def run(csv_file):
    logger.info("🚀 INICIO IMPORTACIÓN A WOOCOMMERCE")
    logger.info(f"📁 Archivo CSV: {csv_file}")

    preload_products()
    preload_categories()

    total_filas = 0
    with open(csv_file, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=",")
        filas = list(reader)
        total_filas = len(filas)
        logger.info(f"📊 Total de productos/packs a importar: {total_filas}")

        for i, row in enumerate(filas, start=1):
            upsert_product(row, i)
            time.sleep(DELAY)

    logger.info(f"🏁 FIN IMPORTACIÓN - {total_filas} productos/packs procesados")

# =========================
if __name__ == "__main__":
    if len(sys.argv) < 2:
        logger.error("❌ Falta CSV")
        sys.exit(1)

    csv_file = sys.argv[1]
    run(csv_file)