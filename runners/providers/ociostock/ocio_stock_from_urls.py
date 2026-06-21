import os
import re
import csv
import sys
import json
import requests
from requests.auth import HTTPBasicAuth
from urllib.parse import urljoin
from pathlib import Path

sys.path.append(
    str(Path(__file__).resolve().parents[3])
)

from runners.environment import HEADLESS, BASE_PATH

from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

# =========================
# CONFIG
# =========================

BASE_DIR = Path(__file__).resolve().parent

# 🔥 PERFIL REAL PERSISTENTE
USER_DATA_DIR = f"{BASE_PATH}/playwright_profiles/ociostock" if BASE_PATH else r"C:\KumeProfiles\OcioStockProfile"

CSV_DELIM = ";"
MAX_TABS = 4

# =========================
# ENV LOGIN
# =========================

load_dotenv()

# =========================
# WOOCOMMERCE API
# =========================
WC_URL = os.getenv("WC_URL")
WC_KEY = os.getenv("WC_CONSUMER_KEY")
WC_SECRET = os.getenv("WC_CONSUMER_SECRET")
API_PRODUCTS = f"{WC_URL}/wp-json/wc/v3/products"

OCIO_USER = os.getenv("OCIOSTOCK_USER")
OCIO_PASSWORD = os.getenv("OCIOSTOCK_PASSWORD")

# =========================
# HELPERS
# =========================

def normalize_price_to_comma(text: str) -> str:
    if not text:
        return ""
    t = text.replace("\xa0", " ").strip()
    t = t.replace("€", "").strip()
    t = re.sub(r"[^\d,\.]", "", t).strip()
    if t.count(",") == 0 and t.count(".") == 1:
        t = t.replace(".", ",")
    return t

def extract_sale_price_from_text(txt: str) -> str:
    if not txt:
        return ""
    t = txt.replace("\xa0", " ").strip()
    pvpr_match = re.search(r"\bPVPR\b", t, flags=re.IGNORECASE)
    if pvpr_match:
        after = t[pvpr_match.end():]
        prices_after = re.findall(r"(\d{1,4}[,\.]\d{2})", after)
        if prices_after:
            return normalize_price_to_comma(prices_after[0])
    any_prices = re.findall(r"(\d{1,4}[,\.]\d{2})", t)
    if any_prices:
        return normalize_price_to_comma(any_prices[0])
    return ""

def first_ean_like(text: str) -> str:
    m = re.search(r"\b(\d{12,14})\b", text)
    return m.group(1) if m else ""

def normalize_abs_url(u: str) -> str:
    if not u:
        return ""
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("/"):
        return urljoin("https://www.ociostock.com", u)
    return u

def dedupe(seq):
    seen = set()
    out = []
    for x in seq:
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out

# =========================
# VERIFICAR SKU EN WOOCOMMERCE
# =========================
def sku_exists(sku):
    try:
        r = requests.get(
            API_PRODUCTS,
            params={"sku": sku.replace("'", "")},
            auth=HTTPBasicAuth(WC_KEY, WC_SECRET),
            timeout=10
        )
        data = r.json()
        return len(data) > 0
    except:
        return False

# =========================
# LOGIN
# =========================

def is_logged(page):
    try:
        content = page.content().lower()
        return (
            "cerrar sesión" in content
            or "mi cuenta" in content
        )
    except:
        return False

def ensure_logged(page):
    page.goto("https://www.ociostock.com/", timeout=60000)
    page.wait_for_timeout(3000)

    if is_logged(page):
        print("✅ SESIÓN REUTILIZADA")
        return

    print("🔐 SESIÓN CADUCADA → AUTOLOGIN")
    try:
        page.goto("https://www.ociostock.com/", timeout=60000)
        page.wait_for_timeout(3000)
        try:
            page.evaluate("""
                () => {
                    const popup = document.querySelector('#aviso_cookies');
                    if (popup) {
                        popup.remove();
                    }
                    const bloqueo = document.querySelector('.bloquear_entorno');
                    if (bloqueo) {
                        bloqueo.remove();
                    }
                }
            """)
        except:
            pass
        page.wait_for_timeout(1500)
        page.locator("#atitLoginTop").click()
        page.wait_for_timeout(2000)
        page.locator('input[type="text"]').first.fill(OCIO_USER)
        page.locator('input[type="password"]').first.fill(OCIO_PASSWORD)
        page.locator("text=ENTRAR").click()
        page.wait_for_timeout(5000)
        page.goto("https://www.ociostock.com/")
        page.wait_for_timeout(3000)
        if not is_logged(page):
            print("❌ AUTOLOGIN FALLIDO")
            sys.exit()
        print("✅ AUTOLOGIN OK + SESIÓN GUARDADA")
    except Exception as e:
        print(f"❌ ERROR LOGIN: {e}")
        sys.exit()

# =========================
# SCRAPE
# =========================

