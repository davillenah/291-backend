"""Install what the backend needs in the Python that runs this: the requirements, and the engine packages and the backend from this checkout.

  .venv/Scripts/python.exe tools/dev/setup_env.py
"""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    packages = [p.parent for area in ("engine", "shared") for p in sorted((REPO / area).glob("*/pyproject.toml"))] + [REPO / "backend"]
    args = ["-r", str(REPO / "requirements-dev.txt"), "-r", str(REPO / "database" / "requirements.txt"), "import-linter"]
    for p in packages:
        args += ["-e", str(p)]
    return subprocess.call([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", *args])


if __name__ == "__main__":
    sys.exit(main())
