"""The analysis of loads: every load of the load list goes into a group (or stays on the board itself) and says how it is protected and operated (its topology). From that the circuits come out, always numbered
C01, C02... and, for the loads of a group, C01-01, C01-02... under the circuit of the group (the feeder). The analysis is kept as plain text a git can follow (`tag;group;topology`); the circuits are a
result (the circuit list), never typed."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.core.errors import Invalid, NotFound
from epc.modules.engineering import extra_loads, sources, tables
from epc.modules.intake import public as intake

DOC = "load_analysis"
MAX_GROUP = 40


class _Numbering:
    """The circuit numbers as the loads go by: the ones on the board (and the feeders of the groups) take the next C number; the loads of a group take the next number under the feeder of the group."""

    def __init__(self) -> None:
        self.top = 0
        self.feeders: Dict[str, str] = {}
        self.inside: Dict[str, int] = {}

    def feeder(self, group: str) -> Optional[str]:
        """The circuit of a group, the first time it is met (it has to be made); None after that."""
        if group in self.feeders:
            return None
        self.top += 1
        self.feeders[group] = f"C{self.top:02d}"
        return self.feeders[group]

    def of(self, group: str) -> str:
        if not group:
            self.top += 1
            return f"C{self.top:02d}"
        self.inside[group] = self.inside.get(group, 0) + 1
        return f"{self.feeders[group]}-{self.inside[group]:02d}"


def loads_of(d: Path) -> List[dict]:
    """Every load of the project: the ones of the load list (what the client asked for) and the ones the engineering added (marked with their `origin`)."""
    return [{**x, "origin": "list"} for x in intake.load_list(d)] + [{**x, "origin": "engineering", "board": x.get("board") or intake.declared_boards(d)[0]["name"]} for x in extra_loads.read(d)]


def assigned(d: Path) -> Dict[str, Dict[str, str]]:
    """What the analysis says about each load, as it was saved (by tag); the loads the engineering added come with the group and topology they were given, unless the analysis says otherwise."""
    path = sources.path_of(d, DOC)
    saved = tables.assignments(path.read_text(encoding="utf-8")) if path and path.is_file() else {}
    return {**{x["tag"]: {"tag": x["tag"], "group": x["group"], "topology": x["topology"]} for x in extra_loads.read(d)}, **saved}


def _circuit(code: str, parent: str, x: Optional[dict], group: str, topology: str, board: str = "") -> dict:
    """A row of the circuit list: a load's circuit, or the feeder of a group (it has no load of its own: it carries the ones under it)."""
    if x is None:
        return {"circuit": code, "board": board, "parent": "", "description": group, "load": None, "unit": "kW", "group": group, "topology": tables.default_of("general"), "length_m": 0.0, "tag": "", "system": "general"}
    return {"circuit": code, "board": board, "parent": parent, "description": x["description"], "load": x["load"], "unit": x["unit"], "group": group, "topology": topology,
            "length_m": float(str(x.get("length") or 0).replace(",", ".")), "tag": x["tag"], "system": x["system"]}


def _board_circuits(loads: List[dict], board: str, asg: Dict[str, Dict[str, str]]) -> List[dict]:
    """The circuits of one board: C01, C02... for its loads and, ahead of the first load of a group, the feeder of the group."""
    num, out = _Numbering(), []
    for x in loads:
        a = asg.get(x["tag"], {})
        group = (a.get("group") or "").strip()
        feeder = num.feeder(group) if group else None
        if feeder:
            out.append(_circuit(feeder, "", None, group, "", board))
        out.append(_circuit(num.of(group), num.feeders.get(group, ""), x, group, a.get("topology") or tables.default_of(x["system"]), board))
    return out


def circuits(d: Path) -> List[dict]:
    """The circuits of the project, board by board (each board numbers its own from C01), in the order the boards were declared."""
    asg, loads = assigned(d), loads_of(d)
    return [c for b in intake.declared_boards(d) for c in _board_circuits([x for x in loads if x["board"] == b["name"]], b["name"], asg)]


def view(d: Path) -> dict:
    """What the screen shows: every load with its group, its topology (and the ones it may have) and the circuit it came out as."""
    asg, made = assigned(d), {c["tag"]: c["circuit"] for c in circuits(d) if c["tag"]}
    rows = [{**x, "group": (asg.get(x["tag"], {}).get("group") or "").strip(), "topology": asg.get(x["tag"], {}).get("topology") or tables.default_of(x["system"]),
             "options": tables.options_of(x["system"]), "circuit": made[x["tag"]]} for x in loads_of(d)]
    return {"rows": rows, "groups": list(dict.fromkeys(r["group"] for r in rows if r["group"])), "ready": sources.is_ready(d, DOC)}


def _errors(rows: List[dict], loads: Dict[str, dict]) -> Dict[str, str]:
    errors: Dict[str, str] = {}
    for i, r in enumerate(rows):
        x = loads.get(r.get("tag", ""))
        if not x:
            errors[f"row:{i + 1}.tag"] = "it is not in the load list"
        elif str(r.get("topology", "")).upper() not in tables.options_of(x["system"]):
            errors[f"row:{i + 1}.topology"] = "one of " + ", ".join(tables.options_of(x["system"]))
        if len(str(r.get("group", "")).strip()) > MAX_GROUP:
            errors[f"row:{i + 1}.group"] = f"up to {MAX_GROUP} characters"
    return errors


def save(d: Path, rows: List[dict], ready: Optional[bool] = None) -> dict:
    """Save the groups and topologies of the loads (what the screen sends); it stops with what is wrong in each row."""
    path = sources.path_of(d, DOC)
    if not path:
        raise NotFound("the analysis is not registered: ask for it in a deliverable requirement")
    errors = _errors(rows, {x["tag"]: x for x in loads_of(d)})
    if errors:
        raise Invalid(errors)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tables.template(DOC, [[r["tag"], str(r.get("group", "")).strip(), str(r["topology"]).upper()] for r in rows]), encoding="utf-8", newline="\n")
    sources.mark(d, DOC, ready)
    return view(d)


def circuit_list(d: Path) -> List[List[str]]:
    """The rows of the circuit list (what the analysis made): circuit, the board it hangs from, parent, description, load, unit, group, topology and length."""
    return [[c["circuit"], c["board"], c["parent"], c["description"], "" if c["load"] is None else c["load"], c["unit"], c["group"], c["topology"], c["length_m"]] for c in circuits(d)]
