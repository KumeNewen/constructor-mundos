import os
import re
import csv
import sys
import json
import requests
from requests.auth import HTTPBasicAuth

from pathlib import Path
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

sys.path.append(
    str(Path(__file__).resolve().parents[3])
)

from runners.environment import HEADLESS, BASE_PATH

# =========================
# CONFIG
# =========================

BASE_DIR = Path(__file__).resolve().parent

# 🔥 PERFIL PERSISTENTE REAL
USER_DATA_DIR = f"{BASE_PATH}/playwright_profiles/recline"

CSV_DELIM = ";"
MAX_TABS = 10

# =========================
# ENV
# =========================

load_dotenv()

RECLINE_USER = os.getenv("RECLINE_USER")
RECLINE_PASSWORD = os.getenv("RECLINE_PASSWORD")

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

def normalize_price(text):

    if not text:
        return ""

    t = text.replace("€", "").replace("\xa0", "").strip()

    t = re.sub(r"[^\d,\.]", "", t)

    if "." in t and "," not in t:
        t = t.replace(".", ",")

    return t


def price_to_float(price_str):

    try:
        return float(price_str.replace(",", "."))
    except:
        return 0.0


def float_to_price(f):

    return f"{f:.2f}".replace(".", ",")


def dedupe(seq):

    seen = set()
    out = []

    for x in seq:

        if x and x not in seen:

            seen.add(x)
            out.append(x)

    return out

# =========================
# LOGIN HELPERS
# =========================

def is_logged(page):

    try:

        html = page.content().lower()

        return (
            "mi cuenta" in html
            or "cerrar sesión" in html
            or "logout" in html
        )

    except:

        return False

# =========================
# COOKIES
# =========================

def handle_cookies(page):

    try:

        cookie_btn = page.locator(
            "text=ACEPTAR SELECCIÓN"
        ).last

        if cookie_btn.count() > 0:

            cookie_btn.wait_for(
                state="visible",
                timeout=5000
            )

            cookie_btn.click(force=True)

            page.wait_for_timeout(2500)

            print("✅ COOKIES ACEPTADAS")

    except:
        pass

    try:

        page.evaluate("""
            () => {

                document.querySelectorAll(
                    '.cookie, .cookies, .modal, .overlay, .popup'
                ).forEach(el => el.remove());

                document.querySelectorAll(
                    'iframe, .chat-widget, .chat, .intercom-lightweight-app'
                ).forEach(el => el.remove());

                document.body.style.overflow = 'auto';

            }
        """)

    except:
        pass

# =========================
# LOGIN
# =========================

def ensure_login(page):

    page.goto(
        "https://rec-line.com/",
        timeout=60000
    )

    page.wait_for_timeout(5000)

    handle_cookies(page)

    page.wait_for_timeout(2500)

    # ✅ YA LOGUEADO
    if is_logged(page):

        print("✅ SESIÓN REUTILIZADA")

        return

    print("🔐 SESIÓN CADUCADA → AUTOLOGIN")

    try:

        # 🔥 LOGIN / REGISTRO
        login_btn = page.locator(
            "text=Login/Registro"
        ).first

        login_btn.wait_for(
            state="visible",
            timeout=20000
        )

        login_btn.click(force=True)

        # 🔥 ESPERAR MODAL
        page.wait_for_timeout(5000)

        handle_cookies(page)

        page.wait_for_timeout(2500)

        # 🔥 BLOQUE LOGIN DERECHO REAL
        login_box = page.locator("form").nth(1)

        login_box.wait_for(
            state="visible",
            timeout=20000
        )

        # 🔥 INPUTS REALES
        email_input = login_box.locator(
            'input[type="email"]'
        ).first

        password_input = login_box.locator(
            'input[type="password"]'
        ).first

        email_input.wait_for(
            state="visible",
            timeout=20000
        )

        password_input.wait_for(
            state="visible",
            timeout=20000
        )

        # =========================
        # EMAIL
        # =========================

        email_input.click(force=True)

        page.wait_for_timeout(1000)

        email_input.fill("")

        page.wait_for_timeout(500)

        try:

            email_input.type(
                RECLINE_USER,
                delay=120
            )

        except:

            email_input.press_sequentially(
                RECLINE_USER,
                delay=120
            )

        page.wait_for_timeout(1500)

        current_email = email_input.input_value()

        if not current_email:

            page.evaluate(
                """([el, value]) => el.value = value""",
                [email_input.element_handle(), RECLINE_USER]
            )

        page.wait_for_timeout(1000)

        # =========================
        # PASSWORD
        # =========================

        password_input.click(force=True)

        page.wait_for_timeout(1000)

        password_input.fill("")

        page.wait_for_timeout(500)

        try:

            password_input.type(
                RECLINE_PASSWORD,
                delay=120
            )

        except:

            password_input.press_sequentially(
                RECLINE_PASSWORD,
                delay=120
            )

        page.wait_for_timeout(1500)

        current_password = password_input.input_value()

        if not current_password:

            page.evaluate(
                """([el, value]) => el.value = value""",
                [password_input.element_handle(), RECLINE_PASSWORD]
            )

        page.wait_for_timeout(2000)

        # 🔥 BOTÓN ACCEDER REAL
        acceder_btn = login_box.locator(
            'button[type="submit"]'
        ).first

        acceder_btn.wait_for(
            state="visible",
            timeout=20000
        )

        acceder_btn.click(force=True)

        page.wait_for_timeout(12000)

        # 🔥 VALIDAR LOGIN
        page.goto(
            "https://rec-line.com/",
            timeout=60000
        )

        page.wait_for_timeout(6000)

        handle_cookies(page)

        page.wait_for_timeout(2000)

        if not is_logged(page):

            print("❌ AUTOLOGIN FALLIDO")

            sys.exit(1)

        print("✅ AUTOLOGIN OK + SESIÓN GUARDADA")

    except Exception as e:

        print(f"❌ ERROR LOGIN: {e}")

        sys.exit(1)

