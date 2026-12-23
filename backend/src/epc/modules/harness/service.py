"""Use cases of the harness module: what each discipline has, starting one, calculating, reading results and publishing its documents."""
import datetime as dt
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from epc.core import clock, folders, harness
from epc.core.errors import Conflict, Invalid, NotFound
from epc.core.fsutil import is_inside, read_json, safe_file, write_json
from epc.modules.engineering import public as engineering
from epc.modules.harness import inputs, repository
from epc.modules.identity import public as identity
from epc.modules.projects import public as projects

MOST_FILES = 500
LOW_VOLTAGE = "low-voltage"
MEMOS = "01_Memorias"
LAST_RUN = "harness-runs.json"
_FEEDS: Dict[str, Callable[[Path, Path], object]] = {}


def register_feed(discipline: str, feed: Callable[[Path, Path], object]) -> None:
    """Another module keeps data of a discipline: `feed(project, folder of the discipline)` puts it in its inputs before each run."""
    _FEEDS[discipline] = feed


def require(d: Path) -> None:
    if not (harness.enabled() and folders.is_harness(d)):
        raise NotFound("this project does not work with the harnesses")


def folder_of(d: Path, discipline: str) -> Path:
    require(d)
    found = harness.disciplines(d).get(discipline)
    if not found:
        raise NotFound(f"{discipline} has not started in this project")
    return found[0]["folder"]


def _state(folder: Path) -> str:
    b = repository.build(folder)
    return (read_json(b / "status.json", {}) or {}).get("state", "") if b else ""


def _discipline(d: Path, name: str, folder: Path) -> dict:
    missing = repository.missing(folder)
    return {"discipline": name, "platform_discipline": projects.platform_discipline(name), "state": _state(folder) or "not_calculated", "modules": len(repository.modules(folder)),
            "missing": sum(missing.values()), "last_run": (read_json(folders.home(d) / LAST_RUN, {}) or {}).get(name)}


def _hidden(rel: Path) -> bool:
    return any(x.startswith(".") for x in rel.parts)


def _in_view(d: Path) -> List[dict]:
    if not folders.is_single(d):
        return []
    out = []
    for item in sorted(p for p in d.iterdir() if p.is_dir() and not _hidden(p.relative_to(d))):
        files = [p for p in sorted(item.rglob("*")) if p.is_file() and not _hidden(p.relative_to(d))]
        out.append({"name": item.name, "total": len(files), "files": [{"path": folders.inside(d, p), "bytes": p.stat().st_size} for p in files[:MOST_FILES]]})
    return out


def overview(d: Path) -> dict:
    require(d)
    started = {n: found[0]["folder"] for n, found in harness.disciplines(d).items()}
    return {"id": projects.project_id(d), "folder": str(d), "single_folder": folders.is_single(d), "disciplines": [_discipline(d, n, f) for n, f in started.items()],
            "available": sorted(n for n, h in harness.harnesses().items() if h["exists"] and n not in started), "in_view": _in_view(d)}


def start(d: Path, discipline: str) -> dict:
    require(d)
    if discipline not in harness.harnesses():
        raise Invalid({"discipline": "one of " + ", ".join(sorted(harness.harnesses()))})
    done = projects.start_discipline(d, discipline)
    if not done["started"]:
        raise Conflict({"discipline": done["detail"]})
    identity.audit_event("harness_discipline_started", target=f"{projects.project_id(d)}:{discipline}", org_slug=projects.read_meta(d).get("org", ""))
    return done


def run(d: Path, discipline: str, offline: bool = True) -> dict:
    """Calculate a discipline with its harness. What stops it (a value still to be filled in, almost always) is an answer, not a failure of the platform."""
    folder = folder_of(d, discipline)
    guard = harness.lock(folder)
    if not guard.acquire(blocking=False):
        raise Conflict({"discipline": "it is being calculated now"})
    try:
        if discipline in _FEEDS:
            _FEEDS[discipline](d, folder)
        res = harness.call(discipline, "run", folder, *(["--offline"] if offline else []))
    finally:
        guard.release()
    ok = res.returncode == 0
    done = {"ok": ok, "at": clock.now_local(), "detail": "" if ok else harness.message(res)}
    f = folders.home(d) / LAST_RUN
    write_json(f, {**(read_json(f, {}) or {}), discipline: done})
    identity.audit_event("harness_run", target=f"{projects.project_id(d)}:{discipline}", org_slug=projects.read_meta(d).get("org", ""), detail={"ok": ok})
    return {"discipline": discipline, **done, "state": _state(folder), "missing": sum(repository.missing(folder).values()), "results": results(d, discipline)["modules"] if ok else []}


def results(d: Path, discipline: str) -> dict:
    """What the last run calculated: each module with its warnings, what is still open and whether it has a report."""
    folder = folder_of(d, discipline)
    b = repository.build(folder)
    out = []
    for m in repository.modules(folder) if b else []:
        said = read_json(b / m / "run.json", None)
        if said is not None:
            out.append({"module": m, "warnings": said.get("warnings", []), "open": said.get("blockers", []), "report": (b / m / "report.md").is_file(),
                        "calculated": dt.datetime.fromtimestamp((b / m / "run.json").stat().st_mtime).isoformat(timespec="seconds")})
    return {"discipline": discipline, "state": _state(folder) or "not_calculated", "modules": out, "documents": [p.name for p in repository.documents(folder)]}


