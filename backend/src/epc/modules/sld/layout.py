"""The positions of a single-line diagram that were moved by hand: the set up or down and sideways, and each circuit that hangs from the bar sideways (millimetres of the sheet). They are saved in the data of
the board (a text a git follows), they do not change what is calculated (the memo does not go stale) and the generator draws the circuits where they were left."""
from pathlib import Path
from typing import Dict, List

from epc.core.errors import Invalid, NotFound
from epc.modules.sld import history, repository
from epc.modules.sld.boards import _resolve

LIMIT_ALL, LIMIT_CIRCUIT = 400.0, 600.0                 # how far (mm) the set or a circuit may be moved


def _number(v, limit: float, where: str, errors: Dict[str, str]) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        errors[where] = "a number (mm)"
        return 0.0
    if abs(x) > limit:
        errors[where] = f"at most {limit:g} mm either way"
    return round(x, 2)


def roots(saved: dict) -> List[str]:
    """The circuits that hang from the bar (the ones that can be moved sideways)."""
    return [c["tag"] for c in saved.get("circuits", []) if not (c.get("parent_tag") or "").strip()]


def view(d: Path, bid: str = "") -> dict:
    """{all: [dx, dy], circuits: {tag: [dx, 0]}, movable: [tags]} of a board."""
    bid = _resolve(d, bid)
    saved = repository.load_input(d, bid) if bid else None
    if not saved:
        raise NotFound("board not found")
    own = saved.get("layout") or {}
    return {"all": list(own.get("all") or [0, 0]), "circuits": dict(own.get("circuits") or {}), "movable": roots(saved)}


def _circuits(raw: dict, movable: set, errors: Dict[str, str]) -> Dict[str, list]:
    """The circuits moved sideways, as [dx, 0] (what is zero is not kept)."""
    out: Dict[str, list] = {}
    for tag, v in (raw or {}).items():
        if tag not in movable:
            errors[f"circuits.{tag}"] = "only the circuits that hang from the bar can be moved"
            continue
        dx = _number(v[0] if isinstance(v, list) and v else v, LIMIT_CIRCUIT, f"circuits.{tag}", errors)
        if dx:
            out[tag] = [dx, 0]
    return out


def _record(d: Path, bid: str, saved: dict, both: list, circuits: dict) -> None:
    """A move that changes where something is goes into the history (what was there is kept to undo it)."""
    before = saved.get("layout") or {}
    if {"all": both, "circuits": circuits} == {"all": list(before.get("all") or [0, 0]), "circuits": dict(before.get("circuits") or {})}:
        return
    moved = ", ".join(f"{t} {v[0]:+g} mm" for t, v in circuits.items()) or "no circuit"
    history.snapshot(d, bid, "layout", f"Moved the drawing: {moved}; the set {both[0]:+g}, {both[1]:+g} mm")


def save(d: Path, body: dict, bid: str = "") -> dict:
    """Keep the positions the person left (what is zero is not kept); it stops with what is wrong."""
    bid = _resolve(d, bid)
    saved = repository.load_input(d, bid) if bid else None
    if not saved:
        raise NotFound("board not found")
    errors: Dict[str, str] = {}
    raw = body.get("all") or [0, 0]
    both = [_number(raw[i] if len(raw) > i else 0, LIMIT_ALL, f"all.{i}", errors) for i in (0, 1)]
    circuits = _circuits(body.get("circuits"), set(roots(saved)), errors)
    if errors:
        raise Invalid(errors)
    _record(d, bid, saved, both, circuits)
    repository.save_input(d, bid, {**{k: v for k, v in saved.items() if k != "schema_version"}, "layout": {"all": both, "circuits": circuits}})
    return view(d, bid)
