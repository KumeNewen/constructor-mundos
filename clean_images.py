import os
import time
from pathlib import Path

BASE = Path.cwd() / "output"

FOLDERS = [
    BASE / "composed",
    BASE / "cache",
    BASE / "cache_downloads"
]

MAX_AGE_HOURS = 48
NOW = time.time()
MAX_AGE_SECONDS = MAX_AGE_HOURS * 3600


def clean_folder(folder):
    if not folder.exists():
        return

    for file in folder.glob("*"):
        try:
            if file.is_file():
                file_age = NOW - file.stat().st_mtime

                if file_age > MAX_AGE_SECONDS:
                    file.unlink()
                    print(f"🧹 Borrado: {file}")
        except Exception as e:
            print(f"❌ Error con {file}: {e}")


def main():
    print("🧹 LIMPIANDO IMÁGENES ANTIGUAS...\n")

    for folder in FOLDERS:
        print(f"→ Revisando: {folder}")
        clean_folder(folder)

    print("\n✅ LIMPIEZA COMPLETADA")


if __name__ == "__main__":
    main()