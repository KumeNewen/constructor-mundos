from pathlib import Path
from playwright.sync_api import sync_playwright

PROFILE_PATH = Path(__file__).resolve().parent / "ociostock_profile"
LOGIN_URL = "https://www.ociostock.com/"

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_PATH),
        headless=False
    )

    page = context.new_page()
    page.goto(LOGIN_URL, wait_until="domcontentloaded")

    print("Haz login manual si hace falta. Cuando ya estés dentro, pulsa ENTER aquí.")
    input()

    context.close()