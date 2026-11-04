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
from epc.core.errors import Invalid, NotFound, first_or_404
from epc.core.fsutil import is_inside, read_json, safe_file, today
from epc.core.hashing import sha256_file
from epc.modules.deliverables import repository
from epc.modules.projects import public as projects


def _row(base: Path, x: dict, now: str) -> dict:
    """A deliverable as the screens show it: what document it is, whether its file can be downloaded and in which formats, and whether it is late."""
    ok = bool(x.get("file") and is_inside(base, x["file"]))
    return {**x, **document_of(str(x.get("name") or ""), str(x.get("discipline") or "")), "downloadable": ok, "formats": _formats(base, x) if ok else [],
            "overdue": x.get("status") != "delivered" and bool(x.get("due")) and x["due"] < now}


def list_items(d: Path) -> list:
    base, now = repository.deliverables_dir(d), today().isoformat()
    out = [_row(base, x, now) for x in repository.read_items(d)]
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
    """The documents each discipline delivers (shared/schemas/document-catalog.json): {discipline: [{key, es, en, format, tool}]}."""
    return read_json(settings.schemas_dir / "document-catalog.json", {"disciplines": {}}).get("disciplines", {})


def document_keys(discipline: str) -> List[str]:
    return [x["key"] for x in catalog().get(discipline, [])]


def _planned(d: Path, req: dict, doc: dict, number: int) -> dict:
    """The deliverable a requirement asks for: one document, however many sheets it has; planned until engineering works on it."""
    meta = projects.read_meta(d)
    code, disc = meta.get("project_code") or d.name, req["discipline"]
    lang = "es" if str(meta.get("locale", "es")).startswith("es") else "en"
    return {"code": f"{code}-{disc[:3].upper()}-{number:03d}", "name": doc[lang], "discipline": disc, "format": doc["format"], "revision": "Rev 00", "status": "planned", "due": "",
            "requirement": req["id"], "doc": doc["key"]}


def _registered(d: Path, req: dict, docs: dict, has: set, seq: int) -> List[dict]:
    """The planned deliverables of the documents a requirement picks and has none yet (codes and ids go on from the last ones)."""
    number = next_code_number(d, f"{projects.read_meta(d).get('project_code') or d.name}-{req['discipline'][:3].upper()}-") - 1
    out = []
    for key in (k for k in req.get("documents") or [] if k in docs and k not in has):
        number, seq = number + 1, seq + 1
        out.append({"id": f"ENT-{seq:03d}", **_planned(d, req, docs[key], number)})
    return out


def sync_requirement(d: Path, req: dict) -> None:
    """Make the deliverables of a requirement the ones it picks (`documents`): the ones it no longer picks leave while still planned; the ones it picks and has none yet are registered."""
    picked = list(req.get("documents") or [])
    items = repository.read_items(d)
    has = {x.get("doc") for x in items if x.get("requirement") == req["id"]}
    keep = [x for x in items if x.get("requirement") != req["id"] or x.get("doc") in picked or x.get("status") != "planned"]
    docs = {x["key"]: x for x in catalog().get(req["discipline"], [])}
    repository.write_items(d, keep + _registered(d, req, docs, has, ids.max_seq(items, "ENT-")))


# what engineering produces (the kind of document its name says) is the document of the catalog it fulfils
FULFILS = {"sld": "sld", "mld": "mld", "lighting": "lighting_plan", "receptacles": "receptacles_plan", "memo": "calc_memo", "layout": "floor_plan"}


def registered_for(d: Path, discipline: str, doc_type: str, taken: set) -> Optional[dict]:
    """The deliverable a requirement registered for what is being issued (its discipline and its kind of document), if nobody has worked on it yet or it is still being worked on."""
    key = FULFILS.get(doc_type)
    return next((x for x in repository.read_items(d) if key and x.get("doc") == key and x.get("discipline") == discipline and x.get("status") in ("planned", "in_progress") and x["id"] not in taken), None)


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
