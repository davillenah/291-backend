"""The naming of the documents of a project: the client's template (see `naming`) with the fields the project gives (task, area, service order). The values are entered when the project is created and can be corrected here."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.core import folders
from epc.core.errors import Invalid
from epc.core.fsutil import read_json, write_json
from epc.modules.masterdata import naming, repository, service
from epc.modules.projects import public as projects

MAX_VALUE = 40


def _file(d: Path) -> Path:
    return folders.workspace(d) / "00-setup" / "naming.json"


def values(d: Path) -> Dict[str, str]:
    data = read_json(_file(d), {}) or {}
    return {k: str(data.get(k, "")) for k in naming.PROJECT_FIELDS}


def _client_naming(d: Path) -> Optional[dict]:
    """The naming the client of the project has set, None when it has not (the documents keep the code the platform gives them)."""
    meta = projects.read_meta(d)
    with repository.scope(meta.get("org", "")):
        known = service.client(meta.get("client_code", ""))
    return (known or {}).get("naming_custom") and known["naming"] or None


def view(d: Path) -> dict:
    """What the project's naming is: the template, which fields the project has to give, what it gave, what is missing and an example of a name."""
    custom = _client_naming(d)
    given = values(d)
    meta = projects.read_meta(d)
    cfg = naming.settings(custom)
    return {"custom": custom is not None, "template": cfg["template"], "fields": [f for f in naming.tokens_of(cfg["template"]) if f in naming.PROJECT_FIELDS],
            "values": given, "missing": naming.missing(custom, given) if custom else [],
            "example": naming.render(custom, given, "electrical", "sld", "Conexiones de luminarias", 1, meta.get("client_code", ""), meta.get("project_code", ""))}


def save(d: Path, given: Dict[str, str]) -> dict:
    errors: Dict[str, str] = {}
    clean = {}
    for field in naming.PROJECT_FIELDS:
        raw = str(given.get(field, "") or "").strip()
        if len(raw) > MAX_VALUE:
            errors[field] = f"at most {MAX_VALUE} characters"
        elif raw and not naming.clean(raw):
            errors[field] = "letters or digits"
        clean[field] = raw
    if errors:
        raise Invalid(errors)
    write_json(_file(d), {"schema_version": "1.0", **clean})
    return view(d)


def document_code(d: Path, discipline: str, doc_type: str, description: str, codes: List[str]) -> Optional[str]:
    """The code of a new document by the client's naming, or None when the client has none. `codes` are those already given in the project: the number follows the highest of the same kind."""
    custom = _client_naming(d)
    if custom is None:
        return None
    meta = projects.read_meta(d)
    given = values(d)
    absent = naming.missing(custom, given)
    if absent:
        raise Invalid({"naming": "the client's naming needs " + ", ".join(absent) + " of the project: enter them in the project's naming"})
    args = (given, discipline, doc_type)
    number = naming.next_number(codes, custom, *args, client=meta.get("client_code", ""), project_code=meta.get("project_code", ""))
    return naming.render(custom, given, discipline, doc_type, description, number, meta.get("client_code", ""), meta.get("project_code", ""))
