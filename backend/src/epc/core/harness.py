"""Gateway to the discipline harnesses and their coordinator (separate repositories, run as child processes, never imported).

Reading is done on the folders, so a list of projects costs no process; creating and calculating is done by their command lines.
`set_runner` is the seam for tests, as in `epc.core.engine`. Off unless `EPC_COORDINATOR` names the folder of the coordinator.
"""
import json
import os
import re
import subprocess
import threading
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

from epc.core import folders
from epc.core.config import settings
from epc.core.errors import Failure, Invalid, NotFound
from epc.core.fsutil import read_json

INDEX = ".projects.json"                 # the projects the coordinator keeps outside its root
PIPELINE_S = 4 * 3600                     # all the disciplines of a project
UNASSIGNED = "SIN-CLIENTE"               # the client of a project that names none
_runner: Callable = subprocess.run
_locks: Dict[str, threading.Lock] = {}
_guard = threading.Lock()


def set_runner(fn: Optional[Callable]) -> None:
    global _runner
    _runner = fn or subprocess.run


def enabled() -> bool:
    return bool(settings.coordinator_dir) and (settings.coordinator_dir / "harness.py").is_file()


_read: Dict[Path, tuple] = {}


def _registry() -> dict:
    """The registry of the coordinator, read again only when its file changes (a list of projects asks for it once for each). Nobody writes in what it returns."""
    file = settings.coordinator_dir / "harnesses.json"
    try:
        st = file.stat()
    except OSError:
        return {}
    stamp = (st.st_mtime_ns, st.st_size)
    if _read.get(file, (None,))[0] != stamp:
        _read[file] = (stamp, read_json(file, {}) or {})
    return _read[file][1]


def _registered() -> Dict[str, dict]:
    """{discipline: {id, folder (of the project), path and entry (of the harness, from the workspace of the coordinator)}}"""
    if not enabled():
        return {}
    return {h["discipline"]: {"id": hid, "folder": h.get("folder") or h["discipline"], "path": h["path"], "entry": h.get("entry", "harness.py")}
            for hid, h in _registry().get("harnesses", {}).items()}


def harnesses() -> Dict[str, dict]:
    """{discipline: {id, folder (of the project), path (of the harness), exists}} as the registry of the coordinator says."""
    registered = _registered()
    base = (settings.coordinator_dir / _registry().get("workspace", "..")).resolve() if registered else Path()
    return {name: {"id": h["id"], "folder": h["folder"], "path": base / h["path"], "exists": (base / h["path"] / h["entry"]).is_file()} for name, h in registered.items()}


def requirements() -> Dict[str, dict]:
    """{harness: {discipline, modules: [{id, title, requires...}]}}: the list of requirements the coordinator generates from the harnesses."""
    return (read_json(settings.coordinator_dir / "knowledge" / "requirements.json", {}) or {}).get("harnesses", {}) if enabled() else {}


