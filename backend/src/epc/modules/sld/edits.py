"""What is done from the drawing of a board: add a circuit of the standardized ones (a group behind a differential and its breakers, a motor...), and change a symbol of the chain of a circuit for another of the
library. They change the data of the board; the calculation, the memo and the diagrams are drawn again afterwards (`jobs.generate(..., refresh=True)`), based on the load, the cable and the rest of each circuit."""
import json
import re
from pathlib import Path
from typing import Dict, List

from epc.core.errors import Invalid, NotFound
from epc.modules.sld import repository
from epc.modules.sld.boards import _resolve, save
from epc.modules.sld.models import Circuit, SldIn

STRUCTURAL = ("lv_cable_arrow_in", "lv_cable_arrow_out", "lv_cable_run", "lv_busbar_node", "lv_earth_pe", "lv_earth_bar")          # the ones the diagram itself draws: not devices to choose

# The standardized circuits: `parent` (a circuit that carries the ones under it; the standard solutions put a differential on it) and `child` (what is repeated `count` times).
TYPICALS = {
    "group-differential": {"name": {"es": "Grupo: 1 diferencial + termomagnéticas", "en": "Group: 1 differential + circuit breakers"}, "count": 10, "max": 40,
                           "parent": {"description": {"es": "Grupo con diferencial", "en": "Group with differential"}, "phase": "3F", "kind": "auto", "topology": "single"},
                           "child": {"description": {"es": "Circuito", "en": "Circuit"}, "phase": "1F", "kind": "mcb", "topology": "single", "load": 2.2, "unit": "kW", "length_m": 15}},
    "motor-dol": {"name": {"es": "Motor con arranque directo y relé térmico", "en": "Motor, direct on line with overload relay"}, "count": 1, "max": 1,
                  "child": {"description": {"es": "Motor", "en": "Motor"}, "phase": "3F", "kind": "auto", "topology": "dol_ol", "load": 7.5, "unit": "kW", "length_m": 30}},
    "single-mcb": {"name": {"es": "Circuito monofásico con termomagnética", "en": "Single-phase circuit with a circuit breaker"}, "count": 1, "max": 40,
                   "child": {"description": {"es": "Circuito", "en": "Circuit"}, "phase": "1F", "kind": "mcb", "topology": "single", "load": 2.2, "unit": "kW", "length_m": 15}},
}


def listing() -> List[dict]:
    """The standardized circuits that can be added: {id, name {es, en}, count, max, load, unit, length_m, group}."""
    return [{"id": k, "name": v["name"], "count": v["count"], "max": v["max"], "load": v["child"]["load"], "unit": v["child"]["unit"], "length_m": v["child"]["length_m"], "group": "parent" in v}
            for k, v in TYPICALS.items()]


def symbols() -> List[dict]:
    """The devices of the symbol library that can replace one of a chain: {id, name_es, name_en, tags}."""
    from epc_symbols import library_dir
    catalog = json.loads((library_dir("sld-lv-symbol") / "_catalog.json").read_text(encoding="utf-8-sig"))["symbols"]
    return [{"id": s["id"], "name_es": s.get("name_es", s["id"]), "name_en": s.get("name_en", s["id"]), "tags": s.get("tags", [])} for s in catalog if s["id"] not in STRUCTURAL]


def _next_number(tags: List[str]) -> int:
    return max([int(m.group(1)) for t in tags for m in [re.fullmatch(r"C(\d+)", t)] if m] or [0]) + 1


def _make(spec: dict, lang: str, tag: str, parent: str, text: str, **over) -> dict:
    return Circuit(**{**{k: v for k, v in spec.items() if k != "description"}, "tag": tag, "parent_tag": parent, "description": text, **over}).model_dump()


def _board(d: Path, bid: str):
    bid = _resolve(d, bid)
    saved = repository.load_input(d, bid) if bid else None
    if not saved:
        raise NotFound("board not found")
    return bid, saved


def _kind(body: dict) -> dict:
    kind = TYPICALS.get(str(body.get("id", "")))
    if not kind:
        raise Invalid({"id": "one of " + ", ".join(TYPICALS)})
    return kind


def _count(kind: dict, body: dict) -> int:
    count = int(body.get("count") or kind["count"])
    if not 1 <= count <= kind["max"]:
        raise Invalid({"count": f"between 1 and {kind['max']}"})
    return count


def _new_circuits(kind: dict, body: dict, tags: List[str]) -> List[dict]:
    """The circuits a standardized one is made of, numbered on from the highest C number the board has: the parent that carries the others (when it has one) and the circuits repeated `count` times."""
    count, lang = _count(kind, body), "en" if body.get("lang") == "en" else "es"
    child = {**kind["child"], **{k: body[k] for k in ("load", "unit", "length_m") if body.get(k) not in (None, "")}}
    text = str(body.get("description") or "").strip() or kind["child"]["description"][lang]
    n = _next_number(tags)
    if "parent" in kind:
        top = f"C{n:02d}"
        return [_make({**kind["parent"], "load": None}, lang, top, "", kind["parent"]["description"][lang])] + [_make(child, lang, f"{top}-{i:02d}", top, f"{text} {i}") for i in range(1, count + 1)]
    return [_make(child, lang, f"C{n + i:02d}", "", text if count == 1 else f"{text} {i + 1}") for i in range(count)]


def _persist(d: Path, bid: str, saved: dict) -> None:
    """Save the board as it is now (what the screen of data saves); the calculation is made by whoever asked, once, afterwards."""
    save(d, SldIn(**{k: v for k, v in saved.items() if k in ("board", "circuits", "feeders", "titleblock")}), bid, notify=False)


def add_typical(d: Path, body: dict, bid: str = "") -> dict:
    """Add a standardized circuit to the board (with the number of circuits, the load and the length asked for). {added: [tags]}."""
    kind = _kind(body)
    bid, saved = _board(d, bid)
    added = _new_circuits(kind, body, [c["tag"] for c in saved["circuits"]])
    saved["circuits"] += added
    _persist(d, bid, saved)
    return {"board_id": bid, "added": [c["tag"] for c in added]}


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


def change_symbol(d: Path, body: dict, bid: str = "") -> dict:
    """Change the symbol of a device of the chain of a circuit (`index` is its place in the chain and `had` the symbol the drawing shows there); an empty `symbol` gives the standard one back."""
    bid, saved = _board(d, bid)
    tag, index, new = str(body.get("circuit", "")), str(int(body.get("index", 0))), str(body.get("symbol") or "")
    circuit = _circuit_named(saved, tag)
    if new and new not in {s["id"] for s in symbols()}:
        raise Invalid({"symbol": "it is not in the symbol library"})
    circuit["symbols"] = _swapped(dict(circuit.get("symbols") or {}), index, str(body.get("had") or ""), new)
    _persist(d, bid, saved)
    return {"board_id": bid, "circuit": tag, "symbols": circuit["symbols"]}
