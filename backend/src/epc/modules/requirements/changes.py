"""Changes to a requirement that is a baseline: a request for change (RFC) in the change register of the methodology, evaluated and decided; only an approved one changes the requirement, which then takes the next
version of the baseline. Everything stays in the trail of the requirement (who asked, who decided, what changed) and in the register."""
from pathlib import Path
from typing import Any, Dict

from epc.core import clock
from epc.core.errors import Conflict, Invalid, NotFound, first_or_404
from epc.core.fsutil import today
from epc.modules.deliverables import public as deliverables
from epc.modules.registers import public as registers
from epc.modules.requirements import repository, service

DECISIONS = ("approved", "rejected", "deferred")
MAX_NOTE = 1000


def _text(value: Any) -> str:
    return ", ".join(map(str, value)) if isinstance(value, list) else str(value)


def _differences(req: dict, fields: dict) -> Dict[str, list]:
    """What the proposal changes: {field: [now, proposed]}."""
    now = service.fields_of(req)
    return {k: [now[k], v] for k, v in fields.items() if k in now and now[k] != v}


def _rfc(d: Path, req: dict, changes: Dict[str, list], justification: str) -> dict:
    lines = "\n".join(f"{k}: {_text(a)} -> {_text(b)}" for k, (a, b) in changes.items())
    return registers.create(d, "change", {"title": f"{req['id']} — {req['statement']}"[:300], "description": lines[:4000], "category": "scope", "requested_by": service.who(),
                                           "impact_scope": req["id"], "status": "open", "justification": justification})


def _required(justification: str) -> str:
    text = (justification or "").strip()
    if not text:
        raise Invalid({"justification": "required: why the baseline changes"})
    if len(text) > MAX_NOTE:
        raise Invalid({"justification": f"at most {MAX_NOTE} characters"})
    return text


def request(d: Path, req_id: str, patch: dict, justification: str) -> dict:
    """Ask to change a baseline requirement: what would change is validated as if it were saved, and the request is opened in the register of changes."""
    reqs = repository.read_all(d)
    req = first_or_404((r for r in reqs if r.get("id") == req_id), "requirement not found")
    if not req.get("baseline"):
        raise Conflict({"requirement": "it is not a baseline yet: edit it directly"})
    why = _required(justification)
    changes = _differences(req, service.clean(d, patch, req))
    if not changes:
        raise Invalid({"changes": "nothing changes"})
    rfc = _rfc(d, req, changes, why)
    req.setdefault("change_requests", []).append({"rfc": rfc["id"], "patch": {k: v[1] for k, v in changes.items()}, "status": "open", "by": service.who(), "at": clock.now_aware(), "justification": why})
    service.stamp(req, "change_requested", rfc=rfc["id"], fields=list(changes))
    repository.write_all(d, reqs)
    return service.view_of(d, req)


def _open_request(req: dict, rfc_id: str) -> dict:
    cr = next((c for c in req.get("change_requests", []) if c["rfc"] == rfc_id), None)
    if not cr:
        raise NotFound("change request not found")
    if cr["status"] != "open":
        raise Conflict({"rfc": f"already {cr['status']}"})
    return cr


def _apply(d: Path, req: dict, cr: dict) -> None:
    """The approved change: the requirement says what was asked, takes the next version of the baseline and its deliverables follow."""
    req.update(service.clean(d, cr["patch"], req))
    req["status"] = service.status_of(req)
    req["updated"] = clock.now_aware()
    version = req["baseline"]["version"] + 1
    service.set_baseline(req, version)
    deliverables.sync_requirement(d, req, cr["rfc"])


def decide(d: Path, req_id: str, rfc_id: str, decision: str, note: str) -> dict:
    """Decide a request for change. Approving applies it (a new version of the baseline); rejecting or deferring leaves the requirement as it is. The decision is recorded in the register and in the trail."""
    if decision not in DECISIONS:
        raise Invalid({"decision": "one of " + ", ".join(DECISIONS)})
    reqs = repository.read_all(d)
    req = first_or_404((r for r in reqs if r.get("id") == req_id), "requirement not found")
    cr = _open_request(req, rfc_id)
    why = (note or "").strip()[:MAX_NOTE]
    registers.update(d, "change", rfc_id, {"status": decision, "decided_on": today().isoformat(), "justification": f"{cr['justification']}\n— {decision}: {why}"[:4000]})
    cr.update(status=decision, decided_by=service.who(), decided_at=clock.now_aware(), note=why)
    if decision == "approved":
        _apply(d, req, cr)
    service.stamp(req, "change_" + decision, rfc=rfc_id, note=why)
    repository.write_all(d, reqs)
    return service.view_of(d, req)