def scrape(page, url):
    try:
        page.goto(url, timeout=30000)
        page.wait_for_selector("h1", timeout=5000)
    except:
        return None

    try:
        page.evaluate("""
            () => {
                const popup = document.querySelector('#aviso_cookies');
                if (popup) {
                    popup.remove();
                }
                const bloqueo = document.querySelector('.bloquear_entorno');
                if (bloqueo) {
                    bloqueo.remove();
                }
            }
        """)
    except:
        pass

    page.wait_for_timeout(1000)

    try:
        name = page.locator("h1").first.inner_text().strip()
    except:
        name = ""

    try:
        body = page.locator("body").inner_text()
    except:
        body = ""

    price_text = body
    for sel in [".price", ".product-price", "[class*='price']"]:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0:
                txt = loc.inner_text()
                if re.search(r"\d{1,4}[,\.]\d{2}", txt):
                    price_text = txt
                    break
        except:
            pass

    price = extract_sale_price_from_text(price_text)
    ean = first_ean_like(body)
    sku = f"'{ean}" if ean else ""
    ean_excel = f"'{ean}" if ean else ""

    images = []
    try:
        imgs = page.locator("img").all()
        for img in imgs:
            for attr in (
                "src",
                "data-src",
                "data-large_image",
                "data-zoom-image"
            ):
                try:
                    v = img.get_attribute(attr)
                except:
                    v = None
                if v and "/productos/imagenes/" in v:
                    images.append(normalize_abs_url(v))
    except:
        pass

    try:
        html = page.content()
        found = re.findall(
            r"https?://[^\"'\s>]*?/productos/imagenes/[^\"'\s>]+",
            html
        )
        images.extend(found)
    except:
        pass

    availability = "instock"
    availability_date = ""
    try:
        availability_raw = page.locator("#availability").get_attribute("data-content")
        if availability_raw == "preorder":
            availability = "preorder"
            try:
                availability_date = page.locator(
                    "#AVAILABILITY_DETAILS"
                ).inner_text().strip()
                availability_date = availability_date.replace("/", "-")
                parts = availability_date.split("-")
                if len(parts) == 3:
                    availability_date = f"{parts[2]}{parts[1]}{parts[0]}"
            except:
                availability_date = ""
    except:
        pass

    return {
        "Tipo": "simple",
        "SKU": sku,
        "GTIN, UPC, EAN o ISBN": ean_excel,
        "Nombre": name,
        "Publicado": "0",
        "Visibilidad en el catálogo": "visible",
        "Precio normal": price,
        "Imágenes": ",".join(dedupe(images)),
        "URL externa": url,
        "Meta: kume_gmc_availability": availability,
        "Meta: kume_gmc_availability_date": availability_date
    }

# =========================
# MAIN (DEFINITIVA CORREGIDA)
# =========================

def run(json_file, output_csv, limit):
    with open(json_file) as f:
        urls = json.load(f)

    # 🔥 NO TRUNCAMOS LA LISTA DE URLs
    # Recorremos todas las URLs y nos detenemos SOLO cuando
    # hayamos encontrado 'limit' productos NUEVOS.

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            channel="chrome",
            headless=HEADLESS,
            args=["--start-maximized"]
        )

        page = context.pages[0] if context.pages else context.new_page()
        ensure_logged(page)

        results = []
        new_products_found = 0
        total_urls = len(urls)

        # Bucle principal: recorremos TODAS las URLs
        for i in range(0, total_urls, MAX_TABS):
            batch = urls[i:i + MAX_TABS]
            pages = [context.new_page() for _ in batch]

            # Abrir todas las páginas del lote
            for pge, url in zip(pages, batch):
                try:
                    pge.goto(url, timeout=30000)
                except:
                    pass

            # Procesar cada página del lote
            for pge, url in zip(pages, batch):
                data = scrape(pge, url)
                if data:
                    sku = data.get("SKU", "").replace("'", "")
                    if sku and sku_exists(sku):
                        print(f"⏭ SKU YA EXISTE: {sku}")
                    else:
                        results.append(data)
                        new_products_found += 1
                        print(f"✅ NUEVO PRODUCTO: {data.get('Nombre', '')} (SKU: {sku})")
                        # Si hemos alcanzado el límite, rompemos el bucle interno
                        if limit > 0 and new_products_found >= limit:
                            break
                pge.close()

            print(f"[{min(i + MAX_TABS, total_urls)}/{total_urls}] productos procesados")

            # Si hemos alcanzado el límite, rompemos el bucle externo
            if limit > 0 and new_products_found >= limit:
                break

        # Escribir el CSV con los productos nuevos
        if results:
            with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
                f.write(f"sep={CSV_DELIM}\n")
                writer = csv.DictWriter(
                    f,
                    fieldnames=results[0].keys(),
                    delimiter=CSV_DELIM
                )
                writer.writeheader()
                writer.writerows(results)
            print(f"✅ CSV generado con {len(results)} productos nuevos")
        else:
            print("⚠️ No se encontraron productos nuevos")

        context.close()

# =========================
# ENTRYPOINT
# =========================

if __name__ == "__main__":
    json_file = sys.argv[1]
    output_csv = sys.argv[2]
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    run(json_file, output_csv, limit)