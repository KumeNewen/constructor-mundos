import csv
import sys
import time
import re
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
import os
from openai import OpenAI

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
logger = setup_logger("phase_9_5_ai_pack")

# =========================================================
# CONFIGURACIÓN LOCAL (SIN DEPENDENCIA DE CONFIG.PY)
# =========================================================
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 2

# =========================
# CONFIG
# =========================
PACKS_FILE = sys.argv[1]
PRODUCTS_FILE = sys.argv[2]
OUTPUT_FILE = sys.argv[3]

DELAY = 0.5

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com/v1"
)

# =========================
# CSV READER
# =========================
def open_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    sep_line = None
    if lines and lines[0].lower().startswith("sep="):
        sep_line = lines[0]
        lines = lines[1:]

    delimiter = max(
        {"\t": lines[0].count("\t"), ";": lines[0].count(";"), ",": lines[0].count(",")},
        key=lambda k: {"\t": lines[0].count("\t"), ";": lines[0].count(";"), ",": lines[0].count(",")}[k]
    )

    reader = csv.DictReader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter, sep_line

# =========================
# LIMPIAR IDS
# =========================
def clean_id(v):
    return str(v or "").replace("'", "").strip()

def parse_ids(raw):
    if not raw:
        return []
    return [clean_id(x) for x in raw.split(",") if clean_id(x)]

# =========================
# MAPA ID → NOMBRE
# =========================
def build_product_map(rows):
    product_map = {}
    for r in rows:
        sku = clean_id(r.get("SKU", ""))
        nombre = r.get("Nombre", "").strip()
        if sku and nombre:
            product_map[sku] = nombre
    return product_map

# =========================================================
# FUNCIÓN DE REINTENTOS PARA DEEPSEEK
# =========================================================

def deepseek_request_with_retry(prompt, max_retries=MAX_RETRIES, timeout=REQUEST_TIMEOUT):
    for intento in range(1, max_retries + 1):
        try:
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=600,  # Aumentado para más campos
                timeout=timeout
            )
            return response
        except Exception as e:
            logger.warning(f"Error en IA (intento {intento}/{max_retries}): {e}")
            time.sleep(RETRY_BACKOFF ** intento)
            continue
    logger.error(f"Fallo en IA después de {max_retries} intentos")
    return None

# =========================
# IA PACK (MEJORADA)
# =========================
def generar_pack(product_names, categoria, precio_total=""):
    productos_txt = "\n".join([f"- {p}" for p in product_names])
    contexto = f"Categoría: {categoria}"
    if precio_total:
        contexto += f"\nPrecio total del pack: {precio_total} €"

    prompt = f"""
Eres un experto en SEO y marketing para productos coleccionables.

Tienes un pack de productos compuesto por:

{productos_txt}

{contexto}

Genera para este pack un conjunto completo de contenido optimizado para SEO y conversión.

Debes generar los siguientes campos, cada uno en una línea con el formato CLAVE: valor:

1. **NOMBRE** (máx 60 caracteres, atractivo, incluye tipo de pack y temática).
2. **CATEGORIA** (si la actual no es adecuada, propon una nueva estructura jerárquica; si no, mantenla).
3. **ETIQUETAS** (8-12 etiquetas relevantes, separadas por coma, incluyendo "pack", "ahorro", "colección", etc.).
4. **DESCRIPCION_CORTA** (máx 100 caracteres, persuasiva, ideal para listados).
5. **DESCRIPCION_LARGA** (200-300 palabras, detallada, con beneficios, historia, llamada a la acción).
6. **META_TITULO** (máx 60 caracteres, optimizado para SEO).
7. **META_DESCRIPCION** (máx 160 caracteres, para resultados de búsqueda).
8. **SLUG** (URL amigable, solo letras minúsculas, números y guiones).
9. **ALT_TEXT** (texto alternativo para la imagen del pack, máx 125 caracteres).

Devuelve SOLO el resultado en este formato exacto, cada línea con su etiqueta y dos puntos:

NOMBRE: <nombre>
CATEGORIA: <categoria>
ETIQUETAS: <etiqueta1, etiqueta2, ...>
DESCRIPCION_CORTA: <descripcion corta>
DESCRIPCION_LARGA: <descripcion larga>
META_TITULO: <meta titulo>
META_DESCRIPCION: <meta descripcion>
SLUG: <slug>
ALT_TEXT: <alt text>

No añadas nada más, ni introducciones ni despedidas.
"""

    response = deepseek_request_with_retry(prompt)

    if response is None:
        logger.error(f"Error en IA para pack después de reintentos")
        return None

    try:
        txt = response.choices[0].message.content.strip()

        # Parsear respuesta
        partes = {
            "NOMBRE": "",
            "CATEGORIA": "",
            "ETIQUETAS": "",
            "DESCRIPCION_CORTA": "",
            "DESCRIPCION_LARGA": "",
            "META_TITULO": "",
            "META_DESCRIPCION": "",
            "SLUG": "",
            "ALT_TEXT": ""
        }
        for clave in partes:
            if f"{clave}:" in txt:
                try:
                    inicio = txt.index(f"{clave}:") + len(f"{clave}:")
                    fin = txt.find("\n", inicio)
                    if fin == -1:
                        fin = len(txt)
                    partes[clave] = txt[inicio:fin].strip()
                except:
                    pass

        # Validar que tenemos nombre y descripción larga
        if not partes["NOMBRE"] or not partes["DESCRIPCION_LARGA"]:
            logger.warning("⚠️ Respuesta incompleta")
            return None

        # Validar longitud
        if len(partes["NOMBRE"]) > 60:
            partes["NOMBRE"] = partes["NOMBRE"][:57] + "..."

        # Limpiar etiquetas (quitar puntos finales)
        if partes["ETIQUETAS"]:
            partes["ETIQUETAS"] = re.sub(r"\.$", "", partes["ETIQUETAS"])

        # Si no hay categoría, usar la original
        if not partes["CATEGORIA"]:
            partes["CATEGORIA"] = categoria

        return partes

    except Exception as e:
        logger.error(f"Error parseando respuesta IA: {e}")
        return None

