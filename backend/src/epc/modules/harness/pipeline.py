"""The whole project calculated by its harnesses: the coordinator runs every discipline, sources first, and delivers the documents of each one as it ends.

The platform starts it, tells how far it went (the coordinator keeps it in the project) and keeps the state of the results up to date by itself:
it is asked again, apart, when a file of the project changes. Nothing here calculates or writes a document."""
import threading
import time
from pathlib import Path
from typing import Dict, List

from epc.core import clock, folders, harness
from epc.core.errors import Conflict, Failure, Invalid
from epc.core.fsutil import is_inside, read_json, write_json
from epc.modules.engineering import public as engineering
from epc.modules.harness import service
from epc.modules.identity import public as identity
from epc.modules.projects import public as projects

PROGRESS, PUBLISHED = "pipeline.json", "published.json"     # of the coordinator, in the workshop of the project
REFUSED = "harness-pipeline.json"                           # why the last one did not start
RUNNING, INTERRUPTED, NEVER_RUN, REFUSED_STATE = "running", "interrupted", "never-run", "refused"
SILENT_S = 30                                               # the coordinator touches its file while it runs
ASK_AGAIN_S = 600                                           # a harness may have been updated, and no file of the project says so
STILL = {"build", "simulations", "cache", "platform"}       # folders that are results or belong to the platform, not data
_active: Dict[str, threading.Thread] = {}
_told: Dict[str, dict] = {}
_asking: Dict[str, threading.Thread] = {}


def _key(d: Path) -> str:
    return str(d).lower()


def _alive(threads: Dict[str, threading.Thread], d: Path) -> bool:
    t = threads.get(_key(d))
    return bool(t and t.is_alive())


# ---- the run
def _progress(d: Path) -> dict:
    """What the coordinator kept of the last run. One that went silent without finishing was interrupted."""
    file = folders.workshop(d) / PROGRESS
    told = read_json(file, {}) or {}
    if told.get("state") == RUNNING and not _alive(_active, d) and time.time() - file.stat().st_mtime > SILENT_S:
        told["state"] = INTERRUPTED
    return told


def _rows(told: dict) -> List[dict]:
    """One row for each discipline of the run: how its calculation went, and its documents."""
    rows = {}
    for x in told.get("disciplines", []):
        rows[(x["language"], x["discipline"])] = {**x, "run": "", "publish": "", "document_state": "", "open": 0, "written": [], "kept": [], "detail": ""}
    for s in told.get("steps", []):
        row = rows.get((s["language"], s["discipline"]))
        if row is None:
            continue
        if s["action"] in ("run", "publish"):
            row[s["action"]] = s["state"]
            row.update({k: s[k] for k in ("document_state", "open", "written", "kept") if k in s})
        if s["state"] in ("failed", "skipped"):
            row["detail"] = s["detail"]
            row["run"] = row["run"] or s["state"]
    return list(rows.values())


def progress(d: Path) -> dict:
    service.require(d)
    told, refused = _progress(d), read_json(folders.home(d) / REFUSED, {}) or {}
    starting = _alive(_active, d)
    if refused and not starting and refused["at"] >= (told.get("finished") or ""):
        return {"state": REFUSED_STATE, "error": refused["error"], "finished": refused["at"], "disciplines": _rows(told), "findings": [], "missing_links": told.get("missing_links", [])}
    state = RUNNING if starting else told.get("state", NEVER_RUN)
    if starting and told.get("state") != RUNNING:                      # the coordinator has not said anything of this one yet
        told = {}
    return {"state": state, "error": told.get("error", ""), "started": told.get("started", ""), "finished": told.get("finished", ""), "current": told.get("current"),
            "disciplines": _rows(told), "findings": told.get("findings", []), "missing_links": told.get("missing_links", [])}


def start(d: Path, offline: bool = True) -> dict:
    """Run everything, apart: the answer comes at once and the progress is asked for. The data cannot be saved meanwhile."""
    service.require(d)
    started = harness.disciplines(d)
    if not started:
        raise Conflict({"discipline": "start a discipline first"})
    if progress(d)["state"] == RUNNING:
        raise Conflict({"pipeline": "it is running now"})
    guards = _hold([harness.lock(f["folder"]) for found in started.values() for f in found])
    try:
        for name, found in started.items():
            service.feed(d, name, found[0]["folder"])
        (folders.home(d) / REFUSED).unlink(missing_ok=True)
        t = threading.Thread(target=_work, args=(d, offline, guards), daemon=True)
        _active[_key(d)] = t
        t.start()
    except BaseException:
        _release(guards)
        raise
    identity.audit_event("harness_pipeline_started", target=projects.project_id(d), org_slug=projects.read_meta(d).get("org", ""))
    return progress(d)


def _hold(locks: List[threading.Lock]) -> List[threading.Lock]:
    held = []
    for x in locks:
        if not x.acquire(blocking=False):
            _release(held)
            raise Conflict({"pipeline": "it is running now"})
        held.append(x)
    return held


def _release(locks: List[threading.Lock]) -> None:
    for x in locks:
        x.release()