# =========================
# SCRAPE
# =========================

def scrape(page, url):

    try:

        page.goto(
            url,
            timeout=25000
        )

        page.wait_for_selector(
            ".product-sheet-price",
            timeout=10000
        )

        handle_cookies(page)

        page.wait_for_timeout(1500)

    except:

        return None

    try:

        name = page.locator(
            "h1"
        ).first.inner_text().strip()

    except:

        name = ""

    try:

        body = page.locator(
            "body"
        ).inner_text()

    except:

        body = ""

    price = ""

    try:

        raw = page.locator(
            ".product-sheet-price"
        ).first.inner_text()

        base = normalize_price(raw)

        if base:

            p = price_to_float(base)

            price = float_to_price(p * 1.85)

    except:
        pass

    ean_match = re.search(
        r"\b(\d{12,14})\b",
        body
    )

    ean = (
        ean_match.group(1)
        if ean_match
        else ""
    )

    sku = f"'{ean}" if ean else ""
    ean_excel = f"'{ean}" if ean else ""

    if sku and sku_exists(sku):

        print(f"⏭ SKU YA EXISTE: {sku}")

        return None

    preorder = "in_stock"
    preorder_date = ""

    match = re.search(
        r"DISPONIBLE:\s*(\d{2}/\d{2}/\d{4})",
        body
    )

    if match:

        preorder = "preorder"
        preorder_date = match.group(1)

    images = []

    try:

        if ean:

            base_url = (
                f"https://rec-line.com/img/productos/800x800/{ean}"
            )

            for i in range(1, 6):

                images.append(
                    f"{base_url}_{i}.webp"
                )

    except:
        pass

    images = dedupe(images)[:3]

    images_str = ",".join(images)

    return {

        "Tipo": "simple",
        "SKU": sku,
        "GTIN, UPC, EAN o ISBN": ean_excel,
        "Nombre": name,
        "Publicado": "0",
        "Visibilidad en el catálogo": "visible",
        "Precio normal": price,
        "Imágenes": images_str,
        "URL externa": url,
        "Meta: kume_gmc_availability": preorder,
        "Meta: kume_gmc_availability_date": preorder_date

    }

# =========================
# RUN
# =========================

def run(json_file, output_csv, limit):

    if not os.path.exists(json_file):

        print(f"❌ JSON no encontrado: {json_file}")

        sys.exit(1)

    with open(
        json_file,
        encoding="utf-8"
    ) as f:

        urls = json.load(f)

    if not urls:

        print("❌ No hay URLs")

        sys.exit(1)

    with sync_playwright() as p:

        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            channel="chrome",
            headless=HEADLESS,
            args=["--start-maximized"]
        )

        # 🔥 BLOQUEAR IMÁGENES
        context.route(
            "**/*",
            lambda route:
                route.abort()
                if route.request.resource_type == "image"
                else route.continue_()
        )

        page = (
            context.pages[0]
            if context.pages
            else context.new_page()
        )

        ensure_login(page)

        results = []

        new_products_found = 0

        for i in range(0, len(urls), MAX_TABS):

            batch = urls[i:i + MAX_TABS]

            pages = [
                context.new_page()
                for _ in batch
            ]

            for page_tab, url in zip(pages, batch):

                try:

                    page_tab.goto(
                        url,
                        timeout=25000
                    )

                except:
                    pass

            for page_tab, url in zip(pages, batch):

                data = scrape(
                    page_tab,
                    url
                )

                if data:

                    results.append(data)

                    new_products_found += 1

                    if limit > 0 and new_products_found >= limit:

                        break

                page_tab.close()

            print(
                f"[{min(i + MAX_TABS, len(urls))}/{len(urls)}]"
            )

            if limit > 0 and new_products_found >= limit:

                break

        if not results:

            print(
                "⚠️ NO SE HAN ENCONTRADO PRODUCTOS NUEVOS"
            )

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

    if len(sys.argv) < 3:

        print(
            "Uso: python recline_from_urls.py <JSON> <CSV> [LIMIT]"
        )

        sys.exit(1)

    json_file = sys.argv[1]

    output_csv = sys.argv[2]

    limit = (
        int(sys.argv[3])
        if len(sys.argv) > 3
        else 20
    )

    run(
        json_file,
        output_csv,
        limit
    )
