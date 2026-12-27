"""Files a discipline harness leaves in a project: inputs and results of the last run."""
from pathlib import Path
from typing import List, Optional

from epc.core import folders, harness
from epc.core.fsutil import read_json

MAX_TEXT = 1_000_000


def build(folder: Path) -> Optional[Path]:
    """The folder of the last run: `<discipline>/.<harness>/build`."""
    return next((p for p in sorted(folder.glob(".*/build")) if p.is_dir()), None)


def _data(folder: Path) -> Path:
    return harness.data_folder(folder) or folder


def modules(folder: Path) -> List[str]:
    return (read_json(_data(folder) / folders.PROJECT_FILE, {}) or {}).get("modules") or []


def empty_values(value) -> int:
    """How many values of the inputs are still to be filled in."""
    if isinstance(value, dict):
        return sum(empty_values(v) for v in value.values())
    if isinstance(value, list):
        return sum(empty_values(v) for v in value)
    return int(value is None)


def _inputs(folder: Path) -> List[Path]:
    return sorted((_data(folder) / "inputs").glob("*.json"))


def input_modules(folder: Path) -> List[str]:
    """The modules that ask for data, complete or not: what is complete can still be corrected."""
    return [f.stem for f in _inputs(folder)]


def missing(folder: Path) -> dict:
    counts = {f.stem: empty_values(read_json(f, {})) for f in _inputs(folder)}
    return {k: n for k, n in counts.items() if n}


def text(path: Path) -> str:
    with path.open("rb") as f:
        return f.read(MAX_TEXT).decode("utf-8-sig", errors="replace")


def documents(folder: Path) -> List[Path]:
    b = build(folder)
    return sorted(p for p in b.glob("*/documents/*") if p.is_file()) if b else []
