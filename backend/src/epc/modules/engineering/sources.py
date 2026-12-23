"""The editable source of a document of a discipline: a plain text file that git can follow (Markdown for the documents that end as a PDF, CSV for the lists, schedules and tables), kept in the engineering
workspace and rendered into the deliverable when it is issued. A drawing is not edited here: it has its own tool."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.core.errors import Conflict, Invalid, first_or_404
from epc.modules.deliverables import public as deliverables
from epc.modules.engineering import repository, tables

EXT = {"pdf": ".md", "xlsx": ".csv", "docx": ".md"}
SOURCE_EXT = {"csv": ".csv", "md": ".md"}                 # what the catalog says a document is written in (`source`), over what its format says
MAX_BYTES = 200_000
AREA = ("documents", "docs")                      # <discipline>/documents/docs/<code>.<ext>: where the file viewer already looks for documents


def _item(d: Path, item_id: str) -> dict:
    return first_or_404((x for x in deliverables.list_items(d) if x["id"] == item_id and x.get("doc")), "document not found")


def _spec(item: dict) -> dict:
    return next((x for x in deliverables.catalog().get(item["discipline"], {}).get("documents", []) if x["key"] == item["doc"]), {})


def _path(d: Path, item: dict) -> Optional[Path]:
    ext = SOURCE_EXT.get(_spec(item).get("source", "")) or EXT.get(item["format"])
    return repository.base(d).joinpath(item["discipline"], *AREA, item["code"] + ext) if ext else None


def _stored(path: Optional[Path]) -> Optional[str]:
    return path.read_text(encoding="utf-8") if path and path.is_file() else None


def _item_of(d: Path, doc_key: str, discipline: str = "electrical") -> Optional[dict]:
    return next((x for x in deliverables.list_items(d) if x.get("doc") == doc_key and x["discipline"] == discipline), None)


def path_of(d: Path, doc_key: str, discipline: str = "electrical") -> Optional[Path]:
    """The file a registered document of a discipline is written in (None when no requirement registered it)."""
    item = _item_of(d, doc_key, discipline)
    return _path(d, item) if item else None


def is_ready(d: Path, doc_key: str, discipline: str = "electrical") -> bool:
    item = _item_of(d, doc_key, discipline)
    return bool(item) and item["status"] in deliverables.READY


def mark(d: Path, doc_key: str, ready: Optional[bool], discipline: str = "electrical") -> None:
    """Say a document is being written (False) or ready to issue (True); None leaves it as it is, but a planned one is being written once somebody touched it."""
    item = _item_of(d, doc_key, discipline)
    if item and (ready is not None or item["status"] == "planned"):
        deliverables.set_work(d, item["id"], "in_review" if ready else "in_progress")


def write_generated(d: Path, doc_key: str, text: str, discipline: str = "electrical") -> bool:
    """Write a document the platform makes (the circuit list) and say it is ready; False when no requirement registered it."""
    path = path_of(d, doc_key, discipline)
    if not path:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    mark(d, doc_key, True, discipline)
    return True


def _blank(d: Path, item: dict, path: Path) -> str:
    if item["doc"] in tables.HEADERS:
        return tables.template(item["doc"])
    return f"# {item['name']}\n\n" if path.suffix == ".md" else ""


def read(d: Path, item_id: str) -> dict:
    """The source of a document: its text, the kind it is (`markdown`, `csv`) and whether it is ready; a drawing has none (`kind` is empty)."""
    item = _item(d, item_id)
    path = _path(d, item)
    kind = {".md": "markdown", ".csv": "csv"}.get(path.suffix, "") if path else ""
    text = _stored(path) if path else ""
    return {"id": item["id"], "code": item["code"], "name": item["name"], "doc": item["doc"], "kind": kind, "text": _blank(d, item, path) if text is None else text,
            "generated": bool(_spec(item).get("generated")), "ready": item["status"] in deliverables.READY, "blocked": bool(item.get("blocked_by")), "path": path.relative_to(repository.base(d)).as_posix() if path else ""}


def write(d: Path, item_id: str, text: str, ready: Optional[bool]) -> dict:
    item = _item(d, item_id)
    if item.get("blocked_by"):
        raise Conflict({"document": "it waits for: " + ", ".join(a["name"] for a in item["blocked_by"])})
    if _spec(item).get("generated"):
        raise Conflict({"document": "the platform makes it: it is not written by hand"})
    path = _path(d, item)
    if not path:
        raise Invalid({"document": "a drawing is made with its own tool"})
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise Invalid({"text": f"at most {MAX_BYTES} bytes"})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
    if ready is not None or item["status"] == "planned":
        deliverables.set_work(d, item["id"], "in_review" if ready else "in_progress")
    return read(d, item_id)
