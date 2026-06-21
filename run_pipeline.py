import os
import subprocess
from pathlib import Path
import csv

# =========================
# LOGGER
# =========================
from logger_config import setup_logger
logger = setup_logger("orquestador")

# =========================
# MÉTRICAS
# =========================
from metrics import add_run_metrics

# =========================================================
# CONFIGURACIÓN LOCAL (SIN DEPENDENCIA DE CONFIG.PY)
# =========================================================
BASE_DIR = Path(__file__).resolve().parent
PROVIDERS_DIR = BASE_DIR / "runners" / "providers"
PHASES_DIR = BASE_DIR / "phases"
OUTPUT_DIR = BASE_DIR / "output"

LIMIT = "5"  # Cambiar a "0" para sin límite
MAX_TABS = 4  # No se usa directamente, pero se deja por si acaso

# =========================
# FUNCIÓN PARA CONTAR FILAS EN CSV
# =========================
def contar_filas_csv(ruta_csv):
    try:
        with open(ruta_csv, "r", encoding="utf-8-sig") as f:
            lines = f.readlines()
            if not lines:
                return 0
            if lines[0].lower().startswith("sep="):
                lines = lines[1:]
            return max(0, len(lines) - 1)
    except Exception as e:
        logger.warning(f"⚠️ No se pudo contar filas en {ruta_csv}: {e}")
        return 0

# =========================
# FUNCIONES AUXILIARES
# =========================
def run_cmd(cmd, cwd=None):
    logger.info(f"🚀 Ejecutando: {' '.join(map(str, cmd))}")
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        logger.error(f"❌ Error ejecutando: {' '.join(map(str, cmd))}")
        raise Exception(f"❌ Error ejecutando: {' '.join(map(str, cmd))}")

def ensure_dirs():
    folders = [
        "phase_1",
        "phase_2_SEO_enriquecido",
        "phase_3_pricing",
        "phase_4_margin_filter",
        "phase_5_duplicate_cleaner",
        "phase_6_product_scoring",
        "phase_7_catalog_filter",
        "phase_8_image_backgrounds",
        "phase_9_pack_builder",
        "phase_10_adapter_wc"
    ]
    for f in folders:
        (OUTPUT_DIR / f).mkdir(parents=True, exist_ok=True)
    logger.info("📁 Estructura de directorios asegurada")

def clean_images():
    script = BASE_DIR / "clean_images.py"
    if script.exists():
        run_cmd(["python", str(script)])
    else:
        logger.warning("⚠️ clean_images.py no encontrado, omitiendo")

