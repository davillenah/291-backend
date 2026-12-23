"""Files of the SLD feature inside workspace/02-engineering/electrical/<package>/ (src = input, build = scratch, drawings/calc = outputs)."""
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Set

from epc.core import engine, folders
from epc.core.config import settings
from epc.core.fsutil import read_json, write_json
from epc.core.text import slugify
from epc.modules.catalogs import public as catalogs

# Excel column <-> form field names, used to turn the plugin's example workbook into form data
BOARD_ROWS = [("NOMBRE", "name"), ("TENSION_V", "voltage_v"), ("SISTEMA", "system"), ("ICC_KA", "icc_ka"), ("FP_DEFAULT", "fp_default"),
              ("FRECUENCIA_HZ", "frequency_hz"), ("PROYECTO", "project"), ("LONG_ACOMETIDA_m", "feeder_length_m")]
CIRCUIT_COLS = [("TAG", "tag"), ("DESCRIPCION", "description"), ("CARGA", "load"), ("UNIDAD_CARGA", "unit"), ("DESTINO", "destination"), ("PARENT_TAG", "parent_tag"),
                ("TOPOLOGY", "topology"), ("FASE", "phase"), ("LONGITUD_m", "length_m"), ("FP", "fp"), ("RENDIMIENTO", "efficiency"), ("KIND", "kind"),
                ("NOTAS", "notes"), ("CABLE_TIPO", "cable_type"), ("METODO", "method"), ("AISLACION", "insulation"), ("MATERIAL", "material"), ("AGRUP_CIRCUITOS", "grouped")]
PACKAGE = "PQ-01"
DISCIPLINE = "electrical"


def pkg(d: Path) -> Path:
    return folders.workspace(d) / "02-engineering" / DISCIPLINE / PACKAGE


def solutions_digest(d: Path) -> str:
    """A short fingerprint of the document of standard solutions in force for the project: the default one plus the MASTER's, the company's and the project's changes."""
    return catalogs.solutions_digest(d)


def installation() -> Dict[str, List[str]]:
    """What a circuit may say of how and with what it is wired: the methods of installation of the tables (B1, B2, C, E, F, G, D1, D2), the insulations and the conductor materials."""
    from epc_aea90364 import aea_ampacity                                  # the engine owns them (single source)
    return {"methods": list(aea_ampacity.METODOS), "insulations": list(aea_ampacity.AISLACIONES), "materials": list(aea_ampacity.MATERIALES)}


def wiring_defaults(criteria: dict) -> Dict[str, str]:
    """What a circuit that leaves its conductor, insulation or method empty gets: the design criteria of the project (and the method the engine takes with that insulation)."""
    from epc_aea90364 import aea_pipeline                                  # the engine decides it (single source)
    _, _, material, insulation, _ = aea_pipeline.resolver_criterios(criteria)
    return {"material": material, "insulation": insulation, "method": "B2" if insulation == "xlpe" else "B1"}


def route_kinds() -> List[str]:
    from epc_aea90364 import aea_route                                     # the engine owns the kinds of installation (single source)
    return list(aea_route.KINDS)


def route_errors(route: List[dict]) -> Dict[str, str]:
    from epc_aea90364 import aea_route
    return aea_route.validate(route)


def route_total(route: List[dict]) -> float:
    from epc_aea90364 import aea_route
    return aea_route.total_length(route)


def boards_dir(d: Path) -> Path:
    return pkg(d) / "src" / "boards"


def slug(name: str) -> str:
    return slugify(name, 40)


def input_file(d: Path, bid: str) -> Path:
    return boards_dir(d) / bid / "sld-input.json"


def work_dir(d: Path, bid: str) -> Path:
    return pkg(d) / "build" / "sld" / bid


def migrate_legacy(d: Path) -> None:
    """A project from before several boards had one `src/sld-input.json` and one `build/sld`: it becomes the first board, nothing is lost."""
    legacy = pkg(d) / "src" / "sld-input.json"
    if not legacy.is_file():
        return
    data = read_json(legacy, {}) or {}
    bid = slug((data.get("board") or {}).get("name", "")) or "tablero-1"
    target = input_file(d, bid)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(legacy), str(target))
    old, new = pkg(d) / "build" / "sld", work_dir(d, bid)
    new.mkdir(parents=True, exist_ok=True)
    for item in ("input.json", "criteria.json", "status.json", "out"):
        if (old / item).exists():
            shutil.move(str(old / item), str(new / item))


def board_ids(d: Path) -> List[str]:
    migrate_legacy(d)
    root = boards_dir(d)
    return sorted(p.parent.name for p in root.glob("*/sld-input.json")) if root.is_dir() else []


def new_id(d: Path, name: str) -> str:
    base, ids, n = slug(name) or "tablero", set(board_ids(d)), 1
    bid = base
    while bid in ids:
        n += 1
        bid = f"{base}-{n}"
    return bid


def load_input(d: Path, bid: str):
    return read_json(input_file(d, bid), None)


def save_input(d: Path, bid: str, data: dict) -> None:
    write_json(input_file(d, bid), {"schema_version": "1.0", **data})


_RUNNING: Set[str] = set()                    # the boards this process is generating
INTERRUPTED = "the generation was interrupted (the server restarted): generate it again"


def generating(d: Path, bid: str, on: bool) -> None:
    """Say that this process starts (or ends) generating a board."""
    (_RUNNING.add if on else _RUNNING.discard)(f"{d.resolve()}::{bid}")


