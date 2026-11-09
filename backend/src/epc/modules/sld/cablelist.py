"""The cable lists of the project: one row per cable (every circuit of every board) with what the calculation gave, the length each one uses (the plan's or the board's) and the load it feeds, made from the
calculation of the boards (single source). The general list has all of them; each system (lighting, receptacles, motor power, HVAC) has the ones of its loads."""
from pathlib import Path
from typing import Dict, List

from epc.modules.engineering import public as engineering
from epc.modules.sld import lengths, repository, results

HEADER = engineering.cable_list_header()
SYSTEM_LISTS = {"lighting": "lighting_cables", "receptacles": "receptacles_cables", "hvac_power": "hvac_power_cables", "power": "power_cables"}          # load system -> its list


def _num(x) -> str:
    return "" if x is None else f"{x:g}" if isinstance(x, (int, float)) else str(x)


def _systems(d: Path) -> Dict[tuple, str]:
    """(board name, circuit) -> the kind of load it feeds, as the circuit list has it."""
    return {(c["board"], c["circuit"]): c["system"] for c in engineering.circuits(d)}


def _verdict(complies) -> str:
    return "" if complies is None else "yes" if complies else "NO"


def _row(name: str, r: dict, c: dict, system: str) -> dict:
    """One cable: the circuit of the calculation (`r`), the data of the circuit with the length it uses (`c`) and the kind of load it feeds."""
    return {"cable": r["tag"], "board": name, "from": c.get("parent_tag") or name, "to": r.get("description") or r["tag"], "system": system, "cable_type": r.get("cable") or "",
            "section_mm2": _num(r.get("S")), "conductor": r.get("material") or "", "insulation": r.get("aislacion") or "", "method": r.get("metodo") or "", "length_m": _num(c.get("length_m")),
            "in_a": _num(r.get("In")), "ib_a": _num(r.get("Ib")), "du_pct": _num(r.get("dU")), "complies": _verdict(r.get("cumple"))}


def _board_rows(d: Path, bid: str, systems: Dict[tuple, str]) -> List[dict]:
    saved = repository.load_input(d, bid) or {}
    name = (saved.get("board") or {}).get("name") or bid
    used = {c["tag"]: c for c in lengths.apply(d, saved).get("circuits", [])}
    return [_row(name, r, used.get(r["tag"], {}), systems.get((name, r["tag"]), "")) for r in results.calculation(d, bid)["rows"]]


def collect(d: Path) -> List[dict]:
    """Every cable of the project, board by board."""
    systems = _systems(d)
    return [row for bid in repository.board_ids(d) for row in _board_rows(d, bid, systems)]


def publish(d: Path) -> List[str]:
    """Write the general cable list and the one of each system that has cables (the ones no requirement asked for are not written): the documents written."""
    rows = collect(d)
    todo = [("cable_list", rows)] + [(doc, [r for r in rows if r["system"] == system]) for system, doc in SYSTEM_LISTS.items()]
    return [doc for doc, mine in todo if engineering.publish_generated(d, doc, engineering.cable_list_text(mine))]
