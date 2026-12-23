"""What is done from the drawing of a board: add a circuit of the standardized ones (a group behind a differential and its breakers, a motor...), and change a symbol of the chain of a circuit for another of the
library. They change the data of the board; the calculation, the memo and the diagrams are drawn again afterwards (`jobs.generate(..., refresh=True)`), based on the load, the cable and the rest of each circuit."""
import json
from pathlib import Path
from typing import Dict, List

from epc.core.errors import Invalid, NotFound
from epc.modules.catalogs import public as catalogs
from epc.modules.engineering import public as engineering
from epc.modules.intake import public as intake
from epc.modules.sld import chain, history, repository
from epc.modules.sld.boards import _resolve, save
from epc.modules.sld.models import SldIn

STRUCTURAL = ("lv_cable_arrow_in", "lv_cable_arrow_out", "lv_cable_run", "lv_busbar_node", "lv_earth_pe", "lv_earth_bar")          # the ones the diagram itself draws: not devices to choose

def symbols() -> List[dict]:
    """The devices of the symbol library that can replace one of a chain: {id, name_es, name_en, tags}."""
    from epc_symbols import library_dir
    catalog = json.loads((library_dir("sld-lv-symbol") / "_catalog.json").read_text(encoding="utf-8-sig"))["symbols"]
    return [{"id": s["id"], "name_es": s.get("name_es", s["id"]), "name_en": s.get("name_en", s["id"]), "tags": s.get("tags", [])} for s in catalog if s["id"] not in STRUCTURAL]


def listing(d: Path) -> List[dict]:
    """The standardized circuits that can be added (the organization's catalog): {id, name {es, en}, count, max, load, unit, length_m, group}."""
    return [{"id": k, "name": v["name"], "count": v["count"], "max": v["max"], "load": v["child"]["load"], "unit": v["child"]["unit"], "length_m": v["child"]["length_m"], "group": "parent" in v}
            for k, v in catalogs.typicals(d).items()]


def _board(d: Path, bid: str):
    bid = _resolve(d, bid)
    saved = repository.load_input(d, bid) if bid else None
    if not saved:
        raise NotFound("board not found")
    return bid, saved


def _kind(d: Path, body: dict) -> dict:
    kind = catalogs.typicals(d).get(str(body.get("id", "")))
    if not kind:
        raise Invalid({"id": "one of " + ", ".join(catalogs.typicals(d))})
    return kind


def _count(kind: dict, body: dict) -> int:
    count = int(body.get("count") or kind["count"])
    if not 1 <= count <= kind["max"]:
        raise Invalid({"count": f"between 1 and {kind['max']}"})
    return count


def _group_name(d: Path, spec: dict, lang: str) -> str:
    """A name for the group of a typical that is not used by another group of the engineering of the project."""
    base = spec["parent"]["description"][lang]
    used = {x["group"] for x in engineering.engineering_loads(d)}
    n = 1
    while f"{base} {n}"[:40] in used:
        n += 1
    return f"{base} {n}"[:40]


def _new_loads(d: Path, kind: dict, body: dict, board: str) -> List[dict]:
    """The loads of the engineering a standardized circuit is made of (they go through the analysis like any load): the ones that are repeated, in a group behind a differential when the typical has one."""
    count, lang = _count(kind, body), "en" if body.get("lang") == "en" else "es"
    child = {**kind["child"], **{k: body[k] for k in ("load", "unit", "length_m") if body.get(k) not in (None, "")}}
    text = str(body.get("description") or "").strip() or kind["child"]["description"][lang]
    group = _group_name(d, kind, lang) if "parent" in kind else ""
    reason = f"typical circuit: {kind['name'][lang]}"
    return [{"tag": tag, "description": text if count == 1 else f"{text} {i + 1}", "load": str(child["load"]), "unit": child["unit"], "system": child["system"], "length": str(child["length_m"]),
             "board": board, "group": group, "topology": child["topology"], "reason": reason} for i, tag in enumerate(engineering.next_engineering_tags(d, count))]