# =========================
# MAIN
# =========================
def run():
    logger.info("🚀 INICIO FASE 9.5 (IA PARA PACKS) - VERSIÓN 2.0")

    packs, delimiter, sep_line = open_csv(PACKS_FILE)
    products, _, _ = open_csv(PRODUCTS_FILE)

    if not packs:
        logger.warning("❌ CSV packs vacío")
        return

    logger.info(f"📦 Packs: {len(packs)}")
    logger.info(f"📚 Productos: {len(products)}")

    product_map = build_product_map(products)

    new_rows = []
    packs_procesados = 0
    packs_mejorados = 0

    # Detectar columnas existentes
    fieldnames = list(packs[0].keys())
    tiene_precio_total = "Precio normal" in fieldnames or "Regular price" in fieldnames

    for i, row in enumerate(packs, start=1):
        raw_ids = row.get("Meta: woosb_products", "")
        ids = parse_ids(raw_ids)

        product_names = [product_map.get(i, "") for i in ids if product_map.get(i)]

        if len(product_names) < 2:
            logger.warning(f"⚠️ Pack {i} sin datos suficientes")
            new_rows.append(row)
            continue

        packs_procesados += 1
        logger.info(f"✨ PACK [{i}] → {product_names}")

        categoria = row.get("Categorías", "")

        # Obtener precio total del pack (si existe)
        precio_total = ""
        if tiene_precio_total:
            precio_total = row.get("Precio normal") or row.get("Regular price", "")

        contenido_ia = generar_pack(product_names, categoria, precio_total)

        if contenido_ia:
            row["Nombre"] = contenido_ia["NOMBRE"]
            row["Categorías"] = contenido_ia["CATEGORIA"]
            row["Etiquetas"] = contenido_ia["ETIQUETAS"]

            # Si no existe columna "Descripción corta", la añadimos o usamos otra
            if "Descripción corta" in fieldnames:
                row["Descripción corta"] = contenido_ia["DESCRIPCION_CORTA"]
            else:
                # Si no existe, la añadimos al final de la descripción larga
                contenido_ia["DESCRIPCION_LARGA"] += f"\n\n--- INFO SEO ---\nDescripción corta: {contenido_ia['DESCRIPCION_CORTA']}"

            row["Descripción"] = contenido_ia["DESCRIPCION_LARGA"]

            # Añadir meta datos (si existen columnas Meta: ...)
            meta_info = f"\n\n--- META SEO ---\nMeta título: {contenido_ia['META_TITULO']}\nMeta descripción: {contenido_ia['META_DESCRIPCION']}\nSlug: {contenido_ia['SLUG']}\nAlt text: {contenido_ia['ALT_TEXT']}"
            row["Descripción"] += meta_info

            packs_mejorados += 1
            logger.info(f"✅ Pack {i} mejorado")
        else:
            logger.warning(f"⚠️ Fallo IA para pack {i}, manteniendo original")

        new_rows.append(row)
        time.sleep(DELAY)

    # =========================
    # WRITE
    # =========================
    with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as f:
        if sep_line:
            f.write(sep_line)

        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(new_rows)

    logger.info(f"✅ FASE 9.5 COMPLETADA")
    logger.info(f"   - Packs procesados: {packs_procesados}")
    logger.info(f"   - Packs mejorados con IA: {packs_mejorados}")
    logger.info(f"📁 Salida: {OUTPUT_FILE}")

if __name__ == "__main__":
    run()