"""The table the electrical work goes on with after the load list (an input of the project): the analysis, which says which board and which circuit each load goes to. Plain text a git can follow:
CSV with `;`. The analysis only says where each load goes: what the load is comes from the list (one source of each fact)."""
from typing import Dict, List

from epc.core import csvtable

ANALYSIS_HEADER = ["tag", "board", "circuit", "parent", "topology"]
HEADERS = {"load_analysis": ANALYSIS_HEADER}
DEFAULT_BOARD = "TGBT"
parse = csvtable.parse


def topology_of(system: str) -> str:
    """How a load starts: a motor with its starter, the rest as a single device."""
    return "dol" if system == "power" else "single"


def template(doc_key: str, loads: List[Dict[str, str]]) -> str:
    """The analysis to start from: every load on the first board, in a circuit of its own (the engineer groups them and says what hangs from what)."""
    return csvtable.dump(HEADERS[doc_key], [[x["tag"], DEFAULT_BOARD, x["tag"], "", topology_of(x.get("system", ""))] for x in loads if x.get("tag")])
