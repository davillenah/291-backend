"""Structured requirements derived from customer input. The analysis step writes them (automatic, by Claude, or by hand: a person writes them from what the customer sent); people answer their open questions here."""
from pathlib import Path
from typing import Any, Dict, List, Optional

from epc.core import clock
from epc.core.errors import Conflict, Invalid, NotFound, first_or_404
from epc.modules.deliverables import public as deliverables
from epc.modules.identity import public as identity
from epc.modules.intake import public as intake
from epc.modules.projects import public as projects
from epc.modules.requirements import repository

MAX_ANSWER = 2000
MAX_STATEMENT = 600
MAX_TEXT = 4000
MAX_ITEMS = 60
TYPES = ("funcional", "no funcional", "restricción", "documental")
PRIORITIES = ("alta", "media", "baja")
DELIVERABLES = ("analysis", "drawings", "calculation", "specification", "report", "other")        # what a deliverable requirement asks for: the types of requirement that Documents have


# what a requirement says (and a baseline fixes); the rest of its record (status, history, change requests) is kept by the system
DEFAULTS = {"statement": "", "type": "funcional", "priority": "media", "discipline": "general", "deliverable": "", "documents": [], "floors": 1, "description": "", "acceptance": [], "checklist": [], "open_questions": [], "source_intake": []}


def fields_of(req: dict) -> dict:
    return {k: req.get(k, v) for k, v in DEFAULTS.items()}


def stamp(req: dict, action: str, **detail: Any) -> None:
    """The trail of a requirement: who did what and when (created, baselined, change requested, approved, answered...)."""
    req.setdefault("history", []).append({"at": clock.now_aware(), "by": _who(), "action": action, **detail})


def _who() -> str:
    u = identity.current_user()
    return u.get("name") or u.get("email") or "-"


def _view(d: Path, r: dict, titles: dict) -> dict:
    return {**r, "baseline": r.get("baseline"), "history": r.get("history", []), "change_requests": r.get("change_requests", []), "answered_questions": r.get("answered_questions", []), "checklist": r.get("checklist", []), "description": r.get("description", ""), "deliverable": r.get("deliverable", ""), "documents": r.get("documents", []), "floors": r.get("floors", 1),
            "origin": r.get("origin", "claude"), "source_titles": [titles.get(i, i) for i in r.get("source_intake", [])]}


def list_requirements(d: Path) -> List[dict]:
    titles = intake.titles_by_id(d)
    return [_view(d, r, titles) for r in repository.read_all(d)]


def count(d: Path) -> int:
    return len(repository.read_all(d))


def answer_question(d: Path, req_id: str, question: str, answer: str) -> dict:
    """Record who answered an open question and when; the question leaves the open list (the requirement is defined once none is left)."""
    answer = (answer or "").strip()
    if not answer:
        raise Invalid({"answer": "required"})
    if len(answer) > MAX_ANSWER:
        raise Invalid({"answer": f"at most {MAX_ANSWER} characters"})
    reqs = repository.read_all(d)
    req = first_or_404((r for r in reqs if r.get("id") == req_id), "requirement not found")
    if question not in req.get("open_questions", []):
        raise NotFound("question not found (already answered?)")
    who = identity.current_user()
    req["open_questions"] = [q for q in req["open_questions"] if q != question]
    req.setdefault("answered_questions", []).append({"question": question, "answer": answer, "by": who.get("name") or who.get("email") or "-",
                                                      "by_email": who.get("email", ""), "at": clock.now_aware()})
    stamp(req, "answered", question=question)
    if not req["open_questions"] and req.get("status") == "abierto":
        req["status"] = "definido"
    repository.write_all(d, reqs)
    return _view(d, req, intake.titles_by_id(d))


# ---- requirements written by hand ----
def _texts(value: Any, field: str, errors: Dict[str, str], limit: int = 400) -> List[str]:
    """A list of short non-empty texts (acceptance criteria, open questions)."""
    items = [str(x).strip() for x in (value or []) if str(x).strip()]
    if len(items) > MAX_ITEMS or any(len(x) > limit for x in items):
        errors[field] = f"at most {MAX_ITEMS} items of {limit} characters"
    return items


def _checklist(value: Any, errors: Dict[str, str]) -> List[dict]:
    out = []
    for x in value or []:
        text = str((x or {}).get("text", "")).strip() if isinstance(x, dict) else str(x).strip()
        if text:
            out.append({"text": text[:300], "done": bool(x.get("done")) if isinstance(x, dict) else False})
    if len(out) > MAX_ITEMS:
        errors["checklist"] = f"at most {MAX_ITEMS} items"
    return out


def _documents(cur: dict, kind: str, discipline: str, errors: Dict[str, str]) -> List[str]:
    """The documents a deliverable requirement asks for: each one is a deliverable of the discipline (one document, however many sheets it has)."""
    picked = list(dict.fromkeys(str(x) for x in cur.get("documents") or [])) if kind == "documental" else []
    valid = {c["key"] for c in deliverables.catalog().get(discipline, {}).get("documents", [])}
    if any(x not in valid for x in picked):
        errors["documents"] = "not a document of the discipline"
        return picked
    return deliverables.close_documents(discipline, picked)          # a document brings what it comes after


def _floors(cur: dict, errors: Dict[str, str]) -> int:
    """How many floors the plans of the requirement are drawn for (one plan per floor): a whole number from 1 to 60."""
    raw = cur.get("floors", 1)
    ok = isinstance(raw, int) and not isinstance(raw, bool) and 1 <= raw <= 60
    if not ok:
        errors["floors"] = "a whole number from 1 to 60"
    return raw if ok else 1


