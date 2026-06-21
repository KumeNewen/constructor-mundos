import requests
import time
import sys
import os
from pathlib import Path
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

# =========================================================
# 🔥 IMPORTACIÓN DE LOGGER_CONFIG
# =========================================================
load_dotenv()

RAIZ_PROYECTO = Path(__file__).resolve().parent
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
logger = setup_logger("stock_sync")

# =========================
# CONFIG
# =========================
WC_URL = os.getenv("WC_URL")
CK = os.getenv("WC_CONSUMER_KEY")
CS = os.getenv("WC_CONSUMER_SECRET")

API_PRODUCTS = f"{WC_URL}/wp-json/wc/v3/products"

DELAY = 0.5
MAX_RETRIES = 3
TIMEOUT = 15

# =========================
# FUNCIÓN DE REINTENTOS
# =========================
def request_with_retry(method, url, auth, max_retries=MAX_RETRIES, timeout=TIMEOUT, **kwargs):
    for intento in range(1, max_retries + 1):
        try:
            if method == "get":
                r = requests.get(url, auth=auth, timeout=timeout, **kwargs)
            elif method == "put":
                r = requests.put(url, auth=auth, timeout=timeout, **kwargs)
            else:
                raise ValueError(f"Método no soportado: {method}")

            if r.status_code in [200, 201]:
                return r

            if 500 <= r.status_code < 600 or r.status_code == 503:
                logger.warning(f"⚠️ Error {r.status_code} en intento {intento}/{max_retries}, reintentando...")
                time.sleep(2 ** intento)
                continue

            return r

        except requests.exceptions.Timeout:
            logger.warning(f"⏳ Timeout en intento {intento}/{max_retries}, reintentando...")
            time.sleep(2 ** intento)
            continue
        except Exception as e:
            logger.error(f"❌ Error inesperado en intento {intento}/{max_retries}: {e}")
            time.sleep(2 ** intento)
            continue

    logger.error(f"❌ Fallo después de {max_retries} intentos")
    return None

# =========================
# GET TODOS LOS PRODUCTOS
# =========================
def get_all_products():
    products = []
    page = 1
    auth = HTTPBasicAuth(CK, CS)

    while True:
        logger.info(f"📦 Cargando página {page} de productos...")

        r = request_with_retry(
            "get",
            API_PRODUCTS,
            auth,
            params={"per_page": 100, "page": page}
        )

        if r is None or r.status_code != 200:
            logger.warning(f"❌ Error cargando página {page}: {r.status_code if r else 'sin respuesta'}")
            break

        data = r.json()

        if not data:
            break

        products.extend(data)
        logger.info(f"📦 Página {page} → {len(data)} productos")
        page += 1

    return products

# =========================
# CHECK STOCK CON CACHÉ
# =========================
stock_cache = {}

def check_stock(url):
    # Si ya hemos comprobado esta URL en esta ejecución, devolver el resultado cacheado
    if url in stock_cache:
        return stock_cache[url]

    # Si no está en caché, comprobar
    for intento in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(
                url,
                timeout=TIMEOUT,
                allow_redirects=True
            )

            # ✅ URL existe
            if r.status_code == 200:
                stock_cache[url] = True
                return True

            # ❌ URL rota
            stock_cache[url] = False
            return False

        except requests.exceptions.Timeout:
            logger.warning(f"⏳ Timeout en {url} (intento {intento}/{MAX_RETRIES})")
            time.sleep(2 ** intento)
            continue
        except Exception as e:
            logger.warning(f"⚠️ Error en {url} (intento {intento}/{MAX_RETRIES}): {e}")
            time.sleep(2 ** intento)
            continue

    # Si agotamos reintentos, consideramos que no está disponible
    logger.error(f"❌ Fallo definitivo al comprobar {url}")
    stock_cache[url] = False
    return False

# =========================
# UPDATE STOCK (SOLO SI CAMBIA)
# =========================
def update_stock(product_id, current_stock_status, in_stock):
    # Si el estado actual ya coincide, no hacemos nada
    if current_stock_status == "instock" and in_stock:
        logger.debug(f"⏭ Producto {product_id} ya estaba en stock, omitiendo")
        return
    if current_stock_status == "outofstock" and not in_stock:
        logger.debug(f"⏭ Producto {product_id} ya estaba agotado, omitiendo")
        return

    # Si ha cambiado, actualizar
    new_status = "instock" if in_stock else "outofstock"
    payload = {"stock_status": new_status}
    auth = HTTPBasicAuth(CK, CS)

    r = request_with_retry(
        "put",
        f"{API_PRODUCTS}/{product_id}",
        auth,
        json=payload
    )

    if r is None:
        logger.error(f"❌ Error actualizando producto {product_id}")
        return

    if r.status_code in [200, 201]:
        logger.info(f"✅ Producto {product_id} → {new_status}")
    else:
        logger.error(f"❌ Error actualizando {product_id}: {r.status_code} - {r.text[:200]}")

# =========================
# MAIN
# =========================
def run():
    logger.info("🚀 INICIO SINCRONIZACIÓN DE STOCK")

    # 1. Obtener todos los productos de WooCommerce
    products = get_all_products()
    logger.info(f"📦 TOTAL PRODUCTOS: {len(products)}")

    if not products:
        logger.warning("⚠️ No se encontraron productos en WooCommerce")
        return

    # 2. Limpiar caché de stock por si se ejecuta varias veces
    global stock_cache
    stock_cache = {}

    # 3. Procesar cada producto
    actualizados = 0
    omitidos = 0
    errores = 0

    for p in products:
        product_id = p["id"]
        external_url = p.get("external_url") or ""

        # 🔥 sin URL proveedor
        if not external_url:
            logger.debug(f"⏭ Producto {product_id} sin URL externa, omitiendo")
            omitidos += 1
            continue

        current_stock_status = p.get("stock_status", "outofstock")
        logger.info(f"🔍 Comprobando: {external_url} (actual: {current_stock_status})")

        in_stock = check_stock(external_url)
        logger.info(f"📊 Stock: {in_stock}")

        # Solo actualizar si ha cambiado
        if (current_stock_status == "instock" and in_stock) or \
           (current_stock_status == "outofstock" and not in_stock):
            omitidos += 1
            logger.debug(f"⏭ Sin cambios, omitiendo")
        else:
            update_stock(product_id, current_stock_status, in_stock)
            actualizados += 1

        time.sleep(DELAY)

    logger.info(f"✅ SINCRONIZACIÓN COMPLETADA")
    logger.info(f"   - Productos actualizados: {actualizados}")
    logger.info(f"   - Productos omitidos (sin cambios): {omitidos}")
    logger.info(f"   - Errores: {errores}")

# =========================
# EJECUCIÓN EN BUCLE (CADA 48 HORAS)
# =========================
if __name__ == "__main__":
    while True:
        try:
            run()
            logger.info("😴 Esperando 48 horas para la próxima sincronización...")
            time.sleep(172800)  # 48 horas
        except Exception as e:
            logger.error(f"❌ ERROR CRÍTICO: {e}")
            logger.info("😴 Esperando 1 hora antes de reintentar...")
            time.sleep(3600)