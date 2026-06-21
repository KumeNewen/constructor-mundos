import csv
import sys
import random
import time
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
logger = setup_logger("phase_6_5_ai_seo")

# =========================================================
# CONFIGURACIÓN LOCAL
# =========================================================
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 2

# 🔥 NUEVOS UMBRALES (más permisivos)
SCORE_MIN = 30          # Antes era 40
PROB_APLICAR = 0.5      # Antes era 0.3 (30%)

# =========================================================
# CARGA DE ENTORNO Y CLIENTE DEEPSEEK
# =========================================================
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com/v1"
)

# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def open_csv(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = f.readlines()

    sep_line = None
    if lines[0].lower().startswith("sep="):
        sep_line = lines[0]
        lines = lines[1:]

    counts = {
        "\t": lines[0].count("\t"),
        ";": lines[0].count(";"),
        ",": lines[0].count(",")
    }
    delimiter = max(counts, key=counts.get)

    reader = csv.DictReader(lines, delimiter=delimiter)
    rows = list(reader)

    return rows, delimiter, sep_line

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
# IA FUNCTION MEJORADA
# =========================================================

def mejorar_producto(nombre, categoria, descripcion, precio="", sku="", marca="", personaje=""):
    """
    Mejora el nombre, categoría, etiquetas y descripción de un producto.
    Ahora también refina categoría y etiquetas si es necesario.
    """
    contexto = f"Nombre: {nombre}\nCategoría actual: {categoria}\nDescripción actual: {descripcion}"
    if precio:
        contexto += f"\nPrecio: {precio} €"
    if sku:
        contexto += f"\nSKU: {sku}"
    if marca:
        contexto += f"\nMarca: {marca}"
    if personaje:
        contexto += f"\nPersonaje: {personaje}"

    prompt = f"""
Eres un experto en SEO y copywriting para productos coleccionables.

Tienes este producto:
{contexto}

Tu tarea es mejorar el contenido para maximizar SEO y conversión, pero SIN cambiar la esencia del producto (marca, personaje, tipo).

Debes generar:

1. **NOMBRE** (máx 60 caracteres, atractivo, incluye tipo, marca, personaje, franquicia si aplica).
2. **CATEGORIA** (si la actual es mejorable, propon una nueva estructura jerárquica; si no, mantenla).
3. **ETIQUETAS** (8-12 etiquetas relevantes, separadas por coma, incluyendo palabras clave LSI).
4. **DESCRIPCION_CORTA** (máx 100 caracteres, persuasiva, ideal para listados).
5. **DESCRIPCION_LARGA** (200-300 palabras, detallada, con beneficios, historia, llamada a la acción).

Devuelve SOLO el resultado en este formato exacto (cada línea con su etiqueta y dos puntos):

NOMBRE: <nombre>
CATEGORIA: <categoria>
ETIQUETAS: <etiqueta1, etiqueta2, ...>
DESCRIPCION_CORTA: <descripcion corta>
DESCRIPCION_LARGA: <descripcion larga>

No añadas nada más, ni introducciones ni despedidas.
"""

    response = deepseek_request_with_retry(prompt)

    if response is None:
        logger.error(f"Error en IA para '{nombre}' después de reintentos")
        return None

    try:
        txt = response.choices[0].message.content

        # Parsear respuesta
        partes = {
            "NOMBRE": "",
            "CATEGORIA": "",
            "ETIQUETAS": "",
            "DESCRIPCION_CORTA": "",
            "DESCRIPCION_LARGA": ""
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

        # Validar que tenemos al menos nombre y descripción
        if not partes["NOMBRE"] or not partes["DESCRIPCION_LARGA"]:
            logger.warning(f"⚠️ Respuesta incompleta para '{nombre}'")
            return None

        # Validar longitud
        if len(partes["NOMBRE"]) > 60:
            partes["NOMBRE"] = partes["NOMBRE"][:57] + "..."

        return partes

    except Exception as e:
        logger.error(f"Error parseando respuesta IA para '{nombre}': {e}")
        return None

# =========================================================
# MAIN (MEJORADO)
# =========================================================

def run():
    INPUT_FILE = sys.argv[1]
    OUTPUT_FILE = sys.argv[2]
    DELAY = 0.5

    logger.info("🚀 INICIO FASE 6.5 (IA SEO REFINAMIENTO) - VERSIÓN 2.0")
    logger.info(f"📁 Input: {INPUT_FILE}")
    logger.info(f"📁 Output: {OUTPUT_FILE}")
    logger.info(f"📊 Umbrales: score >= {SCORE_MIN}, prob = {PROB_APLICAR*100}%")

    rows, delimiter, sep_line = open_csv(INPUT_FILE)
    fieldnames = list(rows[0].keys())

    total_filas = len(rows)
    logger.info(f"📊 Filas leídas: {total_filas}")

    new_rows = []
    ia_aplicadas = 0
    productos_procesados = 0

    # Detectar columnas adicionales para contexto
    tiene_precio = "Precio normal" in fieldnames or "Regular price" in fieldnames
    tiene_sku = "SKU" in fieldnames
    tiene_marca = "Marcas" in fieldnames or "Brand" in fieldnames
    tiene_personaje = "Nombre" in fieldnames  # usaremos el nombre para inferir

    for i, row in enumerate(rows, start=1):
        try:
            score = float(str(row.get("product_score", 0)).replace(",", "."))
        except:
            score = 0

        # 🔥 NUEVO FILTRO: score >= SCORE_MIN y prob
        if score >= SCORE_MIN and random.random() < PROB_APLICAR:
            logger.info(f"✨ IA aplicada [{i}] {row.get('Nombre')} (score={score})")

            nombre = row.get("Nombre", "")
            categoria = row.get("Categorías", "")
            descripcion = row.get("Descripción", "")

            # Obtener contexto adicional
            precio = ""
            if tiene_precio:
                precio = row.get("Precio normal") or row.get("Regular price", "")
            sku = row.get("SKU", "") if tiene_sku else ""
            marca = row.get("Marcas") or row.get("Brand", "") if tiene_marca else ""
            # Para personaje, intentamos extraerlo del nombre (simplificado)
            personaje = nombre.split(" ")[0] if nombre else ""

            # Llamar a la IA
            contenido_mejorado = mejorar_producto(nombre, categoria, descripcion, precio, sku, marca, personaje)

            if contenido_mejorado:
                row["Nombre"] = contenido_mejorado["NOMBRE"]
                row["Categorías"] = contenido_mejorado["CATEGORIA"]
                row["Etiquetas"] = contenido_mejorado["ETIQUETAS"]
                row["Descripción corta"] = contenido_mejorado["DESCRIPCION_CORTA"]
                row["Descripción"] = contenido_mejorado["DESCRIPCION_LARGA"]
                ia_aplicadas += 1
                logger.info(f"✅ Mejora aplicada a [{i}]")

        new_rows.append(row)
        productos_procesados += 1
        time.sleep(DELAY)

    # =========================
    # WRITE CSV EXACTO
    # =========================
    with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as f:
        if sep_line:
            f.write(sep_line)

        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(new_rows)

    logger.info(f"✅ FASE 6.5 COMPLETADA")
    logger.info(f"   - Productos procesados: {productos_procesados}")
    logger.info(f"   - IA aplicadas: {ia_aplicadas}")
    logger.info(f"📁 Salida: {OUTPUT_FILE}")

# =========================
if __name__ == "__main__":
    run()