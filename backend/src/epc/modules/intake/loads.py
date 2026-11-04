"""The load list of the electrical discipline: an input data of the project, written before any design (what each load asks for and what kind of load it is). It is kept as plain text a git can follow
(`workspace/01-input/loads.csv`) and is what the analysis of loads starts from."""
from pathlib import Path
from typing import Dict, List

from epc.core import csvtable
from epc.core.errors import Invalid

UNITS = ("A", "W", "kW", "MW", "VA", "kVA", "MVA", "HP")
SYSTEMS = ("lighting", "receptacles", "hvac_power", "power", "instrumentation", "general")          # lighting, sockets, HVAC, motors, sensors and the rest
TAG_PREFIX = {"lighting": "L", "receptacles": "G", "hvac_power": "H", "power": "M", "instrumentation": "S", "general": "C"}
HEADER = ["tag", "description", "load", "unit", "system"]
MAX_ROWS, MAX_DESCRIPTION = 500, 120


def _file(d: Path) -> Path:
    return d / "workspace" / "01-input" / "loads.csv"


def read(d: Path) -> List[Dict[str, str]]:
    """The loads as they were saved: [{tag, description, load, unit, system}]."""
    f = _file(d)
    return csvtable.parse(f.read_text(encoding="utf-8")) if f.is_file() else []


def _number(text) -> float:
    try:
        return float(str(text).replace(",", "."))
    except ValueError:
        return 0.0


def _errors(i: int, x: dict) -> Dict[str, str]:
    checks = (("description", 0 < len(str(x.get("description", "")).strip()) <= MAX_DESCRIPTION, f"required, up to {MAX_DESCRIPTION} characters"),
              ("load", _number(x.get("load", "")) > 0, "a number > 0"), ("unit", x.get("unit") in UNITS, "one of " + ", ".join(UNITS)),
              ("system", x.get("system") in SYSTEMS, "one of " + ", ".join(SYSTEMS)))
    return {f"row:{i + 1}.{k}": message for k, ok, message in checks if not ok}


def _next_tag(prefix: str, used: set, count: Dict[str, int]) -> str:
    """The next free tag of a kind (L-01, L-02...)."""
    while True:
        count[prefix] = count.get(prefix, 0) + 1
        tag = f"{prefix}-{count[prefix]:02d}"
        if tag not in used:
            used.add(tag)
            return tag


def _tagged(rows: List[dict]) -> List[dict]:
    """Every load with a tag: the one it has, or the next of its kind (L-01, M-02...)."""
    used, count = {str(x.get("tag", "")).strip() for x in rows} - {""}, {}
    return [{**x, "tag": str(x.get("tag", "")).strip() or _next_tag(TAG_PREFIX[x["system"]], used, count)} for x in rows]


def save(d: Path, rows: List[dict]) -> List[Dict[str, str]]:
    """Save the whole list (what the screen sends); it stops with what is wrong in each row."""
    if len(rows) > MAX_ROWS:
        raise Invalid({"rows": f"at most {MAX_ROWS}"})
    errors: Dict[str, str] = {}
    for i, x in enumerate(rows):
        errors.update(_errors(i, x))
    tagged = _tagged(rows) if not errors else []
    if len({x["tag"] for x in tagged}) != len(tagged):
        errors["rows"] = "a tag is repeated"
    if errors:
        raise Invalid(errors)
    f = _file(d)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(csvtable.dump(HEADER, [[x["tag"], str(x["description"]).strip(), str(x["load"]).replace(",", "."), x["unit"], x["system"]] for x in tagged]), encoding="utf-8", newline="\n")
    return read(d)
