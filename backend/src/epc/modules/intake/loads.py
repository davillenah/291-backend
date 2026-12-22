"""The load list of the electrical discipline: an input data of the project, written before any design (what each load asks for and what kind of load it is). It is kept as plain text a git can follow
(`workspace/01-input/loads.csv`) and is what the analysis of loads starts from."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.core import csvtable, folders
from epc.core.errors import Invalid
from epc.modules.harness import public as harness

UNITS = ("A", "W", "kW", "MW", "VA", "kVA", "MVA", "HP")
SYSTEMS = ("lighting", "receptacles", "hvac_power", "power", "instrumentation", "general")          # lighting, sockets, HVAC, motors, sensors and the rest
TAG_PREFIX = {"lighting": "L", "receptacles": "G", "hvac_power": "H", "power": "M", "instrumentation": "S", "general": "O"}          # circuits are the C ones: a load never takes that letter
HEADER = ["tag", "description", "load", "unit", "system", "length", "board"]          # length: the distance in metres from the board to the load; board: the name of the board it hangs from
BOARD_HEADER = ["name", "status"]          # and `fed_from`, when a board says where it is fed from: another board of the list, or a source outside it
BOARD_STATUS = ("new", "existing")                      # a board the project makes or one that is already there
DEFAULT_BOARD = "TGBT"          # the board of a load list that never said any
MAX_BOARDS, MAX_BOARD_NAME = 40, 60
MAX_ROWS, MAX_DESCRIPTION = 500, 120


def _file(d: Path) -> Path:
    return folders.workspace(d) / "01-input" / "loads.csv"


def _boards_file(d: Path) -> Path:
    return folders.workspace(d) / "01-input" / "boards.csv"


def boards(d: Path) -> List[Dict[str, str]]:
    """The boards the project declared when the load list was written: [{name, status}] (status: new or existing); none when it never said."""
    f = _boards_file(d)
    if not f.is_file():
        return _in_harness(d)["boards"]
    return [{"name": x["name"], "status": x.get("status") or "new", **({"fed_from": x["fed_from"]} if x.get("fed_from") else {})} for x in csvtable.parse(f.read_text(encoding="utf-8")) if x.get("name")]


def _in_harness(d: Path) -> dict:
    """What the low-voltage harness already has, for a project whose list was never written here."""
    folder = None if _file(d).is_file() else harness.low_voltage_folder(d)
    return harness.read_loads(folder) if folder else {"boards": [], "rows": []}


def feed_harness(d: Path, folder: Path) -> Optional[dict]:
    """The list in the inputs of the low-voltage harness (nothing when the project has no list: what is there was written there)."""
    return harness.write_loads(d, folder, declared_boards(d), read(d)) if _file(d).is_file() else None


harness.register_feed("low-voltage", feed_harness)


def declare_board(d: Path, name: str, status: str = "new") -> None:
    """Declare a board (when the project does not have it declared yet): a board the engineering works on takes part in the load list like the ones of the client."""
    current = declared_boards(d)
    if name.strip() and name.strip().lower() not in {b["name"].lower() for b in current}:
        _write_boards(d, current + [{"name": name.strip(), "status": status}])


def declared_boards(d: Path) -> List[Dict[str, str]]:
    """The boards the loads hang from: the ones declared or, when none was, the board by default."""
    return boards(d) or [{"name": DEFAULT_BOARD, "status": "new"}]


def read(d: Path) -> List[Dict[str, str]]:
    """The loads as they were saved: [{tag, description, load, unit, system, length, board}]; a load that names no board hangs from the first one."""
    f = _file(d)
    if not f.is_file():
        return _in_harness(d)["rows"]
    first = declared_boards(d)[0]["name"]
    return [{"length": "0", **x, "board": x.get("board") or first} for x in csvtable.parse(f.read_text(encoding="utf-8"))]


def _number(text) -> float:
    try:
        return float(str(text).replace(",", "."))
    except ValueError:
        return 0.0


def _length_ok(value) -> bool:
    try:
        return float(str(0 if value in (None, "") else value).replace(",", ".")) >= 0
    except ValueError:
        return False


def _errors(i: int, x: dict) -> Dict[str, str]:
    checks = (("description", 0 < len(str(x.get("description", "")).strip()) <= MAX_DESCRIPTION, f"required, up to {MAX_DESCRIPTION} characters"),
              ("load", _number(x.get("load", "")) > 0, "a number > 0"), ("unit", x.get("unit") in UNITS, "one of " + ", ".join(UNITS)),
              ("system", x.get("system") in SYSTEMS, "one of " + ", ".join(SYSTEMS)),
              ("length", _length_ok(x.get("length")), "a number >= 0 (metres)"))
    return {f"row:{i + 1}.{k}": message for k, ok, message in checks if not ok}


def _last(used: set, prefix: str) -> int:
    """The highest number a tag of a kind has (L-07: 7): the next one goes on from it, so a tag that was given up is never given again."""
    return max((int(t[len(prefix) + 1:]) for t in used if t.startswith(prefix + "-") and t[len(prefix) + 1:].isdigit()), default=0)


def _next_tag(prefix: str, used: set, count: Dict[str, int]) -> str:
    """The next free tag of a kind (L-01, L-02...)."""
    count[prefix] = max(count.get(prefix, 0), _last(used, prefix)) + 1
    tag = f"{prefix}-{count[prefix]:02d}"
    used.add(tag)
    return tag


def _tagged(rows: List[dict]) -> List[dict]:
    """Every load with a tag: the one it has, or the next of its kind (L-01, M-02...)."""
    used, count = {str(x.get("tag", "")).strip() for x in rows} - {""}, {}
    return [{**x, "tag": str(x.get("tag", "")).strip() or _next_tag(TAG_PREFIX[x["system"]], used, count)} for x in rows]


def _supply_errors(rows: List[dict], names: List[str]) -> Dict[str, str]:
    """A board cannot be fed, directly or through others, from itself."""
    source = {n: str(b.get("fed_from") or "").strip() for n, b in zip(names, rows)}
    errors = {}
    for i, n in enumerate(names):
        seen, at = set(), n
        while at in source and at not in seen:
            seen.add(at)
            at = source[at]
        if at in seen:
            errors[f"board:{i + 1}.fed_from"] = "it ends up fed from itself"
        elif len(source[n]) > MAX_BOARD_NAME:
            errors[f"board:{i + 1}.fed_from"] = f"up to {MAX_BOARD_NAME} characters"
    return errors


def _board_errors(rows: List[dict]) -> Dict[str, str]:
    errors: Dict[str, str] = {}
    names = [str(b.get("name", "")).strip() for b in rows]
    for i, b in enumerate(rows):
        if not 0 < len(names[i]) <= MAX_BOARD_NAME:
            errors[f"board:{i + 1}.name"] = f"required, up to {MAX_BOARD_NAME} characters"
        if b.get("status") not in BOARD_STATUS:
            errors[f"board:{i + 1}.status"] = "one of " + ", ".join(BOARD_STATUS)
    errors.update(_supply_errors(rows, names))
    if len({n.lower() for n in names}) != len(names):
        errors["boards"] = "a board name is repeated"
    if len(rows) > MAX_BOARDS:
        errors["boards"] = f"at most {MAX_BOARDS}"
    return errors


def _write_boards(d: Path, rows: List[dict]) -> None:
    f = _boards_file(d)
    f.parent.mkdir(parents=True, exist_ok=True)
    fed = any(b.get("fed_from") for b in rows)
    lines = [[str(b["name"]).strip(), b["status"]] + ([str(b.get("fed_from") or "").strip()] if fed else []) for b in rows]
    f.write_text(csvtable.dump(BOARD_HEADER + ["fed_from"] * fed, lines), encoding="utf-8", newline="\n")


def _with_boards(rows: List[dict], names: List[str], errors: Dict[str, str]) -> List[dict]:
    """Every load with the name of the board it hangs from, as the boards were declared (a load that names none hangs from the first one)."""
    by_lower = {n.lower(): n for n in names}
    out = []
    for i, x in enumerate(rows):
        name = by_lower.get(str(x.get("board") or names[0]).strip().lower())
        if name is None:
            errors[f"row:{i + 1}.board"] = "one of the boards of the list"
        out.append({**x, "board": name or ""})
    return out


def _names(d: Path, declared: Optional[List[dict]], errors: Dict[str, str]) -> List[str]:
    """The names of the boards the loads may hang from: the ones being declared (when they are fine) or the ones already declared."""
    if declared is not None and not errors:
        return [str(b["name"]).strip() for b in declared]
    return [b["name"] for b in declared_boards(d)]


def _row_errors(rows: List[dict]) -> Dict[str, str]:
    errors: Dict[str, str] = {}
    for i, x in enumerate(rows):
        errors.update(_errors(i, x))
    return errors


def _checked(d: Path, rows: List[dict], declared: Optional[List[dict]]) -> List[dict]:
    """The loads ready to be written (each with its tag and its board), or `Invalid` with what is wrong in the boards or in each row."""
    errors = _board_errors(declared) if declared is not None else {}
    names = _names(d, declared, errors)
    errors.update(_row_errors(rows))
    tagged = [] if errors else _tagged(_with_boards(rows, names, errors))
    if len({x["tag"].lower() for x in tagged}) != len(tagged):
        errors["rows"] = "a tag is repeated"
    if errors:
        raise Invalid(errors)
    return tagged


def _line(x: dict) -> List[str]:
    return [x["tag"], str(x["description"]).strip(), str(x["load"]).replace(",", "."), x["unit"], x["system"], str(x.get("length") or 0).replace(",", "."), x["board"]]


def save(d: Path, rows: List[dict], declared: Optional[List[dict]] = None) -> List[Dict[str, str]]:
    """Save the whole list (what the screen sends) and, when it says so, the boards it hangs from (new or existing, and their names); it stops with what is wrong in each row."""
    if len(rows) > MAX_ROWS:
        raise Invalid({"rows": f"at most {MAX_ROWS}"})
    tagged = _checked(d, rows, declared)
    if declared is not None:
        _write_boards(d, declared)
    f = _file(d)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(csvtable.dump(HEADER, [_line(x) for x in tagged]), encoding="utf-8", newline="\n")
    folder = harness.low_voltage_folder(d)
    if folder:
        feed_harness(d, folder)
    return read(d)
