"""The editable source of a document of a discipline: a plain text file that git can follow (Markdown for the documents that end as a PDF, CSV for the lists and schedules), kept in the engineering workspace
and rendered into the deliverable when it is issued. A drawing is not edited here: it has its own tool."""
from pathlib import Path
from typing import Optional

from epc.core.errors import Conflict, Invalid, first_or_404
from epc.modules.deliverables import public as deliverables
from epc.modules.engineering import repository

EXT = {"pdf": ".md", "xlsx": ".csv", "docx": ".md"}
MAX_BYTES = 200_000
AREA = ("documents", "docs")                      # <discipline>/documents/docs/<code>.<ext>: where the file viewer already looks for documents


def _item(d: Path, item_id: str) -> dict:
    return first_or_404((x for x in deliverables.list_items(d) if x["id"] == item_id and x.get("doc")), "document not found")


def _path(d: Path, item: dict) -> Optional[Path]:
    ext = EXT.get(item["format"])
    return repository.base(d).joinpath(item["discipline"], *AREA, item["code"] + ext) if ext else None


def _blank(item: dict, ext: str) -> str:
    return f"# {item['name']}\n\n" if ext == ".md" else ""


def read(d: Path, item_id: str) -> dict:
    """The source of a document: its text, the kind it is (`markdown`, `csv`) and whether it is ready; a drawing has none (`kind` is empty)."""
    item = _item(d, item_id)
    path = _path(d, item)
    kind = {".md": "markdown", ".csv": "csv"}.get(path.suffix, "") if path else ""
    text = path.read_text(encoding="utf-8") if path and path.is_file() else (_blank(item, path.suffix) if path else "")
    return {"id": item["id"], "code": item["code"], "name": item["name"], "kind": kind, "text": text, "ready": item["status"] in deliverables.READY,
            "blocked": bool(item.get("blocked_by")), "path": path.relative_to(repository.base(d)).as_posix() if path else ""}


def write(d: Path, item_id: str, text: str, ready: Optional[bool]) -> dict:
    item = _item(d, item_id)
    if item.get("blocked_by"):
        raise Conflict({"document": "it waits for: " + ", ".join(a["name"] for a in item["blocked_by"])})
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
