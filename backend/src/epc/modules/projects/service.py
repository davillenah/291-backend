"""Use cases of the projects module: create from the template, list, project tree for the admin console."""
from pathlib import Path
from typing import Dict, List

from epc.core import clock, folders, harness
from epc.core.config import settings
from epc.core.errors import Conflict, Failure, Invalid, NotFound
from epc.core.fsutil import SLUG, count_files, today
from epc.modules.identity import public as identity
from epc.modules.projects import repository
from epc.modules.projects.models import NewProject
from epc_plan import core as plan_core

PHASES = ["IC", "IB", "ID", "IE", "ASB"]          # conceptual, basic, detail, execution engineering and as-built, in the order they are worked
LOCALES = ["es", "en"]


def _well_named(client: str, code: str) -> bool:
    """A name the platform gives, or one the coordinator gave to a folder of its own."""
    ours = SLUG.match(client) and SLUG.match(code) and not client.startswith("_")
    return bool(ours) or f"{client}/{code}" in harness.projects()


def get_dir(client: str, code: str) -> Path:
    if not _well_named(client, code):
        raise NotFound("project not found")
    d = repository.find(client, code)
    if d is None:
        raise NotFound("project not found")
    return d


def admin_view(d: Path) -> dict:
    return {"id": repository.project_id(d), "name": d.name, **repository.read_meta(d),
            "workspace_files": count_files(folders.workspace(d)), "deliverable_files": count_files(folders.deliverables(d)),
            "is_template": d.name == "_template"}


def admin_list() -> List[dict]:
    return [admin_view(d) for d in repository.project_dirs()]


def _other_harnesses() -> List[str]:
    """The disciplines a project can start with that are not in the catalog (drawings, 3D model, specification...)."""
    return sorted(n for n, h in harness.harnesses().items() if h["exists"] and n not in repository.STARTS_WITH.values())


def options() -> dict:
    return {"jurisdictions": repository.jurisdictions(), "methodologies": repository.methodologies(), "locales": LOCALES, "phases": PHASES,
            "harnesses": _other_harnesses()}


def catalog(jurisdiction: str = "AR") -> List[dict]:
    """The disciplines a project can take, each with the subdisciplines the engine declares for it (e.g. electrical:
    lighting, sockets, power, low-voltage and medium-voltage distribution). Read from the engine profiles, never typed here."""
    jur = next((j for j in repository.jurisdictions() if j["id"] == jurisdiction), None)
    if not jur:
        raise NotFound("unknown jurisdiction")
    out = {d: {"discipline": d, "name": {"es": d, "en": d}, "subdisciplines": []} for d in jur["disciplines"]}
    for pid in plan_core.profiles():
        profile = plan_core.load_profile(pid)
        entry = out.get(profile.get("disciplina_proyecto") or "")
        if entry:
            _add_profile(entry, profile)
    return list(out.values())


def _add_profile(entry: dict, profile: dict) -> None:
    """The name and the subdisciplines a profile of the engine adds to its discipline (the first profile that names something wins)."""
    if profile.get("nombre") and entry["name"]["es"] == entry["discipline"]:
        entry["name"] = profile["nombre"]
    known = {s["id"] for s in entry["subdisciplines"]}
    # the element types a profile declares by code: nodes and lines carry their name
    labels = {x["id"]: x.get("etiqueta", {"es": x["id"], "en": x["id"]}) for x in profile.get("nodos", []) + profile.get("tramos", [])}
    for s in profile.get("subdisciplinas", []):
        if s["id"] not in known:
            types = [{"id": c, "name": labels.get(c, {"es": c, "en": c})} for c in s.get("tipos", [])]
            entry["subdisciplines"].append({"id": s["id"], "name": s["nombre"], "types": types})
            known.add(s["id"])


def _subdiscipline_error(p: NewProject, known: Dict[str, dict]) -> str:
    said = ""
    for d, subs in p.subdisciplines.items():
        bad = [s for s in subs if s not in known.get(d, {})]
        if d not in p.disciplines:
            said = f"{d}: the discipline is not in the project"
        elif bad:
            said = f"{d}: unknown subdiscipline {', '.join(bad)}"
    return said


