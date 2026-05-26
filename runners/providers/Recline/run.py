import subprocess
from pathlib import Path

BASE = Path(__file__).parent

# 🔧 CONFIG
JSON_FILE = "urls_recline.json"
OUTPUT_CSV = "output.csv"
LIMIT = 999999


def run_step(cmd):
    result = subprocess.run(cmd, cwd=BASE)
    if result.returncode != 0:
        raise Exception(f"Error ejecutando: {' '.join(cmd)}")


def main():

    print("🚀 RECLINE PIPELINE START")

    # 1. GENERAR URLs
    print("🔗 Generando URLs...")
    run_step(["python", "redline_urls.py"])

    # 2. GENERAR CSV
    print("📦 Generando CSV...")
    run_step(["python", "redline_from_urls.py", JSON_FILE, OUTPUT_CSV, str(LIMIT)])

    print("✅ RECLINE PIPELINE COMPLETADO")


if __name__ == "__main__":
    main()