def seen_status(d: Path, bid: str) -> dict:
    """The status as people see it: a board is being generated until everything that comes from it (the studies too) is made, so "done" means it can be generated again."""
    st = load_status(d, bid)
    return {**st, "state": "running"} if f"{d.resolve()}::{bid}" in _RUNNING else st


def load_status(d: Path, bid: str) -> dict:
    """How the generation of a board is going. One written as running that nobody here is running was cut by a restart: it is said to have failed, so it can be made again."""
    st = read_json(work_dir(d, bid) / "status.json", {"state": "idle", "outputs": [], "log": []})
    if st.get("state") == "running" and f"{d.resolve()}::{bid}" not in _RUNNING:
        return {**st, "state": "failed", "error": INTERRUPTED}
    return st


def save_status(d: Path, bid: str, status: dict) -> None:
    write_json(work_dir(d, bid) / "status.json", status)


def delete_board(d: Path, bid: str) -> None:
    """Removes the board with the files it published (diagrams and calculation); the other boards are not touched."""
    for rel in load_status(d, bid).get("outputs", []):
        (pkg(d) / rel).unlink(missing_ok=True)
    shutil.rmtree(input_file(d, bid).parent, ignore_errors=True)
    shutil.rmtree(work_dir(d, bid), ignore_errors=True)


def run_design(work: Path, name: str, data: dict, criteria: dict, logos: Dict[str, Path], diagrams: str = "sld", catalogs_of: Optional[dict] = None):
    """Criteria-driven calculation + SLD through the engine's `epc_drawing.board_design` (the plugin pipeline, as it runs inside Claude)."""
    work.mkdir(parents=True, exist_ok=True)
    write_json(work / "input.json", data)
    write_json(work / "criteria.json", criteria)
    args = ["--input", work / "input.json", "--criteria", work / "criteria.json", "--out", work, "--name", name, "--diagrams", diagrams]
    for k, p in logos.items():
        args += ["--logo", f"{k}={p}"]
    return engine.run_module("epc_drawing.board_design", args, timeout=900, catalogs=catalogs_of)


def read_summary(work: Path) -> dict:
    return read_json(work / "out" / "summary.json", {}) or {}


def _replaced(rel: str, name: str, previous_name: Optional[str], made: set, now_kinds: set, exact: bool) -> bool:
    """Whether a file of the previous run is replaced by this one: all the ones of the same kind, or (`exact`) only the ones made again."""
    fname = Path(rel).name
    if previous_name != name:
        return True
    if exact:
        return fname in made
    return (fname.startswith(name + "_") and "calc/" in rel) or any(fname.startswith(p) for p in now_kinds)


def publish(d: Path, out: Path, name: str, previous: List[str], previous_name: Optional[str] = None, exact: bool = False) -> List[str]:
    """Copy outputs into the engineering folders (SVG -> drawings/svg, DXF -> drawings/dxf, PDF -> drawings/pdf, calculation JSON -> calc).
    The files of the previous run that this run replaces are removed (an MLD run keeps the SLD files of an earlier run, and vice versa); with `exact` only the files this run made again are replaced
    (a calculation alone keeps the memo and the diagrams of an earlier run: they are stale, not gone)."""
    base = pkg(d)
    prefixes = ("SLD_" + name, "MLD_" + name, name + "_")
    mine = [f for f in sorted(out.iterdir()) if f.name.startswith(prefixes) and f.suffix.lower() in (".svg", ".dxf", ".pdf", ".json", ".md")]
    now_kinds = {p for f in mine for p in prefixes if f.name.startswith(p)}
    made = {f.name for f in mine}
    kept: List[str] = []
    for rel in previous:
        if _replaced(rel, name, previous_name, made, now_kinds, exact):
            (base / rel).unlink(missing_ok=True)
        else:
            kept.append(rel)
    placed: List[str] = []
    for f in mine:
        sub = {".svg": "drawings/svg", ".dxf": "drawings/dxf", ".pdf": "drawings/pdf", ".json": "calc", ".md": "docs"}[f.suffix.lower()]
        if f.suffix.lower() == ".pdf" and f.stem.endswith(("_MC", "_SP")):
            sub = "docs"                                                   # memo and summary: documents, not drawings
        dest = base / sub / f.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, dest)
        placed.append(f"{sub}/{f.name}")
    return kept + placed


def example_data() -> Dict:
    """The plugin's example workbook as input data (a starting point for the form)."""
    import openpyxl
    wb = openpyxl.load_workbook(settings.engine / "sld" / "examples" / "sld" / "input_for_sld_V1.xlsx", data_only=True)
    board = {}
    for row in wb["TABLERO"].iter_rows(values_only=True):
        for col, key in BOARD_ROWS:
            if row and row[0] == col and row[1] is not None:
                board[key] = row[1]
    rows = list(wb["CIRCUITOS"].iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(rows) if r and r[0] == "TAG")
    hdr = [str(h).strip() if h else "" for h in rows[hi]]
    circuits = []
    for r in rows[hi + 1:]:
        if not r or r[0] is None or str(r[0]).lower().startswith(("campo", "fila")):
            continue
        dct = dict(zip(hdr, r))
        circuits.append({key: dct[col] for col, key in CIRCUIT_COLS if dct.get(col) is not None})
    return {"board": board, "circuits": circuits}
