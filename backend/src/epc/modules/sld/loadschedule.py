"""The load schedule of the project: every circuit of every board with the load it carries, its phases and the current and apparent power that come out of the calculation, and a total per board made of the
circuits that carry loads (a feeder of a group is not added: its loads are). Made from the calculation of the boards (single source)."""
from math import sqrt
from pathlib import Path
from typing import Dict, List

from epc.modules.engineering import public as engineering
from epc.modules.sld import lengths, repository, results

HEADER = engineering.load_schedule_header()


def _g(x) -> str:
    return "" if x is None else f"{x:g}" if isinstance(x, (int, float)) else str(x)


def apparent_kva(ib_a, voltage_v, phases: str):
    """The apparent power of a circuit from its design current: three-phase √3·U·I, single-phase phase voltage·I (None when a datum is missing)."""
    if not ib_a or not voltage_v:
        return None
    return (sqrt(3) * voltage_v * ib_a if phases == "3F" else voltage_v / sqrt(3) * ib_a) / 1000.0


def _row(name: str, volts, r: dict, c: dict, feeder: bool) -> dict:
    """One circuit: the calculation of it (`r`), its data with the length it uses (`c`) and whether it is the feeder of a group."""
    kva = apparent_kva(r.get("Ib"), volts, c.get("phase", "3F"))
    return {"board": name, "circuit": r["tag"], "parent": c.get("parent_tag") or "", "description": r.get("description") or r["tag"], "load": _g(c.get("load")), "unit": c.get("unit") or "",
            "phases": c.get("phase") or "", "voltage_v": _g(volts), "ib_a": _g(r.get("Ib")), "in_a": _g(r.get("In")), "kva": "" if kva is None else f"{kva:.2f}", "_feeder": feeder, "_kva": kva or 0.0}


def _board_rows(d: Path, bid: str) -> List[dict]:
    saved = repository.load_input(d, bid) or {}
    board = saved.get("board") or {}
    name, volts = board.get("name") or bid, board.get("voltage_v")
    used = {c["tag"]: c for c in lengths.apply(d, saved).get("circuits", [])}
    parents = {c.get("parent_tag") for c in used.values() if c.get("parent_tag")}
    return [_row(name, volts, r, used.get(r["tag"], {}), r["tag"] in parents) for r in results.calculation(d, bid)["rows"]]


def _with_totals(rows: List[dict]) -> List[dict]:
    """The rows of a board followed by its total row: the apparent power of the circuits that are not feeders of a group."""
    if not rows:
        return rows
    total = sum(r["_kva"] for r in rows if not r["_feeder"])
    return rows + [{"board": rows[0]["board"], "circuit": "TOTAL", "description": "", "kva": f"{total:.2f}"}]


def collect(d: Path) -> List[dict]:
    """Every circuit of the project with its load, board by board, each board closed with its total."""
    return [row for bid in repository.board_ids(d) for row in _with_totals(_board_rows(d, bid))]


def publish(d: Path) -> bool:
    """Write the load schedule from the calculation of the boards; False when no requirement asked for it."""
    return engineering.publish_generated(d, "load_schedule", engineering.load_schedule_text(collect(d)))