def _statement(cur: dict, errors: Dict[str, str]) -> str:
    statement = str(cur.get("statement", "")).strip()
    if not statement:
        errors["statement"] = "required"
    elif len(statement) > MAX_STATEMENT:
        errors["statement"] = f"at most {MAX_STATEMENT} characters"
    return statement


def _one_of(cur: dict, field: str, allowed, default: str, errors: Dict[str, str], message: str = "invalid") -> str:
    value = cur.get(field) or default
    if value != default and value not in allowed:
        errors[field] = message
    return value


def _clean(d: Path, data: dict, base: Optional[dict] = None) -> dict:
    """The fields of a requirement from what the person sent (over `base`, the requirement as it is when it is edited), or the errors."""
    errors: Dict[str, str] = {}
    cur = {**(base or {}), **{k: v for k, v in data.items() if v is not None}}
    statement = _statement(cur, errors)
    kind = _one_of(cur, "type", TYPES, "funcional", errors)
    priority = _one_of(cur, "priority", PRIORITIES, "media", errors)
    discipline = _one_of(cur, "discipline", projects.read_meta(d).get("disciplines", []), "general", errors, "not a discipline of the project")
    deliverable = _one_of(cur, "deliverable", DELIVERABLES, "", errors) if kind == "documental" else ""
    documents = _documents(cur, kind, discipline, errors)
    floors = _floors(cur, errors)
    description = str(cur.get("description", "")).strip()
    if len(description) > MAX_TEXT:
        errors["description"] = f"at most {MAX_TEXT} characters"
    source = [str(s) for s in cur.get("source_intake") or []]
    known = set(intake.titles_by_id(d))
    if any(s not in known for s in source):
        errors["source_intake"] = "unknown input"
    acceptance = _texts(cur.get("acceptance"), "acceptance", errors)
    questions = _texts(cur.get("open_questions"), "open_questions", errors)
    checklist = _checklist(cur.get("checklist"), errors)
    if errors:
        raise Invalid(errors)
    return {"statement": statement, "type": kind, "priority": priority, "discipline": discipline, "deliverable": deliverable, "documents": documents, "floors": floors, "description": description, "acceptance": acceptance,
            "checklist": checklist, "open_questions": questions, "source_intake": source}


def _status(req: dict) -> str:
    return "abierto" if req.get("open_questions") else "definido"


# what the change control (changes.py) needs of this module
clean, status_of, who = _clean, _status, _who


def view_of(d: Path, req: dict) -> dict:
    return _view(d, req, intake.titles_by_id(d))


def _next_id(reqs: List[dict]) -> str:
    nums = [int(r["id"][4:]) for r in reqs if str(r.get("id", "")).startswith("REQ-") and str(r["id"][4:]).isdigit()]
    return f"REQ-{(max(nums) if nums else 0) + 1:03d}"


def create(d: Path, data: dict) -> dict:
    """A requirement written by hand. It takes the next id, says it is manual and who wrote it, and is open while it has open questions."""
    fields = _clean(d, data)
    reqs = repository.read_all(d)
    who = identity.current_user()
    req = {"id": _next_id(reqs), **fields, "status": _status(fields), "origin": "manual", "created_by": who.get("name") or who.get("email") or "-", "created": clock.now_aware()}
    set_baseline(req, 1)                                           # what a person writes is the baseline from the first save: it changes only through a request for change
    reqs.append(req)
    repository.write_all(d, reqs)
    deliverables.sync_requirement(d, req)
    return _view(d, req, intake.titles_by_id(d))


def set_baseline(req: dict, version: int) -> None:
    req["baseline"] = {"version": version, "at": clock.now_aware(), "by": _who()}
    stamp(req, "baselined", version=version)


def _not_baseline(req: dict) -> None:
    if req.get("baseline"):
        raise Conflict({"requirement": f"it is baseline v{req['baseline']['version']}: ask for a change (RFC) and it is recorded in the trail"})


def baseline(d: Path, req_id: str) -> dict:
    """A requirement written by the analysis (a draft) becomes the baseline once a person has checked it."""
    reqs = repository.read_all(d)
    req = first_or_404((r for r in reqs if r.get("id") == req_id), "requirement not found")
    if req.get("baseline"):
        raise Conflict({"requirement": "already a baseline"})
    set_baseline(req, 1)
    repository.write_all(d, reqs)
    return _view(d, req, intake.titles_by_id(d))


def check(d: Path, req_id: str, index: int, done: bool) -> dict:
    """Tick an item of the checklist (the verification of a requirement goes on after its baseline; what the item says does not change)."""
    reqs = repository.read_all(d)
    req = first_or_404((r for r in reqs if r.get("id") == req_id), "requirement not found")
    items = req.get("checklist") or []
    if not 0 <= index < len(items):
        raise NotFound("checklist item not found")
    items[index]["done"] = bool(done)
    stamp(req, "checked" if done else "unchecked", item=items[index]["text"])
    repository.write_all(d, reqs)
    return _view(d, req, intake.titles_by_id(d))


def update(d: Path, req_id: str, data: dict) -> dict:
    reqs = repository.read_all(d)
    req = first_or_404((r for r in reqs if r.get("id") == req_id), "requirement not found")
    _not_baseline(req)
    fields = _clean(d, data, req)
    req.update(fields)
    req["status"] = _status(req)
    req["updated"] = clock.now_aware()
    repository.write_all(d, reqs)
    deliverables.sync_requirement(d, req)
    return _view(d, req, intake.titles_by_id(d))


def delete(d: Path, req_id: str) -> None:
    reqs = repository.read_all(d)
    _not_baseline(first_or_404((r for r in reqs if r.get("id") == req_id), "requirement not found"))
    repository.write_all(d, [r for r in reqs if r.get("id") != req_id])
    deliverables.drop_requirement(d, req_id)