def _element_type_error(p: NewProject, known: Dict[str, dict]) -> str:
    said = ""
    for d, sub, codes in ((d, sub, codes) for d, by_sub in p.element_types.items() for sub, codes in by_sub.items()):
        allowed = known.get(d, {}).get(sub, set())
        bad = [c for c in codes if c not in allowed]
        if sub not in p.subdisciplines.get(d, []):
            said = f"{d}.{sub}: the subdiscipline is not chosen"
        elif bad:
            said = f"{d}.{sub}: unknown element type {', '.join(bad)}"
    return said


def _scope_errors(p: NewProject, jur_catalog: List[dict]) -> Dict[str, str]:
    known = {e["discipline"]: {s["id"]: {x["id"] for x in s["types"]} for s in e["subdisciplines"]} for e in jur_catalog}
    said = {"subdisciplines": _subdiscipline_error(p, known), "element_types": _element_type_error(p, known)}
    return {k: v for k, v in said.items() if v}


def _name_errors(p: NewProject) -> Dict[str, str]:
    msg = "letters, digits, '-' or '_' (max 48), must start with a letter or digit"
    errors = {k: msg for k in ("client_code", "project_code") if not SLUG.match(getattr(p, k))}
    if not p.client_name.strip():
        errors["client_name"] = "required"
    if p.client_code.startswith("_") or p.project_code.startswith("_"):
        errors.setdefault("client_code", "names starting with '_' are reserved")
    return errors


def _discipline_errors(p: NewProject, opts: dict) -> Dict[str, str]:
    jur = next((j for j in opts["jurisdictions"] if j["id"] == p.jurisdiction), None)
    if not jur:
        return {"jurisdiction": "unknown jurisdiction"}
    if not p.disciplines or any(d not in jur["disciplines"] for d in p.disciplines):
        return {"disciplines": "choose at least one discipline of the jurisdiction"}
    return _scope_errors(p, catalog(p.jurisdiction))


def _validate(p: NewProject, opts: dict) -> dict:
    errors = {**_name_errors(p), **_discipline_errors(p, opts)}
    meth = next((m for m in opts["methodologies"] if m["id"] == p.methodology), None)
    if not meth:
        errors["methodology"] = "unknown methodology"
    elif not meth["available"]:
        errors["methodology"] = "not available yet"
    if p.phase not in PHASES:
        errors["phase"] = "unknown phase"
    errors.update(_end_phase_errors(p))
    return errors


EMISSION_PHASE = {"ifa": "ID", "ifc": "IE", "as-built": "ASB"}       # the phase each emission to the client belongs to (the basic engineering review, IFR, is internal)


def phase_reached(meta: dict, phase: str) -> bool:
    """Whether a project goes as far as a phase: a project that says where it ends stops there; one that does not (made before the end phase existed) goes through all of them."""
    end = meta.get("end_phase")
    return end not in PHASES or PHASES.index(phase) <= PHASES.index(end)


def emissions_allowed(meta: dict) -> List[str]:
    """The emissions to the client the project still goes through, in the order they are made."""
    return [e for e, phase in EMISSION_PHASE.items() if phase_reached(meta, phase)]


def _end_phase_errors(p: NewProject) -> dict:
    """The phase a project ends at: one of the phases, not before the one it starts at (not every project goes through detail engineering or as-built)."""
    if p.end_phase not in PHASES:
        return {"end_phase": "unknown phase"}
    if p.phase in PHASES and PHASES.index(p.end_phase) < PHASES.index(p.phase):
        return {"end_phase": "cannot be before the starting phase"}
    return {}


def _new_folder(p: NewProject) -> Path:
    """Where the project goes. With the harnesses, their coordinator creates it: `<base folder>/<client>/<code>`, one folder with the internal data hidden."""
    target = settings.projects_dir / p.client_code / p.project_code
    taken = {k.split("/")[1].lower() for k in harness.projects()}
    if target.exists() or p.project_code.lower() in taken:
        raise Conflict({"project_code": "a project with this client and code already exists"})
    if p.base_folder and not (harness.enabled() and settings.folder_browser):
        raise Invalid({"base_folder": "this server does not let the folder be chosen"})
    if harness.enabled():
        return _by_the_coordinator(p)
    if not repository.reserve(target):                       # another request made it a moment ago: it is theirs
        raise Conflict({"project_code": "a project with this client and code already exists"})
    return target


def _by_the_coordinator(p: NewProject) -> Path:
    language = "en" if (p.locale or "es").startswith("en") else "es"
    try:
        return harness.create_project(p.project_code, p.client_code, language, p.base_folder)
    except Failure as exc:
        raise Invalid({"project_code": str(exc.detail)})


