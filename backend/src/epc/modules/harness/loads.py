"""The load list of the project in the inputs of the low-voltage harness (load-schedule, board-incomers, feeder-sizing).

What the list says is written; what it does not say (power factor, utilization, phases, method of installation...) stays as the engineer left it there, or empty: nothing is assumed.
A load whose active power does not follow from what was typed (amperes, kVA without a power factor, HP of the shaft) is left without power, to be completed.
"""
import copy
from pathlib import Path
from typing import Dict, List, Optional

from epc.core import folders
from epc.core.fsutil import read_json, write_json

KIND = {"lighting": "lighting", "receptacles": "sockets", "hvac_power": "hvac", "power": "motor", "instrumentation": "other", "general": "other"}
SYSTEM = {"lighting": "lighting", "sockets": "receptacles", "hvac": "hvac_power", "motor": "power", "power": "power", "other": "general"}
WATTS = {"W": 1, "kW": 1e3, "MW": 1e6}
VOLT_AMPERES = {"VA": 1, "kVA": 1e3, "MVA": 1e6}
STATE = "harness-loads.json"              # which boards and loads came from the list, and the empty rows of the harness to make new ones from
FILES = {"schedule": "load-schedule", "incomers": "board-incomers", "feeders": "feeder-sizing"}


def _file(folder: Path, name: str) -> Path:
    return folder / "inputs" / f"{FILES[name]}.json"


def _empty(value):
    """The same shape with nothing filled in."""
    if isinstance(value, dict):
        return {k: _empty(v) for k, v in value.items()}
    return [] if isinstance(value, list) else None


def power_w(load, unit: str, power_factor: Optional[float]) -> Optional[float]:
    try:
        value = float(str(load).replace(",", "."))
    except ValueError:
        return None
    if unit in WATTS:
        return round(value * WATTS[unit], 3)
    if unit in VOLT_AMPERES and power_factor:
        return round(value * VOLT_AMPERES[unit] * power_factor, 3)
    return None


def _number(text) -> Optional[float]:
    try:
        return float(str(text).replace(",", ".")) or None
    except ValueError:
        return None


def _circuit(row: dict, old: Optional[dict], blank: dict) -> dict:
    c = copy.deepcopy(old or blank)
    kind = c.get("kind") if SYSTEM.get(c.get("kind")) == row["system"] else KIND[row["system"]]       # a choice the engineer refined there is kept
    return {**c, "id": row["tag"], "description": row["description"], "kind": kind, "power_w": power_w(row["load"], row["unit"], c.get("power_factor"))}


def _keep(items: List[dict], key: str, mine: set, now: set) -> List[dict]:
    """The rows of the harness the list never had (the empty ones and those taken out of the list go)."""
    return [x for x in items if x.get(key) and x[key] not in mine and x[key] not in now]


def _boards(schedule: dict, boards: List[dict], rows: List[dict], state: dict) -> List[dict]:
    blank = state["blank"]["board"]
    old = {b["id"]: b for b in schedule.get("boards", []) if b.get("id")}
    circuits = {c["id"]: c for b in old.values() for c in b.get("circuits", []) if c.get("id")}
    tags = {r["tag"] for r in rows}
    out = []
    for b in boards:
        was = old.get(b["name"]) or {**copy.deepcopy(blank), "circuits": []}
        mine = [_circuit(r, circuits.get(r["tag"]), state["blank"]["circuit"]) for r in rows if r["board"] == b["name"]]
        out.append({**was, "id": b["name"], "name": was.get("name") or b["name"], "circuits": mine + _keep(was["circuits"], "id", set(state["loads"]), tags)})
    return out + _keep(list(old.values()), "id", set(state["boards"]), {b["name"] for b in boards})


