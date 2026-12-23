from pathlib import Path
from typing import List

from epc.core import folders
from epc.core.fsutil import read_json, write_json


def read_items(d: Path) -> List[dict]:
    return read_json(folders.workspace(d) / "05-management" / "deliverables.json", [])


def deliverables_dir(d: Path) -> Path:
    """Client-facing folder: files are served only from here."""
    return folders.deliverables(d)


def write_items(d: Path, items: List[dict]) -> None:
    write_json(folders.workspace(d) / "05-management" / "deliverables.json", items)
