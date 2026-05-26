import subprocess
from pathlib import Path

BASE = Path(__file__).parent
PROVIDERS_DIR = BASE / "providers"


def run_provider(provider_path):

    run_file = provider_path / "run.py"

    if not run_file.exists():
        print(f"⏭️  {provider_path.name} sin run.py → skip")
        return

    print(f"\n🚀 Ejecutando proveedor: {provider_path.name}")

    result = subprocess.run(
        ["python", "run.py"],
        cwd=provider_path
    )

    if result.returncode != 0:
        raise Exception(f"❌ Error en proveedor: {provider_path.name}")

    print(f"✅ {provider_path.name} completado")


def main():

    print("🔥 ORQUESTADOR GLOBAL START")

    providers = [p for p in PROVIDERS_DIR.iterdir() if p.is_dir()]

    for provider in providers:
        run_provider(provider)

    print("\n🎯 TODOS LOS PROVEEDORES COMPLETADOS")


if __name__ == "__main__":
    main()