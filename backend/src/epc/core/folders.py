"""Where the files of a project are: the one place that knows the folder layouts (ADR-0033).

  native    <project>/{.epc, workspace, deliverables}
  harness   the folder of the discipline harnesses: what the platform keeps goes in a hidden folder, and what is delivered in the folder in view
            single folder   <project>/.harness/platform/{.epc, workspace, transmittals}   and  <project>/03_Entregables
            workshop        <project>/.platform/{.epc, workspace, transmittals, deliverables}   (the deliverables of the harnesses live in another folder)
"""
from pathlib import Path
from typing import List, Tuple

from epc.core.fsutil import read_json

INTERNAL = ".harness"            # the hidden workshop of a single folder project
PROJECT_FILE = "project.json"
DELIVERED = {"es": "03_Entregables", "en": "03_Deliverables"}


def workshop(d: Path) -> Path:
    """Where the harnesses work: the hidden folder of the project when it has one, or the project itself."""
    hidden = d / INTERNAL
    return hidden if (hidden / PROJECT_FILE).is_file() else d


def is_harness(d: Path) -> bool:
    return (workshop(d) / PROJECT_FILE).is_file() and not (d / ".epc").is_dir()


def is_single(d: Path) -> bool:
    return workshop(d) != d


def harness_meta(d: Path) -> dict:
    return read_json(workshop(d) / PROJECT_FILE, {}) or {}


def languages(d: Path) -> List[str]:
    return harness_meta(d).get("languages") or []


def language_folders(d: Path) -> List[Tuple[str, Path]]:
    """Where the disciplines of each language are: one language has no folder of its own, unless the project was made with one."""
    spoken, base = languages(d), workshop(d)
    return [(x, base / x if len(spoken) > 1 or (base / x).is_dir() else base) for x in spoken] or [("", base)]


def home(d: Path) -> Path:
    """The folder of what the platform itself keeps of the project."""
    if not is_harness(d):
        return d
    return d / INTERNAL / "platform" if is_single(d) else d / ".platform"


def epc(d: Path) -> Path:
    return home(d) / ".epc"


def meta_file(d: Path) -> Path:
    return epc(d) / "project.json"


def workspace(d: Path) -> Path:
    return home(d) / "workspace"


def deliverables(d: Path) -> Path:
    if not (is_harness(d) and is_single(d)):
        return home(d) / "deliverables"
    spoken = languages(d) or ["es"]
    root = d / spoken[0] if len(spoken) > 1 else d
    return root / DELIVERED.get(spoken[0], DELIVERED["es"])


def transmittals(d: Path) -> Path:
    """The records of what was issued: internal data, so in a harness project they are not left in view."""
    return (home(d) if is_harness(d) else deliverables(d)) / "transmittals"


def inside(d: Path, path: Path) -> str:
    """A file of the project as a path from its folder."""
    return path.relative_to(d).as_posix()
