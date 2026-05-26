import subprocess
from pathlib import Path

BASE = Path(__file__).parent

# 🔧 CONFIGURACIÓN
JSON_FILE = "urls.json"
OUTPUT_CSV = "output.csv"
LIMIT = 999999  # puedes cambiarlo si quieres limitar


def run_step(cmd):
    result = subprocess.run(cmd, cwd=BASE)
    if result.returncode != 0:
        raise Exception(f"Error ejecutando: {' '.join(cmd)}")


def main():

    print("🚀 OCIOSTOCK PIPELINE START")

    # 1. GENERAR URLs (JSON)
    print("🔗 Generando URLs...")
    run_step(["python", "ocio_stock_urls.py", JSON_FILE])

    # 2. GENERAR CSV
    print("📦 Generando CSV...")
    run_step(["python", "ocio_stock_from_urls.py", JSON_FILE, OUTPUT_CSV, str(LIMIT)])

    print("✅ OCIOSTOCK PIPELINE COMPLETADO")


if __name__ == "__main__":
    main()