# =========================
# PROCESAR UN PROVEEDOR
# =========================
def run_provider(provider_name):
    logger.info(f"=" * 40)
    logger.info(f"📦 PROVIDER: {provider_name}")
    logger.info(f"=" * 40)

    provider_path = PROVIDERS_DIR / provider_name

    urls_script = None
    from_urls_script = None

    for f in os.listdir(provider_path):
        if f.endswith("_from_urls.py"):
            from_urls_script = f
        elif f.endswith("_urls.py"):
            urls_script = f

    if not urls_script or not from_urls_script:
        logger.error(f"❌ Scripts no encontrados en {provider_name}")
        raise Exception(f"❌ Scripts no encontrados en {provider_name}")

    # Rutas de archivos
    json_file = OUTPUT_DIR / "phase_1" / f"urls_{provider_name}.json"

    csv_phase1 = OUTPUT_DIR / "phase_1" / f"{provider_name}_phase_1.csv"
    csv_phase1_5 = OUTPUT_DIR / "phase_1" / f"{provider_name}_phase_1_5.csv"
    csv_phase2 = OUTPUT_DIR / "phase_2_SEO_enriquecido" / f"{provider_name}_phase_2.csv"
    csv_phase3 = OUTPUT_DIR / "phase_3_pricing" / f"{provider_name}_phase_3.csv"
    csv_phase4 = OUTPUT_DIR / "phase_4_margin_filter" / f"{provider_name}_phase_4.csv"
    csv_phase5 = OUTPUT_DIR / "phase_5_duplicate_cleaner" / f"{provider_name}_phase_5.csv"
    csv_phase6 = OUTPUT_DIR / "phase_6_product_scoring" / f"{provider_name}_phase_6.csv"
    csv_phase6_5 = OUTPUT_DIR / "phase_6_product_scoring" / f"{provider_name}_phase_6_5.csv"
    csv_phase7 = OUTPUT_DIR / "phase_7_catalog_filter" / f"{provider_name}_phase_7.csv"
    csv_phase8 = OUTPUT_DIR / "phase_8_image_backgrounds" / f"{provider_name}_phase_8.csv"
    csv_phase8_5 = OUTPUT_DIR / "phase_8_image_backgrounds" / f"{provider_name}_phase_8_5.csv"
    csv_phase9 = OUTPUT_DIR / "phase_9_pack_builder" / f"{provider_name}_phase_9.csv"
    csv_phase9_5 = OUTPUT_DIR / "phase_9_pack_builder" / f"{provider_name}_phase_9_5.csv"
    csv_phase10 = OUTPUT_DIR / "phase_10_adapter_wc" / f"{provider_name}_final.csv"

    # Ejecutar fases
    run_cmd(["python", str(provider_path / urls_script), str(json_file)])
    run_cmd(["python", str(provider_path / from_urls_script), str(json_file), str(csv_phase1), LIMIT])
    run_cmd(["python", str(PHASES_DIR / "phase_1_5_adapter.py"), str(csv_phase1), str(csv_phase1_5)])
    run_cmd(["python", str(PHASES_DIR / "phase_2_SEO_enriquecido" / "phase_2_transformer_seo.py"), str(csv_phase1_5), str(csv_phase2)])
    run_cmd(["python", str(PHASES_DIR / "phase_3_pricing.py"), str(csv_phase2), str(csv_phase3)])
    run_cmd(["python", str(PHASES_DIR / "phase_4_margin_filter.py"), str(csv_phase3), str(csv_phase4)])
    run_cmd(["python", str(PHASES_DIR / "phase_5_duplicate_cleaner.py"), str(csv_phase4), str(csv_phase5)])
    run_cmd(["python", str(PHASES_DIR / "phase_6_product_scoring.py"), str(csv_phase5), str(csv_phase6)])
    run_cmd(["python", str(PHASES_DIR / "phase_6_5_ai_seo.py"), str(csv_phase6), str(csv_phase6_5)])
    run_cmd(["python", str(PHASES_DIR / "phase_7_catalog_filter.py"), str(csv_phase6_5), str(csv_phase7)])
    run_cmd(["python", str(PHASES_DIR / "phase_8_image_backgrounds.py"), str(csv_phase7), str(csv_phase8)])
    run_cmd(["python", str(PHASES_DIR / "phase_8_5_upload_images.py"), str(csv_phase8), str(csv_phase8_5)])
    run_cmd(["python", str(PHASES_DIR / "phase_9_pack_builder.py"), str(csv_phase8_5), str(csv_phase9)])
    run_cmd(["python", str(PHASES_DIR / "phase_9_5_ai_pack.py"), str(csv_phase9), str(csv_phase8_5), str(csv_phase9_5)])
    run_cmd(["python", str(PHASES_DIR / "phase_10_adapter_wc.py"), str(csv_phase8_5), str(csv_phase9_5), str(csv_phase10)])
    run_cmd(["python", str(PHASES_DIR / "wc_import_upsert.py"), str(csv_phase10)])

    # Contar métricas de este proveedor
    total_simples = contar_filas_csv(csv_phase8_5)
    total_packs = contar_filas_csv(csv_phase9_5)
    total_final = contar_filas_csv(csv_phase10)

    logger.info(f"📊 MÉTRICAS {provider_name}:")
    logger.info(f"   - Productos simples: {total_simples}")
    logger.info(f"   - Packs generados: {total_packs}")
    logger.info(f"   - Total final: {total_final}")

    return {
        "simples": total_simples,
        "packs": total_packs,
        "final": total_final
    }

# =========================
# MAIN
# =========================
def main():
    logger.info("🚀 INICIO DEL PIPELINE COMPLETO")
    logger.info(f"📌 LÍMITE: {LIMIT} productos por proveedor")

    ensure_dirs()
    clean_images()

    providers = [
        d for d in os.listdir(PROVIDERS_DIR)
        if (PROVIDERS_DIR / d).is_dir()
    ]

    logger.info(f"📦 Proveedores detectados: {providers}")

    total_simples = 0
    total_packs = 0
    total_final = 0
    proveedores_procesados = 0

    for provider in providers:
        try:
            resultado = run_provider(provider)
            total_simples += resultado["simples"]
            total_packs += resultado["packs"]
            total_final += resultado["final"]
            proveedores_procesados += 1
        except Exception as e:
            logger.error(f"❌ Error procesando {provider}: {e}")

    metrics = {
        "productos_procesados": total_simples,
        "packs_generados": total_packs,
        "productos_finales": total_final,
        "proveedores": proveedores_procesados,
        "limite_usado": LIMIT,
        "errores": 0
    }
    add_run_metrics(metrics)

    logger.info("📊 MÉTRICAS GLOBALES REGISTRADAS:")
    logger.info(f"   - Productos simples: {total_simples}")
    logger.info(f"   - Packs generados: {total_packs}")
    logger.info(f"   - Total final: {total_final}")
    logger.info(f"   - Proveedores: {proveedores_procesados}")

    logger.info("🏁 PIPELINE COMPLETO FINALIZADO")

if __name__ == "__main__":
    main()