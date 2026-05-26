import os
import json
import sys
from urllib.parse import urljoin
from pathlib import Path

from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

sys.path.append(
    str(Path(__file__).resolve().parents[3])
)

from runners.environment import HEADLESS, BASE_PATH

sys.path.append(os.path.dirname(__file__))
from tcg_config import ALLOWED_CATEGORIES

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 🔥 PERFIL PERSISTENTE REAL
USER_DATA_DIR = f"{BASE_PATH}/playwright_profiles/tcgfactory"

MAX_PAGES = 3

OUTPUT_JSON = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    BASE_DIR,
    "urls_tcg.json"
)

# =========================
# ENV
# =========================

load_dotenv()

TCG_USER = os.getenv("TCG_USER")
TCG_PASSWORD = os.getenv("TCG_PASSWORD")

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
# LOGIN PERSISTENTE REAL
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

        # 🔥 BOTÓN INICIAR SESIÓN REAL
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

        # 🔥 ESPERAR FORMULARIO REAL
        page.wait_for_selector(
            '#login-form',
            timeout=20000
        )

        # 🔥 INPUT EMAIL REAL
        email_input = page.locator(
            '#login-form input[type="email"]'
        ).first

        # 🔥 INPUT PASSWORD REAL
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

        # 🔥 BOTÓN LOGIN REAL
        submit_btn = page.locator(
            '#login-form button[type="submit"]'
        ).first

        submit_btn.wait_for(
            state="visible",
            timeout=20000
        )

        submit_btn.click(force=True)

        page.wait_for_timeout(10000)

        # 🔥 VALIDACIÓN FINAL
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
# EXTRACTOR
# =========================

def extract_product_urls(page):

    urls = []

    products = page.locator(
        ".product-miniature a"
    ).all()

    for link in products:

        try:

            href = link.get_attribute("href")

        except:
            continue

        if not href:
            continue

        if "/distribucion/" in href:

            full_url = urljoin(
                "https://tcgfactory.com",
                href
            )

            urls.append(full_url)

    return list(set(urls))

# =========================
# MAIN
# =========================

def run(output_path):

    with sync_playwright() as p:

        context = p.chromium.launch_persistent_context(
            USER_DATA_DIR,
            channel="chrome",
            headless=HEADLESS,
            args=["--start-maximized"]
        )

        page = (
            context.pages[0]
            if context.pages
            else context.new_page()
        )

        # 🔥 LOGIN ROBUSTO
        ensure_login(page)

        all_urls = []

        for category in ALLOWED_CATEGORIES:

            print(f"\n📦 CATEGORIA: {category}")

            for i in range(1, MAX_PAGES + 1):

                url = f"{category}?page={i}"

                print(f"Página {i}...")

                try:

                    page.goto(
                        url,
                        timeout=30000
                    )

                    page.wait_for_timeout(3000)

                    accept_cookies(page)

                except:

                    print("❌ Error cargando página")

                    continue

                urls = extract_product_urls(page)

                print(f"→ {len(urls)} encontrados")

                all_urls.extend(urls)

        all_urls = list(set(all_urls))

        os.makedirs(
            os.path.dirname(output_path),
            exist_ok=True
        )

        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                all_urls,
                f,
                indent=2
            )

        print(f"\n✅ URLs guardadas: {len(all_urls)}")
        print(f"📁 Archivo: {output_path}")

        context.close()

# =========================
# RUN
# =========================

if __name__ == "__main__":

    run(OUTPUT_JSON)
