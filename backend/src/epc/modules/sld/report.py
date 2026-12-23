"""The electrical technical report of the project: scope, criteria, a summary of every board and its calculation, and the observations a reader must know (circuits that do not comply, boards not calculated or out of date)."""
from pathlib import Path
from typing import Dict, List

from epc.modules.engineering import public as engineering
from epc.modules.projects import public as projects
from epc.modules.sld import results, studies
from epc.modules.sld.studies import _n

TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Informe técnico eléctrico", "scope": "Alcance", "scope_t": "Instalación eléctrica de baja tensión del proyecto: {n} tablero(s) y {c} circuito(s) calculados según AEA 90364 e IRAM 2178.",
           "criteria": "Criterios", "limits": "Caída de tensión máxima (%)", "conductor": "Conductor", "rcd": "Diferencial (mA)", "boards": "Tableros", "board": "Tablero", "circuits": "Circuitos", "p": "P (kW)",
           "smax": "Sección máx. (mm²)", "ok": "Cumplen", "state": "Estado", "calc": "Calculado", "none": "Sin calcular", "stale": "Desactualizado", "obs": "Observaciones", "o_none": "Sin observaciones.",
           "o_fail": "El circuito {t} del tablero {b} no cumple.", "o_calc": "El tablero {b} no está calculado.", "o_stale": "El tablero {b} cambió después de su último cálculo: volver a calcular.",
           "docs": "Documentos de respaldo", "docs_t": "Memoria de cálculo y síntesis de cada tablero, estudios de cortocircuito, selectividad, puesta a tierra, reactiva y respaldo, listas de cables y unifilares: ver el listado de entregables.",
           "missing": "Todavía no hay ningún tablero."},
    "en": {"title": "Electrical technical report", "scope": "Scope", "scope_t": "Low-voltage electrical installation of the project: {n} board(s) and {c} circuit(s) calculated to AEA 90364 and IRAM 2178.",
           "criteria": "Criteria", "limits": "Maximum voltage drop (%)", "conductor": "Conductor", "rcd": "RCD (mA)", "boards": "Boards", "board": "Board", "circuits": "Circuits", "p": "P (kW)",
           "smax": "Max. section (mm²)", "ok": "Comply", "state": "State", "calc": "Calculated", "none": "Not calculated", "stale": "Out of date", "obs": "Observations", "o_none": "No observations.",
           "o_fail": "Circuit {t} of board {b} does not comply.", "o_calc": "Board {b} is not calculated.", "o_stale": "Board {b} changed after its last calculation: calculate again.",
           "docs": "Supporting documents", "docs_t": "Calculation memo and synthesis of each board, short-circuit, selectivity, earthing, reactive and backup studies, cable lists and single-line diagrams: see the deliverables list.",
           "missing": "There is no board yet."},
}


def _fmt(v) -> str:
    return "–" if v in (None, "", [], {}) else (", ".join(str(x) for x in v) if isinstance(v, (list, tuple)) else str(v))


def _state(b: dict, rows: List[dict], w: Dict[str, str]) -> str:
    return w["none"] if not rows else w["stale"] if b["stale"] else w["calc"]


def _board_row(b: dict, rows: List[dict], w: Dict[str, str]) -> str:
    kw = sum(float(r.get("p_kw") or 0) for r in rows if not r.get("padre"))
    smax = max((r.get("S") or 0 for r in rows), default=0)
    ok = sum(1 for r in rows if r.get("cumple") is not False)
    return f"| {b['name']} | {len(rows)} | {_n(kw)} | {_n(smax) if smax else '–'} | {ok}/{len(rows)} | {_state(b, rows, w)} |"


def _observations(boards: List[dict], rows_of: Dict[str, List[dict]], w: Dict[str, str]) -> List[str]:
    out = []
    for b in boards:
        rows = rows_of[b["id"]]
        if not rows:
            out.append(w["o_calc"].format(b=b["name"]))
            continue
        if b["stale"]:
            out.append(w["o_stale"].format(b=b["name"]))
        out += [w["o_fail"].format(t=r["tag"], b=b["name"]) for r in rows if r.get("cumple") is False]
    return out


def report_text(boards: List[dict], rows_of: Dict[str, List[dict]], criteria: dict, lang: str) -> str:
    """The report as Markdown (`boards`: id, name, stale; `rows_of`: the rows of each board's calculation; `criteria`: the ones of the first calculated board)."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    if not boards:
        return f"# {w['title']}\n\n{w['missing']}\n"
    n_c = sum(len(r) for r in rows_of.values())
    crit = criteria or {}
    head = [f"# {w['title']}", "", f"## {w['scope']}", "", w["scope_t"].format(n=len(boards), c=n_c), "", f"## {w['criteria']}", "",
            f"- {w['limits']}: {_fmt(crit.get('limits_pct'))}", f"- {w['conductor']}: {_fmt(crit.get('conductor'))}", f"- {w['rcd']}: {_fmt(crit.get('rcd_ma'))}", "",
            f"## {w['boards']}", "", f"| {w['board']} | {w['circuits']} | {w['p']} | {w['smax']} | {w['ok']} | {w['state']} |", "|---|---:|---:|---:|---:|---|"]
    obs = _observations(boards, rows_of, w)
    return "\n".join(head + [_board_row(b, rows_of[b["id"]], w) for b in boards] + ["", f"## {w['obs']}", ""] + [f"- {o}" for o in obs or [w["o_none"]]] + ["", f"## {w['docs']}", "", w["docs_t"], ""])


def publish(d: Path) -> bool:
    """Write the electrical technical report of the project; False when no requirement asked for it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    boards = studies.collect(d)
    calcs = {b["id"]: results.calculation(d, b["id"]) for b in boards}
    criteria = next((c["criteria"] for c in calcs.values() if c.get("criteria")), {})
    return engineering.publish_electrical_report(d, report_text(boards, {k: v["rows"] for k, v in calcs.items()}, criteria, lang))
