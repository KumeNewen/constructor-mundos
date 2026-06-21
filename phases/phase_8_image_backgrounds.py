import csv
import sys
import re
import hashlib
import time
from pathlib import Path
import unicodedata
import requests
from PIL import Image, UnidentifiedImageError
from concurrent.futures import ThreadPoolExecutor, as_completed

# =========================================================
# 🔥 IMPORTACIÓN DE LOGGER_CONFIG
# =========================================================
RAIZ_PROYECTO = Path(__file__).resolve().parents[1]
if str(RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROYECTO))

try:
    from logger_config import setup_logger
except ImportError as e:
    print(f"❌ Error importando logger_config. Ruta buscada: {RAIZ_PROYECTO}")
    sys.exit(1)

# =========================
# LOGGER
# =========================
logger = setup_logger("phase_8_backgrounds")

# =========================================================
# CONFIGURACIÓN LOCAL (SIN DEPENDENCIA DE CONFIG.PY)
# =========================================================
BASE_DIR = Path(__file__).resolve().parent.parent
BACKGROUNDS_DIR = BASE_DIR / "backgrounds"
OUTPUT_DIR = BASE_DIR / "output"
CACHE_DIR = OUTPUT_DIR / "cache"
COMPOSED_DIR = OUTPUT_DIR / "composed"

MAX_WORKERS_DOWNLOAD = 8
DOWNLOAD_TIMEOUT = 20
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 2

