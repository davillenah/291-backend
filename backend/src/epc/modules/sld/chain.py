"""The chain of the electrical work: the load list (an input of the project) says what each load asks for and how far it is, the analysis puts the loads in groups and says their topology, and from that the
circuits come out (the circuit list); from them the boards and their circuits are made and the calculation, the memos (calculation memo and summary) and the single-line and multi-line diagrams are generated
one after the other. The fine detail (methods of installation, the real route) is adjusted later over the circuits made here: a circuit that already exists keeps it."""
import threading
from pathlib import Path
from typing import Dict, List

from epc.core.errors import Invalid
from epc.modules.engineering import public as engineering
from epc.modules.intake import public as intake
from epc.modules.sld import boards, jobs, repository
from epc.modules.sld.models import Circuit, SldIn

SINGLE_PHASE = ("lighting", "receptacles", "instrumentation")          # the kinds of load wired on one phase; the rest are three-phase (the detail is adjusted later)


def _number(text):
    try:
        return float(str(text).replace(",", "."))
    except ValueError:
        return None


def _circuit(c: dict) -> dict:
    """A circuit of the circuit list as the board knows it: a feeder of a group carries no load of its own."""
    return Circuit(tag=c["circuit"], description=(c["description"] or c["circuit"])[:120], load=None if c["load"] in (None, "") else _number(c["load"]), unit=c["unit"],
                   phase="1F" if c["system"] in SINGLE_PHASE else "3F", topology=engineering.engine_topology(c["topology"]), parent_tag=c["parent"], length_m=c["length_m"]).model_dump()


def plan(circuits: List[dict]) -> List[dict]:
    """The circuits of the main board, the feeders of the groups first as the circuit list has them."""
    return [_circuit(c) for c in circuits]


def _board_id(d: Path, name: str) -> str:
    found = next((b["id"] for b in boards.boards(d) if b["name"].lower() == name.lower()), "")
    return found or boards.create_board(d, name)["board_id"]


def _merged(old: List[dict], new: List[dict]) -> List[dict]:
    """The circuits of the list over the ones the board has: a circuit that exists keeps what was adjusted by hand (method, route...); the ones that are not in the list stay."""
    kept = {c["tag"]: c for c in old}
    keys = ("description", "load", "unit", "phase", "topology", "parent_tag", "length_m")
    merged = [Circuit(**{**kept.get(c["tag"], {}), **{k: c[k] for k in keys}, "tag": c["tag"]}).model_dump() for c in new]
    return merged + [c for c in old if c["tag"] not in {n["tag"] for n in new}]


def _save(d: Path, name: str, circuits: List[dict]) -> str:
    bid = _board_id(d, name)
    data = boards.view(d, bid)["input"]
    data["circuits"] = _merged(data["circuits"], circuits)
    boards.save(d, SldIn(**data), bid, notify=False)                    # the chain makes everything itself, right after
    return bid


def _generate(d: Path, ids: List[str]) -> None:
    """Board by board: the calculation with its memos, then the diagrams (they need the memo of the board as it is now)."""
    for bid in ids:
        try:
            if jobs.generate(d, wait=True, diagrams="none", bid=bid).get("state") == "done":
                jobs.generate(d, wait=True, diagrams="sld,mld", bid=bid)
        except Exception as exc:                                         # noqa: BLE001 - said in the status of the board; the chain goes on with the next one
            repository.save_status(d, bid, {**repository.load_status(d, bid), "state": "failed", "error": str(exc)[:600]})


def prepare(d: Path) -> List[str]:
    """Make the circuit list, the boards and their circuits (nothing is drawn or calculated): the ids of the boards that have circuits. It stops with what is wrong if the data do not allow it."""
    circuits = engineering.circuits(d)
    if not circuits:
        raise Invalid({"load_list": "write the load list in the input data first"})
    ids = [_save(d, b["name"], plan([c for c in circuits if c["board"] == b["name"]])) for b in intake.declared_boards(d) if any(c["board"] == b["name"] for c in circuits)]
    boards.sync_declared(d)                                           # the boards declared with no loads yet exist too, and the board list is as they are
    engineering.publish_circuit_list(d)
    return ids


def run(d: Path, wait: bool = False) -> Dict[str, object]:
    """Make the circuit list, the board and its circuits and start generating everything: {boards: [id], started}. It stops with what is wrong if the data do not allow it."""
    ids = prepare(d)
    worker = threading.Thread(target=_generate, args=(d, ids), daemon=True)
    worker.start()
    if wait:
        worker.join()
    return {"boards": ids, "started": True}
