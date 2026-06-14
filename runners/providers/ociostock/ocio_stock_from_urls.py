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

OCIO_USER = os.getenv("OCIOSTOCK_USER")
OCIO_PASSWORD = os.getenv("OCIOSTOCK_PASSWORD")

WC_URL = "https://www.kume-newen.com/wp-json/wc/v3/products"
WC_KEY = "ck_2276132c0015ae7c606ec2558024885be9169ea8"
WC_SECRET = "cs_0e0852dab2f116075a8518eef9d9b7b5ec817835"


def sku_exists(sku):

    try:

        r = requests.get(
            WC_URL,
            params={"sku": sku.replace("'", "")},
            auth=HTTPBasicAuth(WC_KEY, WC_SECRET),
            timeout=10
        )

        data = r.json()

        return len(data) > 0

    except:

        return False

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

    page.screenshot(path="01_inicio.png")

    # ✅ YA LOGUEADO
    if is_logged(page):

        print("✅ SESIÓN REUTILIZADA")

        return

    print("🔐 SESIÓN CADUCADA → AUTOLOGIN")

    try:

        # 🔥 HOME
        page.goto("https://www.ociostock.com/", timeout=60000)
        page.wait_for_timeout(3000)

        # 🔥 ELIMINAR POPUP COOKIES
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
        page.wait_for_load_state("networkidle")

        try:

            login_btn = page.locator("#atitLoginTop")

            if login_btn.count() > 0 and login_btn.first.is_visible():

                try:
                    login_btn.first.click(timeout=3000)
                    page.wait_for_timeout(2000)
                except:
                    pass

        except:
            pass

        try:
            user_input = page.locator('input[type="text"]').first

            if not user_input.input_value().strip():
                user_input.fill(OCIO_USER)
        except:
            pass

        try:
            pass_input = page.locator('input[type="password"]').first

            if not pass_input.input_value().strip():
                pass_input.fill(OCIO_PASSWORD)
        except:
            pass

        page.wait_for_load_state("networkidle")

        try:

            entrar = page.locator("text=ENTRAR")

            if entrar.count() > 0:
                entrar.first.click(timeout=5000)

        except:
            pass

        page.wait_for_timeout(5000)

        page.screenshot(path="02_despues_login.png")

        # 🔥 VERIFICAR LOGIN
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
    
    # 🔥 ELIMINAR COOKIES POST-LOGIN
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

    if sku and sku_exists(sku):

        print(f"⏭ SKU YA EXISTE: {sku}")

        return None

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

    # =========================
    # AVAILABILITY
    # =========================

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
# MAIN
# =========================

def run(json_file, output_csv, limit):

    with open(json_file) as f:

        urls = json.load(f)


    with sync_playwright() as p:

        # 🔥 CHROME REAL + PERFIL PERSISTENTE
        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            channel="chrome",
            headless=HEADLESS,
            args=["--start-maximized"]
        )

        page = context.pages[0] if context.pages else context.new_page()

        # 🔥 LOGIN INTELIGENTE
        ensure_logged(page)

        results = []

        new_products_found = 0

        for i in range(0, len(urls), MAX_TABS):

            batch = urls[i:i + MAX_TABS]

            pages = [context.new_page() for _ in batch]

            for pge, url in zip(pages, batch):

                pge.goto(url)

            for pge, url in zip(pages, batch):

                data = scrape(pge, url)

                if data:

                    results.append(data)

                    new_products_found += 1

                    if limit > 0 and new_products_found >= limit:

                        break

                pge.close()

            print(f"[{min(i + MAX_TABS, len(urls))}/{len(urls)}]")

            if limit > 0 and new_products_found >= limit:

                break

        if not results:

            print("⚠️ NO SE HAN ENCONTRADO PRODUCTOS NUEVOS")

            context.close()

            return

        with open(
            output_csv,
            "w",
            encoding="utf-8-sig",
            newline=""
        ) as f:

            f.write(f"sep={CSV_DELIM}\n")

            writer = csv.DictWriter(
                f,
                fieldnames=results[0].keys(),
                delimiter=CSV_DELIM
            )

            writer.writeheader()
            writer.writerows(results)

        print("✅ CSV generado")

        context.close()


# =========================
# ENTRYPOINT
# =========================

if __name__ == "__main__":

    json_file = sys.argv[1]
    output_csv = sys.argv[2]

    limit = int(sys.argv[3]) if len(sys.argv) > 3 else 0

    run(json_file, output_csv, limit)
