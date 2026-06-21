import csv
import sys
import re
import time
from pathlib import Path
import unicodedata
from collections import defaultdict
import itertools
import uuid
import os
from openai import OpenAI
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
logger = setup_logger("phase_9_pack_builder")

# =========================================================
# CONFIGURACIÓN LOCAL
# =========================================================
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"

CATEGORY_ALIAS = {
    "peliculas": "cine",
    "disney": "cine",
}

PACK_IMAGES = {
    "anime": [
        "https://www.kume-newen.com/wp-content/uploads/pack-anime-cinematico-coleccionistas-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-anime-clasico-nostalgico-kume-newen.png",
    ],
    "cine": [
        "https://www.kume-newen.com/wp-content/uploads/pack-cine-premium-coleccionistas-kume-newen.png",
        "https://www.kume-newen.com/wp-content/uploads/pack-peliculas-blockbuster-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-peliculas-coleccionistas-premium-kume-newen.webp",
    ],
    "series": [
        "https://www.kume-newen.com/wp-content/uploads/pack-series-cine-universo-coleccionista-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-series-sci-fi-fantasia-kume-newen.png",
    ],
    "musica": [
        "https://www.kume-newen.com/wp-content/uploads/pack-musica-pop-coleccionistas-kume-newen.png",
        "https://www.kume-newen.com/wp-content/uploads/pack-musica-rock-legendario-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-musica-universo-artistas-kume-newen.webp",
    ],
    "videojuegos": [
        "https://www.kume-newen.com/wp-content/uploads/pack-videojuegos-futurista-nextgen-kume-newen.png",
        "https://www.kume-newen.com/wp-content/uploads/pack-videojuegos-retro-vintage-kume-newen.webp",
        "https://www.kume-newen.com/wp-content/uploads/pack-videojuegos-universo-gamer-kume-newen.webp",
    ],
    "deportes": [
        "https://www.kume-newen.com/wp-content/uploads/pack-deportes-coleccionistas-legendarios-kume-newen.png",
    ],
}

# =========================================================
# CLIENTE DEEPSEEK
# =========================================================
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com/v1"
)

REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 2

def deepseek_request_with_retry(prompt, max_retries=MAX_RETRIES, timeout=REQUEST_TIMEOUT):
    for intento in range(1, max_retries + 1):
        try:
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=300,
                timeout=timeout
            )
            return response
        except Exception as e:
            logger.warning(f"Error en IA (intento {intento}/{max_retries}): {e}")
            time.sleep(RETRY_BACKOFF ** intento)
            continue
    logger.error(f"Fallo en IA después de {max_retries} intentos")
    return None

# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def norm(s):
    s = str(s or "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())

def detect_delimiter(text):
    for d in ("\t", ";", ","):
        if text.count(d) > 10:
            return d
    return ","

# =========================================================
# IA PARA GENERAR NOMBRE DE PACK
# =========================================================

def generar_nombre_pack(productos, categoria):
    """
    Genera un nombre atractivo para el pack usando IA.
    """
    nombres = [p.get("Nombre", "producto") for p in productos]
    prompt = f"""
Tienes un pack de productos coleccionables de la categoría "{categoria}".

Productos incluidos:
{chr(10).join([f"- {n}" for n in nombres])}

Genera un NOMBRE atractivo y SEO para este pack (máx 60 caracteres).
Debe ser original, descriptivo y que invite a comprar.

Devuelve SOLO el nombre, sin nada más.
"""
    response = deepseek_request_with_retry(prompt)
    if response is None:
        return "Pack " + " + ".join(nombres[:2])
    try:
        nombre = response.choices[0].message.content.strip()
        if len(nombre) > 60:
            nombre = nombre[:57] + "..."
        return nombre
    except:
        return "Pack " + " + ".join(nombres[:2])

# =========================================================
# FUNCIÓN PARA SUGERIR PACKS CON IA (AGRUPA PRODUCTOS)
# =========================================================

def sugerir_packs_con_ia(productos, categoria, max_por_pack=3):
    """
    Usa IA para agrupar productos en packs coherentes.
    Devuelve una lista de grupos (listas de productos).
    """
    if len(productos) < 2:
        return []

    # Si hay pocos productos, usamos la lógica tradicional
    if len(productos) <= 6:
        return None  # Usar lógica tradicional

    # Preparar lista de productos para la IA (solo nombres y precios)
    lista_productos = []
    for p in productos[:20]:  # Limitamos a 20 para no saturar la IA
        nombre = p.get("Nombre", "producto")
        precio = p.get("Precio normal", "")
        lista_productos.append(f"- {nombre} (Precio: {precio} €)" if precio else f"- {nombre}")

    prompt = f"""
Eres un experto en merchandising y coleccionismo.

Tienes una lista de productos de la categoría "{categoria}":

{chr(10).join(lista_productos)}

Tu tarea es agrupar estos productos en packs de 2 o 3 productos que sean coherentes (misma franquicia, mismo personaje, misma temática, o que complementen una colección).

Devuelve los grupos en formato JSON, como una lista de listas de nombres de productos.
Ejemplo: [["Producto A", "Producto B"], ["Producto C", "Producto D", "Producto E"]]

SOLO devuelve el JSON, nada más.
"""
    response = deepseek_request_with_retry(prompt)
    if response is None:
        return None

    try:
        import json
        texto = response.choices[0].message.content
        # Limpiar posibles markdown
        texto = re.sub(r"```json\s*", "", texto)
        texto = re.sub(r"```\s*", "", texto)
        grupos = json.loads(texto)
        # Mapear nombres a productos
        grupos_productos = []
        for grupo in grupos:
            grupo_productos = []
            for nombre in grupo:
                # Buscar producto por nombre (aproximado)
                for p in productos:
                    if nombre.lower() in p.get("Nombre", "").lower():
                        grupo_productos.append(p)
                        break
            if len(grupo_productos) >= 2:
                grupos_productos.append(grupo_productos)
        return grupos_productos
    except Exception as e:
        logger.warning(f"⚠️ Error parseando respuesta IA: {e}")
        return None

# =========================================================
# IMAGE ROTATORS
# =========================================================
IMAGE_ROTATORS = {k: itertools.cycle(v) for k, v in PACK_IMAGES.items()}

# =========================================================
# MAIN (MODIFICADO)
# =========================================================

def main():
    logger.info("🚀 INICIO FASE 9 (PACK BUILDER) - CON IA")

    if len(sys.argv) < 3:
        logger.error("ERROR: uso -> input.csv output.csv")
        sys.exit(1)

    input_csv = Path(sys.argv[1]).resolve()
    output_csv = Path(sys.argv[2]).resolve()

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    raw = input_csv.read_text(encoding="utf-8-sig", errors="ignore")
    delimiter = detect_delimiter(raw)

    reader = csv.DictReader(raw.splitlines(), delimiter=delimiter)
    headers = reader.fieldnames or []

    col_type = "Type" if "Type" in headers else "Tipo"
    col_sku = "SKU"
    col_name = "Name" if "Name" in headers else "Nombre"
    col_reg = "Regular price" if "Regular price" in headers else "Precio normal"
    col_sale = "Sale price" if "Sale price" in headers else "Precio rebaja"
    col_cat = "Categories" if "Categories" in headers else "Categorías"
    col_img = "Images" if "Images" in headers else "Imágenes"
    col_tags = "Tags" if "Tags" in headers else "Etiquetas"
    col_meta = "Meta: woosb_products"

    for c in (col_type, col_sku, col_name, col_reg, col_cat, col_img, col_tags):
        if c not in headers:
            logger.error(f"❌ Falta columna requerida: {c}")
            sys.exit(1)

    if col_sale not in headers:
        headers.append(col_sale)
    if col_meta not in headers:
        headers.append(col_meta)

    rows = list(reader)

    # Agrupar por categoría completa
    by_cat = defaultdict(list)
    for r in rows:
        if "simple" not in str(r.get(col_type, "")).lower():
            continue

        raw_cat = str(r.get(col_cat, "")).strip()
        parent_cat = raw_cat.split(">")[0].strip() if raw_cat else ""

        name_norm = norm(r.get(col_name, ""))

        if "pokemon" in name_norm:
            parent_cat = "Pokemon"
        elif "naruto" in name_norm or "dragonball" in name_norm or "onepiece" in name_norm:
            parent_cat = str(r.get(col_name, "")).split(" ")[0]
        elif "marvel" in name_norm or "dc" in name_norm or "batman" in name_norm or "spiderman" in name_norm:
            parent_cat = "Cine"
        elif "funko" in name_norm or "pop" in name_norm:
            parent_cat = "Funko Pop"
        elif "figura" in name_norm or "figure" in name_norm:
            parent_cat = "Figuras"
        elif not parent_cat or "sincategorizar" in norm(parent_cat) or "uncategorized" in norm(parent_cat):
            parent_cat = "Anime"

        key = raw_cat if raw_cat else parent_cat
        if not key:
            key = "Sin categorizar"

        by_cat[key].append(r)

    logger.info(f"📊 Agrupados en {len(by_cat)} categorías/franquicias")

    def price(v):
        try:
            return float(str(v).replace(",", "."))
        except:
            return 0.0

    pack_rows = []
    total_packs_generados = 0

    for cat_key, items in by_cat.items():
        raw_key = norm(cat_key)
        parent_key = raw_key.split(">")[0].strip() if ">" in raw_key else raw_key
        parent_key_clean = CATEGORY_ALIAS.get(parent_key, parent_key)

        if parent_key_clean not in PACK_IMAGES:
            parent_key_clean = "cine"

        # Limpiar duplicados por SKU
        clean_items = []
        used_skus = set()
        for r in items:
            sku = r[col_sku]
            if sku not in used_skus:
                used_skus.add(sku)
                clean_items.append(r)

        if len(clean_items) < 2:
            continue

        # 🔥 INTENTAR AGUPAR CON IA (si hay suficientes productos)
        grupos_ia = None
        if len(clean_items) > 6:
            grupos_ia = sugerir_packs_con_ia(clean_items, cat_key)

        if grupos_ia:
            # Usar los grupos sugeridos por IA
            for grupo in grupos_ia:
                if len(grupo) < 2:
                    continue

                # Generar nombre con IA
                nombre_pack = generar_nombre_pack(grupo, cat_key)

                # Calcular precios
                regular_price = round(sum(price(g[col_reg]) for g in grupo), 2)
                sale_price = round(regular_price * 0.9, 2)

                # SKU del pack
                pack_sku = f"PACK-{cat_key[:10].upper().replace(' ', '-')}-{uuid.uuid4().hex[:8]}"
                img = next(IMAGE_ROTATORS.get(parent_key_clean, itertools.cycle(PACK_IMAGES["cine"])))

                pack = {h: "" for h in headers}
                pack[col_type] = "woosb"
                pack[col_sku] = pack_sku
                pack[col_name] = nombre_pack
                pack[col_reg] = str(regular_price).replace(".", ",")
                pack[col_sale] = str(sale_price).replace(".", ",")
                pack[col_cat] = cat_key
                pack[col_img] = img
                pack[col_meta] = ",".join(g[col_sku] for g in grupo)

                pack_rows.append(pack)
                total_packs_generados += 1

                # Marcar SKUs usados
                for g in grupo:
                    used_skus.add(g[col_sku])

        else:
            # 🔥 FALLBACK: Lógica tradicional (agrupar secuencialmente)
            i = 0
            while i < len(clean_items) - 1:
                group = clean_items[i:i+3]
                if len(group) < 2:
                    break

                skus = []
                for g in group:
                    if g[col_sku] not in skus:
                        skus.append(g[col_sku])

                if len(skus) < 2:
                    i += 3
                    continue

                # Generar nombre con IA (incluso en fallback)
                nombre_pack = generar_nombre_pack(group, cat_key)

                regular_price = round(sum(price(g[col_reg]) for g in group), 2)
                sale_price = round(regular_price * 0.9, 2)

                pack_sku = f"PACK-{cat_key[:10].upper().replace(' ', '-')}-{uuid.uuid4().hex[:8]}"
                img = next(IMAGE_ROTATORS.get(parent_key_clean, itertools.cycle(PACK_IMAGES["cine"])))

                pack = {h: "" for h in headers}
                pack[col_type] = "woosb"
                pack[col_sku] = pack_sku
                pack[col_name] = nombre_pack
                pack[col_reg] = str(regular_price).replace(".", ",")
                pack[col_sale] = str(sale_price).replace(".", ",")
                pack[col_cat] = cat_key
                pack[col_img] = img
                pack[col_meta] = ",".join(skus)

                pack_rows.append(pack)
                total_packs_generados += 1

                for sku in skus:
                    used_skus.add(sku)

                i += 3

    if not pack_rows:
        logger.warning("⚠️ No se generó ningún pack")
        with output_csv.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=headers, delimiter=delimiter)
            writer.writeheader()
            writer.writerows([])
        logger.info(f"✅ FASE 9 COMPLETADA - Packs generados: 0")
        return

    with output_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(pack_rows)

    logger.info(f"✅ FASE 9 COMPLETADA - Packs generados: {total_packs_generados}")
    logger.info(f"📁 Salida: {output_csv}")

if __name__ == "__main__":
    main()