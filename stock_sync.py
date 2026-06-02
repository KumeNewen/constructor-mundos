import requests
import time

# =========================
# CONFIG
# =========================
WC_URL = "https://www.kume-newen.com"

CK = "ck_2276132c0015ae7c606ec2558024885be9169ea8"
CS = "cs_0e0852dab2f116075a8518eef9d9b7b5ec817835"

API_PRODUCTS = f"{WC_URL}/wp-json/wc/v3/products"

DELAY = 0.5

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
            params={
                "per_page": 100,
                "page": page
            },
            timeout=30
        )

        if r.status_code != 200:
            print(f"❌ Error API: {r.status_code}")
            break

        data = r.json()

        if not data:
            break

        products.extend(data)

        print(f"📦 Página {page} → {len(data)} productos")

        page += 1

    return products

# =========================
# CHECK STOCK
# =========================
def check_stock(url):

    try:

        r = requests.get(
            url,
            timeout=15,
            allow_redirects=True
        )

        # ✅ URL existe
        if r.status_code == 200:
            return True

        # ❌ URL rota
        return False

    except Exception as e:

        print(f"❌ Error URL: {url}")
        print(e)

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

        print(
            f"✅ Product {product_id} → "
            f"{payload['stock_status']}"
        )

    else:

        print(
            f"❌ Error updating {product_id}"
        )

        print(r.text)

# =========================
# MAIN
# =========================
def run():

    products = get_all_products()

    print(f"\n📦 TOTAL PRODUCTOS: {len(products)}")

    for p in products:

        product_id = p["id"]

        external_url = p.get("external_url") or ""

        # 🔥 sin URL proveedor
        if not external_url:
            continue

        print(f"\n🔍 Checking:")
        print(external_url)

        in_stock = check_stock(external_url)

        print(f"📊 Stock: {in_stock}")

        update_stock(product_id, in_stock)

        time.sleep(DELAY)

# =========================
if __name__ == "__main__":

    while True:

        try:
            print("\n🚀 INICIO STOCK SYNC\n")
            run()
            print("\n✅ FIN STOCK SYNC\n")

        except Exception as e:
            print(f"\n❌ ERROR CRÍTICO: {e}\n")

        print("😴 Esperando 48 horas...")
        time.sleep(172800)