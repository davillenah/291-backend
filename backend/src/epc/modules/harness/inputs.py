"""The inputs of a discipline, to be completed from the platform: what each module asks for, what is still empty, and saving it.

The harness says the shape of its inputs (`schemas/inputs/<module>.schema.json`); a value left empty is not an error, it is still to be filled in, and nothing is assumed for it.
"""
from pathlib import Path
from typing import Dict, List, Optional

from jsonschema.validators import validator_for

from epc.core import harness
from epc.core.errors import Conflict, Invalid, NotFound
from epc.core.fsutil import read_json, write_json
from epc.core.hashing import sha256_json

MOST_ERRORS = 50


def _file(folder: Path, module: str) -> Path:
    """The inputs of a module: one of the files that are there, never a path made of what was asked."""
    found = next((f for f in ((harness.data_folder(folder) or folder) / "inputs").glob("*.json") if f.stem == module), None)
    if found is None:
        raise NotFound("this discipline has no such inputs")
    return found


def _schema(discipline: str, module: str) -> Optional[dict]:
    h = harness.harnesses().get(discipline)
    return read_json(h["path"] / "schemas" / "inputs" / f"{module}.schema.json", None) if h else None


def empty_paths(value, at: str = "") -> List[str]:
    """Where the values still to be filled in are: `boards[0].simultaneity`."""
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in empty_paths(v, f"{at}.{k}" if at else k)]
    if isinstance(value, list):
        return [p for i, v in enumerate(value) for p in empty_paths(v, f"{at}[{i}]")]
    return [at] if value is None else []


def errors_of(data: dict, schema: Optional[dict]) -> Dict[str, str]:
    """What does not have the shape the harness asks for, by its path."""
    if not schema:
        return {}
    found = [e for e in validator_for(schema)(schema).iter_errors(data) if e.instance is not None]
    return {e.json_path.removeprefix("$").lstrip(".") or "data": e.message[:300] for e in found[:MOST_ERRORS]}


def view(folder: Path, discipline: str, module: str) -> dict:
    data = read_json(_file(folder, module), None)
    if not isinstance(data, dict):
        raise Conflict({"data": "the file of these inputs cannot be read"})
    return {"discipline": discipline, "module": module, "version": sha256_json(data), "data": data, "missing": empty_paths(data), "schema": _schema(discipline, module)}


def save(folder: Path, discipline: str, module: str, version: str, data: dict) -> dict:
    """Save the inputs of a module over the version that was read: what another person (or the harness) wrote since is never lost."""
    file = _file(folder, module)
    guard = harness.lock(folder)
    if not guard.acquire(timeout=0.5):
        raise Conflict({"discipline": "it is being calculated now"})
    try:
        if view(folder, discipline, module)["version"] != version:
            raise Conflict({"version": "these inputs changed since they were opened: open them again"})
        wrong = errors_of(data, _schema(discipline, module))
        if wrong:
            raise Invalid(wrong)
        write_json(file, data)
    finally:
        guard.release()
    return view(folder, discipline, module)
