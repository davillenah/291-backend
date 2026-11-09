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


def _board_rows(d: Path, bid: str, systems: Dict[tuple, str]) -> List[dict]:
    saved = repository.load_input(d, bid) or {}
    name = (saved.get("board") or {}).get("name") or bid
    used = {c["tag"]: c for c in lengths.apply(d, saved).get("circuits", [])}
    rows = []
    for r in results.calculation(d, bid)["rows"]:
        c = used.get(r["tag"], {})
        rows.append({"cable": r["tag"], "board": name, "from": c.get("parent_tag") or name, "to": r.get("description") or r["tag"], "system": systems.get((name, r["tag"]), ""), "cable_type": r.get("cable") or "",
                     "section_mm2": _num(r.get("S")), "conductor": r.get("material") or "", "insulation": r.get("aislacion") or "", "method": r.get("metodo") or "", "length_m": _num(c.get("length_m")),
                     "in_a": _num(r.get("In")), "ib_a": _num(r.get("Ib")), "du_pct": _num(r.get("dU")), "complies": "" if r.get("cumple") is None else "yes" if r.get("cumple") else "NO"})
    return rows


def collect(d: Path) -> List[dict]:
    """Every cable of the project, board by board."""
    systems = _systems(d)
    return [row for bid in repository.board_ids(d) for row in _board_rows(d, bid, systems)]


def publish(d: Path) -> None:
    """Write the general cable list and the one of each system that has cables (the ones no requirement asked for are not written)."""
    rows = collect(d)
    engineering.publish_generated(d, "cable_list", engineering.cable_list_text(rows))
    for system, doc in SYSTEM_LISTS.items():
        engineering.publish_generated(d, doc, engineering.cable_list_text([r for r in rows if r["system"] == system]))
