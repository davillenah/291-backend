"""The reactive power compensation study of the project: per board, the power factor of the loads it carries (the design power and power factor of each circuit that hangs from no other), what is missing to
reach the target and the capacitor bank that closes it, in commercial steps, with the current its cable and protection carry. The calculation is the engine's (`epc_aea90364.aea_reactive`)."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.modules.engineering import public as engineering
from epc.modules.projects import public as projects
from epc.modules.sld import repository, results, studies
from epc.modules.sld.studies import _n

TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Estudio de compensación de energía reactiva", "intro": "Factor de potencia de las cargas de cada tablero, reactiva que falta para llegar al factor de potencia objetivo y banco de capacitores en escalones comerciales con la corriente de su cable y su protección.",
           "summary": "Resumen", "board": "Tablero", "p": "P (kW)", "q": "Q (kvar)", "s": "S (kVA)", "pf": "fp actual", "target": "fp objetivo", "qc": "A compensar (kvar)", "state": "Estado", "needs": "Compensar", "ok": "No hace falta",
           "bank": "Banco propuesto", "step": "Escalón (kvar)", "steps": "Escalones", "installed": "Instalado (kvar)", "ic": "Ic (A)", "design": "Cable y protección (A)", "cable": "Cable", "device": "Protección", "none": "Sin memoria o sin cargas",
           "assume": "Supuestos", "a1": "Compensación central en las barras del tablero, carga trifásica equilibrada y sin armónicos importantes (con cargas no lineales el banco lleva reactancias de desintonía).",
           "a2": "La potencia y el factor de potencia salen de los circuitos de cabecera del tablero, sin factor de simultaneidad.", "a3": "Los escalones comerciales y el 1,43 de la corriente de diseño del cable y la protección son valores típicos de la página de normas.",
           "a4": "No se verifica la resonancia con la red ni el contactor y el regulador del banco.", "missing": "Todavía no hay ningún tablero calculado."},
    "en": {"title": "Reactive power compensation study", "intro": "Power factor of the loads of each board, the reactive power missing to reach the target power factor and the capacitor bank in commercial steps with the current of its cable and protection.",
           "summary": "Summary", "board": "Board", "p": "P (kW)", "q": "Q (kvar)", "s": "S (kVA)", "pf": "Current pf", "target": "Target pf", "qc": "To compensate (kvar)", "state": "State", "needs": "Compensate", "ok": "Not needed",
           "bank": "Proposed bank", "step": "Step (kvar)", "steps": "Steps", "installed": "Installed (kvar)", "ic": "Ic (A)", "design": "Cable and protection (A)", "cable": "Cable", "device": "Protection", "none": "No memo or no loads",
           "assume": "Assumptions", "a1": "Central compensation at the bars of the board, a balanced three-phase load and no significant harmonics (with non-linear loads the bank carries detuning reactors).",
           "a2": "The power and the power factor come from the circuits at the head of the board, without a simultaneity factor.", "a3": "The commercial steps and the 1.43 of the design current of the cable and the protection are typical values of the norms page.",
           "a4": "Resonance with the network and the contactor and the controller of the bank are not checked.", "missing": "No board has been calculated yet."},
}


def _bank_cable(volts: float, icc_ka: float, design_a: float) -> Optional[dict]:
    """The cable and the protection for the current the bank draws: the pipeline sizes it like any circuit (three-phase, 5 m, Iz >= In)."""
    from epc_aea90364 import aea_pipeline as P
    row = {"TAG": "BANCO", "DESCRIPCION": "BANCO DE CAPACITORES", "CARGA": design_a, "UNIDAD_CARGA": "A", "LONGITUD_m": 5, "FASE": "3F", "TOPOLOGY": "single", "KIND": "auto"}
    try:
        datos, _ = P.calculate({"TENSION_V": volts, "ICC_KA": icc_ka, "FP_DEFAULT": 0.85}, [row])
    except ValueError:
        return None
    return datos["BANCO"]


def study(board: dict) -> Optional[dict]:
    """The compensation of one board: {p_kw, q_kvar, s_kva, fp, target, qc_kvar, bank, cable} from `board` (voltage_v, icc_ka, pf_target, rows of its calculation); None while it has no loads."""
    from epc_aea90364 import aea_reactive as R
    loads = [(float(r["p_kw"]), float(r.get("fp") or 0.85)) for r in board["rows"] if not r.get("padre") and r.get("p_kw")]
    if not loads:
        return None
    b = R.balance(loads)
    target = float(board["pf_target"] or R.fp_objetivo_defecto())
    qc = R.reactiva_a_compensar(b["p_kw"], b["fp"], target)
    volts = float(board["voltage_v"] or 400)
    bank = R.banco(qc, volts)
    cable = _bank_cable(volts, float(board["icc_ka"] or 10), bank["corriente_diseno_a"]) if qc > 0 else None
    return {**b, "target": target, "qc_kvar": qc, "bank": bank, "cable": cable}


def _summary(rows: List[dict], w: Dict[str, str]) -> List[str]:
    out = [f"| {w['board']} | {w['p']} | {w['q']} | {w['s']} | {w['pf']} | {w['target']} | {w['qc']} | {w['state']} |", "|---|---:|---:|---:|---:|---:|---:|---|"]
    for b in rows:
        s = b["study"]
        if not s:
            out.append(f"| {b['name']} | | | | | | | {w['none']} |")
            continue
        out.append(f"| {b['name']} | {_n(s['p_kw'])} | {_n(s['q_kvar'])} | {_n(s['s_kva'])} | {s['fp']:.2f} | {s['target']:.2f} | {_n(s['qc_kvar'])} | {w['needs'] if s['qc_kvar'] > 0 else w['ok']} |")
    return out


def _bank(b: dict, w: Dict[str, str]) -> List[str]:
    s = b["study"]
    k, c = s["bank"], s["cable"]
    out = [f"## {w['bank']} · {b['name']}", "", f"| {w['step']} | {w['steps']} | {w['installed']} | {w['ic']} | {w['design']} |", "|---:|---:|---:|---:|---:|",
           f"| {_n(k['escalon_kvar'])} | {k['escalones']} | {_n(k['instalado_kvar'])} | {_n(k['corriente_a'])} | {_n(k['corriente_diseno_a'])} |", ""]
    if c:
        out += [f"- {w['cable']}: {_n(c['S'])} mm²", f"- {w['device']}: {c['disp']}", ""]
    return out


def compensation_text(boards: List[dict], lang: str) -> str:
    """The study as Markdown (`boards`: name, study (see `study`) or None): the summary of every board and the bank of those that need one."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    if not any(b["study"] for b in boards):
        return f"# {w['title']}\n\n{w['missing']}\n"
    parts = [f"# {w['title']}", "", w["intro"], "", f"## {w['summary']}", ""] + _summary(boards, w) + [""]
    for b in boards:
        if b["study"] and b["study"]["qc_kvar"] > 0:
            parts += _bank(b, w)
    return "\n".join(parts + [f"## {w['assume']}", "", f"- {w['a1']}", f"- {w['a2']}", f"- {w['a3']}", f"- {w['a4']}", ""])


def collect(d: Path) -> List[dict]:
    out = []
    for b in studies.collect(d):
        board = (repository.load_input(d, b["id"]) or {}).get("board") or {}
        rows = results.calculation(d, b["id"])["rows"] if b["memo"] else []
        out.append({"id": b["id"], "name": b["name"], "study": study({**board, "rows": rows, "pf_target": board.get("pf_target") or 0}) if rows else None})
    return out


def publish(d: Path) -> bool:
    """Write the compensation study of the project; False when no requirement asked for it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    return engineering.publish_reactive_study(d, compensation_text(collect(d), lang))
