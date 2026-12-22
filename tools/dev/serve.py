"""Run the API from the checkout, with the engine packages on the path (nothing to install but the requirements).

  python tools/dev/serve.py            # http://127.0.0.1:8202, or the port of EPC_PORT
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main() -> None:
    paths = [str(REPO / "backend" / "src")] + [str(p) for area in ("engine", "shared") for p in sorted((REPO / area).glob("*/src"))]
    sys.path[:0] = paths
    os.environ["PYTHONPATH"] = os.pathsep.join(paths + [p for p in [os.environ.get("PYTHONPATH", "")] if p])       # the engines run as child processes
    import uvicorn
    uvicorn.run("epc.main:app", host="127.0.0.1", port=int(os.environ.get("EPC_PORT", "8202")))


if __name__ == "__main__":
    main()
