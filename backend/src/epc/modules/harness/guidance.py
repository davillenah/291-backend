"""What the coordinator says about the harnesses: which ones there are and whether they understand each other, what each discipline of a project
asks of the others, what waits for a person, and the data each module needs (its data plan).
The plan keeps only whether a group of data arrived: the values themselves are completed in the inputs of the harness."""
from pathlib import Path
from typing import Dict, List

from epc.core import clock, folders, harness
from epc.core.errors import Invalid
from epc.core.fsutil import read_json, write_json
from epc.modules.harness.service import folder_of, require
from epc.modules.identity import public as identity
from epc.modules.projects import public as projects

RECEIVED = "harness-data.json"                    # {discipline: {group: {status, note, at, by}}}
PENDING = "pending"
STATES = (PENDING, "received", "not_applicable")
MAX_NOTE = 300


def installed() -> dict:
    """The harnesses of this installation, for the technical console."""
    if not harness.enabled():
        return {"enabled": False, "ok": False, "missing": [], "contracts_differ": False, "harnesses": []}
    checked = harness.coordinator("check", answers=(0, 1))
    return {"enabled": True, "ok": checked["ok"], "missing": checked["missing"], "contracts_differ": len(set(checked["majors"].values())) > 1, "harnesses": harness.coordinator("list")}


def questions(d: Path) -> dict:
    """The open questions between disciplines (and who can answer them) and what the record of the project leaves waiting for a person."""
    require(d)
    waiting = harness.coordinator("overview", d.name)["pending"]
    return {"questions": harness.coordinator("ask", d.name, answers=(0, 1)), "pending": waiting}


def _modules(discipline: str) -> List[dict]:
    found = [h for h in harness.requirements().values() if h.get("discipline") == discipline]
    return [{"id": m["id"], "title": m.get("title", m["id"]), "requires": sorted(m.get("requires", []))} for h in found for m in h.get("modules", [])]


def _recorded(d: Path) -> Dict[str, dict]:
    return read_json(folders.home(d) / RECEIVED, {}) or {}


def plan(d: Path, discipline: str) -> dict:
    """The data each module of the discipline needs, what arrived, and which modules have all of it."""
    folder_of(d, discipline)
    modules = _modules(discipline)
    kept = _recorded(d).get(discipline, {})
    groups = [{"group": g, "status": PENDING, "note": "", **kept.get(g, {})} for g in sorted({g for m in modules for g in m["requires"]})]
    waiting = {g["group"] for g in groups if g["status"] == PENDING}
    return {"discipline": discipline, "groups": groups, "modules": [{**m, "waiting": [g for g in m["requires"] if g in waiting]} for m in modules]}


def record(d: Path, discipline: str, group: str, status: str, note: str) -> dict:
    if group not in {g["group"] for g in plan(d, discipline)["groups"]}:
        raise Invalid({"group": "it is not in the data plan of this discipline"})
    if status not in STATES:
        raise Invalid({"status": "one of " + ", ".join(STATES)})
    if len(note) > MAX_NOTE:
        raise Invalid({"note": f"at most {MAX_NOTE} characters"})
    file = folders.home(d) / RECEIVED
    with harness.lock(file):                                    # two people may answer different groups at once
        kept = _recorded(d)
        kept.setdefault(discipline, {})[group] = {"status": status, "note": note.strip(), "at": clock.now_local(), "by": identity.current_user().get("email", "")}
        write_json(file, kept)
    identity.audit_event("harness_data_recorded", target=f"{projects.project_id(d)}:{discipline}/{group}", org_slug=projects.read_meta(d).get("org", ""), detail={"status": status})
    return plan(d, discipline)
