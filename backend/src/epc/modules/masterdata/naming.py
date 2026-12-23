"""The naming of documents a client asks for: a template of fields, e.g. `{task}-{area}-{so}-{disc}-{type}-{number}_{description}` gives `2015-111-SO657523-E-SLD-001_CONEXIONES_DE_LUMINARIAS`.

Each client has its own (its standard, set once in Data of the organization). Some fields belong to the project and are given when it is created (`task`, `area`, `so`: the task, the area and the service order or change of the client); the others come from
the document: the discipline and the type of document by the codes the client uses, the number in the sequence of the same prefix, and the description. Pure functions: nothing here reads or writes files."""
import re
import unicodedata
from typing import Dict, List, Optional

DEFAULT_TEMPLATE = "{task}-{area}-{so}-{disc}-{type}-{number}_{description}"
PROJECT_FIELDS = ("task", "area", "so")                     # given by the project
FIELDS = PROJECT_FIELDS + ("disc", "type", "number", "description", "project", "client")
DISCIPLINE_CODES = {"architecture": "A", "civil": "C", "mechanical": "M", "electrical": "E", "instrumentation": "I", "hvac": "H", "fire": "F", "telecom": "T"}
TYPE_CODES = {"memo": "MC", "summary": "SP", "lighting": "ILU", "receptacles": "TOM", "sld": "SLD", "mld": "MLD", "layout": "PLN", "other": "DOC"}
TOKEN = re.compile(r"\{(\w+)\}")
MAX_TEMPLATE = 120
MAX_CODE = 6


def defaults() -> dict:
    return {"template": DEFAULT_TEMPLATE, "disciplines": dict(DISCIPLINE_CODES), "types": dict(TYPE_CODES), "number_digits": 3}


def settings(naming: Optional[dict]) -> dict:
    """The naming of a client with what it did not say filled in from the defaults."""
    given = naming or {}
    base = defaults()
    return {"template": (given.get("template") or base["template"]).strip(), "disciplines": {**base["disciplines"], **(given.get("disciplines") or {})},
            "types": {**base["types"], **(given.get("types") or {})}, "number_digits": int(given.get("number_digits") or base["number_digits"])}


def tokens_of(template: str) -> List[str]:
    return TOKEN.findall(template or "")


def _template_error(template: str) -> str:
    unknown = sorted(set(tokens_of(template)) - set(FIELDS))
    if len(template) > MAX_TEMPLATE:
        return f"at most {MAX_TEMPLATE} characters"
    if unknown:
        return "unknown fields: " + ", ".join("{" + u + "}" for u in unknown) + "; the fields are " + ", ".join("{" + f + "}" for f in FIELDS)
    if tokens_of(template).count("number") != 1:
        return "the template needs {number} once: it is what tells the documents of the same kind apart"
    if re.search(r'[\\/:*?"<>|\s]', TOKEN.sub("", template)):
        return "the template is a file name: it cannot have spaces or any of \\ / : * ? \" < > |"
    return ""


def validate(naming: Optional[dict]) -> Dict[str, str]:
    """What is wrong with a naming, field by field (empty when it is fine)."""
    errors: Dict[str, str] = {}
    if not naming:
        return errors
    cfg = settings(naming)
    wrong = _template_error(cfg["template"])
    if wrong:
        errors["template"] = wrong
    if not 1 <= cfg["number_digits"] <= 6:
        errors["number_digits"] = "between 1 and 6"
    for part in ("disciplines", "types"):
        bad = [k for k, v in (naming.get(part) or {}).items() if not re.fullmatch(r"[A-Za-z0-9]{1,%d}" % MAX_CODE, str(v))]
        if bad:
            errors[part] = f"codes of 1 to {MAX_CODE} letters or digits: {', '.join(bad)}"
    return errors


def clean(text: str) -> str:
    """A description as it goes in a file name: no accents, capitals, `_` between words, nothing else."""
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Z0-9]+", "_", plain.upper()).strip("_")


def _values(cfg: dict, project: Dict[str, str], discipline: str, doc_type: str, description: str, number: Optional[int], client: str, project_code: str) -> Dict[str, str]:
    return {"task": clean(project.get("task", "")) or "", "area": clean(project.get("area", "")) or "", "so": clean(project.get("so", "")) or "",
            "disc": cfg["disciplines"].get(discipline) or discipline[:1].upper(), "type": cfg["types"].get(doc_type) or cfg["types"]["other"],
            "number": "" if number is None else f"{number:0{cfg['number_digits']}d}", "description": clean(description), "project": clean(project_code), "client": clean(client)}


def missing(naming: Optional[dict], project: Dict[str, str]) -> List[str]:
    """The fields of the project that the client's template uses and the project did not give."""
    return [f for f in tokens_of(settings(naming)["template"]) if f in PROJECT_FIELDS and not clean(project.get(f, ""))]


def render(naming: Optional[dict], project: Dict[str, str], discipline: str, doc_type: str, description: str, number: int, client: str = "", project_code: str = "") -> str:
    """The name of a document by the client's template."""
    cfg = settings(naming)
    name = TOKEN.sub(lambda m: _values(cfg, project, discipline, doc_type, description, number, client, project_code).get(m.group(1), ""), cfg["template"])
    return re.sub(r"[-_]{2,}", lambda m: m.group(0)[0], name).strip("-_")                 # a field left empty does not leave `--` or `_` behind


def number_pattern(naming: Optional[dict], project: Dict[str, str], discipline: str, doc_type: str, client: str = "", project_code: str = "") -> "re.Pattern":
    """What the names already given to documents of this kind look like, with the number captured: the fields before `{number}` as they are, the rest (the description) anything."""
    cfg = settings(naming)
    vals = _values(cfg, project, discipline, doc_type, "", None, client, project_code)
    head, _, _ = cfg["template"].partition("{number}")
    prefix = TOKEN.sub(lambda m: vals.get(m.group(1), ""), head)
    return re.compile("^" + re.escape(prefix) + r"(\d+)(?:[-_].*)?$")


def next_number(codes: List[str], naming: Optional[dict], project: Dict[str, str], discipline: str, doc_type: str, client: str = "", project_code: str = "") -> int:
    pattern = number_pattern(naming, project, discipline, doc_type, client, project_code)
    return max([int(m.group(1)) for c in codes if (m := pattern.match(str(c)))], default=0) + 1


def example(naming: Optional[dict]) -> str:
    """A sample name by the template, for the person to see what it gives."""
    return render(naming, {"task": "2015", "area": "111", "so": "SO657523"}, "electrical", "sld", "Conexiones de luminarias", 1, "FORD", "P-1")
