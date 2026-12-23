"""The short-circuit current at the bars of each board, followed from the head of the installation (the engine does the electrical calculation, `epc_aea90364.short_circuit.ik_barras`): a head board that says
what feeds it (the short-circuit power of the network and/or a transformer) gets its current from that; a board fed by a circuit of another board gets the current of the upstream bars reduced by the cable between
them. For each board: the maximum current, the minimum one (c_min and the cable hot), the peak and what the board declared."""
from pathlib import Path
from typing import Dict, Optional

from epc.modules.sld import boards, lengths, repository, results


def _feeder(d: Path, up_id: str, tag: str) -> Optional[dict]:
    """The cable of the circuit of the upstream board that feeds the board: its section and the length it uses; None while that board has no calculation or the circuit is not in it."""
    saved = repository.load_input(d, up_id) or {}
    section = next((r.get("S") for r in results.calculation(d, up_id)["rows"] if r["tag"] == tag), None)
    length = next((c.get("length_m") for c in lengths.apply(d, saved).get("circuits", []) if c.get("tag") == tag), None)
    if not (section and length is not None):
        return None
    return {"section_mm2": float(section), "length_m": float(length), "board": (saved.get("board") or {}).get("name") or up_id}


def _source(d: Path, bid: str) -> dict:
    """What feeds a head board, from its own data: {red: {sk_va}, trafo: {sn_va, uk_pct}} with only what was given."""
    b = (repository.load_input(d, bid) or {}).get("board") or {}
    out: dict = {}
    if (b.get("net_sk_mva") or 0) > 0:
        out["red"] = {"sk_va": float(b["net_sk_mva"]) * 1e6}
    if (b.get("trafo_kva") or 0) > 0:
        out["trafo"] = {"sn_va": float(b["trafo_kva"]) * 1e3, "uk_pct": float(b.get("trafo_uk_pct") or 6)}
    return out


def _bars(volts: float, minimal: bool, **origin) -> Optional[dict]:
    from epc_aea90364.short_circuit import ik_barras
    try:
        return ik_barras(volts, minimal, **origin)
    except ValueError:
        return None                                                     # a section the tables do not have, or nothing to calculate from


def _from_source(volts: float, source: dict) -> Optional[dict]:
    mx = _bars(volts, False, **source)
    return {"max": mx, "min": _bars(volts, True, **source), "from": "source"} if mx else None


def _from_feeder(volts: float, feeder: dict, upstream: dict) -> Optional[dict]:
    """The bars below a cable: the maximum from the maximum above (the declared one when nothing better is known), the minimum from the minimum above (none while the board above has none)."""
    cable = {"seccion_mm2": feeder["section_mm2"], "longitud_m": feeder["length_m"]}
    mx = _bars(volts, False, red={"ik_a": upstream["max_a"]}, cable=cable) if upstream["max_a"] else None
    mn = _bars(volts, True, red={"ik_a": upstream["min_a"]}, cable=cable) if upstream["min_a"] else None
    return {"max": mx, "min": mn, "from": feeder["board"]} if mx else None


def _kA(x) -> float:
    return round(x / 1000.0, 2)


def follow(d: Path) -> Dict[str, dict]:
    """{board id: {declared_ka, calculated_ka, min_ka, peak_ka (None when it cannot be followed), from (the upstream board, or "source"), section_mm2, length_m}} for every board of the project."""
    info = {b["id"]: b for b in boards.boards(d)}
    done: Dict[str, dict] = {}

    def solve(bid: str, seen: tuple = ()) -> dict:
        if bid in done:
            return done[bid]
        b = info[bid]
        volts = float(b["voltage_v"] or 400)
        out = {"declared_ka": b["icc_ka"], "calculated_ka": None, "min_ka": None, "peak_ka": None, "from": "", "section_mm2": None, "length_m": None, "max_a": float(b["icc_ka"]) * 1000.0, "min_a": None}
        up, found = b["supplied_from"], None
        if up in info and up != bid and up not in seen and b["supply_tag"]:
            feeder = _feeder(d, up, b["supply_tag"])
            found = _from_feeder(volts, feeder, solve(up, seen + (bid,))) if feeder else None
            if found:
                out.update(section_mm2=feeder["section_mm2"], length_m=feeder["length_m"])
        elif _source(d, bid):
            found = _from_source(volts, _source(d, bid))
        if found:
            out.update(calculated_ka=_kA(found["max"]["ik_a"]), min_ka=_kA(found["min"]["ik_a"]) if found["min"] else None, peak_ka=_kA(found["max"]["ip_a"]),
                       max_a=found["max"]["ik_a"], min_a=found["min"]["ik_a"] if found["min"] else None, **{"from": found["from"]})
        done[bid] = out
        return out

    for bid in info:
        solve(bid)
    return done
