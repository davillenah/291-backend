"""Files a discipline harness leaves in a project: inputs, results of the last run and the documents published in view."""
import shutil
from pathlib import Path
from typing import List, Optional

from epc.core import folders, harness
from epc.core.fsutil import read_json, write_json
from epc.core.hashing import sha256_file

PUBLISHED = "harness-published.json"           # {path in the project: sha256} of what was published, to see what a person changed since
EDITABLES = "02_Editables"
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


def published(d: Path) -> dict:
    return read_json(folders.home(d) / PUBLISHED, {}) or {}


def publish(d: Path, made: Path, target: Path) -> dict:
    """Copy what was made to the folder in view. A document a person changed (or put there) is never overwritten: it is named in `kept`."""
    record, written, kept = published(d), [], []
    target.mkdir(parents=True, exist_ok=True)
    for src in sorted(p for p in made.iterdir() if p.is_file()):
        dst = target / src.name
        rel = folders.inside(d, dst)
        if dst.exists() and sha256_file(dst) != record.get(rel):
            kept.append(rel)
            continue
        shutil.copyfile(src, dst)
        record[rel] = sha256_file(dst)
        written.append(rel)
    write_json(folders.home(d) / PUBLISHED, record)
    return {"written": written, "kept": kept}
