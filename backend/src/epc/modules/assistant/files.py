"""The text of a file a person left in the project, for the assistant to read. Nothing is written."""
import zipfile
from pathlib import Path

from lxml import etree

from epc.core.errors import Invalid

PLAIN = {".txt", ".md", ".csv", ".json", ".xml"}
MOST_BYTES, MOST_ROWS, MOST_PAGES = 30_000_000, 2000, 80
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _sheet(path: Path) -> str:
    from openpyxl import load_workbook
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        out = []
        for sheet in book.worksheets:
            out.append(f"## {sheet.title}")
            rows = sheet.iter_rows(max_row=MOST_ROWS, values_only=True)
            out += ["\t".join("" if v is None else str(v) for v in row) for row in rows if any(v is not None for v in row)]
        return "\n".join(out)
    finally:
        book.close()


def _word(path: Path) -> str:
    with zipfile.ZipFile(path) as box:
        root = etree.fromstring(box.read("word/document.xml"), etree.XMLParser(resolve_entities=False, no_network=True))
    return "\n".join("".join(t.text or "" for t in p.iter(f"{WORD}t")) for p in root.iter(f"{WORD}p"))


def _pdf(path: Path) -> str:
    from pypdf import PdfReader
    return "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages[:MOST_PAGES])


READERS = {".xlsx": _sheet, ".xlsm": _sheet, ".docx": _word, ".pdf": _pdf}


def text_of(path: Path) -> str:
    kind = path.suffix.lower()
    if path.stat().st_size > MOST_BYTES:
        raise Invalid({"path": "the file is too large to be read"})
    if kind in PLAIN:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    if kind not in READERS:
        raise Invalid({"path": "this kind of file has no text to read"})
    try:
        return READERS[kind](path)
    except Exception as exc:                                  # a damaged file, or one with a password: the libraries fail each in its own way
        raise Invalid({"path": f"the file cannot be read: {type(exc).__name__}"})
