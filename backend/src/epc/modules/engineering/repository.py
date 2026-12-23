"""Reads the engineering workspace of a project: workspace/02-engineering/<discipline>/<package>/{drawings/svg,calc,docs}."""
import csv
import datetime as dt
import json
from pathlib import Path
from typing import Callable, Dict, List

from epc.core import folders

SVG_DIR = ("drawings", "svg")
TEXT_AREAS = ("calc", "docs")
TEXT_EXT = {".md", ".txt", ".csv", ".json", ".xlsx"}
PDF_EXT = ".pdf"                                       # how a PDF is recognised (a document that was issued is opened as it is); the work environment does not list PDFs
LISTED_EXT = TEXT_EXT                                       # what the engineering folder lists as a document: PDFs and DXFs are made when a transmittal is issued, not kept in the work environment
MAX_TEXT_BYTES = 1_000_000
MAX_ROWS, MAX_COLS = 300, 30


def base(d: Path) -> Path:
    return folders.workspace(d) / "02-engineering"


def scan(d: Path) -> List[Dict]:
    root = base(d)
    out: List[Dict] = []
    if not root.is_dir():
        return out
    for f in sorted(root.rglob("*")):
        if not f.is_file() or f.name.startswith(".") or "_discipline" in f.parts:
            continue
        rel = f.relative_to(root)
        parts = rel.parts
        if len(parts) < 4:                                  # <discipline>/<package>/<area>/<file>
            continue
        area = "/".join(parts[2:-1])
        if f.suffix.lower() == ".svg" and tuple(parts[2:4]) == SVG_DIR:
            what = "diagram"
        elif parts[2] in TEXT_AREAS and f.suffix.lower() in LISTED_EXT:
            what = "document"
        else:
            continue
        st = f.stat()
        out.append({"path": rel.as_posix(), "discipline": parts[0], "package": parts[1], "area": area, "name": f.stem, "ext": f.suffix.lower(),
                    "what": what, "size": st.st_size, "modified": dt.datetime.fromtimestamp(st.st_mtime).date().isoformat()})
    return out


def read_text(path: Path) -> str:
    with open(path, "rb") as fh:
        raw = fh.read(MAX_TEXT_BYTES + 1)
    return raw[:MAX_TEXT_BYTES].decode("utf-8-sig", errors="replace")


def too_big(path: Path) -> bool:
    return path.stat().st_size > MAX_TEXT_BYTES


def csv_rows(text: str) -> List[List[str]]:
    rows = list(csv.reader(text.splitlines(), delimiter=";" if text.split("\n", 1)[0].count(";") > text.split("\n", 1)[0].count(",") else ","))
    return [r[:MAX_COLS] for r in rows[:MAX_ROWS]]


def xlsx_sheets(path: Path) -> Dict[str, List[List[str]]]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return {ws.title: [["" if c is None else str(c) for c in row[:MAX_COLS]] for row in ws.iter_rows(max_row=MAX_ROWS, values_only=True)] for ws in wb.worksheets}
    finally:
        wb.close()


# ---- design criteria: the catalog (per jurisdiction and discipline) and what each organization changed of it ----
def load_catalog(path: Path) -> Dict:
    from epc.core.fsutil import read_json
    return read_json(path, {}) or {}


def criteria_file(slug: str) -> Path:
    """<EPC_DATA>/orgs/<organization>/design-criteria.json (the platform team outside any organization keeps its own at the root of <EPC_DATA>)."""
    from epc.core.config import settings
    return settings.data_dir.joinpath(*("orgs", slug) * bool(slug), "design-criteria.json")


def load_criteria(slug: str) -> Dict:
    """{"overrides": {jurisdiction: {discipline: {criterion: {value, source, note, updated}}}}, "history": [...]}"""
    from epc.core.fsutil import read_json
    data = read_json(criteria_file(slug), {}) or {}
    data.setdefault("schema_version", "1.1")
    data.setdefault("overrides", {})
    data.setdefault("history", [])
    return data


def save_criteria(slug: str, data: Dict) -> None:
    from epc.core.fsutil import write_json
    write_json(criteria_file(slug), data)


# ---- sources that can be issued to the client ----
DELIVERABLE_DOC_EXT = (".xlsx", ".docx")

Provider = Callable[[Path], List[Dict]]
_PROVIDERS: List[Provider] = []


def register_issuable(provider: Provider) -> None:
    """Another module offers what it can issue (the sheets of the plans, the lighting studies...): `provider(project_dir)` gives candidates like those of `issuable`. A file of a candidate may be a
    function `make(dst: Path)` instead of a path: the file is made when the transmittal is issued, not before."""
    if provider not in _PROVIDERS:
        _PROVIDERS.append(provider)


def _offered_by_modules(d: Path) -> List[Dict]:
    """What the other modules offer to be issued."""
    return [c for provider in _PROVIDERS for c in provider(d)]


def _memo_pdf(memo_json: Path, builder: str) -> Callable[[Path], None]:
    """The PDF of a board memo or summary, made from its calculation when it is issued."""
    def make(dst: Path) -> None:
        from epc.core import engine
        from epc_aea90364 import board_memo
        engine.render_report_pdf(getattr(board_memo, builder)(json.loads(memo_json.read_text(encoding="utf-8"))), dst)
    return make


def _memo_documents(pkg: Path, disc: str) -> List[Dict]:
    """The memo (MC) and the summary (SP) of each calculated board: their PDF is made at issue time from the calculation that is kept."""
    out = []
    for memo in sorted((pkg / "calc").glob("*_memoria.json")):
        name = memo.name[: -len("_memoria.json")]
        for suffix, builder in (("MC", "memoria_doc"), ("SP", "sintesis_doc")):
            if (pkg / "docs" / f"{name}_{suffix}.md").is_file():
                out.append({"id": f"{disc}/{pkg.name}/docs/{name}_{suffix}.pdf", "name": f"{name}_{suffix}", "discipline": disc, "package": pkg.name, "kind": "document", "files": {"pdf": _memo_pdf(memo, builder)}})
    return out


def issuable(d: Path) -> List[Dict]:
    """Drawings (DXF master + its PDF), documents of the engineering workspace and what the other modules offer, that may become deliverables."""
    root = base(d)
    out: List[Dict] = []
    if not root.is_dir():
        return out
    for pkg in sorted(root.glob("*/*")):
        if not pkg.is_dir() or "_discipline" in pkg.parts or pkg.name.startswith("_"):
            continue
        disc = pkg.parent.name
        for dxf in sorted((pkg / "drawings" / "dxf").glob("*.dxf")):
            files = {"dxf": dxf}
            pdf = pkg / "drawings" / "pdf" / (dxf.stem + ".pdf")
            if pdf.is_file():
                files["pdf"] = pdf
            out.append({"id": f"{disc}/{pkg.name}/drawing/{dxf.stem}", "name": dxf.stem, "discipline": disc, "package": pkg.name, "kind": "drawing", "files": files})
        for area in ("calc", "docs"):
            for f in sorted((pkg / area).glob("*")):
                if f.is_file() and f.suffix.lower() in DELIVERABLE_DOC_EXT:
                    out.append({"id": f"{disc}/{pkg.name}/{area}/{f.stem}{f.suffix.lower()}", "name": f.stem, "discipline": disc, "package": pkg.name,
                                "kind": "document", "files": {f.suffix.lstrip(".").lower(): f}})
        out += _memo_documents(pkg, disc)
    return out + _offered_by_modules(d)
