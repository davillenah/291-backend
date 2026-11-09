"""The short-circuit current at the bars of each board, followed from the head of the installation: a board fed by a circuit of another board gets the current of the upstream bars reduced by the cable between
them (the engine does the electrical calculation, `epc_aea90364.short_circuit.ik_aguas_abajo`). A head board keeps the current declared in its data. What this gives is compared with what each board declared."""
from pathlib import Path
from typing import Dict, Optional

from epc.modules.sld import boards, lengths, repository, results


def _feeder(d: Path, up_id: str, tag: str) -> Optional[dict]:
    """The cable of the circuit of the upstream board that feeds the board: its section and the length it uses; None while that board has no calculation or the circuit is not in it."""
    saved = repository.load_input(d, up_id) or {}
    rows = {r["tag"]: r for r in results.calculation(d, up_id)["rows"]}
    circuit = next((c for c in lengths.apply(d, saved).get("circuits", []) if c.get("tag") == tag), None)
    row = rows.get(tag)
    if not circuit or not row or not row.get("S"):
        return None
    return {"section_mm2": float(row["S"]), "length_m": float(circuit.get("length_m") or 0), "board": (saved.get("board") or {}).get("name") or up_id}


def _ik_from(feeder: dict, volts: float, up_ik_a: float) -> Optional[float]:
    from epc_aea90364.short_circuit import ik_aguas_abajo
    try:
        return ik_aguas_abajo(volts, up_ik_a, feeder["section_mm2"], feeder["length_m"])
    except ValueError:
        return None                                                     # a section the tables do not have: it cannot be followed


def follow(d: Path) -> Dict[str, dict]:
    """{board id: {declared_ka, calculated_ka (or None), from (the upstream board), section_mm2, length_m}} for every board of the project."""
    info = {b["id"]: b for b in boards.boards(d)}
    done: Dict[str, dict] = {}

    def solve(bid: str, seen: tuple = ()) -> dict:
        if bid in done:
            return done[bid]
        b = info[bid]
        out = {"declared_ka": b["icc_ka"], "calculated_ka": None, "from": "", "section_mm2": None, "length_m": None}
        up = b["supplied_from"]
        if up in info and up != bid and up not in seen and b["supply_tag"]:
            feeder = _feeder(d, up, b["supply_tag"])
            upstream = solve(up, seen + (bid,))
            base = upstream["calculated_ka"] or upstream["declared_ka"]
            ik = _ik_from(feeder, float(b["voltage_v"] or 400), float(base) * 1000.0) if feeder and base else None
            if ik:
                out.update(calculated_ka=round(ik / 1000.0, 2), **{"from": feeder["board"], "section_mm2": feeder["section_mm2"], "length_m": feeder["length_m"]})
        done[bid] = out
        return out

    for bid in info:
        solve(bid)
    return done
