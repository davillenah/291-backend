"""The chain of the electrical work: the load list (an input of the project) says what each load asks for, the analysis says which board and which circuit each one goes to; from those two the boards and their circuits are made and
the calculation, the memos (calculation memo and summary) and the single-line and multi-line diagrams are generated one after the other. The fine detail (lengths, methods of installation) is adjusted later
over the circuits made here: a circuit that already exists keeps it."""
import threading
from pathlib import Path
from typing import Dict, List, Tuple

from epc.core.errors import Invalid
from epc.modules.engineering import public as engineering
from epc.modules.intake import public as intake
from epc.modules.sld import boards, jobs, repository
from epc.modules.sld.models import Circuit, SldIn
from epc.modules.sld.validation import TOPOLOGIES, UNITS

Plan = Dict[str, List[dict]]
SINGLE_PHASE = ("lighting", "receptacles", "instrumentation")          # the kinds of load that are wired on one phase; the rest are three-phase (the detail is adjusted later)


def _number(text: str):
    try:
        return float(str(text).replace(",", "."))
    except ValueError:
        return None


def _load_errors(tag: str, x: dict) -> Dict[str, str]:
    """What is wrong with a load of the list (its power and its unit)."""
    checks = (("load", (_number(x.get("load", "")) or 0) > 0, "a number > 0"), ("unit", x.get("unit", "") in UNITS, "one of " + ", ".join(UNITS)))
    return {f"load:{tag}.{k}": message for k, ok, message in checks if not ok}


def _assigned(loads: List[dict], assigns: List[dict]) -> Tuple[Dict[Tuple[str, str], List[dict]], Dict[str, str]]:
    """The loads of each (board, circuit) as the analysis put them, and what is missing or wrong: a load that was not assigned, or one the list does not have."""
    by_tag, errors, groups = {x["tag"]: x for x in loads if x.get("tag")}, {}, {}
    for a in assigns:
        x = by_tag.get(a.get("tag", ""))
        if not x:
            errors[f"analysis:{a.get('tag', '')}"] = "it is not in the load list"
            continue
        errors.update(_load_errors(x["tag"], x))
        groups.setdefault((a.get("board") or "TGBT", a.get("circuit") or x["tag"]), []).append(x)
    errors.update({f"analysis:{t}": "it is not assigned to a circuit" for t in by_tag if t not in {a.get("tag") for a in assigns}})
    return groups, errors


def _circuit(tag: str, group: List[dict], meta: dict) -> dict:
    """The circuit of a group of loads: their power added (they must share the unit), the phases and the topology the analysis gave."""
    unit = group[0]["unit"]
    total = round(sum(_number(x.get("load", "")) or 0 for x in group), 3)
    return Circuit(tag=tag, description="; ".join(x.get("description") or x["tag"] for x in group)[:120], load=total, unit=unit, phase="1F" if group[0].get("system") in SINGLE_PHASE else "3F",
                   topology=meta.get("topology") or "single", parent_tag=meta.get("parent", "")).model_dump()


def _same_unit(groups: Dict[Tuple[str, str], List[dict]]) -> Dict[str, str]:
    return {f"circuit:{c}.unit": "the loads of a circuit share the unit" for (_, c), g in groups.items() if len({x["unit"] for x in g}) > 1}


def _by_board(groups: Dict[Tuple[str, str], List[dict]], assigns: List[dict]) -> Plan:
    """The circuit of each group of loads, on its board."""
    meta = {(a.get("board") or "TGBT", a.get("circuit") or a.get("tag")): a for a in assigns}
    out: Plan = {}
    for (board, tag), group in groups.items():
        if all(x.get("unit") for x in group):
            out.setdefault(board, []).append(_circuit(tag, group, meta[(board, tag)]))
    return out


def _topology_errors(made: Plan) -> Dict[str, str]:
    return {f"circuit:{c['tag']}.topology": "one of " + ", ".join(TOPOLOGIES) for cs in made.values() for c in cs if c["topology"] not in TOPOLOGIES}


def _with_parents(circuits: List[dict]) -> List[dict]:
    """The circuits with, first, the ones that only have others hanging from them (a feeder): made without a load."""
    have = {c["tag"] for c in circuits}
    return [Circuit(tag=p).model_dump() for p in sorted({c["parent_tag"] for c in circuits if c["parent_tag"]} - have)] + circuits


def plan(loads: List[dict], assigns: List[dict]) -> Tuple[Plan, Dict[str, str]]:
    """The circuits of each board: {board: [circuit]} and the errors."""
    groups, errors = _assigned(loads, assigns)
    errors.update(_same_unit(groups))
    made = _by_board(groups, assigns)
    errors.update(_topology_errors(made))
    return {board: _with_parents(circuits) for board, circuits in made.items()}, errors


def _board_id(d: Path, name: str) -> str:
    found = next((b["id"] for b in boards.boards(d) if b["name"].lower() == name.lower()), "")
    return found or boards.create_board(d, name)["board_id"]


def _merged(old: List[dict], new: List[dict]) -> List[dict]:
    """The circuits of the analysis over the ones the board has: a circuit that exists keeps what was adjusted by hand (length, method...); the ones that are not in the analysis stay."""
    kept = {c["tag"]: c for c in old}
    merged = [{**kept.get(c["tag"], {}), **{k: c[k] for k in ("description", "load", "unit", "phase", "topology", "parent_tag")}, "tag": c["tag"]} for c in new]
    return [Circuit(**c).model_dump() for c in merged] + [c for c in old if c["tag"] not in {n["tag"] for n in new}]


def _save(d: Path, board: str, circuits: List[dict]) -> str:
    bid = _board_id(d, board)
    data = boards.view(d, bid)["input"]
    data["circuits"] = _merged(data["circuits"], circuits)
    boards.save(d, SldIn(**data), bid)
    return bid


def _generate(d: Path, ids: List[str]) -> None:
    """Board by board: the calculation with its memos, then the diagrams (they need the memo of the board as it is now)."""
    for bid in ids:
        try:
            if jobs.generate(d, wait=True, diagrams="none", bid=bid).get("state") == "done":
                jobs.generate(d, wait=True, diagrams="sld,mld", bid=bid)
        except Exception as exc:                                         # noqa: BLE001 - said in the status of the board; the chain goes on with the next one
            repository.save_status(d, bid, {**repository.load_status(d, bid), "state": "failed", "error": str(exc)[:600]})


def run(d: Path, wait: bool = False) -> dict:
    """Make the boards and circuits of the load list and the analysis and start generating everything: {boards: [id], started}. It stops with what is wrong if the data do not allow it."""
    loads, assigns = intake.load_list(d), engineering.table_rows(d, "load_analysis")
    if not loads:
        raise Invalid({"load_list": "write the load list in the input data first"})
    made, errors = plan(loads, assigns)
    if errors:
        raise Invalid(errors)
    ids = [_save(d, board, circuits) for board, circuits in made.items()]
    worker = threading.Thread(target=_generate, args=(d, ids), daemon=True)
    worker.start()
    if wait:
        worker.join()
    return {"boards": ids, "started": True}