def _work(d: Path, offline: bool, guards: List[threading.Lock]) -> None:
    try:
        problem = harness.pipeline(d, offline)
    except Failure as exc:
        problem = str(exc)
    finally:
        _release(guards)
    _note_last_runs(d)
    if problem:
        write_json(folders.home(d) / REFUSED, {"at": clock.now_local(), "error": problem})


def _note_last_runs(d: Path) -> None:
    """Each discipline says how its last calculation went, whoever started it."""
    file, told = folders.home(d) / service.LAST_RUN, _progress(d)
    kept = read_json(file, {}) or {}
    for s in told.get("steps", []):
        if s["action"] == "run" and s["state"] in ("done", "failed"):
            kept[s["discipline"]] = {"ok": s["state"] == "done", "at": s["at"], "detail": s["detail"].removeprefix("error: ") if s["state"] == "failed" else ""}
    write_json(file, kept)


# ---- the state of the results, kept up to date by itself
def _fingerprint(d: Path) -> int:
    """Changes when a file of the project that says something of its results changes."""
    found = []
    for base, names, files in folders.workshop(d).walk():
        names[:] = [n for n in names if n not in STILL]
        found += [(str(base / f), (base / f).stat().st_mtime_ns) for f in files if f != PROGRESS and (base / f).is_file()]
    found += [(str(f), f.stat().st_mtime_ns) for f in folders.workshop(d).glob("**/build/status.json")]
    return hash(tuple(sorted(found)))


def _states(told: dict) -> List[dict]:
    """The state of each discipline. One that still waits for the data of another is not up to date, whatever its own last run says."""
    rows = []
    for x in told["languages"]:
        waiting = {k["target"] for k in x["links"] if k["state"] != "current"}
        rows += [{"language": x["language"], "discipline": y["discipline"], "changed": y["changed"],
                  "state": "stale" if y["state"] == "current" and y["discipline"] in waiting else y["state"]} for y in x["disciplines"]]
    return rows


def _ask(d: Path, mark: int) -> None:
    try:
        told = harness.coordinator("status", d.name, answers=(0, 1))
        links = [{"source": k["source"], "target": k["target"], "state": k["state"]} for x in told["languages"] for k in x["links"]]
        _told[_key(d)] = {"mark": mark, "at": time.monotonic(), "answer": {"current": told["current"], "disciplines": _states(told), "links": links, "error": ""}}
    except (Failure, KeyError) as exc:
        _told[_key(d)] = {"mark": mark, "at": time.monotonic(), "answer": {"current": False, "disciplines": [], "links": [], "error": str(exc)}}


def status(d: Path) -> dict:
    """The last known state; `checking` while it is being asked again, because something changed."""
    service.require(d)
    known, mark = _told.get(_key(d)), _fingerprint(d)
    fresh = known is not None and known["mark"] == mark and time.monotonic() - known["at"] < ASK_AGAIN_S
    if not fresh and not _alive(_asking, d) and not _alive(_active, d):
        t = threading.Thread(target=_ask, args=(d, mark), daemon=True)
        _asking[_key(d)] = t
        t.start()
    answer = known["answer"] if known else {"current": False, "disciplines": [], "links": [], "error": ""}
    return {**answer, "checking": not fresh, "at": clock.now_local()}


# ---- the data that go from one discipline to another
def connect(d: Path, source: str, target: str, profile: str) -> dict:
    """Declare one of the links the coordinator proposed for this project."""
    offered = progress(d)["missing_links"]
    if not any((k["from"], k["to"], k["profile"]) == (source, target, profile) for k in offered):
        raise Invalid({"link": "it is not one of those proposed for this project"})
    harness.command("link", d.name, source, target, "--profile", profile)
    identity.audit_event("harness_link_declared", target=f"{projects.project_id(d)}:{source}>{target}", org_slug=projects.read_meta(d).get("org", ""))
    file = folders.workshop(d) / PROGRESS
    told = read_json(file, {}) or {}
    told["missing_links"] = [k for k in told.get("missing_links", []) if (k["from"], k["to"], k["profile"]) != (source, target, profile)]
    write_json(file, told)
    return progress(d)


# ---- what can be issued
def issuable(d: Path) -> List[dict]:
    """The delivered documents of the disciplines with nothing open: a draft is not offered to be issued."""
    if not (harness.enabled() and folders.is_harness(d) and folders.is_single(d)):
        return []
    found: Dict[tuple, dict] = {}
    record = read_json(folders.workshop(d) / PUBLISHED, {}) or {}
    for lang, files in record.items():
        job = d / lang if len(folders.languages(d)) > 1 else d
        for rel, kept in sorted(files.items()):
            path = job / rel
            if kept["state"] == "draft" or not is_inside(job, rel) or not path.is_file():
                continue
            name = kept["discipline"]
            one = found.setdefault((lang, name, path.parent, path.stem), {
                "id": f"harness/{lang}/{name}/{path.stem}", "name": path.stem, "discipline": projects.platform_discipline(name), "package": name,
                "kind": "document", "files": {}})
            one["files"][path.suffix[1:].lower()] = path
    return list(found.values())


engineering.register_issuable(issuable)
