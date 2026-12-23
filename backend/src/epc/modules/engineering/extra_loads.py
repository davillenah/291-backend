"""The loads the engineering adds (from the drawing of a board, for example): they are not in the load list, which is what the client asked for, but they are loads of the project like the others: they go through the
analysis (group and topology), the circuit list, the calculation and the memos. They are plain text a git follows (`workspace/02-engineering/electrical/engineering-loads.csv`), each with the board it hangs from, the
group and topology it was given and what it was added for."""
import re
from pathlib import Path
from typing import Dict, List

from epc.core import csvtable, folders

HEADER = ["tag", "description", "load", "unit", "system", "length", "board", "group", "topology", "reason"]
PREFIX = "E"                                              # E-01, E-02...: never the letter of a load of the list nor the C of the circuits
MAX_ROWS = 500


def file_of(d: Path) -> Path:
    return folders.workspace(d) / "02-engineering" / "electrical" / "engineering-loads.csv"


def read(d: Path) -> List[Dict[str, str]]:
    """The loads the engineering added, as they were saved."""
    f = file_of(d)
    return [{"length": "0", "group": "", "topology": "", "reason": "", **x} for x in csvtable.parse(f.read_text(encoding="utf-8"))] if f.is_file() else []


def next_tags(d: Path, count: int) -> List[str]:
    """The next free tags (E-01...): they go on from the highest one, so one that was given up is not given again."""
    top = max([int(m.group(1)) for x in read(d) for m in [re.fullmatch(PREFIX + r"-(\d+)", x["tag"])] if m] or [0])
    return [f"{PREFIX}-{top + i + 1:02d}" for i in range(count)]


def append(d: Path, rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Add loads (each with the keys of the header; a missing one is empty)."""
    allrows = read(d) + [{k: str(r.get(k, "")) for k in HEADER} for r in rows]
    f = file_of(d)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(csvtable.dump(HEADER, [[r.get(k, "") for k in HEADER] for r in allrows[:MAX_ROWS]]), encoding="utf-8", newline="\n")
    return read(d)
