"""Deliverables of a project: list, safe downloads, counters used by dashboards."""
import csv
import io
import re
import tempfile
import zipfile
from pathlib import Path
from typing import List, Optional, Tuple

from epc.core import ids
from epc.core.documents import document_of
from epc.core.config import settings
from epc.core.errors import Conflict, Invalid, NotFound, first_or_404
from epc.core.fsutil import is_inside, read_json, safe_file, today
from epc.core.hashing import sha256_file
from epc.modules.deliverables import repository
from epc.modules.projects import public as projects


def _row(base: Path, x: dict, now: str) -> dict:
    """A deliverable as the screens show it: what document it is, whether its file can be downloaded and in which formats, and whether it is late."""
    ok = bool(x.get("file") and is_inside(base, x["file"]))
    return {**x, **document_of(str(x.get("name") or ""), str(x.get("discipline") or "")), "downloadable": ok, "formats": _formats(base, x) if ok else [],
            "overdue": x.get("status") != "delivered" and bool(x.get("due")) and x["due"] < now}


def _links(rows: List[dict]) -> List[dict]:
    """What each document of the catalog comes after, as the deliverables of the project (`after`), and which of those are not yet in review or delivered (`blocked_by`)."""
    by_doc = {(r.get("discipline"), r["doc"]): r for r in rows if r.get("doc")}
    for r in rows:
        spec = _documents(r.get("discipline") or "").get(r.get("doc") or "", {})
        r["after"] = [{"id": p["id"], "code": p["code"], "name": p["name"], "ready": p["status"] in READY} for k in spec.get("after", []) if (p := by_doc.get((r.get("discipline"), k)))]
        r["blocked_by"] = [a for a in r["after"] if not a["ready"]]
    return rows


def list_items(d: Path) -> list:
    base, now = repository.deliverables_dir(d), today().isoformat()
    out = _links([_row(base, x, now) for x in repository.read_items(d)])
    return sorted(out, key=lambda x: (x["order"], x["subject"].lower(), x.get("revision", "")))


def _deliverable_exts() -> set:
    """Extensions allowed to leave the workspace (policy `deliver: true`); .svg and the like never appear."""
    return {"." + k for k, v in format_policy().get("formats", {}).items() if v.get("deliver")}


def _alternatives(base: Path, file: str) -> List[Path]:
    """Same-name files next to the primary one in other deliverable formats (e.g. the .pdf of a .dxf drawing)."""
    p = (base / file)
    return [s for s in sorted(p.parent.glob(p.stem + ".*")) if s != p and s.suffix.lower() in _deliverable_exts() and is_inside(base, s.relative_to(base).as_posix())]


def _formats(base: Path, item: dict) -> List[str]:
    primary = Path(item["file"]).suffix.lstrip(".").lower() or item.get("format", "")
    return [primary] + [s.suffix.lstrip(".").lower() for s in _alternatives(base, item["file"])]


def file_for(d: Path, item_id: str, fmt: Optional[str] = None) -> Tuple[Path, str]:
    item = next((x for x in repository.read_items(d) if x.get("id") == item_id), None)
    if not item or not item.get("file"):
        raise NotFound("file not found")
    base = repository.deliverables_dir(d)
    path = safe_file(base, item["file"])
    ext = path.suffix.lstrip(".").lower()
    if fmt and fmt.lower() != ext:
        alt = first_or_404((s for s in _alternatives(base, item["file"]) if s.suffix.lstrip(".").lower() == fmt.lower()), "format not available")
        return alt, f"{item.get('code', item_id)}.{fmt.lower()}"
    return path, f"{item.get('code', item_id)}.{item.get('format', ext)}"


def counts(d: Path) -> dict:
    items, now = repository.read_items(d), today().isoformat()
    return {"total": len(items), "delivered": sum(1 for x in items if x.get("status") == "delivered"),
            "overdue": sum(1 for x in items if x.get("status") != "delivered" and x.get("due") and x["due"] < now)}


def due_soon(d: Path, limit_iso: str) -> int:
    return sum(1 for x in repository.read_items(d) if x.get("status") != "delivered" and x.get("due") and x["due"] <= limit_iso)


def format_policy() -> dict:
    return read_json(settings.schemas_dir / "deliverable-policy.json", {"formats": {}})


# ---- the documents a discipline delivers, and the deliverables a requirement asks for ----
def catalog() -> dict:
    """The documents each discipline delivers (shared/schemas/document-catalog.json): {discipline: {code, systems: [{key, code, es, en}], documents: [{key, system, type, es, en, format, tool, group, after}]}}."""
    return read_json(settings.schemas_dir / "document-catalog.json", {"disciplines": {}}).get("disciplines", {})


def _documents(discipline: str) -> dict:
    return {x["key"]: x for x in catalog().get(discipline, {}).get("documents", [])}


def document_keys(discipline: str) -> List[str]:
    return list(_documents(discipline))


