"""File-system access for projects: the native ones, in <projects_dir>/<client>/<code>, and those of the discipline harnesses (`epc.core.folders` knows where each keeps its files)."""
import importlib.util
import re
import shutil
from pathlib import Path
from typing import List, Optional

from epc.core import folders, harness
from epc.core.config import settings
from epc.core.fsutil import read_json, write_json
from epc.modules.identity import public as identity


# the discipline of the platform each harness works for (the others, like drawing, serve them all)
PLATFORM_DISCIPLINE = {"low-voltage": "electrical", "medium-voltage": "electrical", "lighting": "electrical", "earthing-lightning": "electrical", "photovoltaic": "electrical",
                       "hvac": "hvac", "civil-structural": "civil", "fire-protection": "fire", "telecommunications": "telecom", "instrumentation-control": "instrumentation",
                       "mechanical": "mechanical"}
# and the harness a project starts with for each discipline of the platform
STARTS_WITH = {"electrical": "low-voltage", "hvac": "hvac", "civil": "civil-structural", "fire": "fire-protection", "telecom": "telecommunications", "instrumentation": "instrumentation-control",
               "mechanical": "mechanical"}


def _visible(d: Path) -> bool:
    """Tenant isolation: a customer sees only the projects of their organization; staff and simulated mode see all."""
    orgs = identity.visible_orgs()
    return orgs is None or read_meta(d).get("org") in orgs


def project_dirs() -> List[Path]:
    return _native_dirs() + [d for d in harness.projects().values() if _visible(d)]


def _native_dirs() -> List[Path]:
    root = settings.projects_dir
    if not root.exists():
        return []
    return [d for d in (pj.parent.parent for pj in sorted(root.glob("*/*/.epc/project.json")) if not pj.parent.parent.parent.name.startswith("_")) if _visible(d)]


def project_id(d: Path) -> str:
    return harness.key(d) if folders.is_harness(d) else f"{d.parent.name}/{d.name}"


def find(client: str, code: str) -> Optional[Path]:
    d = settings.projects_dir / client / code
    if not folders.meta_file(d).exists():
        d = harness.projects().get(f"{client}/{code}")
    return d if d and _visible(d) else None


def read_meta(d: Path) -> dict:
    stored = read_json(folders.meta_file(d), {}) or {}
    return {**_harness_meta(d), **stored} if folders.is_harness(d) else stored


def _harness_meta(d: Path) -> dict:
    """What a project made by the harnesses says of itself, in the terms of the platform (it is read, never written, until something is changed)."""
    client = harness.key(d).split("/")[0]
    named = folders.harness_meta(d).get("client") or client
    return {"schema_version": "1.0", "client": named, "client_code": client, "project_code": d.name, "project_name": "", "jurisdiction": "AR", "methodology": "pm2",
            "locale": (folders.languages(d) or ["es"])[0], "phase": "IC", "disciplines": sorted({PLATFORM_DISCIPLINE[x] for x in harness.disciplines(d) if x in PLATFORM_DISCIPLINE})}


def status_file(d: Path) -> Path:
    return folders.workspace(d) / "05-management" / "project-status.json"


def read_status(d: Path) -> dict:
    return read_json(status_file(d), {})


def write_status(d: Path, **values) -> None:
    """Change some data of the state of a project; what is not named stays."""
    write_json(status_file(d), {**(read_status(d) or {}), **values})


def _issues(d: Path) -> List[dict]:
    told = read_json(folders.workshop(d) / "issued.json", {}) if folders.is_harness(d) else {}
    return [x for by_discipline in (told or {}).values() for x in by_discipline.values()]


def last_issue(d: Path) -> Optional[dict]:
    """The last revision the harnesses issued to the client, as the coordinator keeps it (`issued.json`): revision, date and how many documents."""
    issues = _issues(d)
    if not issues:
        return None
    last = max(issues, key=lambda x: (x["date"], x["revision"]))
    same = [x for x in issues if (x["date"], x["revision"]) == (last["date"], last["revision"])]
    return {"revision": last["revision"], "date": last["date"], "documents": sum(len(x["names"]) for x in same)}


