"""Design criteria: the catalog of the norm (per jurisdiction and discipline), the value in force for an organization (its changes over the base values, with their source and history) and the report of the criteria.

The criteria are set by the organization: every project of it uses them (a project does not have criteria of its own)."""

import importlib
import re
from pathlib import Path
from typing import Dict, List, Optional

from epc.core import clock
from epc.core.config import settings
from epc.core.errors import Invalid, NotFound, first_or_404
from epc.core.fsutil import read_json
from epc.modules.engineering import repository
from epc.modules.identity import public as identity
from epc.modules.projects import public as projects


SOURCES = ("client", "standard", "organization")


SLUG_RE = re.compile(r"^[a-z][a-z0-9_-]{0,40}$")


def _criteria_file(pack: Optional[str], discipline: str) -> Optional[Path]:
    """The design-criteria catalog is data of the norm engine the jurisdiction names for the discipline (`epc_<pack>.norm_data`)."""
    if not pack or not re.match(r"^[a-z0-9_]+$", pack):
        return None
    try:
        module = importlib.import_module(f"epc_{pack}.norm_data")
    except ImportError:
        return None
    return module.criteria_file(discipline)


def _catalog(jur: str, discipline: str) -> Dict:
    if not SLUG_RE.match(discipline):
        raise Invalid({"discipline": "invalid"})
    file = _criteria_file(projects.norm_engine(jur, discipline), discipline)
    cat = repository.load_catalog(file) if file else {}
    if not cat:
        raise NotFound(f"no design criteria catalog for {jur}/{discipline}")
    return {**cat, "jurisdiction": jur}


def available() -> List[dict]:
    """The jurisdictions and disciplines that have a catalog of criteria: [{jurisdiction, discipline}]."""
    out = []
    for f in sorted((settings.engine / "jurisdictions").glob("*/jurisdiction.json")):
        jur = f.parent.name
        for discipline in read_json(f, {}).get("packs", {}):
            try:
                _catalog(jur, discipline)
            except (NotFound, Invalid):
                continue
            out.append({"jurisdiction": jur, "discipline": discipline})
    return out


def org_slug() -> str:
    return identity.active_org_slug()


def _clean(spec: dict, value):
    t = spec["type"]
    if t == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            try:
                value = float(str(value).replace(",", "."))
            except ValueError:
                raise Invalid({"value": "must be a number"})
        if value < spec.get("min", float("-inf")) or value > spec.get("max", float("inf")):
            raise Invalid({"value": f"must be between {spec.get('min')} and {spec.get('max')}"})
        return round(float(value), 3)
    if t == "choice":
        for opt in spec["options"]:
            if str(opt) == str(value):
                return opt
        raise Invalid({"value": "one of " + ", ".join(str(o) for o in spec["options"])})
    text = str(value).strip()
    if not text or len(text) > 200:
        raise Invalid({"value": "required, up to 200 characters"})
    return text


def _changes(data: dict, jur: str, discipline: str) -> dict:
    return data["overrides"].setdefault(jur, {}).setdefault(discipline, {})


def _item(spec: dict, o: Optional[dict]) -> dict:
    """A criterion with the value in force: what the organization set (`o`) or the base value."""
    o = o or {}
    return {**spec, "value": o.get("value", spec["default"]), "overridden": bool(o), "source": o.get("source", "default"), "note": o.get("note", ""), "updated": o.get("updated")}


def view_for(slug: str, jur: str, discipline: str) -> dict:
    """The criteria of an organization for a jurisdiction and a discipline: the base values with what the organization changed."""
    cat = _catalog(jur, discipline)
    data = repository.load_criteria(slug)
    ov = data["overrides"].get(jur, {}).get(discipline, {})
    items = [_item(spec, ov.get(spec["id"])) for spec in cat["criteria"]]
    return {"discipline": discipline, "jurisdiction": jur, "validated": cat.get("validated", False), "notice": cat.get("note", ""),
            "items": items, "changed": sum(1 for i in items if i["overridden"]),
            "history": [h for h in data["history"] if h["discipline"] == discipline and h.get("jurisdiction", jur) == jur][-20:][::-1]}


def criteria_view(d: Path, discipline: str) -> dict:
    """The criteria in force for a project: those of the organization it belongs to, for the jurisdiction of the project."""
    meta = projects.read_meta(d)
    return view_for(meta.get("org", ""), meta.get("jurisdiction", "AR"), discipline)