# =========================
# PATHS DERIVADOS
# =========================
for d in [CACHE_DIR, COMPOSED_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# =========================
# FALLBACK INDEX (para rotación)
# =========================
fallback_index = 0

# =========================================================
# KEYWORD_BG_MAP y FALLBACK_BACKGROUNDS (definidos localmente)
# =========================================================
KEYWORD_BG_MAP = {
    "anime": "BG_ANIME_KUME_NEO.png",
    "naruto": "BG_ANIME_KUME_NEO.png",
    "dragon ball": "BG_ANIME_KUME_NEO.png",
    "dragonball": "BG_ANIME_KUME_NEO.png",
    "one piece": "BG_ANIME_KUME_NEO.png",
    "onepiece": "BG_ANIME_KUME_NEO.png",
    "demon slayer": "BG_ANIME_KUME_NEO.png",
    "kimetsu": "BG_ANIME_KUME_NEO.png",
    "jujutsu": "BG_ANIME_KUME_NEO.png",
    "chainsaw": "BG_ANIME_KUME_NEO.png",
    "bleach": "BG_ANIME_KUME_NEO.png",
    "pokemon": "BG_ANIME_KUME_NEO.png",
    "pokémon": "BG_ANIME_KUME_NEO.png",
    "cine": "BG_CINE_KUME_NEO.png",
    "peliculas": "BG_CINE_KUME_NEO.png",
    "star wars": "BG_CINE_KUME_NEO.png",
    "harry potter": "BG_CINE_KUME_NEO.png",
    "señor de los anillos": "BG_CINE_KUME_NEO.png",
    "jurassic": "BG_CINE_KUME_NEO.png",
    "marvel": "BG_COMICS_KUME_NEO.png",
    "dc": "BG_COMICS_KUME_NEO.png",
    "batman": "BG_COMICS_KUME_NEO.png",
    "spiderman": "BG_COMICS_KUME_NEO.png",
    "avengers": "BG_COMICS_KUME_NEO.png",
    "series": "BG_SERIES_KUME_NEO.png",
    "stranger things": "BG_SERIES_KUME_NEO.png",
    "game of thrones": "BG_SERIES_KUME_NEO.png",
    "juego de tronos": "BG_SERIES_KUME_NEO.png",
    "walking dead": "BG_SERIES_KUME_NEO.png",
    "musica": "BG_MUSICA_KUME_NEO.png",
    "música": "BG_MUSICA_KUME_NEO.png",
    "rock": "BG_MUSICA_KUME_NEO.png",
    "metallica": "BG_MUSICA_KUME_NEO.png",
    "beatles": "BG_MUSICA_KUME_NEO.png",
    "queen": "BG_MUSICA_KUME_NEO.png",
    "videojuegos": "BG_VIDEOJUEGOS_KUME_NEO.png",
    "gaming": "BG_VIDEOJUEGOS_KUME_NEO.png",
    "mario": "BG_VIDEOJUEGOS_KUME_NEO.png",
    "zelda": "BG_VIDEOJUEGOS_KUME_NEO.png",
    "sonic": "BG_VIDEOJUEGOS_KUME_NEO.png",
    "fortnite": "BG_VIDEOJUEGOS_KUME_NEO.png",
    "minecraft": "BG_VIDEOJUEGOS_KUME_NEO.png",
    "deportes": "BG_DEPORTES_KUME_NEO.png",
    "nba": "BG_DEPORTES_KUME_NEO.png",
    "futbol": "BG_DEPORTES_KUME_NEO.png",
    "fútbol": "BG_DEPORTES_KUME_NEO.png",
    "wwe": "BG_DEPORTES_KUME_NEO.png",
    "disney": "BG_DISNEY_KUME_NEO.png",
    "mickey": "BG_DISNEY_KUME_NEO.png",
    "pixar": "BG_DISNEY_KUME_NEO.png",
}

FALLBACK_BACKGROUNDS = [
    BACKGROUNDS_DIR / "BG_1200x1200_COLECCIONISMO_KUME_NEO.png",
    BACKGROUNDS_DIR / "BG_1200x1200_FUTURISTA_KUME_NEO.png",
    BACKGROUNDS_DIR / "BG_1200x1200_COMICS_KUME_NEO.png",
    BACKGROUNDS_DIR / "BG_1200x1200_GALERIA_KUME_NEO.png"
]

# =========================
# NORMALIZADOR
# =========================
def norm(s):
    s = str(s or "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())

# =========================
# CSV
# =========================
def load_csv(file_path):
    raw = file_path.read_text(encoding="utf-8-sig", errors="ignore")
    raw = raw.replace("\ufeff", "")
    lines = raw.splitlines()
    if lines and "sep=" in lines[0].lower():
        lines = lines[1:]
    sample = lines[0] if lines else ""
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(lines, delimiter=delimiter)
    return list(reader), reader.fieldnames, delimiter

# =========================
# IMÁGENES
# =========================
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

# =========================
# DESCARGA CON REINTENTOS (USANDO CONFIG LOCAL)
# =========================
def download_image(url):
    h = sha1(url)
    cache = CACHE_DIR / f"{h}.png"
    if cache.exists():
        return cache

    for intento in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(url, timeout=DOWNLOAD_TIMEOUT)
            if r.status_code == 200:
                cache.write_bytes(r.content)
                logger.info(f"✅ Descargada: {url}")
                return cache
            else:
                logger.warning(f"⚠️ Error {r.status_code} descargando {url} (intento {intento}/{MAX_RETRIES})")
                time.sleep(RETRY_BACKOFF ** intento)
        except Exception as e:
            logger.warning(f"⚠️ Error en descarga (intento {intento}/{MAX_RETRIES}): {e}")
            time.sleep(RETRY_BACKOFF ** intento)
    logger.error(f"❌ Fallo definitivo al descargar {url}")
    return None

# =========================
# FONDO INTELIGENTE (USANDO KEYWORD_BG_MAP LOCAL)
# =========================
def pick_background_intelligent(category_cell, nombre_cell=""):
    global fallback_index
    texto_completo = f"{category_cell} {nombre_cell}".lower()
    for keyword, bg_filename in KEYWORD_BG_MAP.items():
        if keyword in texto_completo:
            bg_path = BACKGROUNDS_DIR / bg_filename
            if bg_path.exists():
                logger.info(f"🎯 Fondo asignado por keyword '{keyword}': {bg_filename}")
                return bg_path
            else:
                logger.warning(f"⚠️ Fondo {bg_filename} no encontrado")
    # Fallback rotativo
    bg = FALLBACK_BACKGROUNDS[fallback_index]
    fallback_index = (fallback_index + 1) % len(FALLBACK_BACKGROUNDS)
    logger.info(f"🔄 Fondo fallback: {bg.name}")
    return bg

# =========================
# ELIMINAR FONDO BLANCO
# =========================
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

# =========================
# COMPOSICIÓN ULTRA ROBUSTA
# =========================
def compose(fg_path, bg_path, out):
    try:
        try:
            fg = Image.open(fg_path)
        except Exception as e:
            logger.error(f"❌ No se pudo abrir la imagen del producto: {fg_path} - {e}")
            raise

        if fg.mode != 'RGBA':
            fg = fg.convert('RGBA')

        fg = remove_white_bg(fg)

        try:
            bg = Image.open(bg_path).convert("RGBA")
        except Exception as e:
            logger.error(f"❌ No se pudo abrir el fondo: {bg_path} - {e}")
            raise

        W, H = bg.size
        fw, fh = fg.size
        scale = min((W * 0.75) / fw, (H * 0.75) / fh)
        nuevo_ancho = int(fw * scale)
        nuevo_alto = int(fh * scale)

        try:
            fg = fg.resize((nuevo_ancho, nuevo_alto), Image.LANCZOS)
        except Exception as e:
            logger.warning(f"⚠️ Error al redimensionar, usando tamaño original: {e}")

        x = (W - nuevo_ancho) // 2
        y = (H - nuevo_alto) // 2

        try:
            bg.paste(fg, (x, y), fg)
        except Exception as e:
            logger.warning(f"⚠️ Error en paste con máscara, intentando sin máscara: {e}")
            bg.paste(fg, (x, y))

        bg.save(out, "PNG")
        logger.info(f"🖼️ Compuesta imagen: {out}")

    except Exception as e:
        logger.error(f"❌ Error en compose: {e}")
        raise

# =========================
# MAIN
# =========================
def main():
    logger.info("🚀 INICIO FASE 8 (IMÁGENES CON FONDO INTELIGENTE)")

    if len(sys.argv) < 3:
        logger.error("Uso: python script.py input.csv output.csv")
        sys.exit(1)

    input_csv = Path(sys.argv[1])
    output_csv = Path(sys.argv[2])

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    rows, headers, delimiter = load_csv(input_csv)

    img_col = "Imágenes"
    cat_col = None
    name_col = None

    for h in headers:
        h_norm = norm(h)
        if "categor" in h_norm:
            cat_col = h
        if "nombre" in h_norm:
            name_col = h

    if img_col not in headers:
        logger.error("❌ No existe columna 'Imágenes'")
        sys.exit(1)

    # Recopilar URLs
    urls_to_download = []
    for r in rows:
        cell = r.get(img_col, "")
        url = first_image(cell)
        if url:
            urls_to_download.append(url)

    logger.info(f"📊 {len(urls_to_download)} imágenes a procesar")

    # Descargar en paralelo (usando MAX_WORKERS_DOWNLOAD local)
    downloaded = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_DOWNLOAD) as executor:
        future_to_url = {executor.submit(download_image, url): url for url in urls_to_download}
        for future in as_completed(future_to_url):
            url = future_to_url[future]
            try:
                cache_path = future.result()
                if cache_path:
                    downloaded[url] = cache_path
            except Exception as e:
                logger.error(f"Error descargando {url}: {e}")

    # Procesar cada fila
    procesadas = 0
    exitosas = 0
    fallidas = 0

    for r in rows:
        cell = r.get(img_col, "")
        url = first_image(cell)
        if not url:
            continue

        procesadas += 1
        cache = downloaded.get(url)
        if not cache:
            logger.error(f"❌ No se pudo descargar: {url}")
            fallidas += 1
            continue

        # Validar imagen
        try:
            test_img = Image.open(cache)
            test_img.verify()
            test_img.close()
        except Exception as e:
            logger.error(f"❌ Imagen corrupta o inválida: {cache} - {e}")
            fallidas += 1
            continue

        category = r.get(cat_col, "") if cat_col else ""
        nombre = r.get(name_col, "") if name_col else ""
        bg = pick_background_intelligent(category, nombre)

        if not bg:
            logger.error(f"❌ No se encontró fondo para: {url}")
            fallidas += 1
            continue

        h = sha1(url)
        out = COMPOSED_DIR / f"{h}.png"
        try:
            compose(cache, bg, out)
            r[img_col] = rebuild_images(cell, str(out.resolve()))
            exitosas += 1
        except Exception as e:
            logger.error(f"❌ Error al componer imagen {url}: {e}")
            fallidas += 1

    with output_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)

    logger.info(f"✅ FASE 8 COMPLETADA")
    logger.info(f"   - Procesadas: {procesadas}")
    logger.info(f"   - Exitosas: {exitosas}")
    logger.info(f"   - Fallidas: {fallidas}")
    logger.info(f"📁 Salida: {output_csv}")

if __name__ == "__main__":
    main()