def close_documents(discipline: str, picked: List[str]) -> List[str]:
    """What a requirement asks for with what each document comes after (a unifilar needs its calculation memo, a memo its analysis...), in the order of the catalog."""
    docs = _documents(discipline)
    need: set = set()
    stack = [k for k in picked if k in docs]
    while stack:
        key = stack.pop()
        if key not in need:
            need.add(key)
            stack += docs[key]["after"]
    return [k for k in docs if k in need]


def _prefix(d: Path, discipline: str, doc: dict) -> str:
    """The code of a deliverable without its number: <project>-<discipline letter>-<system>-<type>-, by family and system."""
    spec = catalog()[discipline]
    system = next(x["code"] for x in spec["systems"] if x["key"] == doc["system"])
    return f"{projects.read_meta(d).get('project_code') or d.name}-{spec['code']}-{system}-{doc['type']}-"


def _floors_of(req: dict, doc: dict) -> int:
    """A plan document is one deliverable per floor of the requirement; the others are one."""
    return max(1, int(req.get("floors") or 1)) if doc.get("per_floor") else 1


def _planned(d: Path, req: dict, doc: dict, number: int, floor: int = 0) -> dict:
    """The deliverable a requirement asks for: one document, however many sheets it has; planned until engineering works on it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    name = f"{doc[lang]} L{floor}" if doc.get("per_floor") else doc[lang]
    return {"code": f"{_prefix(d, req['discipline'], doc)}{number:03d}", "name": name, **({"level": f"L{floor}"} if doc.get("per_floor") else {}), "discipline": req["discipline"], "format": doc["format"], "revision": "Rev 00", "status": "planned", "due": "",
            "requirement": req["id"], "doc": doc["key"], "system": doc["system"]}


def _registered(d: Path, req: dict, has: dict, seq: int, rfc: str = "") -> List[dict]:
    """The planned deliverables of the documents a requirement picks and nobody has registered yet (ids go on from the last one; the number goes on by code prefix); `rfc` is the change that added them."""
    docs, out, used = _documents(req["discipline"]), [], {}
    for key in (k for k in req.get("documents") or [] if k in docs):
        prefix = _prefix(d, req["discipline"], docs[key])
        for floor in range(_floors_of(req, docs[key])):
            if f"L{floor}" in has.get(key, set()) or (not docs[key].get("per_floor") and key in has):
                continue
            used[prefix] = used.get(prefix, next_code_number(d, prefix) - 1) + 1
            seq += 1
            out.append({"id": f"ENT-{seq:03d}", **_planned(d, req, docs[key], used[prefix], floor), **({"rfc": rfc} if rfc else {})})
    return out


def _registered_levels(items: List[dict], discipline: str) -> dict:
    """Document -> the levels already registered for it (a plan has one per floor; an old plan with no level is the ground one)."""
    has: dict = {}
    for x in items:
        if x.get("discipline") == discipline and x.get("doc"):
            has.setdefault(x["doc"], set()).add(x.get("level") or "L0")
    return has


def _stays(x: dict, req: dict, picked: List[str], floors: dict) -> bool:
    """Whether a deliverable stays when the requirement is synced: not of this requirement, worked on already, or still picked and on a floor the requirement still has."""
    if x.get("requirement") != req["id"] or x.get("status") != "planned":
        return True
    if x.get("doc") not in picked:
        return False
    return not x.get("level") or int(x["level"][1:] or 0) < floors.get(x["doc"], 1)


def sync_requirement(d: Path, req: dict, rfc: str = "") -> None:
    """Make the deliverables of a requirement the ones it picks (`documents`, a plan once per floor): the ones it no longer picks leave while still planned; the ones it picks that nobody registered are
    registered (a trunk document that two requirements ask for is one deliverable). `rfc` is the approved change that brings the new ones."""
    picked = list(req.get("documents") or [])
    items = repository.read_items(d)
    floors = {k: _floors_of(req, v) for k, v in _documents(req["discipline"]).items()}
    keep = [x for x in items if _stays(x, req, picked, floors)]
    repository.write_items(d, keep + _registered(d, req, _registered_levels(items, req["discipline"]), ids.max_seq(items, "ENT-"), rfc))


# what engineering produces (the kind of document its name says) is the document of the catalog it fulfils
FULFILS = {"sld": "sld", "mld": "mld", "lighting": "lighting_plan", "receptacles": "receptacles_plan", "memo": "calc_memo", "layout": "floor_plan"}
READY = ("in_review", "delivered")                    # what a document that others come after must be in


def registered_for(d: Path, discipline: str, doc_type: str, taken: set) -> Optional[dict]:
    """The deliverable a requirement registered for what is being issued (its discipline and its kind of document), if it is not yet issued; with what it still waits for (`blocked_by`)."""
    key = FULFILS.get(doc_type)
    return next((x for x in list_items(d) if key and x.get("doc") == key and x["discipline"] == discipline and x["status"] in ("planned", "in_progress") and x["id"] not in taken), None)


WORK = {"in_progress", "in_review"}                    # what engineering sets by hand: being written, or ready to issue


def set_work(d: Path, item_id: str, status: str) -> dict:
    """Engineering says a document is being written or ready to issue (what others that come after it wait for); a delivered one stays delivered."""
    items = repository.read_items(d)
    item = first_or_404((x for x in items if x.get("id") == item_id), "deliverable not found")
    if status not in WORK:
        raise Invalid({"status": "one of " + ", ".join(sorted(WORK))})
    if item.get("status") == "delivered":
        raise Conflict({"status": "already delivered"})
    item["status"] = status
    repository.write_items(d, items)
    return item


def drop_requirement(d: Path, req_id: str) -> None:
    """A requirement that is deleted takes with it the deliverables it asked for that nobody has worked on."""
    items = repository.read_items(d)
    repository.write_items(d, [x for x in items if x.get("requirement") != req_id or x.get("status") != "planned"])


# ---- packages (ZIP of what was delivered) ----
REV_RE = re.compile(r"_(Rev\d+)$")


def _delivered_files(d: Path) -> List[dict]:
    """One entry per file that was delivered (primary and alternative formats), with its group (emission/transmittal_Rev)."""
    base = repository.deliverables_dir(d)
    out = []
    for x in repository.read_items(d):
        f = x.get("file")
        if x.get("status") != "delivered" or not f or not is_inside(base, f):
            continue
        parts = Path(f).parts
        group = "/".join(parts[:2]) if len(parts) >= 3 else ""
        for p in [base / f] + _alternatives(base, f):
            rel = p.relative_to(base).as_posix()
            out.append({"item": x, "path": p, "rel": rel, "group": group})
    return out


def _group_info(group: str) -> dict:
    emission, _, tr = group.partition("/")
    m = REV_RE.search(tr)
    return {"id": group, "emission": emission.upper(), "transmittal": REV_RE.sub("", tr), "rev": m.group(1) if m else ""}


def packages(d: Path) -> dict:
    files = _delivered_files(d)
    groups = {}
    for f in files:
        if f["group"]:
            groups.setdefault(f["group"], 0)
            groups[f["group"]] += 1
    revs = [m.group(1) for g in groups if (m := REV_RE.search(g))]
    return {"count": len(files), "rev": max(revs) if revs else "Rev00",
            "groups": [{**_group_info(g), "count": n} for g, n in sorted(groups.items())]}


def package_zip(d: Path, group: Optional[str] = None) -> Tuple[Path, str]:
    """ZIP with the delivered files (folder structure kept) and an INDICE.csv. `group` limits it to one transmittal."""
    files = _delivered_files(d)
    info = packages(d)
    if group:
        if group not in {g["id"] for g in info["groups"]}:
            raise Invalid({"group": "unknown package"})
        files = [f for f in files if f["group"] == group]
    if not files:
        raise NotFound("nothing delivered yet")
    meta = projects.read_meta(d)
    code = meta.get("project_code") or d.name
    if group:
        g = _group_info(group)
        name = f"{code}_{g['emission']}_{g['transmittal']}_{g['rev']}.zip"
    else:
        name = f"{code}_Paquete_{info['rev']}.zip"
    index = io.StringIO()
    w = csv.writer(index, delimiter=";")
    w.writerow(["codigo", "nombre", "disciplina", "revision", "formato", "fecha_entrega", "archivo", "sha256"])
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    tmp.close()
    with zipfile.ZipFile(tmp.name, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files, key=lambda f: f["rel"]):
            z.write(f["path"], f["rel"])
            it = f["item"]
            w.writerow([it.get("code", ""), it.get("name", ""), it.get("discipline", ""), it.get("revision", ""), f["path"].suffix.lstrip("."),
                        it.get("delivered_on", ""), f["rel"], sha256_file(f["path"])])
        z.writestr("INDICE.csv", "\ufeff" + index.getvalue())
    return Path(tmp.name), name


# ---- registering issued deliverables (used by the issuing module through public.py) ----
def _issued(items: List[dict], it: dict, seq: int) -> dict:
    """What was issued, as a deliverable: the one a requirement registered (it keeps its id and its link and is now in review) or a new one with the next id."""
    own = {k: v for k, v in it.items() if k != "registered_id"}
    planned = next((x for x in items if it.get("registered_id") and x["id"] == it["registered_id"]), None)
    if planned:
        planned.update(own)
        return planned
    items.append({"id": f"ENT-{seq:03d}", **own})
    return items[-1]


def add_items(d: Path, new: List[dict]) -> List[dict]:
    """Register what was issued (ids ENT-nnn are assigned here) and return it."""
    items = repository.read_items(d)
    out = [_issued(items, it, ids.max_seq(items, "ENT-") + 1) for it in new]
    repository.write_items(d, items)
    return out


def next_code_number(d: Path, prefix: str) -> int:
    """Next number for deliverable codes that start with `prefix` (e.g. 'P-1-ELE-')."""
    nums = [int(m.group(1)) for x in repository.read_items(d) if (m := re.match(re.escape(prefix) + r"(\d+)$", str(x.get("code", ""))))]
    return max(nums, default=0) + 1


def set_delivered(d: Path, item_ids: List[str], date_iso: str) -> None:
    items = repository.read_items(d)
    for x in items:
        if x.get("id") in item_ids:
            x["status"], x["delivered_on"] = "delivered", date_iso
    repository.write_items(d, items)
