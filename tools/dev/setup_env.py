"""Install what the backend needs in the Python that runs this: the requirements, and the engine packages and the backend from this checkout.
The one list of packages for this computer, CI and the image: a new package of `engine/` enters the three by existing.

  .venv/Scripts/python.exe tools/dev/setup_env.py            development and CI: with the tools of the tests
  python tools/dev/setup_env.py --runtime                    the image: only what the API needs to run

Versions are fixed in `constraints.txt`; `python tools/dev/lock.py` (needs uv) writes it again.
"""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONSTRAINTS = REPO / "constraints.txt"


def packages() -> list:
    return [p.parent for area in ("engine", "shared") for p in sorted((REPO / area).glob("*/pyproject.toml"))]


def arguments(runtime: bool = False) -> list:
    args = ["-c", str(CONSTRAINTS), "-r", str(REPO / ("requirements.txt" if runtime else "requirements-dev.txt")), "-r", str(REPO / "database" / "requirements.txt")]
    for p in packages():
        args += ["-e", str(p)]
    return args + ["-e", f"{REPO / 'backend'}[{'analysis' if runtime else 'dev'}]"]


def main() -> int:
    return subprocess.call([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", *arguments("--runtime" in sys.argv[1:])])


if __name__ == "__main__":
    sys.exit(main())