# ---- processes
def _run(folder: Path, args: Sequence, timeout: int) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env.pop("PYTHONPATH", None)                                  # the packages of this platform are not the harness's
    try:
        return _runner([settings.harness_python, "harness.py", *[str(a) for a in args]], cwd=folder, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise Failure(f"the harness did not finish in {timeout} s")
    except OSError as exc:
        raise Failure(f"the harness could not be started: {exc}")


def message(res: subprocess.CompletedProcess) -> str:
    """What the harness said was wrong: its last line, without the word it starts with."""
    lines = [x.strip() for x in (res.stderr or res.stdout or "").splitlines() if x.strip()]
    return re.sub(r"^error:\s*", "", lines[-1]) if lines else "the harness gave no message"


def coordinator(command: str, *args: str, answers: Sequence[int] = (0,)):
    """What a command of the coordinator prints as JSON. `check` and `ask` end with 1 when they have something to report, and what they print is still the answer: `answers` says so."""
    res = _run(settings.coordinator_dir, ["--json", command, *args], 120)
    try:
        if res.returncode in answers:
            return json.loads(res.stdout)
    except ValueError:
        pass
    raise Failure(message(res))


def command(name: str, *args: str) -> str:
    """What a command of the coordinator that has no JSON says."""
    res = _run(settings.coordinator_dir, [name, *args], 120)
    if res.returncode != 0:
        raise Failure(message(res))
    return res.stdout


def pipeline(d: Path, offline: bool) -> str:
    """Run the complete pipeline of a project and wait for it. Empty when it ran, whatever came of it (its file says so); otherwise, why it did not."""
    res = _run(settings.coordinator_dir, ["pipeline", d.name, *(["--offline"] if offline else [])], PIPELINE_S)
    return "" if res.returncode in (0, 1) else message(res)


def call(discipline: str, *args, timeout: int = 300) -> subprocess.CompletedProcess:
    """`python harness.py <args>` in the harness of a discipline. The caller decides what a non-zero exit code means."""
    h = harnesses().get(discipline)
    if not h or not h["exists"]:
        raise NotFound(f"there is no harness for {discipline}")
    return _run(h["path"], args, timeout)


def lock(key: Path) -> threading.Lock:
    """One calculation at a time in each folder."""
    with _guard:
        return _locks.setdefault(str(key).lower(), threading.Lock())


# ---- projects
def root() -> Path:
    """The projects folder of this machine, as the coordinator resolves it: its environment variable (a folder, or `documents`), or its registry."""
    wanted = os.environ.get("COORDINATOR_PROJECTS", "").strip()
    if wanted and Path(wanted).is_absolute():
        return Path(wanted)
    if wanted:
        return _documents_root()
    return (settings.coordinator_dir / _registry().get("projects", "../00-projects")).resolve()


_documents: Dict[str, Path] = {}


def _documents_root() -> Path:
    """Windows may keep Documents elsewhere: the coordinator knows where, and it is asked once."""
    key = str(settings.coordinator_dir)
    if key not in _documents:
        _documents[key] = Path(coordinator("projects-folder")["folder"])
    return _documents[key]


def _children(folder: Path) -> List[Path]:
    return sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))) if folder.is_dir() else []


def client_code(name: str) -> str:
    """The client as it goes in an address: letters, digits and dashes."""
    return re.sub(r"[^A-Za-z0-9_]+", "-", name).strip("-")[:48] or UNASSIGNED


def _in_base(base: Path) -> List[Path]:
    """The projects of the root and those in the folder of a client."""
    found = []
    for p in _children(base):
        found += [p] if folders.is_harness(p) else [x for x in _children(p) if folders.is_harness(x)]
    return found


def projects() -> Dict[str, Path]:
    """{<client>/<project>: folder} of the harness projects: in the root, in the folder of a client, or in another base folder."""
    if not enabled():
        return {}
    base = root()
    found = _in_base(base)
    found += [p for p in map(Path, read_json(base / INDEX, []) or []) if folders.is_harness(p) and p not in found]
    return {f"{client_code(_client(base, p))}/{p.name}": p for p in found}


def key(d: Path) -> str:
    return f"{client_code(_client(root(), d))}/{d.name}"


def _client(base: Path, d: Path) -> str:
    return folders.harness_meta(d).get("client") or (d.parent.name if d.parent.parent == base else "")


def data_folder(folder: Path) -> Optional[Path]:
    """Where a discipline keeps its `project.json` and its inputs: its folder, or the hidden one inside it (as photovoltaic does). None when it has not started."""
    return next((p.parent for p in [folder / folders.PROJECT_FILE, *sorted(folder.glob(f".*/{folders.PROJECT_FILE}"))] if p.is_file()), None)


def disciplines(d: Path) -> Dict[str, List[dict]]:
    """{discipline: [{language, folder}]} of the disciplines that have started in the project."""
    out: Dict[str, List[dict]] = {}
    places = folders.language_folders(d)
    for name, h in _registered().items():
        for lang, place in places:
            f = place / h["folder"]
            if data_folder(f):
                out.setdefault(name, []).append({"language": lang, "folder": f})
    return out


def create_project(code: str, client: str, language: str, base: str) -> Path:
    if base and not Path(base).is_absolute():
        raise Invalid({"base_folder": "the whole path of a folder of this computer"})
    coordinator("new-project", code, "--kind=real", "--languages", language, "--single-folder", f"--client={client}", *([f"--folder={base}"] if base else []))
    made = (Path(base) if base else root()) / client / code
    if not folders.is_harness(made):
        raise Failure(f"the coordinator did not create the project in {made}")
    return made