def jurisdictions() -> List[dict]:
    out = []
    base = settings.engine / "jurisdictions"
    for d in sorted(base.iterdir()) if base.exists() else []:
        jf = d / "jurisdiction.json"
        if d.is_dir() and not d.name.startswith("_") and jf.exists():
            j = read_json(jf, {})
            out.append({"id": d.name, "name": j.get("name", d.name), "default_locale": j.get("default_locale", "es"),
                        "status": j.get("status", "active"),
                        "disciplines": sorted(x.name for x in d.iterdir() if x.is_dir() and not x.name.startswith("_"))})
    return out


def norm_engine(jurisdiction: str, discipline: str) -> Optional[str]:
    """The norm engine (an area of `engine/`, like `aea90364`) that holds the norm data of a discipline in a jurisdiction: `jurisdiction.json` says it in `packs`."""
    if not re.match(r"^[A-Z]{2}$", jurisdiction or ""):
        return None
    packs = read_json(settings.engine / "jurisdictions" / jurisdiction / "jurisdiction.json", {}).get("packs", {})
    return packs.get(discipline) or None


def methodologies() -> List[dict]:
    out = []
    base = settings.methodologies_dir
    for d in sorted(base.iterdir()) if base.exists() else []:
        if d.is_dir():
            mf = d / "methodology.json"
            m = read_json(mf, {}) if mf.exists() else {}
            out.append({"id": d.name, "name": m.get("name", d.name), "available": mf.exists(), "default": bool(m.get("default"))})
    return out


def copy_template(target: Path) -> None:
    if folders.is_harness(target):
        return _copy_template_in_harness(target)
    shutil.copytree(settings.template_dir, target, ignore=shutil.ignore_patterns("plugins.lock", "project.json"), dirs_exist_ok=True)


def reserve(target: Path) -> bool:
    """Make the folder of a new project; False when it is already there. Only who made it may remove it (`remove_created`)."""
    try:
        target.mkdir(parents=True)
    except FileExistsError:
        return False
    return True


def _copy_template_in_harness(d: Path) -> None:
    """The working folders of the platform in the hidden part of a harness project: what is delivered goes in the folder in view."""
    shutil.copytree(settings.template_dir, folders.home(d), ignore=shutil.ignore_patterns("plugins.lock", "project.json", "deliverables", "README.md", ".gitignore"))


def write_meta(target: Path, meta: dict) -> None:
    write_json(folders.meta_file(target), meta)


def stamp_status(target: Path, phase: str, today_iso: str) -> None:
    f = status_file(target)
    if f.exists():
        st = read_json(f, {})
        st.update(phase=phase, start=today_iso, updated=today_iso)
        write_json(f, st)


def _load_build_tool():
    spec = importlib.util.spec_from_file_location("epc_build", settings.build_tool)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def refresh_lock(target: Path) -> int:
    """Write <project>/.epc/plugins.lock from the plugins as they are now. Returns the number of locked plugins.
    The versioned registry.json is never written here: two projects created at once would read it half written."""
    build = _load_build_tool()
    build.cmd_lock(str(folders.home(target)), build.current_registry())
    return len(read_json(folders.epc(target) / "plugins.lock", {}).get("plugins", {}))


def write_created_event(target: Path, at: str, plugins: int) -> None:
    write_json(folders.epc(target) / "ledger" / "0001_created.json", {"event": "project_created", "at": at, "plugins": plugins})


def remove_created(target: Path) -> None:
    """Remove only a folder created by the current request (must be inside the projects directory, or a project the coordinator has just created)."""
    if target.exists() and (settings.projects_dir.resolve() in target.resolve().parents or folders.is_harness(target)):
        shutil.rmtree(target, ignore_errors=True)
