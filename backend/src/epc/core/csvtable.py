"""Tables kept as plain text a git can follow: CSV with `;`, a header and one row per line."""
import csv
import io
from typing import Dict, List


def dump(header: List[str], rows: List[List[str]]) -> str:
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return out.getvalue()


def parse(text: str) -> List[Dict[str, str]]:
    """The rows of a table as {column: value}, without the empty ones; the separator is `;` or `,` (what the header uses most)."""
    head = text.split("\n", 1)[0]
    reader = csv.DictReader(io.StringIO(text), delimiter=";" if head.count(";") >= head.count(",") else ",")
    return [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in reader if any((v or "").strip() for v in r.values())]