def _start_disciplines(d: Path, p: NewProject) -> List[dict]:
    """Start in the project the harness of each discipline chosen. One that cannot start does not undo the project: the answer says it, and it can be started later."""
    if not folders.is_harness(d):
        return []
    chosen = [*map(repository.STARTS_WITH.get, p.disciplines), *p.harnesses]
    return [start_discipline(d, x) for x in filter(None, dict.fromkeys(chosen))]


def start_discipline(d: Path, discipline: str) -> dict:
    """The empty project of a discipline, with every value to be filled in, in the folder of each language."""
    h = harness.harnesses().get(discipline)
    if not h or not h["exists"]:
        return {"discipline": discipline, "started": False, "detail": "there is no harness for it on this computer"}
    if discipline in harness.disciplines(d):
        return {"discipline": discipline, "started": True, "detail": "it had already started"}
    for _, place in folders.language_folders(d):
        res = harness.call(discipline, "new", place / h["folder"], timeout=60)
        if res.returncode != 0:
            return {"discipline": discipline, "started": False, "detail": harness.message(res)}
    return {"discipline": discipline, "started": True, "detail": ""}


def _scope(p: NewProject) -> dict:
    """What was chosen of each discipline of the project, without repetitions and in order."""
    subs = {d: sorted(set(v)) for d, v in p.subdisciplines.items() if d in p.disciplines}
    types = {d: {s: sorted(set(c)) for s, c in by.items() if c and s in p.subdisciplines.get(d, [])} for d, by in p.element_types.items() if d in p.disciplines}
    return {"subdisciplines": subs, "element_types": types}


def create(p: NewProject) -> dict:
    opts = options()
    errors = _validate(p, opts)
    if errors:
        raise Invalid(errors)
    if not settings.template_dir.is_dir():
        raise Failure("project skeleton not found (management/templates/project-skeleton)")
    owner = identity.org_for_new_project(p.org)
    target = _new_folder(p)
    try:
        repository.copy_template(target)
        created = clock.now_local()
        meta = {"schema_version": "1.0", "client": p.client_name.strip(), "client_code": p.client_code, "project_code": p.project_code,
                "project_name": p.project_name.strip(), "jurisdiction": p.jurisdiction, "locale": p.locale or "es",
                "methodology": p.methodology, "disciplines": p.disciplines, **_scope(p), "phase": p.phase, "end_phase": p.end_phase, "engine_min_version": "0.1.0", "created": created}
        if owner:
            meta["org"] = owner
        repository.write_meta(target, meta)
        repository.stamp_status(target, p.phase, today().isoformat())
        locked = repository.refresh_lock(target)
        repository.write_created_event(target, created, locked)
    except Exception as e:
        repository.remove_created(target)
        raise Failure(f"could not create project: {e}")
    return {**admin_view(target), "plugins_locked": locked, "harness": _start_disciplines(target, p)}


def set_org(client: str, code: str, org: str) -> dict:
    """Staff: give a project to an organization (projects created before accounts existed have none and are visible only to staff)."""
    d = get_dir(client, code)
    if org and not identity.org_exists(org):
        raise Invalid({"org": "unknown organization"})
    meta = repository.read_meta(d)
    if org:
        meta["org"] = org
    else:
        meta.pop("org", None)
    repository.write_meta(d, meta)
    return admin_view(d)


def tree(project_id: str, area: str, depth: int, formats: dict) -> dict:
    parts = Path(project_id).parts
    if len(parts) != 2:
        raise NotFound("bad path")
    root = get_dir(*parts)                                                            # only a project the caller may see
    areas = {"workspace": folders.workspace(root), "deliverables": folders.deliverables(root)}
    base = areas.get(area)
    if base is None or not base.exists():
        raise NotFound("area not found")

    def walk(d: Path, level: int):
        items = []
        for p in sorted(d.iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
            if p.name == ".gitkeep":
                continue
            if p.is_dir():
                items.append({"name": p.name, "type": "dir", "files": count_files(p), "children": walk(p, level + 1) if level < depth else []})
            else:
                ext = p.suffix.lstrip(".").lower()
                rule = formats.get(ext, {})
                items.append({"name": p.name, "type": "file", "ext": ext, "size": p.stat().st_size, "deliver": rule.get("deliver", False),
                              "role": rule.get("role", "internal")})
        return items

    return {"project": project_id, "area": area, "tree": walk(base, 1)}
