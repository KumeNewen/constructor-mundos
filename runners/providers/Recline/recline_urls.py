import os
import re
import json
import sys
import importlib.util
from pathlib import Path

sys.path.append(
    str(Path(__file__).resolve().parents[3])
)

from runners.environment import HEADLESS, BASE_PATH

from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# 🔥 PERFIL PERSISTENTE REAL
USER_DATA_DIR = f"{BASE_PATH}/playwright_profiles/recline"

# =========================
# ENV LOGIN
# =========================

load_dotenv()

RECLINE_USER = os.getenv("RECLINE_USER")
RECLINE_PASSWORD = os.getenv("RECLINE_PASSWORD")

# =========================
# CONFIG DINÁMICA (LOCAL)
# =========================

CONFIG_PATH = os.path.join(BASE_DIR, "recline_config.py")

if not os.path.exists(CONFIG_PATH):
    print("❌ Falta recline_config.py")
    sys.exit(1)

spec = importlib.util.spec_from_file_location(
    "recline_config",
    CONFIG_PATH
)

config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)

if not hasattr(config, "ALLOWED_CATEGORIES"):
    print("❌ ALLOWED_CATEGORIES no definido")
    sys.exit(1)

ALLOWED_CATEGORIES = config.ALLOWED_CATEGORIES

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

def accept_cookies(page):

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

# =========================
# EXTRAER URLS
# =========================

def extract_product_urls(page):

    urls = set()

    try:

        links = page.locator("a").all()

        for a in links:

            href = a.get_attribute("href")

            if not href:
                continue

            if re.search(r"-\d{12}$", href):

                if href.startswith("/"):
                    href = "https://rec-line.com" + href

                urls.add(href)

    except:
        pass

    return urls

# =========================
# LOGIN
# =========================

def ensure_login(page):

    page.goto(
        "https://rec-line.com/",
        timeout=60000
    )

    page.wait_for_timeout(5000)

    accept_cookies(page)

    page.wait_for_timeout(2000)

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

        page.wait_for_timeout(5000)

        accept_cookies(page)

        page.wait_for_timeout(2000)

        # 🔥 BLOQUE DERECHO REAL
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
# SCRAPER
# =========================

def scrape_all(output_file):

    all_urls = set()

    with sync_playwright() as p:

        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            channel="chrome",
            headless=HEADLESS,
            args=["--start-maximized"]
        )

        page = (
            context.pages[0]
            if context.pages
            else context.new_page()
        )

        ensure_login(page)

        for category in ALLOWED_CATEGORIES:

            print(f"\n📦 CATEGORIA: {category}")

            page_num = 1

            while True:

                if page_num == 1:
                    url = category
                else:
                    separador = "&" if "?" in category else "?"
                    url = f"{category}{separador}pag={page_num}"

                try:

                    page.goto(
                        url,
                        timeout=60000
                    )

                    page.wait_for_timeout(3000)

                    accept_cookies(page)

                except:

                    break

                found = extract_product_urls(page)

                if not found:

                    print(
                        f"❌ Página {page_num} sin resultados → fin"
                    )

                    break

                print(
                    f"✅ Página {page_num}: {len(found)} URLs"
                )

                all_urls.update(found)

                page_num += 1

        with open(
            output_file,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                sorted(list(all_urls)),
                f,
                indent=2
            )

        print(f"\n💾 URLs guardadas: {len(all_urls)}")

        context.close()

# =========================
# RUN
# =========================

if __name__ == "__main__":

    if len(sys.argv) != 2:

        print(
            "Uso: python recline_urls.py <OUTPUT_JSON>"
        )

        sys.exit(1)

    scrape_all(sys.argv[1])
