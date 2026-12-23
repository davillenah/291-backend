"""The calculation, the memo and the summary of each board make themselves. Nobody asks for them: this runs when the conditions are met (the load analysis, the board list and the circuit list are ready) and runs again
when something changes (a board is saved, the chain is run, a screen with memos is opened); a board whose calculation or memo is behind its data is made again, one board after the other, in the background."""
import logging
import threading
from pathlib import Path
from typing import Dict, List, Set

from epc.core.errors import Conflict, Invalid
from epc.modules.engineering import public as engineering
from epc.modules.sld import boards, jobs, results

CONDITIONS = ("load_analysis", "board_list", "circuit_list")          # the documents that have to be ready (and registered) before the memos make themselves
log = logging.getLogger(__name__)
_BUSY: Set[str] = set()
_AGAIN: Set[str] = set()
_GUARD = threading.Lock()


def busy(d: Path) -> bool:
    """Whether the boards of the project are being made now."""
    with _GUARD:
        return str(d.resolve()) in _BUSY


def conditions(d: Path) -> bool:
    """Whether all the information is there: the analysis, the board list and the circuit list are registered and ready."""
    return engineering.documents_ready(d, CONDITIONS)


def pending(d: Path) -> List[str]:
    """The boards that have circuits and whose calculation is missing or whose memo is behind its data (and are not being generated now)."""
    out = []
    for b in boards.boards(d):
        if b["circuits"] == 0 or b["state"] == "running":
            continue
        if not results.calculation(d, b["id"])["rows"] or not results.memo(d, b["id"])["available"] or results.memo(d, b["id"])["stale"]:
            out.append(b["id"])
    return out


def run(d: Path) -> int:
    """Make what is pending, board by board; returns how many boards were made. A board whose data do not allow it yet (or that is being generated) is left for the next time."""
    made = 0
    for bid in pending(d):
        try:
            if jobs.generate(d, wait=True, diagrams="none", bid=bid).get("state") == "done":
                made += 1
        except (Conflict, Invalid):
            continue
    return made


def _loop(d: Path, key: str) -> None:
    try:
        while True:
            run(d)
            with _GUARD:
                if key not in _AGAIN:
                    _BUSY.discard(key)
                    return
                _AGAIN.discard(key)                                      # something changed while it was making: look again
    except Exception:                                                    # noqa: BLE001 - the status of each board tells what failed; the next change tries again
        log.exception("the memos of %s were not made", d.name)
        with _GUARD:
            _BUSY.discard(key)


def schedule(d: Path, wait: bool = False) -> Dict[str, object]:
    """Start (in the background) what the conditions allow; {"conditions": bool, "pending": [board ids], "started": bool}."""
    ok = conditions(d)
    todo = pending(d) if ok else []
    key = str(d.resolve())
    started = False
    if ok and todo:
        with _GUARD:
            if key in _BUSY:
                _AGAIN.add(key)
            else:
                _BUSY.add(key)
                started = True
        if started:
            worker = threading.Thread(target=_loop, args=(d, key), daemon=True)
            worker.start()
            if wait:
                worker.join()
    return {"conditions": ok, "pending": todo, "started": started}
