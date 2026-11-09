"""The lightning protection study of the project: the structure the head board is in (size, surroundings, strike density and risk factors), how often it is struck, the efficiency the protection must have and the level, air terminals and down conductors that give it. The calculation is the engine's (`epc_aea90364.aea_lightning`)."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.modules.engineering import public as engineering
from epc.modules.projects import public as projects
from epc.modules.sld import repository
from epc.modules.sld.studies import _n

DEFAULTS = {"lightning_env": "aislada", "lightning_structure": "comun_techo_comun", "lightning_content": "valor_normal", "lightning_occupancy": "normal", "lightning_consequences": "sin_continuidad_de_servicio"}
TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Estudio de protección contra descargas atmosféricas", "intro": "Frecuencia de impactos directos sobre la estructura, eficiencia que debe tener la protección y nivel de protección con sus captores y bajadas.",
           "data": "Datos de la estructura", "dims": "Largo × ancho × alto (m)", "ng": "Densidad de descargas Ng (1/km²·año)", "env": "Entorno", "structure": "Estructura", "content": "Contenido", "occupancy": "Ocupación", "conseq": "Consecuencias",
           "result": "Resultado", "ad": "Superficie de captación (m²)", "nd": "Impactos directos por año", "nc": "Frecuencia tolerable por año", "eff": "Eficiencia requerida", "level": "Nivel de protección",
           "sphere": "Esfera rodante (m)", "mesh": "Malla del captor (m)", "down": "Distancia entre bajadas (m)", "none": "No hace falta protección: la frecuencia de impactos es menor que la tolerable.",
           "plus": "El nivel I pide además medidas adicionales (por ejemplo apantallamiento y protección de las líneas).", "pending": "Sin datos: cargar en el tablero las dimensiones de la estructura y la densidad de descargas Ng.",
           "bad": "Algún dato no es válido: {e}", "assume": "Supuestos", "a1": "Estructura aislada y rectangular, criterio simplificado de frecuencias. No evalúa pérdida de vidas ni de servicios.",
           "a2": "Los factores, los niveles y los parámetros de diseño son valores típicos sin revisar (revisión del dueño pendiente): no usar para ejecutar la obra.", "a3": "La puesta a tierra de las bajadas se verifica en el estudio de puesta a tierra."},
    "en": {"title": "Lightning protection study", "intro": "Direct strike frequency on the structure, the efficiency the protection must have and the protection level with its air terminals and down conductors.",
           "data": "Structure data", "dims": "Length × width × height (m)", "ng": "Ground flash density Ng (1/km²·year)", "env": "Surroundings", "structure": "Structure", "content": "Contents", "occupancy": "Occupancy", "conseq": "Consequences",
           "result": "Result", "ad": "Collection area (m²)", "nd": "Direct strikes per year", "nc": "Tolerable frequency per year", "eff": "Required efficiency", "level": "Protection level",
           "sphere": "Rolling sphere (m)", "mesh": "Air-terminal mesh (m)", "down": "Down-conductor spacing (m)", "none": "No protection needed: the strike frequency is below the tolerable one.",
           "plus": "Level I also asks for additional measures (for example shielding and protection of the lines).", "pending": "No data: enter the size of the structure and the ground flash density Ng on the board.",
           "bad": "A value is not valid: {e}", "assume": "Assumptions", "a1": "Isolated rectangular structure, simplified frequency criterion. It does not assess loss of life or of services.",
           "a2": "The factors, levels and design parameters are typical, unreviewed values (owner review pending): do not use them to build.", "a3": "The earthing of the down conductors is checked in the earthing study."},
}


def structure(board: dict) -> Optional[dict]:
    """The structure data of a board (size, Ng and the risk keys, with defaults); None while the size or Ng are missing."""
    dims = [float(board.get(k) or 0) for k in ("lightning_l_m", "lightning_w_m", "lightning_h_m")]
    ng = float(board.get("lightning_ng") or 0)
    if not all(v > 0 for v in dims) or ng <= 0:
        return None
    return {"l": dims[0], "w": dims[1], "h": dims[2], "ng": ng, **{k: board.get(k) or v for k, v in DEFAULTS.items()}}


def evaluate(s: dict) -> dict:
    """The engine's evaluation of a structure `s` (see `structure`)."""
    from epc_aea90364 import aea_lightning as L
    return L.evaluar(s["l"], s["w"], s["h"], s["ng"], s["lightning_env"], s["lightning_structure"], s["lightning_content"], s["lightning_occupancy"], s["lightning_consequences"])


def _data(s: dict, w: Dict[str, str]) -> List[str]:
    return [f"## {w['data']}", "", f"- {w['dims']}: {_n(s['l'])} × {_n(s['w'])} × {_n(s['h'])}", f"- {w['ng']}: {_n(s['ng'])}", f"- {w['env']}: {s['lightning_env']}", f"- {w['structure']}: {s['lightning_structure']}",
            f"- {w['content']}: {s['lightning_content']}", f"- {w['occupancy']}: {s['lightning_occupancy']}", f"- {w['conseq']}: {s['lightning_consequences']}", ""]


def _result(r: dict, w: Dict[str, str]) -> List[str]:
    out = [f"## {w['result']}", "", f"| {w['ad']} | {w['nd']} | {w['nc']} | {w['eff']} | {w['level']} |", "|---:|---:|---:|---:|---|",
           f"| {_n(r['ad_m2'])} | {r['nd']:.4f} | {r['nc']:.4f} | {_n(r['eficiencia'])} | {r['nivel']} |", ""]
    p = r["parametros"]
    if p is None:
        return out + [w["none"], ""]
    out += [f"| {w['sphere']} | {w['mesh']} | {w['down']} |", "|---:|---:|---:|", f"| {_n(p['esfera_m'])} | {_n(p['malla_m'])} | {_n(p['bajadas_m'])} |", ""]
    return out + ([w["plus"], ""] if r["nivel"] == "I+" else [])


def lightning_text(s: Optional[dict], lang: str, error: str = "") -> str:
    """The study as Markdown for the structure `s` (None: no data yet; `error`: what the engine refused)."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    head = [f"# {w['title']}", "", w["intro"], ""]
    tail = [f"## {w['assume']}", "", f"- {w['a1']}", f"- {w['a2']}", f"- {w['a3']}", ""]
    if s is None:
        return "\n".join(head + [w["pending"], ""] + tail)
    if error:
        return "\n".join(head + _data(s, w) + [w["bad"].format(e=error), ""] + tail)
    return "\n".join(head + _data(s, w) + _result(evaluate(s), w) + tail)


def collect(d: Path) -> Optional[dict]:
    """The structure of the first board that has the data for it."""
    for bid in repository.board_ids(d):
        s = structure((repository.load_input(d, bid) or {}).get("board") or {})
        if s:
            return s
    return None


def publish(d: Path) -> bool:
    """Write the lightning protection study of the project; False when no requirement asked for it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    s = collect(d)
    error = ""
    if s:
        try:
            evaluate(s)
        except ValueError as ex:
            error = str(ex)
    return engineering.publish_generated(d, "lightning_study", lightning_text(s, lang, error))
