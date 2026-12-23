"""Write `constraints.txt`: the version of every third-party package, for Python 3.12 and later on any system (needs uv).

  python tools/dev/lock.py             keep what is fixed and add what is missing
  python tools/dev/lock.py --upgrade   take the latest versions
"""
import subprocess
import sys
import tomllib
from pathlib import Path

from setup_env import CONSTRAINTS, REPO, packages


def third_party() -> list:
    """What the packages of this repository declare, without the packages themselves."""
    found = set()
    for p in [*packages(), REPO / "backend"]:
        project = tomllib.loads((p / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        extra = project.get("optional-dependencies", {}) if p.name == "backend" else {}
        found.update(d for ds in [project.get("dependencies", []), *extra.values()] for d in ds if not d.startswith("epc-"))
    return sorted(found)


def main() -> int:
    cmd = ["uv", "pip", "compile", "-q", "--universal", "--python-version", "3.12", "--no-annotate", "--custom-compile-command", "python tools/dev/lock.py",
           "-o", str(CONSTRAINTS), "requirements-dev.txt", "database/requirements.txt", "-", *(["--upgrade"] if "--upgrade" in sys.argv[1:] else [])]
    return subprocess.run(cmd, cwd=REPO, input="\n".join(third_party()), text=True).returncode


if __name__ == "__main__":
    sys.exit(main())
