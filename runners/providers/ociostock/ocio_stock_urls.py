import os
import sys
import json
from pathlib import Path

sys.path.append(
    str(Path(__file__).resolve().parents[3])
)

from runners.environment import HEADLESS, BASE_PATH

from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from ocio_stock_config import ALLOWED_CATEGORIES

# =========================
# CONFIG
# =========================

BASE_DIR = Path(__file__).resolve().parent

# 🔥 PERFIL REAL PERSISTENTE
USER_DATA_DIR = f"{BASE_PATH}/playwright_profiles/ociostock" if BASE_PATH else r"C:\KumeProfiles\OcioStockProfile"

WAIT = 8000

# =========================
# ENV LOGIN
# =========================

load_dotenv()

OCIO_USER = os.getenv("OCIOSTOCK_USER")
OCIO_PASSWORD = os.getenv("OCIOSTOCK_PASSWORD")

# =========================
# LOGIN HELPERS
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


# =========================
# LOGIN
# =========================

def ensure_logged(page):

    page.goto("https://www.ociostock.com/", timeout=60000)
    page.wait_for_timeout(3000)

    # ✅ SESIÓN YA VÁLIDA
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

        # 🔥 ABRIR LOGIN DESPLEGABLE
        page.screenshot(path="ociostock_vps.png")
        page.locator("#atitLoginTop").click()

        page.wait_for_timeout(7000)

        # 🔥 USERNAME
        page.locator('input[type="text"]').first.fill(OCIO_USER)

        # 🔥 PASSWORD
        page.locator('input[type="password"]').first.fill(OCIO_PASSWORD)

        # 🔥 LOGIN
        page.locator("text=ENTRAR").click()

        page.wait_for_timeout(7000)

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

def collect_products(page, url):

    try:

        page.goto(
            url,
            wait_until="networkidle",
            timeout=60000
        )

    except:

        print(f"❌ Error cargando {url}")

        return []

    page.wait_for_timeout(WAIT)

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

    stable_rounds = 0
    last_count = 0

    for _ in range(200):

        page.mouse.wheel(0, 5000)

        page.wait_for_timeout(5000)

        current_count = page.locator('a[href*="-p-"]').count()

        if current_count == last_count:
            stable_rounds += 1
        else:
            stable_rounds = 0

        if stable_rounds >= 5:
            break

        last_count = current_count

    try:

        urls = page.evaluate("""
        () => Array.from(
            document.querySelectorAll('a[href*="-p-"]')
        ).map(a => a.href)
        """)

    except:

        return []

    return list(set(urls or []))


# =========================
# MAIN
# =========================

def run(output_file):

    output_path = Path(output_file)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with sync_playwright() as p:

        # 🔥 CHROME REAL + PERFIL PERSISTENTE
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

        # 🔥 LOGIN INTELIGENTE
        ensure_logged(page)

        all_urls = []

        for cat in ALLOWED_CATEGORIES:

            print(f"\n===== {cat} =====")

            urls = collect_products(page, cat)

            print(f"Detectadas: {len(urls)}")

            all_urls.extend(urls)

        all_urls = list(set(all_urls))

        print(f"\nTOTAL URLs únicas: {len(all_urls)}")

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

        print(f"\n📁 Archivo generado: {output_path}")

        context.close()


# =========================
# ENTRYPOINT
# =========================

if __name__ == "__main__":

    if len(sys.argv) < 2:

        print("Uso: python ocio_stock_urls.py output.json")

        sys.exit()

    run(sys.argv[1])