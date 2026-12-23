"""The memo of cables and raceways of the project: what the automatic design sized on each sheet (the cable of each circuit with the length the plan measured and the smallest conduit or tray of each stretch), kept
with the sheet each time it is sized and put together in one document of the project."""
from pathlib import Path
from typing import Dict, List

from epc.core.fsutil import read_json, write_json
from epc.modules.engineering import public as engineering
from epc.modules.layout import repository
from epc.modules.projects import public as projects

FILE = "sizing.json"
TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Memoria de cables y canalizaciones", "intro": "Lo que dimensionó el diseño automático en cada hoja: el cable de cada circuito con el largo que midió el plano (pasos por plenos incluidos) y la menor canalización que lleva los cables de cada tramo.",
           "sheet": "Hoja", "cables": "Cables", "boxes": "Canalizaciones", "circuit": "Circuito", "section": "Sección (mm²)", "in": "In (A)", "length": "Largo (m)", "du": "Caída (%)", "plenums": "Plenos",
           "stretch": "Tramo", "kind": "Tipo", "circuits": "Circuitos", "count": "Cables", "size": "Medida (mm)", "fill": "Ocupación (%)", "limit": "Límite (%)", "warnings": "Avisos", "missing": "Todavía no se dimensionó ninguna hoja con el diseño automático."},
    "en": {"title": "Cables and raceways memo", "intro": "What the automatic design sized on each sheet: the cable of each circuit with the length the plan measured (plenum crossings included) and the smallest raceway that carries the cables of each stretch.",
           "sheet": "Sheet", "cables": "Cables", "boxes": "Raceways", "circuit": "Circuit", "section": "Section (mm²)", "in": "In (A)", "length": "Length (m)", "du": "Drop (%)", "plenums": "Plenums",
           "stretch": "Stretch", "kind": "Kind", "circuits": "Circuits", "count": "Cables", "size": "Size (mm)", "fill": "Fill (%)", "limit": "Limit (%)", "warnings": "Warnings", "missing": "No sheet has been sized with the automatic design yet."},
}


def _n(x, digits: int = 1) -> str:
    return "–" if x is None else f"{round(float(x), digits):g}"


def _size(size: dict) -> str:
    return f"Ø{_n(size.get('diametro_mm'))}" if size.get("diametro_mm") else f"{_n(size.get('ancho_mm'))}×{_n(size.get('alto_mm'))}"


def store(d: Path, sheet: str, result: dict) -> None:
    """Keep what was sized on a sheet and make the memo of the project again."""
    write_json(repository.level_dir(d, sheet) / FILE, result)
    publish(d)


def _circuits(rows: List[dict], w: Dict[str, str]) -> List[str]:
    out = [f"| {w['circuit']} | {w['section']} | {w['in']} | {w['length']} | {w['du']} | {w['plenums']} |", "|---|---:|---:|---:|---:|---|"]
    for c in rows:
        plenums = f"{', '.join(c['plenums'])} (+{_n(c.get('rise_m'))} m)" if c.get("plenums") else "–"
        out.append(f"| {c['tag']} | {_n(c.get('section_mm2'))} | {_n(c.get('in_a'), 0)} | {_n(c.get('length_m'))} | {_n(c.get('du_pct'), 2)} | {plenums} |")
    return out


def _boxes(rows: List[dict], w: Dict[str, str]) -> List[str]:
    out = [f"| {w['stretch']} | {w['kind']} | {w['circuits']} | {w['count']} | {w['size']} | {w['fill']} | {w['limit']} |", "|---|---|---|---:|---|---:|---:|"]
    for c in rows:
        out.append(f"| {c.get('tag') or c.get('line', '')} | {c.get('kind', '')} | {', '.join(c.get('circuits', []))} | {c.get('cables', '')} | {_size(c.get('size') or {})} | {_n(c.get('used_pct'))}{'' if c.get('fits', True) else ' ⚠'} | {_n(c.get('limit_pct'), 0)} |")
    return out


def _sheet(name: str, result: dict, w: Dict[str, str]) -> List[str]:
    parts = [f"## {w['sheet']} {name}", "", f"### {w['cables']}", ""] + _circuits(result.get("circuits", []), w) + ["", f"### {w['boxes']}", ""] + _boxes(result.get("containers", []), w) + [""]
    if result.get("warnings"):
        parts += [f"### {w['warnings']}", ""] + [f"- {x}" for x in result["warnings"]] + [""]
    return parts


def text(sheets: List[tuple], lang: str) -> str:
    """The memo as Markdown (`sheets`: (sheet, what was sized on it)); sorted as the sheets are."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    if not sheets:
        return f"# {w['title']}\n\n{w['missing']}\n"
    parts = [f"# {w['title']}", "", w["intro"], ""]
    for name, result in sheets:
        parts += _sheet(name, result, w)
    return "\n".join(parts)


def publish(d: Path) -> bool:
    """Write the memo of cables and raceways from what each sheet has sized; False when no requirement asked for it."""
    sized = [(s, read_json(repository.level_dir(d, s) / FILE, None)) for s in repository.levels(d)]
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    return engineering.publish_generated(d, "raceway_memo", text([(s, r) for s, r in sized if r], lang))
