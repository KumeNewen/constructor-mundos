import requests
import time
from bs4 import BeautifulSoup

# =========================
# CONFIG
# =========================
WC_URL = "https://www.kume-newen.com"
CK = "ck_2276132c0015ae7c606ec2558024885be9169ea8"
CS = "cs_0e0852dab2f116075a8518eef9d9b7b5ec817835"

API_PRODUCTS = f"{WC_URL}/wp-json/wc/v3/products"

DELAY = 0.5

# =========================
# KEYWORDS STOCK
# =========================
OUT_OF_STOCK = [
    # Español
    "agotado",
    "sin stock",
    "no disponible",
    "en reposición",
    "consultar",
    "consulte a su comercial",

    # Inglés
    "out of stock",
    "sold out",
    "unavailable",
    "temporarily unavailable",
    "backorder",
]

# =========================
# GET TODOS LOS PRODUCTOS
# =========================
def get_all_products():
    products = []
    page = 1

    while True:
        r = requests.get(
            API_PRODUCTS,
            auth=(CK, CS),
            params={"per_page": 100, "page": page},
            timeout=30
        )

        if r.status_code != 200:
            break

        data = r.json()

        if not data:
            break

        products.extend(data)
        page += 1

    return products

# =========================
# CHECK STOCK PROVEEDOR
# =========================
def check_stock(url):

    try:
        r = requests.get(url, timeout=15)

        # ❌ no carga
        if r.status_code != 200:
            return False

        html = r.text.lower()
        soup = BeautifulSoup(html, "html.parser")

        # 🔥 CAPA 1 → ficha real
        h1 = soup.find("h1")
        imgs = soup.find_all("img")

        if not h1 or len(imgs) < 2:
            return False

        # 🔥 CAPA 2 → palabras de sin stock
        for word in OUT_OF_STOCK:
            if word in html:
                return False

        # ✅ stock
        return True

    except:
        return False

# =========================
# UPDATE STOCK
# =========================
def update_stock(product_id, in_stock):

    payload = {
        "stock_status": "instock" if in_stock else "outofstock"
    }

    r = requests.put(
        f"{API_PRODUCTS}/{product_id}",
        auth=(CK, CS),
        json=payload,
        timeout=30
    )

    if r.status_code in [200, 201]:
        print(f"🔄 Updated {product_id} → {payload['stock_status']}")
    else:
        print(f"❌ Error {product_id}: {r.text}")

# =========================
# MAIN
# =========================
def run():

    products = get_all_products()

    print(f"📦 Productos encontrados: {len(products)}")

    for p in products:

        product_id = p["id"]

        # 🔥 URL proveedor
        external_url = p.get("external_url") or ""

        if not external_url:
            continue

        print(f"\n🔍 Checking: {external_url}")

        in_stock = check_stock(external_url)

        update_stock(product_id, in_stock)

        time.sleep(DELAY)

# =========================
if __name__ == "__main__":
    run()