def _incomers(data: dict, boards: List[dict], state: dict) -> List[dict]:
    names = {b["name"] for b in boards}
    old = {x["circuit"]: x for x in data.get("incomers", []) if x.get("circuit")}
    out = []
    for b in boards:
        x = {**copy.deepcopy(old.get(b["name"]) or state["blank"]["incomer"]), "circuit": b["name"]}
        if b.get("fed_from"):
            x["fed_from"] = b["fed_from"] if b["fed_from"] in names else ""           # for the harness, empty is the origin of the installation: a source outside the list
        out.append(x)
    return out + _keep(list(old.values()), "circuit", set(state["boards"]), names)


def _feeders(data: dict, rows: List[dict], state: dict) -> List[dict]:
    old = {x["circuit"]: x for x in data.get("feeders", []) if x.get("circuit")}
    out = []
    for r in rows:
        length = _number(r.get("length"))
        if r["tag"] not in old and length is None:
            continue                                                   # nothing to say of it: an empty row would only stop the calculation
        x = {**copy.deepcopy(old.get(r["tag"]) or state["blank"]["feeder"]), "circuit": r["tag"]}
        out.append(x if length in (None, x.get("length_m")) else {**x, "length_m": length})
    out += _keep(list(old.values()), "circuit", set(state["loads"]), {r["tag"] for r in rows})
    place = {tag: i for i, tag in enumerate(old)}
    return sorted(out, key=lambda x: place.get(x["circuit"], len(place)))                       # the order the engineer gave them; the new ones at the end


def _first(items: Optional[list]) -> dict:
    return (items or [{}])[0]


def _state(d: Path, data: Dict[str, dict]) -> dict:
    stored = read_json(folders.home(d) / STATE, None)
    if stored:
        return stored
    board = _first(data["schedule"].get("boards"))
    return {"boards": [], "loads": [], "blank": {"board": {**_empty(board), "circuits": []}, "circuit": _empty(_first(board.get("circuits"))),
                                                 "incomer": _empty(_first(data["incomers"].get("incomers"))), "feeder": _empty(_first(data["feeders"].get("feeders")))}}


def write(d: Path, folder: Path, boards: List[dict], rows: List[dict]) -> dict:
    """Put the list in the inputs of the harness. Returns the loads that still need their active power."""
    data = {k: read_json(_file(folder, k), {}) or {} for k in FILES}
    state = _state(d, data)
    used = {r["board"] for r in rows}
    boards = [b for b in boards if b["status"] == "new" or b["name"] in used]           # an existing board that only feeds the others is their source
    data["schedule"]["boards"] = _boards(data["schedule"], boards, rows, state)
    data["incomers"]["incomers"] = _incomers(data["incomers"], boards, state)
    data["feeders"]["feeders"] = _feeders(data["feeders"], rows, state)
    for k, content in data.items():
        write_json(_file(folder, k), content)
    write_json(folders.home(d) / STATE, {**state, "boards": [b["name"] for b in boards], "loads": [r["tag"] for r in rows]})
    return {"without_power": [c["id"] for b in data["schedule"]["boards"] for c in b["circuits"] if c.get("power_w") is None]}


def read(folder: Path) -> dict:
    """{boards, rows}: what the harness already has, as a load list of the platform."""
    schedule = read_json(_file(folder, "schedule"), {}) or {}
    source = {x.get("circuit"): x.get("fed_from") for x in (read_json(_file(folder, "incomers"), {}) or {}).get("incomers", [])}
    length = {x.get("circuit"): x.get("length_m") for x in (read_json(_file(folder, "feeders"), {}) or {}).get("feeders", [])}
    boards = [b for b in schedule.get("boards", []) if b.get("id")]
    rows = [{"tag": c["id"], "description": c.get("description") or "", "load": "" if c.get("power_w") is None else f"{c['power_w']:g}" if c["power_w"] < 1e6 else str(c["power_w"]), "unit": "W",
             "system": SYSTEM.get(c.get("kind"), "general"), "length": str(length.get(c["id"]) or 0), "board": b["id"]} for b in boards for c in b.get("circuits", []) if c.get("id")]
    return {"boards": [{"name": b["id"], "status": "new", **({"fed_from": source[b["id"]]} if source.get(b["id"]) else {})} for b in boards], "rows": rows}
