"""The HVAC power study of the project: the circuits that feed air-conditioning equipment (the loads of the HVAC system), their power, current, cable and drop, and how the ones with a motor starter start. Made from the calculation of the boards (single source)."""
from pathlib import Path
from typing import Dict, List

from epc.modules.engineering import public as engineering
from epc.modules.projects import public as projects
from epc.modules.sld import lengths, motors, repository, results, studies
from epc.modules.sld.studies import _n

SYSTEM = "hvac_power"
TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Análisis de climatización", "intro": "Circuitos de los equipos de climatización de cada tablero, con su potencia, corriente, cable y caída de tensión, y el arranque de los que llevan arrancador de motor.",
           "board": "Tablero", "equipment": "Equipo", "p": "P (kW)", "ib": "Ib (A)", "in": "In (A)", "cable": "Cable", "du": "ΔU (%)", "ok": "Cumple", "start": "Arranque", "iarr": "I arranque (A)", "dustart": "ΔU arranque (%)",
           "yes": "Cumple", "no": "No cumple", "total": "Potencia instalada de climatización", "boards": "Resumen por tablero", "n": "Equipos", "none": "Sin equipos de climatización", "missing": "Todavía no hay ningún tablero calculado.",
           "obs": "Observaciones", "o_none": "Sin observaciones.", "o_fail": "El equipo {t} del tablero {b} no cumple.", "o_start": "El equipo {t} del tablero {b} supera la caída máxima en el arranque.",
           "assume": "Supuestos", "a1": "Los equipos son los circuitos cargados como climatización en la lista de cargas.", "a2": "La carga térmica y los caudales de aire son datos del proyecto de climatización: no se calculan aquí.",
           "a3": "El arranque usa los valores típicos de la página de normas: confirmarlos con el fabricante del equipo."},
    "en": {"title": "HVAC power analysis", "intro": "Circuits of the air-conditioning equipment of each board, with their power, current, cable and voltage drop, and the start of the ones with a motor starter.",
           "board": "Board", "equipment": "Equipment", "p": "P (kW)", "ib": "Ib (A)", "in": "In (A)", "cable": "Cable", "du": "ΔU (%)", "ok": "Complies", "start": "Start", "iarr": "Starting I (A)", "dustart": "Start ΔU (%)",
           "yes": "Complies", "no": "Does not comply", "total": "Installed HVAC power", "boards": "Summary by board", "n": "Units", "none": "No HVAC equipment", "missing": "No board has been calculated yet.",
           "obs": "Observations", "o_none": "No observations.", "o_fail": "Equipment {t} of board {b} does not comply.", "o_start": "Equipment {t} of board {b} exceeds the maximum drop while starting.",
           "assume": "Assumptions", "a1": "The equipment is the circuits loaded as HVAC in the load list.", "a2": "The thermal load and the air flows are data of the HVAC design: they are not calculated here.",
           "a3": "The start uses the typical values of the norms page: confirm them with the equipment maker."},
}


def equipment(rows: List[dict], systems: Dict[str, str], starts: Dict[str, dict]) -> List[dict]:
    """The HVAC circuits of a board (`systems`: circuit -> kind of load; `starts`: circuit -> its start from `motors.motors`)."""
    out = []
    for r in rows:
        if systems.get(r["tag"]) != SYSTEM:
            continue
        s = starts.get(r["tag"], {})
        out.append({"tag": r["tag"], "kw": float(r.get("p_kw") or 0.0), "ib": r.get("Ib"), "in": r.get("In"), "cable": r.get("cable") or "", "du": r.get("dU"), "ok": r.get("cumple"),
                    "iarr": s.get("i_arranque_a"), "dustart": s.get("caida_pct"), "start_ok": s.get("cumple")})
    return out


def _num(v) -> str:
    return "–" if v is None else _n(v)


def _row(b: dict, e: dict, w: Dict[str, str]) -> str:
    ok = "" if e["ok"] is None else w["yes"] if e["ok"] else w["no"]
    return f"| {b['name']} | {e['tag']} | {_n(e['kw'])} | {_num(e['ib'])} | {_num(e['in'])} | {e['cable'] or '–'} | {_num(e['du'])} | {ok} | {_num(e['iarr'])} | {_num(e['dustart'])} |"


def _observations(boards: List[dict], w: Dict[str, str]) -> List[str]:
    out = []
    for b in boards:
        out += [w["o_fail"].format(t=e["tag"], b=b["name"]) for e in b["equipment"] if e["ok"] is False]
        out += [w["o_start"].format(t=e["tag"], b=b["name"]) for e in b["equipment"] if e["start_ok"] is False]
    return out


def _table(boards: List[dict], w: Dict[str, str]) -> List[str]:
    head = f"| {w['board']} | {w['equipment']} | {w['p']} | {w['ib']} | {w['in']} | {w['cable']} | {w['du']} | {w['ok']} | {w['iarr']} | {w['dustart']} |"
    table = [head, "|---|---|---:|---:|---:|---|---:|---|---:|---:|"] + [_row(b, e, w) for b in boards for e in b["equipment"]]
    return table if len(table) > 2 else table + [f"| {w['none']} | | | | | | | | | |"]


def _summary(boards: List[dict], w: Dict[str, str]) -> List[str]:
    return [f"| {w['board']} | {w['n']} | {w['p']} |", "|---|---:|---:|"] + [f"| {b['name']} | {len(b['equipment'])} | {_n(sum(e['kw'] for e in b['equipment']))} |" for b in boards]


def hvac_text(boards: List[dict], lang: str) -> str:
    """The study as Markdown (`boards`: name, equipment (see `equipment`)): the table of equipment, the installed power and the observations."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    if not boards:
        return f"# {w['title']}\n\n{w['missing']}\n"
    table, summary = _table(boards, w), _summary(boards, w)
    total = sum(e["kw"] for b in boards for e in b["equipment"])
    obs = _observations(boards, w)
    return "\n".join([f"# {w['title']}", "", w["intro"], "", f"## {w['boards']}", ""] + summary + ["", f"**{w['total']}: {_n(total)} kW**", ""] + table + ["", f"## {w['obs']}", ""]
                     + [f"- {o}" for o in obs or [w["o_none"]]] + ["", f"## {w['assume']}", "", f"- {w['a1']}", f"- {w['a2']}", f"- {w['a3']}", ""])


def collect(d: Path) -> List[dict]:
    systems = {(c["board"], c["circuit"]): c["system"] for c in engineering.circuits(d)}
    out = []
    for b in studies.collect(d):
        if not b["memo"]:
            continue
        saved = lengths.apply(d, repository.load_input(d, b["id"]) or {})
        rows = results.calculation(d, b["id"])["rows"]
        starts = {m["tag"]: m for m in motors.motors(saved, rows)}
        mine = {r["tag"]: systems.get((b["name"], r["tag"]), "") for r in rows}
        out.append({"id": b["id"], "name": b["name"], "equipment": equipment(rows, mine, starts)})
    return out


def publish(d: Path) -> bool:
    """Write the HVAC power study of the project; False when no requirement asked for it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    return engineering.publish_generated(d, "hvac_power_study", hvac_text(collect(d), lang))
