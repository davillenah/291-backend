"""The two tables the electrical work starts from: the load list (what each load asks for) and the analysis (which board and which circuit each load goes to). Plain text a git can follow:
CSV with `;`. The analysis only says where each load goes: what the load is comes from the list (one source of each fact)."""
import csv
import io
from typing import Dict, List

LOAD_HEADER = ["tag", "description", "load", "unit", "phase"]
ANALYSIS_HEADER = ["tag", "board", "circuit", "parent", "topology"]
HEADERS = {"load_list": LOAD_HEADER, "load_analysis": ANALYSIS_HEADER}
DEFAULT_BOARD = "TGBT"


def dump(header: List[str], rows: List[List[str]]) -> str:
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return out.getvalue()


def parse(text: str) -> List[Dict[str, str]]:
    """The rows of a table as {column: value}, without the empty ones; the separator is `;` or `,` (what the header uses)."""
    head = text.split("\n", 1)[0]
    reader = csv.DictReader(io.StringIO(text), delimiter=";" if head.count(";") >= head.count(",") else ",")
    return [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in reader if any((v or "").strip() for v in r.values())]


def analysis_template(loads: List[Dict[str, str]]) -> str:
    """The analysis to start from: every load on the first board, in a circuit of its own (the engineer groups them and says what hangs from what)."""
    return dump(ANALYSIS_HEADER, [[x.get("tag", ""), DEFAULT_BOARD, x.get("tag", ""), "", "single"] for x in loads if x.get("tag")])


def template(doc_key: str, loads: List[Dict[str, str]]) -> str:
    """What a table document of the electrical work holds before anybody writes in it."""
    return analysis_template(loads) if doc_key == "load_analysis" else dump(HEADERS[doc_key], [])
