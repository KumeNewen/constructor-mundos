import csv
import sys
import re
import base64
from pathlib import Path
import requests

WP_URL = "https://www.kume-newen.com/wp-json/wp/v2/media"
WP_USER = "Vicente"
WP_PASS = "yBXg Wzw9 VvGD LckJ 1J86 Bu33"


def get_headers():
    creds = f"{WP_USER}:{WP_PASS}"
    token = base64.b64encode(creds.encode()).decode()
    return {"Authorization": f"Basic {token}"}


def load_csv(file_path):
    raw = Path(file_path).read_text(encoding="utf-8-sig", errors="ignore")
    raw = raw.replace("\ufeff", "")
    lines = raw.splitlines()

    if lines and "sep=" in lines[0].lower():
        lines = lines[1:]

    sample = lines[0] if lines else ""
    delimiter = ";" if sample.count(";") > sample.count(",") else ","

    reader = csv.DictReader(lines, delimiter=delimiter)
    return list(reader), reader.fieldnames, delimiter


# 🔴 DETECCIÓN 100% CONTROLADA
def find_image_column(headers):

    # prioridad absoluta exacta
    for h in headers:
        if h and h.strip().lower() == "imágenes":
            return h

    for h in headers:
        if h and h.strip().lower() == "imagenes":
            return h

    # fallback MUY controlado
    for h in headers:
        if h and h.lower().startswith("imágenes"):
            return h

    return None


def parse_images(cell):
    if not cell:
        return []
    return re.split(r"\s*[;,]\s*|\s{2,}", str(cell).strip())


def rebuild_images(images):
    return ",".join(images)


def detect_mime(path):
    ext = path.suffix.lower()
    if ext == ".png":
        return "image/png"
    if ext in [".jpg", ".jpeg"]:
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    return "application/octet-stream"


def fix_path(p):
    # 🔴 normalización completa
    p = p.replace("\\", "/")
    return Path(p)


def upload_image(local_path):
    try:
        path = fix_path(local_path)

        if not path.exists():
            print("NO EXISTE:", path)
            return None

        headers = get_headers()

        with open(path, "rb") as f:
            files = {
                "file": (path.name, f, detect_mime(path))
            }

            response = requests.post(WP_URL, headers=headers, files=files, timeout=30)

        if response.status_code in [200, 201]:
            return response.json().get("source_url")

        print("ERROR WP:", response.status_code, response.text)

    except Exception as e:
        print("ERROR SUBIDA:", local_path, str(e))

    return None


def main():

    if len(sys.argv) < 3:
        print("Uso: python phase_8_5_upload_images.py input.csv output.csv")
        sys.exit(1)

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    rows, headers, delimiter = load_csv(input_csv)

    img_col = find_image_column(headers)

    if not img_col:
        print("❌ NO SE ENCONTRÓ COLUMNA 'Imágenes'")
        sys.exit(1)

    uploaded = 0
    skipped = 0
    failed = 0

    for r in rows:

        cell = r.get(img_col, "")
        images = parse_images(cell)

        if not images:
            skipped += 1
            continue

        new_images = []

        for img in images:

            # ya es URL
            if img.startswith("http"):
                new_images.append(img)
                skipped += 1
                continue

            new_url = upload_image(img)

            if new_url:
                new_images.append(new_url)
                uploaded += 1
            else:
                new_images.append(img)
                failed += 1

        r[img_col] = rebuild_images(new_images)

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)

    print("✅ FASE 8.5 COMPLETADA")
    print(f"UPLOADED: {uploaded} | SKIPPED: {skipped} | FAILED: {failed}")


if __name__ == "__main__":
    main()