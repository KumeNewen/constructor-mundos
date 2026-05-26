import os
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

PROVIDERS_DIR = BASE_DIR / "runners" / "providers"
PHASES_DIR = BASE_DIR / "phases"
OUTPUT = BASE_DIR / "output"

# 🔴 MANTENER
LIMIT = "10"

def run_cmd(cmd, cwd=None):
    print(f"\n🚀 Ejecutando: {' '.join(map(str, cmd))}")
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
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
        (OUTPUT / f).mkdir(parents=True, exist_ok=True)

def clean_images():
    script = BASE_DIR / "clean_images.py"
    if script.exists():
        run_cmd(["python", str(script)])

def run_provider(provider_name):
    print(f"\n========================")
    print(f"📦 PROVIDER: {provider_name}")
    print(f"========================")

    provider_path = PROVIDERS_DIR / provider_name

    urls_script = None
    from_urls_script = None

    for f in os.listdir(provider_path):
        if f.endswith("_from_urls.py"):
            from_urls_script = f
        elif f.endswith("_urls.py"):
            urls_script = f

    if not urls_script or not from_urls_script:
        raise Exception(f"❌ Scripts no encontrados en {provider_name}")

    json_file = OUTPUT / "phase_1" / f"urls_{provider_name}.json"

    csv_phase1 = OUTPUT / "phase_1" / f"{provider_name}_phase_1.csv"
    csv_phase1_5 = OUTPUT / "phase_1" / f"{provider_name}_phase_1_5.csv"
    csv_phase2 = OUTPUT / "phase_2_SEO_enriquecido" / f"{provider_name}_phase_2.csv"
    csv_phase3 = OUTPUT / "phase_3_pricing" / f"{provider_name}_phase_3.csv"
    csv_phase4 = OUTPUT / "phase_4_margin_filter" / f"{provider_name}_phase_4.csv"
    csv_phase5 = OUTPUT / "phase_5_duplicate_cleaner" / f"{provider_name}_phase_5.csv"
    csv_phase6 = OUTPUT / "phase_6_product_scoring" / f"{provider_name}_phase_6.csv"
    csv_phase6_5 = OUTPUT / "phase_6_product_scoring" / f"{provider_name}_phase_6_5.csv"
    csv_phase7 = OUTPUT / "phase_7_catalog_filter" / f"{provider_name}_phase_7.csv"
    csv_phase8 = OUTPUT / "phase_8_image_backgrounds" / f"{provider_name}_phase_8.csv"
    csv_phase8_5 = OUTPUT / "phase_8_image_backgrounds" / f"{provider_name}_phase_8_5.csv"
    csv_phase9 = OUTPUT / "phase_9_pack_builder" / f"{provider_name}_phase_9.csv"
    csv_phase9_5 = OUTPUT / "phase_9_pack_builder" / f"{provider_name}_phase_9_5.csv"
    csv_phase10 = OUTPUT / "phase_10_adapter_wc" / f"{provider_name}_final.csv"

    run_cmd([
        "python",
        str(provider_path / urls_script),
        str(json_file)
    ])

    run_cmd([
        "python",
        str(provider_path / from_urls_script),
        str(json_file),
        str(csv_phase1),
        LIMIT
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_1_5_adapter.py"),
        str(csv_phase1),
        str(csv_phase1_5)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_2_SEO_enriquecido" / "phase_2_transformer_seo.py"),
        str(csv_phase1_5),
        str(csv_phase2)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_3_pricing.py"),
        str(csv_phase2),
        str(csv_phase3)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_4_margin_filter.py"),
        str(csv_phase3),
        str(csv_phase4)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_5_duplicate_cleaner.py"),
        str(csv_phase4),
        str(csv_phase5)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_6_product_scoring.py"),
        str(csv_phase5),
        str(csv_phase6)
    ])
    
    run_cmd([
        "python",
        str(PHASES_DIR / "phase_6_5_ai_seo.py"),
        str(csv_phase6),
        str(csv_phase6_5)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_7_catalog_filter.py"),
        str(csv_phase6_5),
        str(csv_phase7)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_8_image_backgrounds.py"),
        str(csv_phase7),
        str(csv_phase8)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "phase_8_5_upload_images.py"),
        str(csv_phase8),
        str(csv_phase8_5)
    ])

    # 🔥 NUEVA FASE 9 (PACK BUILDER)
    run_cmd([
        "python",
        str(PHASES_DIR / "phase_9_pack_builder.py"),
        str(csv_phase8_5),
        str(csv_phase9)
    ])

    # 🔥 FASE 9.5 (IA PACK OPTIMIZATION)
    run_cmd([
        "python",
        str(PHASES_DIR / "phase_9_5_ai_pack.py"),
        str(csv_phase9),
        str(csv_phase8_5),
        str(csv_phase9_5)
    ])

    # 🔥 FASE 10 (ADAPTER) ← ahora usa productos individuales
    run_cmd([
        "python",
        str(PHASES_DIR / "phase_10_adapter_wc.py"),
        str(csv_phase8_5),
        str(csv_phase10)
    ])

    run_cmd([
        "python",
        str(PHASES_DIR / "wc_import_upsert.py"),
        str(csv_phase10)
    ])

    print(f"\n✅ COMPLETADO: {provider_name}")

def main():
    ensure_dirs()
    clean_images()

    providers = [
        d for d in os.listdir(PROVIDERS_DIR)
        if (PROVIDERS_DIR / d).is_dir()
    ]

    print(f"\n📦 Providers detectados: {providers}")

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=3) as executor:
        executor.map(run_provider, providers)

    print("\n🚀 PIPELINE COMPLETO FINALIZADO")

if __name__ == "__main__":
    main()

# CONSTRUCTOR_SYNC_OK