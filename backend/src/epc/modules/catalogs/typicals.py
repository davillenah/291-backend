"""The standardized circuits (the typical ones): "a group behind a differential with its circuit breakers", "a motor with direct-on-line start and overload relay". They are the catalog of the organization: the ones that come
with the platform are the starting point, the organization changes, adds or removes its own (company level) and a project may still differ (project level); the global ones are the MASTER's. Each file holds only what its
level changes with respect to the levels above it (a `null` removes one), the same way the standard solutions and the drawing layers do.

A typical: {"name": {es, en}, "count": how many circuits it makes, "max": the most that can be asked, "parent": {"description": {es, en}} (when it has one, a group behind a differential: the loads hang from it),
"child": {"description": {es, en}, "system": kind of load, "topology": its topology (capitals), "load", "unit", "length_m"}}."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.core import folders
from epc.core.config import settings
from epc.core.errors import Invalid
from epc.modules.catalogs import repository
from epc.modules.identity import public as identity
from epc.modules.projects import public as projects

FILE = "typical-circuits.json"
UNITS = ("A", "W", "kW", "MW", "VA", "kVA", "MVA", "HP")
SYSTEMS = ("lighting", "receptacles", "hvac_power", "power", "instrumentation", "general")
TOPOLOGIES = ("SINGLE", "DOL_RCD", "MANUAL", "DOL", "DOL_OL", "STAR_DELTA", "SOFTSTARTER", "VFD", "NA")
MAX_TYPICALS, MAX_COUNT = 60, 100

DEFAULTS: Dict[str, dict] = {
    "group-differential": {"name": {"es": "Grupo: 1 diferencial + termomagnéticas", "en": "Group: 1 differential + circuit breakers"}, "count": 10, "max": 40,
                           "parent": {"description": {"es": "Grupo con diferencial", "en": "Group with differential"}},
                           "child": {"description": {"es": "Circuito", "en": "Circuit"}, "system": "receptacles", "topology": "SINGLE", "load": 2.2, "unit": "kW", "length_m": 15}},
    "motor-dol": {"name": {"es": "Motor con arranque directo y relé térmico", "en": "Motor, direct on line with overload relay"}, "count": 1, "max": 1,
                  "child": {"description": {"es": "Motor", "en": "Motor"}, "system": "power", "topology": "DOL_OL", "load": 7.5, "unit": "kW", "length_m": 30}},
    "single-mcb": {"name": {"es": "Circuito monofásico con termomagnética", "en": "Single-phase circuit with a circuit breaker"}, "count": 1, "max": 40,
                   "child": {"description": {"es": "Circuito", "en": "Circuit"}, "system": "receptacles", "topology": "SINGLE", "load": 2.2, "unit": "kW", "length_m": 15}},
}
PARENT = {"global": None, "company": "the platform", "project": "the organization"}


def global_file() -> Path:
    return settings.data_dir / "global" / FILE


def company_file(slug: str) -> Path:
    return settings.data_dir / "orgs" / slug / FILE


def project_file(project_dir: Path) -> Path:
    return folders.workspace(project_dir) / "00-setup" / FILE


def _org(level: str, project_dir: Optional[Path]) -> str:
    slug = projects.read_meta(project_dir).get("org", "") if project_dir is not None else identity.active_org_slug()
    if level == "company" and not slug:
        raise Invalid({"organization": "this level belongs to an organization: work inside one"})
    return slug


def _files(level: str, project_dir: Optional[Path]) -> List[Path]:
    """The files that apply up to and including the level, in order of authority."""
    files = [global_file()]
    if level in ("company", "project"):
        files.append(company_file(_org("company", project_dir)))
    if level == "project":
        files.append(project_file(project_dir))
    return files


def _merge(base: Dict[str, dict], extra: dict) -> Dict[str, dict]:
    out = {k: dict(v) for k, v in base.items()}
    for key, spec in (extra.get("typicals") or {}).items():
        if spec is None:
            out.pop(key, None)
        else:
            out[key] = spec
    return out


def _doc(files: List[Path]) -> Dict[str, dict]:
    doc = {k: dict(v) for k, v in DEFAULTS.items()}
    for f in files:
        doc = _merge(doc, repository.read(f))
    return doc


def effective(project_dir: Optional[Path] = None) -> Dict[str, dict]:
    """The typical circuits in force for a project (or, with none, for the organization the caller works in): the platform's, then the MASTER's, the organization's and the project's changes."""
    org = projects.read_meta(project_dir).get("org", "") if project_dir is not None else ""
    files = [global_file()] + ([company_file(org)] if org else []) + ([project_file(project_dir)] if project_dir is not None else [])
    return _doc(files)


def _text_errors(where: str, v: object) -> Dict[str, str]:
    ok = isinstance(v, dict) and all(isinstance(v.get(k), str) and 0 < len(v[k].strip()) <= 120 for k in ("es", "en"))
    return {} if ok else {where: "text in Spanish and in English, up to 120 characters"}


def _number(where: str, v: object, lower: float, exclusive: bool = False) -> Dict[str, str]:
    ok = isinstance(v, (int, float)) and not isinstance(v, bool) and (v > lower if exclusive else v >= lower)
    return {} if ok else {where: "a number " + (">" if exclusive else ">=") + f" {lower:g}"}


def _child_errors(where: str, c: object) -> Dict[str, str]:
    if not isinstance(c, dict):
        return {where: "the circuit that is repeated is needed"}
    errors = _text_errors(where + ".description", c.get("description"))
    errors.update(_number(where + ".load", c.get("load"), 0, True))
    errors.update(_number(where + ".length_m", c.get("length_m"), 0))
    for key, allowed in (("system", SYSTEMS), ("unit", UNITS), ("topology", TOPOLOGIES)):
        if c.get(key) not in allowed:
            errors[f"{where}.{key}"] = "one of " + ", ".join(allowed)
    return errors


def validate_one(key: str, spec: object) -> Dict[str, str]:
    """What is wrong in one typical circuit (field by field)."""
    where = f"typicals.{key}"
    if not isinstance(spec, dict):
        return {where: "a typical circuit"}
    errors = _text_errors(where + ".name", spec.get("name"))
    errors.update(_number(where + ".max", spec.get("max"), 1))
    errors.update(_number(where + ".count", spec.get("count"), 1))
    if not errors and not 1 <= spec["count"] <= spec["max"] <= MAX_COUNT:
        errors[where + ".count"] = f"between 1 and its maximum (at most {MAX_COUNT})"
    errors.update(_child_errors(where + ".child", spec.get("child")))
    if "parent" in spec:
        errors.update(_text_errors(where + ".parent.description", (spec["parent"] or {}).get("description")) if isinstance(spec["parent"], dict) else {where + ".parent": "the group that carries the others"})
    return errors


def validate(doc: Dict[str, dict]) -> Dict[str, str]:
    errors: Dict[str, str] = {}
    if len(doc) > MAX_TYPICALS:
        errors["typicals"] = f"at most {MAX_TYPICALS}"
    for key, spec in doc.items():
        if not key.replace("-", "").replace("_", "").isalnum() or len(key) > 40:
            errors[f"typicals.{key}"] = "an identifier of letters, numbers, - and _ (up to 40)"
        errors.update(validate_one(key, spec))
    return errors


def _override_of(doc: Dict[str, dict], base: Dict[str, dict]) -> dict:
    """What a level changes with respect to the ones above it: what is new or different, and `null` for what it removes."""
    own = {k: v for k, v in doc.items() if base.get(k) != v}
    own.update({k: None for k in base if k not in doc})
    return {"typicals": own} if own else {}


def view(level: str, project_dir: Optional[Path] = None) -> dict:
    """The typical circuits as this level sees them, the ones it inherits and which it changed."""
    files = _files(level, project_dir)
    base, doc = _doc(files[:-1]) if level != "global" else {k: dict(v) for k, v in DEFAULTS.items()}, _doc(files)
    return {"typicals": doc, "default": base, "inherits": PARENT[level], "changed": sorted(k for k in set(doc) | set(base) if doc.get(k) != base.get(k)),
            "options": {"units": list(UNITS), "systems": list(SYSTEMS), "topologies": list(TOPOLOGIES)}}


def save(level: str, body: dict, project_dir: Optional[Path] = None) -> dict:
    """Store what this level sent (`typicals`: id -> the typical, or null to remove one; what is not sent stays). Only what differs from what it inherits is kept."""
    files = _files(level, project_dir)
    base = _doc(files[:-1]) if level != "global" else {k: dict(v) for k, v in DEFAULTS.items()}
    doc = _merge(_doc(files), {"typicals": body.get("typicals") or {}})
    errors = validate(doc)
    if errors:
        raise Invalid(errors)
    own = _override_of(doc, base)
    repository.write(files[-1], own) if own else repository.delete(files[-1])
    identity.audit_event("typical_circuits_changed", target=level, org_slug="" if level == "global" else _org(level, project_dir), detail={"changed": sorted(own.get("typicals", {}))})
    return view(level, project_dir)


def reset(level: str, project_dir: Optional[Path] = None) -> dict:
    repository.delete(_files(level, project_dir)[-1])
    identity.audit_event("typical_circuits_reset", target=level, org_slug="" if level == "global" else _org(level, project_dir))
    return view(level, project_dir)
