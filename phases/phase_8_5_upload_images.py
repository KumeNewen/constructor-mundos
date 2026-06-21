import csv
import sys
import re
import base64
import time
from pathlib import Path
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv

load_dotenv()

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
logger = setup_logger("phase_8_5_upload")

# =========================================================
# CONFIGURACIÓN LOCAL (SIN DEPENDENCIA DE CONFIG.PY)
# =========================================================
MAX_WORKERS_UPLOAD = 1  # 🔥 SUBIDA SECUENCIAL (EVITA SATURACIÓN)
REQUEST_TIMEOUT = 60     # 🔥 MÁS TIEMPO PARA CADA SUBIDA
MAX_RETRIES = 10         # 🔥 MUCHOS REINTENTOS
RETRY_BACKOFF = 2        # 🔥 BACKOFF EXPONENCIAL (2s, 4s, 8s, 16s, 32s...)

# =========================================================
# CREDENCIALES (desde .env) CON VALOR POR DEFECTO
# =========================================================
import os
WP_URL = os.getenv("WP_URL", "https://www.kume-newen.com") + "/wp-json/wp/v2/media"
WP_USER = os.getenv("WP_USER", "Vicente")
WP_PASS = os.getenv("WP_PASS", "yBXg Wzw9 VvGD LckJ 1J86 Bu33")

def get_headers():
    creds = f"{WP_USER}:{WP_PASS}"
    token = base64.b64encode(creds.encode()).decode()
    return {"Authorization": f"Basic {token}"}

# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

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


def find_image_column(headers):
    for h in headers:
        if h and h.strip().lower() == "imágenes":
            return h
    for h in headers:
        if h and h.strip().lower() == "imagenes":
            return h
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
    return Path(p.replace("\\", "/"))


def upload_single_image(local_path, max_retries=MAX_RETRIES):
    """
    Sube una imagen a WordPress con reintentos automáticos INFALIBLES.
    """
    path = fix_path(local_path)
    if not path.exists():
        logger.error(f"❌ Archivo NO EXISTE: {path}")
        return None

    for intento in range(1, max_retries + 1):
        try:
            headers = get_headers()
            with open(path, "rb") as f:
                files = {
                    "file": (path.name, f, detect_mime(path))
                }
                logger.info(f"📤 Subiendo {path.name} (intento {intento}/{max_retries})...")
                response = requests.post(WP_URL, headers=headers, files=files, timeout=REQUEST_TIMEOUT)

            # ✅ ÉXITO
            if response.status_code in [200, 201]:
                url = response.json().get("source_url")
                logger.info(f"✅ Subida exitosa: {path.name} → {url}")
                return url

            # ⚠️ ERRORES RECUPERABLES (502, 503, 429, 500)
            elif response.status_code in [502, 503, 429, 500]:
                espera = RETRY_BACKOFF ** intento
                logger.warning(f"⚠️ Error {response.status_code} (intento {intento}/{max_retries}), esperando {espera}s...")
                time.sleep(espera)
                continue

            # ❌ ERRORES NO RECUPERABLES
            else:
                logger.error(f"❌ Error WP {response.status_code}: {response.text[:200]}")
                # No reintentamos, devolvemos None

        except requests.exceptions.Timeout:
            logger.warning(f"⏳ Timeout en {path.name} (intento {intento}/{max_retries}), reintentando...")
            time.sleep(RETRY_BACKOFF ** intento)
            continue

        except Exception as e:
            logger.error(f"❌ Error al subir {path.name} (intento {intento}/{max_retries}): {e}")
            time.sleep(RETRY_BACKOFF ** intento)
            continue

    # Si llegamos aquí, agotamos todos los reintentos
    logger.error(f"❌ Fallo definitivo al subir {path.name} después de {max_retries} intentos")
    return None


def main():
    logger.info("🚀 INICIO FASE 8.5 (SUBIDA DE IMÁGENES A WORDPRESS) - INFALIBLE")

    if len(sys.argv) < 3:
        logger.error("Uso: python phase_8_5_upload_images.py input.csv output.csv")
        sys.exit(1)

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    rows, headers, delimiter = load_csv(input_csv)

    img_col = find_image_column(headers)

    if not img_col:
        logger.error("❌ NO SE ENCONTRÓ COLUMNA 'Imágenes'")
        sys.exit(1)

    # Recopilar todas las imágenes locales a subir
    images_to_upload = []
    for r in rows:
        cell = r.get(img_col, "")
        images = parse_images(cell)
        for img in images:
            if not img.startswith("http"):
                images_to_upload.append(img)

    logger.info(f"📊 {len(images_to_upload)} imágenes locales a subir")

    if not images_to_upload:
        logger.info("✅ No hay imágenes locales para subir")
        with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=headers, delimiter=delimiter)
            writer.writeheader()
            writer.writerows(rows)
        return

    # Subir en paralelo (con MAX_WORKERS_UPLOAD = 1, es secuencial)
    uploaded_urls = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_UPLOAD) as executor:
        future_to_path = {executor.submit(upload_single_image, path): path for path in images_to_upload}
        for future in as_completed(future_to_path):
            path = future_to_path[future]
            try:
                url = future.result()
                if url:
                    uploaded_urls[path] = url
                else:
                    logger.error(f"❌ Fallo definitivo al subir {path}")
            except Exception as e:
                logger.error(f"Error subiendo {path}: {e}")

    # Actualizar el CSV con las URLs subidas
    for r in rows:
        cell = r.get(img_col, "")
        images = parse_images(cell)
        new_images = []
        for img in images:
            if img.startswith("http"):
                new_images.append(img)
            else:
                new_url = uploaded_urls.get(img)
                if new_url:
                    new_images.append(new_url)
                else:
                    new_images.append(img)  # mantener la ruta local si falló
        r[img_col] = rebuild_images(new_images)

    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)

    logger.info(f"✅ FASE 8.5 COMPLETADA")
    logger.info(f"   - Subidas exitosas: {len(uploaded_urls)}")
    logger.info(f"   - Total imágenes procesadas: {len(images_to_upload)}")
    logger.info(f"📁 Salida: {output_csv}")


if __name__ == "__main__":
    main()