def module_result(d: Path, discipline: str, module: str) -> dict:
    folder = folder_of(d, discipline)
    b = repository.build(folder)
    if not b or module not in repository.modules(folder) or not (b / module).is_dir():
        raise NotFound("it has not been calculated")
    report = b / module / "report.md"
    return {"module": module, "results": read_json(b / module / "results.json", {}), "report": repository.text(report) if report.is_file() else ""}


def document(d: Path, discipline: str, name: str) -> dict:
    path = next((p for p in repository.documents(folder_of(d, discipline)) if p.name == name), None)
    if path is None:
        raise NotFound("document not found")
    return {"name": name, "text": repository.text(path)}


def missing(d: Path, discipline: str) -> dict:
    folder = folder_of(d, discipline)
    counts = repository.missing(folder)
    return {"discipline": discipline, "total": sum(counts.values()), "modules": counts, "inputs": repository.input_modules(folder)}


def module_inputs(d: Path, discipline: str, module: str) -> dict:
    return inputs.view(folder_of(d, discipline), discipline, module)


def save_module_inputs(d: Path, discipline: str, module: str, version: str, data: dict) -> dict:
    saved = inputs.save(folder_of(d, discipline), discipline, module, version, data)
    identity.audit_event("harness_inputs_saved", target=f"{projects.project_id(d)}:{discipline}/{module}", org_slug=projects.read_meta(d).get("org", ""), detail={"missing": len(saved["missing"])})
    return saved


def file_in_view(d: Path, rel: str) -> Path:
    """A file of the folders in view: never the hidden ones."""
    require(d)
    if _hidden(Path(rel)) or not folders.is_single(d):
        raise NotFound("file not found")
    return safe_file(d, rel)


def publish(d: Path, discipline: str) -> dict:
    """The memos and workbooks of the last run, as Word and Excel, in the folder of editable documents."""
    folder = folder_of(d, discipline)
    if discipline != LOW_VOLTAGE:
        raise Invalid({"discipline": "only low-voltage is published from here: the others publish with their own harness"})
    if not folders.is_single(d):
        raise Invalid({"discipline": "only in a project of a single folder"})
    if not repository.build(folder):
        raise Conflict({"discipline": "calculate it first"})
    lang = (folders.languages(d) or ["es"])[0]
    problems = []
    with tempfile.TemporaryDirectory(prefix="publish-") as tmp:
        for args in (["export", folder, "--to", tmp], ["workbook", folder, "--to", tmp, "--lang", lang], ["materials", folder, "--to", tmp, "--lang", lang]):
            res = harness.call(discipline, *args)
            if res.returncode != 0:
                problems.append(f"{args[0]}: {harness.message(res)}")
        done = repository.publish(d, Path(tmp), _editables(d) / MEMOS)
    return {**done, "problems": problems}


def _editables(d: Path) -> Path:
    return folders.deliverables(d).parent / repository.EDITABLES


def issuable(d: Path) -> List[dict]:
    """The published documents of a discipline whose harness says it has nothing open: a draft is not offered to be issued."""
    if not (harness.enabled() and folders.is_harness(d) and folders.is_single(d)):
        return []
    found = harness.disciplines(d).get(LOW_VOLTAGE)
    if not found or _state(found[0]["folder"]) in ("", "draft"):
        return []
    return [{"id": f"harness/{LOW_VOLTAGE}/{Path(rel).name}", "name": Path(rel).stem, "discipline": "electrical", "package": LOW_VOLTAGE, "kind": "document",
             "files": {Path(rel).suffix[1:].lower(): d / rel}} for rel in sorted(repository.published(d)) if is_inside(d, rel)]


engineering.register_issuable(issuable)


# ---- the folders of this computer, to choose where a project is created
def _drives() -> List[str]:
    import os
    import string
    return [f"{x}:\\" for x in string.ascii_uppercase if os.path.isdir(f"{x}:\\")] if os.name == "nt" else ["/"]


COMPUTER = "computer"                            # above the drives


def _place(path: str, default: Path) -> Tuple[Path, str]:
    here = Path(path) if path else default
    if not here.is_absolute() or str(here).startswith("\\\\"):              # a network address would be contacted just by looking
        raise Invalid({"path": "the whole path of a folder of this computer"})
    here = here.resolve()
    return here, COMPUTER if here.parent == here else str(here.parent)


def _subfolders(here: Path) -> List[dict]:
    if not here.is_dir():                                                    # the projects folder is made with the first project
        return []
    try:
        names = sorted((p.name for p in here.iterdir() if not p.name.startswith((".", "$")) and p.is_dir()), key=str.lower)
    except OSError:
        raise Invalid({"path": "that folder cannot be opened"})
    return [{"name": n, "path": str(here / n)} for n in names]


def computer_folders(path: str = "") -> dict:
    if not harness.enabled():
        return {"enabled": False, "browse": False, "default": "", "path": "", "parent": None, "folders": []}
    from epc.core.config import settings
    default = harness.root()
    answer = {"enabled": True, "browse": settings.folder_browser, "default": str(default) if settings.folder_browser else "", "path": "", "parent": None, "folders": []}
    if not settings.folder_browser:
        return answer
    if path == COMPUTER:
        return {**answer, "path": COMPUTER, "folders": [{"name": x, "path": x} for x in _drives()]}
    here, parent = _place(path, default)
    if not here.is_dir() and here != default.resolve():
        raise NotFound("that folder does not exist")
    return {**answer, "path": str(here), "parent": parent, "folders": _subfolders(here)}