def _persist(d: Path, bid: str, saved: dict) -> None:
    """Save the board as it is now (what the screen of data saves); the calculation is made by whoever asked, once, afterwards."""
    save(d, SldIn(**{k: v for k, v in saved.items() if k in ("board", "circuits", "feeders", "titleblock")}), bid, notify=False)


def add_typical(d: Path, body: dict, bid: str = "") -> dict:
    """Add a standardized circuit to the board: its loads are added to the engineering loads (the client's load list is not touched), so they take part in the analysis, the circuit list, the calculation and the
    memos like any other; the board, its circuits and its lists are made again. {added: [circuits]}."""
    kind = _kind(d, body)
    bid, saved = _board(d, bid)
    board = saved["board"]["name"]
    loads = _new_loads(d, kind, body, board)
    history.snapshot(d, bid, "typical", f"Added the standardized circuit {body['id']} ({len(loads)}): " + ", ".join(x["tag"] for x in loads), extra=engineering.change_files(d))
    intake.declare_board(d, board)
    engineering.add_engineering_loads(d, loads)
    chain.prepare(d)
    tags = {x["tag"] for x in loads}
    made = [c["circuit"] for c in engineering.circuits(d) if c["board"] == board and (c["tag"] in tags or (c["group"] and c["group"] == loads[0]["group"]))]
    return {"board_id": bid, "added": made, "loads": sorted(tags)}


def _swapped(swaps: Dict[str, str], index: str, shown: str, new: str) -> Dict[str, str]:
    """The changes of a circuit once the device at `index` (which the drawing shows as `shown`) takes `new`; the change is kept against the symbol the standard chain has there, so asking for that one (or none) gives it back."""
    old = next((k for k in swaps if k.split(":")[0] == index), None)
    standard = old.split(":", 1)[1] if old else shown
    swaps.pop(old, None)
    if new and new != standard:
        swaps[f"{index}:{standard}"] = new
    return swaps


def _circuit_named(saved: dict, tag: str) -> dict:
    circuit = next((c for c in saved["circuits"] if c["tag"] == tag), None)
    if circuit is None:
        raise Invalid({"circuit": "it is not a circuit of the board"})
    return circuit


PROPERTIES = ("cable_type", "method", "insulation", "material", "length_m", "kind")          # what the person can change of the cable (and the protection family) of a circuit from the drawing


def change_circuit(d: Path, body: dict, bid: str = "") -> dict:
    """Change the properties of the cable of a circuit (type of cable, method of installation, insulation, conductor, length) or the kind of its protection; what is not sent stays. The length said here is the one used."""
    bid, saved = _board(d, bid)
    circuit = _circuit_named(saved, str(body.get("circuit", "")))
    given = {k: body[k] for k in PROPERTIES if k in body and body[k] is not None}
    if not given:
        raise Invalid({"circuit": "nothing to change"})
    history.snapshot(d, bid, "circuit", f"Changed {circuit['tag']}: " + ", ".join(f"{k} = {v}" for k, v in given.items()))
    circuit.update(given)
    if "length_m" in given:
        circuit["length_source"] = "data"                                                           # a length typed by hand is not replaced by the one of the plan
    _persist(d, bid, saved)
    return {"board_id": bid, "circuit": circuit["tag"], "changed": given}


def change_symbol(d: Path, body: dict, bid: str = "") -> dict:
    """Change the symbol of a device of the chain of a circuit (`index` is its place in the chain and `had` the symbol the drawing shows there); an empty `symbol` gives the standard one back."""
    bid, saved = _board(d, bid)
    tag, index, new = str(body.get("circuit", "")), str(int(body.get("index", 0))), str(body.get("symbol") or "")
    circuit = _circuit_named(saved, tag)
    if new and new not in {s["id"] for s in symbols()}:
        raise Invalid({"symbol": "it is not in the symbol library"})
    history.snapshot(d, bid, "symbol", f"Changed the symbol of {tag}, place {int(index) + 1}: {body.get('had') or '?'} -> {new or 'the standard one'}")
    circuit["symbols"] = _swapped(dict(circuit.get("symbols") or {}), index, str(body.get("had") or ""), new)
    _persist(d, bid, saved)
    return {"board_id": bid, "circuit": tag, "symbols": circuit["symbols"]}
