"""Where the sheet settings of an organization live: <EPC_DATA>/orgs/<organization>/sheet-settings.json (the platform team outside any organization keeps its own at the root of <EPC_DATA>).

  {"schema_version": "1.0",
   "formats": {"A1": {...}},      how the organization changed the IRAM sheet of each format (see `epc_titleblock.layout`); a format that is not here is the standard one
   "style": {...}}                the pens, the pen of each layer and the text heights of its drawings (see `epc_arch.drawing.style_with`)"""
from pathlib import Path

from epc.core.config import settings
from epc.core.fsutil import read_json, write_json


def file(slug: str) -> Path:
    return (settings.data_dir / "orgs" / slug if slug else settings.data_dir) / "sheet-settings.json"


def read(slug: str) -> dict:
    data = read_json(file(slug), {}) or {}
    return {"formats": dict(data.get("formats") or {}), "style": data.get("style") or None}


def write(slug: str, data: dict) -> None:
    write_json(file(slug), {"schema_version": "1.0", "formats": data["formats"], "style": data["style"]})
