"""Project management views: portfolio, project summary and progress reports.

This module composes data from other modules through their public interfaces only. WBS/EDT, project backlog,
schedule, risks and change control will grow here.
"""
import datetime as dt
from pathlib import Path
from typing import List, Tuple

from epc.core import folders, ids
from epc.core.fsutil import is_inside, safe_file, today
from epc.core.errors import Invalid, NotFound
from epc.modules.deliverables import public as deliverables
from epc.modules.intake import public as intake
from epc.modules.management import repository
from epc.modules.management.models import StateIn
from epc.modules.projects import public as projects
from epc.modules.requirements import public as requirements

HEALTH_ORDER = {"delayed": 0, "at_risk": 1, "on_track": 2}
ACTIVE, WAITING, CLOSED = "active", "waiting_client", "closed"     # waiting: issued for tender, the next step is of the client
STATE_ORDER = {ACTIVE: 0, WAITING: 1}


def summary(d: Path) -> dict:
    meta, st = projects.read_meta(d), projects.read_status(d)
    return {
        "id": projects.project_id(d), "name": meta.get("project_name") or meta.get("project_code") or d.name,
        "client": meta.get("client", projects.project_id(d).split("/")[0]), "code": meta.get("project_code", d.name), "disciplines": meta.get("disciplines", []),
        "subdisciplines": meta.get("subdisciplines", {}), "element_types": meta.get("element_types", {}),
        "methodology": meta.get("methodology"), "state": st.get("state", ACTIVE), "tender": st.get("tender"), "phase": st.get("phase") or meta.get("phase"), "end_phase": meta.get("end_phase"),
        "progress": st.get("progress_pct", 0), "health": st.get("health", "on_track"), "manager": st.get("manager", ""),
        "location": st.get("location", ""), "start": st.get("start"), "due": st.get("due"), "next_milestone": st.get("next_milestone"),
        "updated": st.get("updated"), "created": meta.get("created"),
        "deliverables": deliverables.counts(d), "inputs": intake.input_counts(d),
    }


def _in_state(ps: List[dict], state: str) -> List[dict]:
    return [p for p in ps if p["state"] == state]


def portfolio() -> dict:
    dirs = projects.list_project_dirs()
    ps = [summary(d) for d in dirs]
    by_id = {projects.project_id(d): d for d in dirs}
    active, waiting = _in_state(ps, ACTIVE), _in_state(ps, WAITING)
    soon = (today() + dt.timedelta(days=14)).isoformat()
    due_soon = sum(deliverables.due_soon(by_id[p["id"]], soon) for p in active)
    kpis = {
        "total": len(ps), "active": len(active), "waiting": len(waiting), "closed": len(ps) - len(active) - len(waiting),
        "on_track": sum(1 for p in active if p["health"] == "on_track"), "at_risk": sum(1 for p in active if p["health"] == "at_risk"),
        "delayed": sum(1 for p in active if p["health"] == "delayed"),
        "deliverables_delivered": sum(p["deliverables"]["delivered"] for p in ps), "deliverables_total": sum(p["deliverables"]["total"] for p in ps),
        "deliverables_due_soon": due_soon, "inputs_open": sum(p["inputs"]["open"] for p in active + waiting),
    }
    ps.sort(key=lambda p: (STATE_ORDER.get(p["state"], 2), HEALTH_ORDER.get(p["health"], 3), p["due"] or "9999"))
    return {"kpis": kpis, "projects": ps, "today": today().isoformat()}


def detail(d: Path) -> dict:
    s = summary(d)
    s["milestones"] = projects.read_status(d).get("milestones", [])
    s["requirements_count"] = requirements.count(d)
    s["last_issue"] = projects.last_issue(d)
    return s


def set_state(d: Path, change: StateIn) -> dict:
    """Move a project between active, issued for tender (waiting for the client) and closed. What was sent stays written when it goes on."""
    values = {"state": change.state, "updated": today().isoformat()}
    if change.state == WAITING:
        if not change.sent_on:
            raise Invalid("the date of the emission is required")
        if change.sent_on > today():
            raise Invalid("the date of the emission cannot be in the future")
        values["tender"] = {"sent_on": change.sent_on.isoformat(), "revision": change.revision.strip(), "note": change.note.strip()}
    projects.write_status(d, **values)
    return detail(d)


def reports(d: Path) -> list:
    base = folders.deliverables(d)
    items = [{**x, "downloadable": bool(x.get("file") and is_inside(base, x["file"]))} for x in repository.reports_index(d)]
    return sorted(items, key=lambda x: x.get("date", ""), reverse=True)


def report_file(d: Path, report_id: str) -> Tuple[Path, str]:
    item = next((x for x in repository.reports_index(d) if x.get("id") == report_id), None)
    if not item or not item.get("file"):
        raise NotFound("file not found")
    return safe_file(folders.deliverables(d), item["file"]), f"{report_id}.pdf"


def publish_report(d: Path, source_pdf: Path, title: str, kind: str, date_iso: str, summary: str) -> dict:
    """Make a generated report visible to the client: copy the PDF under deliverables/informes and add it to the reports index (id INF-nnn)."""
    import shutil
    items = repository.reports_index(d)
    n = ids.max_seq(items, "INF-") + 1
    rid = f"INF-{n:03d}"
    dst = folders.deliverables(d) / "informes" / f"{rid}.pdf"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_pdf, dst)
    item = {"id": rid, "title": title, "type": kind, "date": date_iso, "file": f"informes/{rid}.pdf", "summary": summary}
    repository.save_reports_index(d, items + [item])
    return item
