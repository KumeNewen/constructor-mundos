import platform

IS_LINUX = platform.system() == "Linux"

PYTHON_CMD = "python3" if IS_LINUX else "python"

HEADLESS = True if IS_LINUX else False

BASE_PATH = "/root" if IS_LINUX else ""