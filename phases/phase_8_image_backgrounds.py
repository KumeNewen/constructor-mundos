import csv
import sys
import re
import hashlib
import random
from pathlib import Path
import unicodedata
import requests
from PIL import Image

# -----------------------------
# PATHS
# -----------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
BACKGROUNDS_DIR = BASE_DIR / "backgrounds"
FALLBACKS = [
    BACKGROUNDS_DIR / "BG_1200x1200_COLECCIONISMO_KUME_NEO.png",
    BACKGROUNDS_DIR / "BG_1200x1200_FUTURISTA_KUME_NEO.png",
    BACKGROUNDS_DIR / "BG_1200x1200_ENERGIA_KUME_NEO.png",
    BACKGROUNDS_DIR / "BG_1200x1200_GALERIA_KUME_NEO.png"
]

fallback_index = 0
OUTPUT_DIR = BASE_DIR / "output"
CACHE_DIR = OUTPUT_DIR / "cache"
COMPOSED_DIR = OUTPUT_DIR / "composed"

for d in [CACHE_DIR, COMPOSED_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# -----------------------------
# NORMALIZADOR
# -----------------------------
def norm(s):
    s = str(s or "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())

# -----------------------------
# CSV ROBUSTO (FIX REAL)
# -----------------------------
def load_csv(file_path):
    raw = file_path.read_text(encoding="utf-8-sig", errors="ignore")

    # 🔥 eliminar BOM oculto
    raw = raw.replace("\ufeff", "")

    lines = raw.splitlines()

    # 🔥 eliminar sep=
    if lines and "sep=" in lines[0].lower():
        lines = lines[1:]

    # 🔥 detectar delimitador real
    sample = lines[0]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","

    reader = csv.DictReader(lines, delimiter=delimiter)

    return list(reader), reader.fieldnames, delimiter

# -----------------------------
# IMÁGENES
# -----------------------------
def first_image(cell):
    if not isinstance(cell, str):
        return ""
    m = re.search(r"https?://[^\s,;]+", cell)
    return m.group(0) if m else ""

def rebuild_images(cell, new):
    parts = re.split(r"[,\s]+", cell or "")
    if parts:
        parts[0] = new
    return ",".join(parts)

def sha1(s):
    return hashlib.sha1(s.encode("utf-8", "ignore")).hexdigest()[:12]

def download(url, dest):
    try:
        r = requests.get(url, timeout=20)
        if r.status_code == 200:
            dest.write_bytes(r.content)
            return True
    except:
        pass
    return False

# -----------------------------
# BACKGROUND
# -----------------------------
def pick_background(category_cell):

    global fallback_index

    if category_cell:

        cats = re.split(r"[>,/|,]+", category_cell)
        cats_norm = [norm(c) for c in cats if c.strip()]

        for bg in BACKGROUNDS_DIR.glob("*"):

            bg_key = norm(bg.stem)

            for c in cats_norm:

                if bg_key in c or c in bg_key:

                    return bg

    bg = FALLBACKS[fallback_index]

    fallback_index = (fallback_index + 1) % len(FALLBACKS)

    return bg

# -----------------------------
# REMOVE BG
# -----------------------------
def remove_white_bg(img):
    img = img.convert("RGBA")
    new_data = []

    for r, g, b, a in img.getdata():
        if r > 245 and g > 245 and b > 245:
            new_data.append((255, 255, 255, 0))
        else:
            new_data.append((r, g, b, a))

    img.putdata(new_data)
    return img

# -----------------------------
# COMPOSE
# -----------------------------
def compose(fg_path, bg_path, out):
    fg = Image.open(fg_path)
    fg = remove_white_bg(fg)

    bg = Image.open(bg_path).convert("RGBA")

    W, H = bg.size
    fw, fh = fg.size

    scale = min((W * 0.75) / fw, (H * 0.75) / fh)
    fg = fg.resize((int(fw * scale), int(fh * scale)))

    x = (W - fg.size[0]) // 2
    y = (H - fg.size[1]) // 2

    bg.alpha_composite(fg, (x, y))
    bg.save(out, "PNG")

# -----------------------------
# MAIN
# -----------------------------
def main():

    if len(sys.argv) < 3:
        print("Uso: python script.py input.csv output.csv")
        sys.exit(1)

    input_csv = Path(sys.argv[1])
    output_csv = Path(sys.argv[2])

    rows, headers, delimiter = load_csv(input_csv)

    img_col = "Imágenes"
    cat_col = None

    for h in headers:
        if "categor" in norm(h):
            cat_col = h
            break

    if img_col not in headers:
        print("❌ No existe columna 'Imágenes'")
        print(headers)
        sys.exit(1)

    for r in rows:
        cell = r.get(img_col, "")
        url = first_image(cell)

        if not url:
            continue

        h = sha1(url)

        cache = CACHE_DIR / f"{h}.png"
        if not cache.exists():
            if not download(url, cache):
                continue

        category = r.get(cat_col, "") if cat_col else ""
        bg = pick_background(category)

        if not bg:
            continue

        out = COMPOSED_DIR / f"{h}.png"
        compose(cache, bg, out)

        r[img_col] = rebuild_images(cell, str(out.resolve()))

    with output_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)

    print("✅ OK")

if __name__ == "__main__":
    main()