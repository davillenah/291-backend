"""The motor power study of the project: every circuit with a motor starter, its starting current and the voltage drop of its cable while it starts. The calculation is the engine's (`epc_aea90364.aea_motor`)."""
from pathlib import Path
from typing import Dict, List

from epc.modules.engineering import public as engineering
from epc.modules.projects import public as projects
from epc.modules.sld import lengths, repository, results, studies
from epc.modules.sld.studies import _n

MOTOR_TOPOLOGIES = frozenset({"dol", "dol_ol", "star_delta", "softstarter", "vfd", "dol_rcd"})
TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Estudio de fuerza motriz", "intro": "Motores de cada tablero con su arrancador, la corriente de arranque y la caída de tensión del cable durante el arranque.",
           "board": "Tablero", "motor": "Motor", "starter": "Arrancador", "p": "P (kW)", "in": "In (A)", "k": "Arranque (× In)", "iarr": "I arranque (A)", "cable": "Cable (mm²)", "l": "Largo (m)",
           "du": "ΔU arranque (%)", "limit": "Límite (%)", "state": "Estado", "ok": "Cumple", "fail": "No cumple", "na": "Sin dato (> 70 mm²)", "none": "Sin motores", "missing": "Todavía no hay ningún tablero calculado.",
           "obs": "Observaciones", "o_none": "Todos los motores cumplen.", "o_fail": "El motor {t} del tablero {b} supera la caída máxima en el arranque: usar arrancador suave, variador o más sección.",
           "assume": "Supuestos", "a1": "El límite de caída en el arranque y los múltiplos de arranque son valores típicos de la página de normas: confirmarlos con el fabricante del motor.",
           "a2": "La caída se calcula solo en el cable del motor, con el cos φ de arranque de la tabla de GDC.", "a3": "No se verifica el par de arranque ni la reactancia del transformador."},
    "en": {"title": "Motor power study", "intro": "Motors of each board with their starter, the starting current and the voltage drop of the cable while starting.",
           "board": "Board", "motor": "Motor", "starter": "Starter", "p": "P (kW)", "in": "In (A)", "k": "Start (× In)", "iarr": "Starting I (A)", "cable": "Cable (mm²)", "l": "Length (m)",
           "du": "Start ΔU (%)", "limit": "Limit (%)", "state": "State", "ok": "Complies", "fail": "Does not comply", "na": "No data (> 70 mm²)", "none": "No motors", "missing": "No board has been calculated yet.",
           "obs": "Observations", "o_none": "Every motor complies.", "o_fail": "Motor {t} of board {b} exceeds the maximum drop while starting: use a soft starter, a drive or a larger section.",
           "assume": "Assumptions", "a1": "The drop limit while starting and the starting multiples are typical values of the norms page: confirm them with the motor maker.",
           "a2": "The drop is calculated only in the motor's cable, with the starting power factor of the GDC table.", "a3": "Starting torque and transformer reactance are not checked."},
}


def _start(r: dict, top: str) -> dict:
    """One motor circuit with its start from the engine."""
    from epc_aea90364 import aea_motor as M
    length = float(r.get("largo_m") or 0.0)
    s = M.caida_arranque(float(r["Ib"]), top, length, float(r["S"]), str(r.get("material") or "cu"), int(r.get("fases") or 3))
    return {"tag": r["tag"], "topology": top, "kw": float(r.get("p_kw") or 0.0), "in_a": float(r["Ib"]), "section": r["S"], "length": length, **s}


def motors(saved: dict, rows: List[dict]) -> List[dict]:
    """The motor circuits of a board with their start: tag, starter, P, In, cable and the engine's start result."""
    kinds = {c["tag"]: c.get("topology", "single") for c in saved.get("circuits", [])}
    return [_start(r, kinds[r["tag"]]) for r in rows if kinds.get(r["tag"]) in MOTOR_TOPOLOGIES and r.get("S") and r.get("Ib")]


def _state(m: dict, w: Dict[str, str]) -> str:
    return w["na"] if m["cumple"] is None else w["ok"] if m["cumple"] else w["fail"]


def _rows(b: dict, w: Dict[str, str]) -> List[str]:
    return [f"| {b['name']} | {m['tag']} | {m['topology']} | {_n(m['kw'])} | {_n(m['in_a'])} | {_n(m['k_arr'])} | {_n(m['i_arranque_a'])} | {_n(m['section'])} | {_n(m['length'])} | {'–' if m['caida_pct'] is None else _n(m['caida_pct'])} | {_n(m['limite_pct'])} | {_state(m, w)} |" for m in b["motors"]]


def _table(boards: List[dict], w: Dict[str, str]) -> List[str]:
    head = f"| {w['board']} | {w['motor']} | {w['starter']} | {w['p']} | {w['in']} | {w['k']} | {w['iarr']} | {w['cable']} | {w['l']} | {w['du']} | {w['limit']} | {w['state']} |"
    table = [head, "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"] + [r for b in boards for r in _rows(b, w)]
    return table if len(table) > 2 else table + [f"| {w['none']} | | | | | | | | | | | |"]


def motor_text(boards: List[dict], lang: str) -> str:
    """The study as Markdown (`boards`: name, motors (see `motors`)): the table of motors and the ones that fail."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    if not boards:
        return f"# {w['title']}\n\n{w['missing']}\n"
    fails = [w["o_fail"].format(t=m["tag"], b=b["name"]) for b in boards for m in b["motors"] if m["cumple"] is False]
    return "\n".join([f"# {w['title']}", "", w["intro"], ""] + _table(boards, w) + ["", f"## {w['obs']}", ""] + [f"- {o}" for o in fails or [w["o_none"]]] + ["", f"## {w['assume']}", "", f"- {w['a1']}", f"- {w['a2']}", f"- {w['a3']}", ""])


def collect(d: Path) -> List[dict]:
    out = []
    for b in studies.collect(d):
        if not b["memo"]:
            continue
        saved = lengths.apply(d, repository.load_input(d, b["id"]) or {})
        out.append({"id": b["id"], "name": b["name"], "motors": motors(saved, results.calculation(d, b["id"])["rows"])})
    return out


def publish(d: Path) -> bool:
    """Write the motor power study of the project; False when no requirement asked for it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    return engineering.publish_power_study(d, motor_text(collect(d), lang))
