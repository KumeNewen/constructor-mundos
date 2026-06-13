import os
import re
import csv
import sys
import json
import requests
from requests.auth import HTTPBasicAuth
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

sys.path.append(
    str(Path(__file__).resolve().parents[3])
)

from runners.environment import HEADLESS, BASE_PATH

# =========================
# CONFIG
# =========================

USER_DATA_DIR = f"{BASE_PATH}/playwright_profiles/tcgfactory"

CSV_DELIM = ";"
MAX_TABS = 4

# =========================
# ENV
# =========================

load_dotenv()

TCG_USER = os.getenv("TCG_USER")
TCG_PASSWORD = os.getenv("TCG_PASSWORD")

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


def dedupe(seq):

    seen = set()
    out = []

    for x in seq:

        if x and x not in seen:

            seen.add(x)
            out.append(x)

    return out

# =========================
# COOKIES
# =========================

def accept_cookies(page):

    try:

        cookie_btn = page.locator(
            'button.cookiesplus-btn.cookiesplus-accept'
        ).first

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

# =========================
# LOGIN HELPERS
# =========================

def is_logged(page):

    try:

        html = page.content().lower()

        return (
            "iniciar sesión" not in html
            and "alta de cliente" not in html
        )

    except:

        return False

# =========================
# LOGIN
# =========================

def ensure_login(page):

    page.goto(
        "https://tcgfactory.com/es/",
        timeout=60000
    )

    page.wait_for_timeout(5000)

    # 🔥 COOKIES
    accept_cookies(page)

    page.wait_for_timeout(2000)

    # ✅ YA LOGUEADO
    if is_logged(page):

        print("✅ YA LOGUEADO")

        return

    print("🔐 SESIÓN CADUCADA → AUTOLOGIN")

    try:

        # 🔥 BOTÓN LOGIN REAL
        login_btn = page.locator(
            'a[title="Accede a tu cuenta de cliente"]'
        ).first

        login_btn.wait_for(
            state="visible",
            timeout=20000
        )

        login_btn.click(force=True)

        page.wait_for_timeout(5000)

        # 🔥 COOKIES OTRA VEZ
        accept_cookies(page)

        page.wait_for_timeout(2000)

        # 🔥 FORMULARIO REAL
        page.wait_for_selector(
            '#login-form',
            timeout=20000
        )

        # 🔥 INPUTS REALES
        email_input = page.locator(
            '#login-form input[type="email"]'
        ).first

        password_input = page.locator(
            '#login-form input[type="password"]'
        ).first

        email_input.wait_for(
            state="visible",
            timeout=20000
        )

        password_input.wait_for(
            state="visible",
            timeout=20000
        )

        # 🔥 EMAIL
        email_input.click(force=True)

        page.wait_for_timeout(500)

        email_input.fill("")

        page.wait_for_timeout(500)

        email_input.type(
            TCG_USER,
            delay=80
        )

        page.wait_for_timeout(1000)

        # 🔥 PASSWORD
        password_input.click(force=True)

        page.wait_for_timeout(500)

        password_input.fill("")

        page.wait_for_timeout(500)

        password_input.type(
            TCG_PASSWORD,
            delay=80
        )

        page.wait_for_timeout(1500)

        # 🔥 BOTÓN SUBMIT REAL
        submit_btn = page.locator(
            '#login-form button[type="submit"]'
        ).first

        submit_btn.wait_for(
            state="visible",
            timeout=20000
        )

        submit_btn.click(force=True)

        page.wait_for_timeout(10000)

        # 🔥 VALIDAR LOGIN
        page.goto(
            "https://tcgfactory.com/es/",
            timeout=60000
        )

        page.wait_for_timeout(5000)

        accept_cookies(page)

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
            timeout=30000
        )

        page.wait_for_selector(
            "h1",
            timeout=5000
        )

        accept_cookies(page)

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

    # PRECIO
    price = ""

    pvpr_match = re.search(
        r"PVPR.*?(\d{1,4}[,\.]\d{2})",
        body,
        re.IGNORECASE
    )

    if pvpr_match:

        price = normalize_price(
            pvpr_match.group(1)
        )

    else:

        try:

            price_el = page.locator(
                ".current-price, .price"
            ).first

            if price_el.count():

                price = normalize_price(
                    price_el.inner_text()
                )

        except:
            pass

    # EAN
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


    # PREORDER
    preorder = "no"
    preorder_date = ""

    match_reserva = re.search(
        r"Fecha límite de reserva:\s*(\d{2}-\d{2}-\d{4})",
        body
    )

    if match_reserva:

        preorder = "yes"
        preorder_date = match_reserva.group(1)

    # IMAGEN
    image = ""

    try:

        img = page.locator(
            "#bigpic, .product-cover img"
        ).first

        src = img.get_attribute("src")

        if src:

            if src.startswith("//"):

                src = "https:" + src

            elif src.startswith("/"):

                src = "https://tcgfactory.com" + src

            image = src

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
        "Imágenes": image,
        "URL externa": url,

        # 🔥 SOLO ESTO CAMBIADO
        "Meta: kume_gmc_availability": preorder,
        "Meta: kume_gmc_availability_date": preorder_date
    }

# =========================
# RUN
# =========================

def run(json_file, output_csv, limit):

    with open(json_file) as f:

        urls = json.load(f)

    with sync_playwright() as p:

        context = p.chromium.launch_persistent_context(
            USER_DATA_DIR,
            channel="chrome",
            headless=HEADLESS,
            args=["--start-maximized"]
        )

        main = (
            context.pages[0]
            if context.pages
            else context.new_page()
        )

        # 🔥 LOGIN ROBUSTO
        ensure_login(main)

        results = []

        new_products_found = 0

        for i in range(0, len(urls), MAX_TABS):

            batch = urls[i:i + MAX_TABS]

            pages = [
                context.new_page()
                for _ in batch
            ]

            for page, url in zip(pages, batch):

                try:

                    page.goto(
                        url,
                        timeout=30000
                    )

                except:
                    pass

            for page, url in zip(pages, batch):

                data = scrape(page, url)

                if data:

                    results.append(data)

                    new_products_found += 1

                    if limit > 0 and new_products_found >= limit:

                        break

                page.close()

            print(
                f"[{min(i + MAX_TABS, len(urls))}/{len(urls)}]"
            )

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
# RUN
# =========================

if __name__ == "__main__":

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
