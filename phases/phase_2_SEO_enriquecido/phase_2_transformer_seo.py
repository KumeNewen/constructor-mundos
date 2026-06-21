import sys
import shutil
import csv
from pathlib import Path
import yaml
import unicodedata
import re
import os
import time
from openai import OpenAI
from dotenv import load_dotenv

# =========================================================
# 🔥 IMPORTACIÓN DE LOGGER_CONFIG
# =========================================================
RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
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
logger = setup_logger("phase_2_seo")

# =========================================================
# CONFIGURACIÓN LOCAL
# =========================================================
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 2

# =========================================================
# CARGA DE ENTORNO Y CLIENTE DEEPSEEK
# =========================================================
load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com/v1"
)

# =========================================================
# FUNCIONES AUXILIARES (EXISTENTES)
# =========================================================

def normalize(text):
    text = text.lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text

def clean_text(text):
    text = text.replace("_", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def load_yaml(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def detectar_categoria(nombre, rules):
    n = normalize(nombre)
    for bloque, data in rules.items():
        if not isinstance(data, dict):
            continue
        if "franchises" not in data:
            continue
        for fdata in data["franchises"].values():
            for kw in fdata.get("keywords", []):
                if normalize(kw) in n:
                    return " > ".join(fdata.get("category_path", []))
    return "Sin categorizar"

def detectar_marca(nombre, brand_rules):
    n = normalize(nombre)
    for marca, kws in brand_rules.get("brands", {}).items():
        for kw in kws:
            if normalize(kw) in n:
                return marca
    return ""

def generar_etiquetas(nombre, marca, categoria):
    etiquetas = []
    etiquetas.append("figura")
    etiquetas.append("coleccionismo")
    if marca:
        etiquetas.append(marca)
    franquicia = ""
    if ">" in categoria:
        franquicia = categoria.split(">")[-1].strip()
    if franquicia:
        etiquetas.append(franquicia)
    nombre_limpio = clean_text(nombre)
    palabras = nombre_limpio.split()
    personaje_tokens = []
    for p in palabras:
        np = normalize(p)
        if np in {
            "figura", "funko", "pop", "mega", "vinyl", "super",
            "sized", "rides", "deluxe", "edition", "exclusive"
        }:
            continue
        personaje_tokens.append(p)
    personaje = " ".join(personaje_tokens[:3]).strip()
    if personaje:
        etiquetas.append(personaje)
    final = []
    for e in etiquetas:
        e = clean_text(e)
        if e and e.lower() not in [x.lower() for x in final]:
            final.append(e)
    return ", ".join(final)

def limpiar_tokens(texto):
    texto = re.sub(r"\b(figura)\s+\1\b", r"\1", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\b(minix)\s+\1\b", r"\1", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip()

def detectar_elementos(nombre, categoria, marca):
    base = clean_text(nombre)
    franquicia = ""
    if ">" in categoria:
        franquicia = categoria.split(">")[-1].strip()
    if not franquicia or franquicia.lower() == "sin categorizar":
        franquicia = ""
    palabras = base.split()
    stopwords_nombre = {
        "figura", "producto", "pop", "funko", "star", "wars",
        "marvel", "disney", "anime", "manga", "cm", "the"
    }
    personaje_tokens_tmp = [
        p for p in palabras
        if normalize(p) not in stopwords_nombre
        and not re.match(r"^\d+$", p)
    ]
    personaje = " ".join(personaje_tokens_tmp[:3]).strip()
    tipo = ""
    if "figura" in normalize(base):
        tipo = "Figura"
    elif "camiseta" in normalize(base):
        tipo = "Camiseta"
    elif "taza" in normalize(base):
        tipo = "Taza"
    else:
        tipo = "Producto"
    return base, personaje, franquicia, marca, tipo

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
                max_tokens=800,  # Aumentado para dar más espacio a los nuevos campos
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
# FUNCIÓN GENERAR CONTENIDO CON IA (MEJORADA BRUTALMENTE)
# =========================================================

def generar_contenido_ia(nombre_original, precio="", sku=""):
    """
    Genera contenido SEO enriquecido con IA.
    Ahora incluye: nombre SEO, categoría, etiquetas, desc corta, desc larga,
    meta título, meta descripción, slug, alt text, keywords LSI, beneficios,
    especificaciones, preguntas frecuentes.
    """
    contexto = f"Nombre original: {nombre_original}"
    if precio:
        contexto += f"\nPrecio: {precio} €"
    if sku:
        contexto += f"\nSKU: {sku}"

    prompt = f"""
Eres un experto en SEO y marketing para productos coleccionables (figuras, merchandising, etc.).

Tienes este producto:
{contexto}

Genera para este producto un conjunto completo de contenido optimizado para SEO y conversión.

Debes generar los siguientes campos, cada uno en una línea con el formato CLAVE: valor:

1. **NOMBRE_SEO** (máx 60 caracteres, incluye tipo, marca, personaje, franquicia y tamaño si aplica). Debe ser atractivo y claro.
2. **CATEGORIA** (sigue estructura jerárquica: "Categoría Principal > Subcategoría > Franquicia". Si no estás seguro, usa "Sin categorizar").
3. **ETIQUETAS** (8-12 etiquetas relevantes, separadas por coma, sin puntos. Incluye términos como coleccionismo, figura, personaje, franquicia, tipo, regalo, exclusivo, etc.).
4. **DESCRIPCION_CORTA** (máx 100 caracteres, persuasiva y clara, ideal para listados).
5. **DESCRIPCION_LARGA** (200-300 palabras, detallada, con palabras clave, beneficios para el coleccionista, historias o curiosidades, y llamada a la acción).
6. **META_TITULO** (máx 60 caracteres, optimizado para SEO, atractivo en resultados de búsqueda).
7. **META_DESCRIPCION** (máx 160 caracteres, descripción para resultados de búsqueda, con llamada a la acción).
8. **SLUG** (URL amigable, solo letras minúsculas, números y guiones, basada en el nombre).
9. **ALT_TEXT** (texto alternativo para la imagen principal, máx 125 caracteres, descriptivo).
10. **KEYWORDS_LSI** (10-15 palabras clave relacionadas, separadas por coma, que ayuden a posicionar el producto).
11. **BENEFICIOS** (3-5 beneficios clave para el comprador, separados por punto y coma, ej. "Pieza única; Ideal para regalo; Amplía tu colección").
12. **ESPECIFICACIONES** (si puedes inferirlas del nombre: material, tamaño, peso, etc. Formato "Material: PVC; Tamaño: 20 cm; Peso: 300 g").
13. **PREGUNTAS_FRECUENTES** (3-5 preguntas y respuestas sobre el producto, separadas por "||", ej. "¿De qué material está hecho? PVC de alta calidad||¿Es una edición limitada? Sí, tirada limitada").

Devuelve SOLO el resultado en este formato exacto, cada línea con su etiqueta y dos puntos:

NOMBRE_SEO: <nombre>
CATEGORIA: <categoria>
ETIQUETAS: <etiqueta1, etiqueta2, ...>
DESCRIPCION_CORTA: <descripcion corta>
DESCRIPCION_LARGA: <descripcion larga>
META_TITULO: <meta titulo>
META_DESCRIPCION: <meta descripcion>
SLUG: <slug>
ALT_TEXT: <alt text>
KEYWORDS_LSI: <keyword1, keyword2, ...>
BENEFICIOS: <beneficio1; beneficio2; ...>
ESPECIFICACIONES: <especificacion1; especificacion2; ...>
PREGUNTAS_FRECUENTES: <pregunta1? respuesta1||pregunta2? respuesta2||...>

No añadas nada más, ni introducciones ni despedidas.
"""

    response = deepseek_request_with_retry(prompt)
    if response is None:
        logger.error(f"Error en IA para '{nombre_original}' después de reintentos")
        return None

    try:
        texto = response.choices[0].message.content
        # Parsear respuesta
        partes = {
            "NOMBRE_SEO": "",
            "CATEGORIA": "",
            "ETIQUETAS": "",
            "DESCRIPCION_CORTA": "",
            "DESCRIPCION_LARGA": "",
            "META_TITULO": "",
            "META_DESCRIPCION": "",
            "SLUG": "",
            "ALT_TEXT": "",
            "KEYWORDS_LSI": "",
            "BENEFICIOS": "",
            "ESPECIFICACIONES": "",
            "PREGUNTAS_FRECUENTES": ""
        }
        for clave in partes:
            if f"{clave}:" in texto:
                try:
                    inicio = texto.index(f"{clave}:") + len(f"{clave}:")
                    fin = texto.find("\n", inicio)
                    if fin == -1:
                        fin = len(texto)
                    partes[clave] = texto[inicio:fin].strip()
                except:
                    pass
        # Si no tenemos al menos nombre y categoría, fallamos
        if not partes["NOMBRE_SEO"] or not partes["CATEGORIA"]:
            return None
        return partes
    except Exception as e:
        logger.error(f"Error parseando respuesta IA para '{nombre_original}': {e}")
        return None

# =========================================================
# FUNCIÓN MAIN (MODIFICADA)
# =========================================================

def main():
    logger.info("🚀 INICIO FASE 2 (SEO ENRIQUECIDO CON IA) - VERSIÓN 2.0")

    base_path = Path.cwd()
    script_dir = Path(__file__).resolve().parent

    input_csv = base_path / sys.argv[1]
    output_csv = base_path / sys.argv[2]

    logger.info(f"📁 Input: {input_csv}")
    logger.info(f"📁 Output: {output_csv}")

    # Cargar reglas YAML (fallback)
    rules = load_yaml(script_dir / "rules_categories.yml")
    brand_rules = load_yaml(script_dir / "brand_rules.yml")

    # Copiar CSV de entrada a salida
    shutil.copyfile(input_csv, output_csv)

    # Leer el CSV
    with open(output_csv, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, delimiter=";"))

    total_filas = len(rows) - 1
    logger.info(f"📊 Filas a procesar: {total_filas}")

    ia_aplicadas = 0
    fallbacks = 0

    # Identificar columnas adicionales si existen (precio, SKU)
    headers = rows[0] if rows else []
    precio_col = None
    sku_col = None
    for idx, h in enumerate(headers):
        if h and "precio normal" in h.lower():
            precio_col = idx
        if h and "sku" in h.lower():
            sku_col = idx

    for i in range(1, len(rows)):
        row = rows[i]

        # Saltar filas vacías o sin nombre
        if not row or all(not str(c).strip() for c in row):
            continue
        if len(row) < 5 or not row[4].strip():
            continue
        if len(row) < 29:
            continue

        nombre_original = row[4]
        precio = row[precio_col] if precio_col is not None and len(row) > precio_col else ""
        sku = row[sku_col] if sku_col is not None and len(row) > sku_col else ""

        # --- INTENTAR CON IA (mejorada) ---
        contenido_ia = generar_contenido_ia(nombre_original, precio, sku)

        if contenido_ia:
            # Asignar campos principales
            row[4] = contenido_ia["NOMBRE_SEO"]          # Nombre
            row[8] = contenido_ia["DESCRIPCION_CORTA"]    # Desc corta
            row[9] = contenido_ia["DESCRIPCION_LARGA"]    # Desc larga
            row[27] = contenido_ia["CATEGORIA"]           # Categoría
            row[28] = contenido_ia["ETIQUETAS"]           # Etiquetas

            # 🔥 NUEVOS CAMPOS (añadirlos al final del CSV o en columnas específicas)
            # Para no romper el formato, los añadimos como metadatos en columnas existentes
            # o podemos extender el CSV con nuevas columnas (pero eso requiere modificar el pipeline)
            # Por ahora, los guardamos en meta_data o en columnas de texto libre.
            # Como el CSV tiene columnas "Meta: ...", las podemos usar.
            # Buscamos si existe la columna "Meta: seo_meta_title" o similar, y la rellenamos.
            # Si no existe, añadimos los datos a la columna "Descripción" o a "Etiquetas".
            # Para simplificar, concatenamos la info extra en la descripción larga (ya es larga)
            # pero mejor: añadimos las metas al final de la descripción larga en formato HTML.
            # O mejor: añadimos campos personalizados en una nueva columna "Meta: seo_extra".
            # Como no tenemos esa columna, por ahora los añadimos al final de la descripción larga
            # en un bloque estructurado.

            extra_info = f"\n\n--- INFORMACIÓN SEO ---\n"
            extra_info += f"Meta título: {contenido_ia['META_TITULO']}\n"
            extra_info += f"Meta descripción: {contenido_ia['META_DESCRIPCION']}\n"
            extra_info += f"Slug: {contenido_ia['SLUG']}\n"
            extra_info += f"Alt text: {contenido_ia['ALT_TEXT']}\n"
            extra_info += f"Keywords LSI: {contenido_ia['KEYWORDS_LSI']}\n"
            extra_info += f"Beneficios: {contenido_ia['BENEFICIOS']}\n"
            extra_info += f"Especificaciones: {contenido_ia['ESPECIFICACIONES']}\n"
            extra_info += f"Preguntas frecuentes: {contenido_ia['PREGUNTAS_FRECUENTES']}"

            # Añadir esta info a la descripción larga (si no queremos crear nuevas columnas)
            row[9] = row[9] + extra_info

            ia_aplicadas += 1
            logger.info(f"✅ IA aplicada a fila {i}: {nombre_original}")
        else:
            # --- FALLBACK: usar lógica YAML + plantillas ---
            categoria = detectar_categoria(nombre_original, rules)
            marca = detectar_marca(nombre_original, brand_rules)

            base_nombre, personaje, franquicia, marca_txt, tipo = detectar_elementos(nombre_original, categoria, marca)
            variante = i % 8

            # Reconstruir nombre
            base = clean_text(nombre_original)
            extra_match = re.search(r"\b\d+\s?cm\b", base.lower())
            extra = extra_match.group(0) if extra_match else ""
            base_sin_extra = re.sub(r"\b\d+\s?cm\b", "", base, flags=re.IGNORECASE).strip()
            tokens = base_sin_extra.split()
            vistos = []
            for t in tokens:
                if t.lower() not in [v.lower() for v in vistos]:
                    vistos.append(t)
            tokens = vistos

            tipo_token = ""
            resto = []
            if tokens:
                if tokens[0].lower() in ["figura", "camiseta", "taza", "producto"]:
                    tipo_token = tokens[0]
                    resto = tokens[1:]
                else:
                    tipo_token = tipo if tipo else ""
                    resto = tokens

            franquicia_tokens = franquicia.split() if franquicia else []
            personaje_tokens = resto[:]
            if franquicia_tokens:
                resto_norm = [normalize(x) for x in resto]
                fran_norm = [normalize(x) for x in franquicia_tokens]
                if len(resto_norm) >= len(fran_norm):
                    for idx in range(len(resto_norm) - len(fran_norm) + 1):
                        if resto_norm[idx:idx + len(fran_norm)] == fran_norm:
                            personaje_tokens = resto[:idx] + resto[idx + len(franquicia_tokens):]
                            break

            personaje_txt = " ".join(personaje_tokens).strip()
            partes_nombre = []
            if tipo_token:
                partes_nombre.append(tipo_token)
            if marca and normalize(marca) not in normalize(" ".join(partes_nombre)):
                partes_nombre.append(marca)
            if personaje_txt:
                partes_nombre.append(personaje_txt)
            if franquicia:
                partes_nombre.append(franquicia)
            if extra:
                partes_nombre.append(extra)

            nuevo_nombre = " ".join(partes_nombre).strip()
            nuevo_nombre = re.sub(r"\s+", " ", nuevo_nombre)
            if not nuevo_nombre:
                nuevo_nombre = base_nombre

            # Descripciones con plantillas fijas
            if variante == 0:
                descripcion = f"{nuevo_nombre}. Figura coleccionable de {personaje_txt or personaje or franquicia or 'cultura pop'}, vinculada al universo {franquicia or 'coleccionista'}. Una pieza pensada para fans que buscan ampliar su colección con un producto reconocible, fácil de exponer y coherente con otros artículos de la misma línea."
            elif variante == 1:
                descripcion = f"{nuevo_nombre}. Producto orientado a coleccionistas de {franquicia or 'figuras y merchandising'}, ideal para quienes buscan una pieza temática con presencia visual clara. Encaja bien en vitrinas, estanterías y composiciones junto a otros personajes relacionados."
            elif variante == 2:
                descripcion = f"{nuevo_nombre}. Figura pensada para fans de {personaje_txt or franquicia or 'la cultura pop'} que quieren reforzar su colección con una pieza específica y reconocible. Su formato permite integrarla fácilmente dentro de colecciones de cine, series, anime, videojuegos o cultura pop."
            elif variante == 3:
                descripcion = f"{nuevo_nombre}. Coleccionable centrado en {personaje_txt or franquicia or 'un personaje destacado'}, adecuado para ampliar colecciones temáticas y crear conjuntos visualmente coherentes. Una opción interesante tanto para exposición personal como para regalo."
            elif variante == 4:
                descripcion = f"{nuevo_nombre}. Figura de colección relacionada con {franquicia or 'la cultura pop'}, pensada para fans que valoran piezas identificables, ordenadas y fáciles de combinar. Aporta variedad al conjunto y ayuda a completar líneas de colección."
            elif variante == 5:
                descripcion = f"{nuevo_nombre}. Pieza coleccionable de {personaje_txt or franquicia or 'merchandising'}, con enfoque visual y temático para quienes buscan ampliar su colección con productos reconocibles. Funciona bien como complemento dentro de una selección más amplia."
            elif variante == 6:
                descripcion = f"{nuevo_nombre}. Artículo de colección pensado para seguidores de {franquicia or 'universos populares'}, especialmente útil para completar vitrinas, estanterías o espacios dedicados a personajes y sagas favoritas."
            else:
                descripcion = f"{nuevo_nombre}. Producto coleccionable con presencia clara para exposición, regalo o ampliación de colección. Una figura pensada para fans que buscan piezas temáticas, reconocibles y fáciles de integrar con otros productos relacionados."

            descripcion_corta = ""
            if franquicia and personaje_txt:
                descripcion_corta = f"{nuevo_nombre}. Figura coleccionable de {personaje_txt} dentro del universo {franquicia}, pensada para fans y coleccionistas."
            elif franquicia:
                descripcion_corta = f"{nuevo_nombre}. Figura coleccionable del universo {franquicia}, ideal para ampliar una colección temática."
            else:
                descripcion_corta = f"{nuevo_nombre}. Figura coleccionable pensada para completar colecciones de cultura pop, cine, anime o gaming."

            row[4] = nuevo_nombre
            row[8] = descripcion_corta
            row[9] = descripcion
            row[27] = categoria
            row[28] = generar_etiquetas(nombre_original, marca, categoria)

            fallbacks += 1
            logger.warning(f"⚠️ Fallback (YAML) para fila {i}: {nombre_original}")

    # Guardar CSV
    with open(output_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerows(rows)

    logger.info(f"✅ FASE 2 COMPLETADA")
    logger.info(f"   - IA aplicadas: {ia_aplicadas}")
    logger.info(f"   - Fallbacks: {fallbacks}")
    logger.info(f"   - Total: {total_filas}")

if __name__ == "__main__":
    main()