def _spec(cat: dict, key: str) -> dict:
    spec = first_or_404((s for s in cat["criteria"] if s["id"] == key), "unknown criterion")
    return spec


def _now() -> str:
    return clock.now_local()


def set_criterion(slug: str, jur: str, discipline: str, key: str, body) -> dict:
    cat = _catalog(jur, discipline)
    spec = _spec(cat, key)
    if body.source not in SOURCES:
        raise Invalid({"source": "one of " + ", ".join(SOURCES)})
    if len(body.note) > 300:
        raise Invalid({"note": "up to 300 characters"})
    value = _clean(spec, body.value)
    data = repository.load_criteria(slug)
    ov = _changes(data, jur, discipline)
    before = ov[key]["value"] if key in ov else spec["default"]
    now = _now()
    if value == spec["default"] and not body.note.strip():
        ov.pop(key, None)                                       # back to the default: nothing to keep as an override
    else:
        ov[key] = {"value": value, "source": body.source, "note": body.note.strip(), "updated": now}
    if value != before:
        data["history"].append({"jurisdiction": jur, "discipline": discipline, "key": key, "from": before, "to": value, "source": body.source, "note": body.note.strip(), "at": now, "by": _who()})
    repository.save_criteria(slug, data)
    return view_for(slug, jur, discipline)


def _who() -> str:
    u = identity.current_user()
    return u.get("name") or u.get("email") or "-"


def reset_criterion(slug: str, jur: str, discipline: str, key: str) -> dict:
    cat = _catalog(jur, discipline)
    spec = _spec(cat, key)
    data = repository.load_criteria(slug)
    ov = _changes(data, jur, discipline)
    if key in ov:
        before = ov.pop(key)["value"]
        data["history"].append({"jurisdiction": jur, "discipline": discipline, "key": key, "from": before, "to": spec["default"], "source": "default", "note": "", "at": _now(), "by": _who()})
        repository.save_criteria(slug, data)
    return view_for(slug, jur, discipline)


_T = {"es": {"title": "Criterios de diseño", "ref": "Organización", "agreed": "Criterios modificados respecto de los valores base", "none": "Ningún criterio modificado: se usan los valores base.",
             "all": "Todos los criterios", "src": {"client": "pedido del cliente", "standard": "norma", "organization": "decisión de la organización", "default": "valor base"},
             "warn": "Valores base propuestos por la plataforma, sin validar contra las normas: confirmar antes de emitir.", "gen": "Generado automáticamente a partir de los criterios de la organización."},
      "en": {"title": "Design criteria", "ref": "Organization", "agreed": "Criteria changed from the base values", "none": "No criterion changed: base values are used.",
             "all": "All criteria", "src": {"client": "client requirement", "standard": "standard", "organization": "organization decision", "default": "base value"},
             "warn": "Base values proposed by the platform, not validated against the standards: confirm before issuing.", "gen": "Generated automatically from the criteria of the organization."}}


def report_for(slug: str, jur: str, discipline: str, lang: str) -> dict:
    lang = lang if lang in _T else "es"
    t = _T[lang]
    v = view_for(slug, jur, discipline)
    out = [f"# {t['title']} - {discipline}", "", f"{t['ref']}: {slug or '-'} ({jur})", ""]
    out += [] if v["validated"] else [f"> {t['warn']}", ""]
    out += [f"## {t['agreed']}", ""] + _changed_lines(v["items"], t, lang)
    out += ["", f"## {t['all']}"] + _all_lines(v["items"], lang)
    out += ["", f"_{t['gen']}_", ""]
    return {"markdown": "\n".join(out), "lang": lang}


def _value(i: dict) -> str:
    return f"{i['value']} {i['unit']}".strip()


def _changed_lines(items: List[dict], t: dict, lang: str) -> List[str]:
    lines = [f"- **{i['label'][lang]}**: {_value(i)} ({t['src'][i['source']]})" + (f" - {i['note']}" if i["note"] else "") for i in items if i["overridden"]]
    return lines or [t["none"]]


def _all_lines(items: List[dict], lang: str) -> List[str]:
    out: List[str] = []
    group = None
    for i in items:
        if i["group"][lang] != group:
            group = i["group"][lang]
            out += ["", f"### {group}", ""]
        out.append(f"- {i['label'][lang]}: {_value(i)}")
    return out
