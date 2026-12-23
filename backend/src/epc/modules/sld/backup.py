"""The generator set and UPS study of the project: the circuits marked essential on each board (a circuit takes the mark of the nearest group above it), the generator set that carries them with the start of the
hardest motor, the UPS for the ones marked so with its battery for the autonomy of the board, and the transfer switch. The calculation is the engine's (`epc_aea90364.aea_backup`)."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.modules.engineering import public as engineering
from epc.modules.projects import public as projects
from epc.modules.sld import lengths, loadschedule, repository, results, studies
from epc.modules.sld.studies import _n

TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Estudio de grupo electrógeno y UPS", "intro": "Cargas esenciales de cada tablero, grupo electrógeno que las lleva con el arranque del motor más exigente, UPS para las que no admiten corte con su batería y el interruptor de transferencia red / grupo.",
           "summary": "Resumen", "board": "Tablero", "gen_loads": "Cargas con grupo", "ups_loads": "Cargas con UPS", "s_run": "S en marcha (kVA)", "s_start": "S con el arranque (kVA)", "motor": "Motor que arranca", "gen": "Grupo (kVA)",
           "ups": "UPS (kVA)", "battery": "Batería (kWh)", "ats": "Transferencia (A)", "autonomy": "Autonomía (min)", "circuits": "Circuitos esenciales", "circuit": "Circuito", "service": "Respaldo", "kva": "S (kVA)", "top": "Arranque",
           "none": "Sin circuitos esenciales", "assume": "Supuestos", "a1": "Los múltiplos de arranque, la carga continua máxima del grupo, el múltiplo transitorio, la reserva de la UPS y los rendimientos son valores típicos de la página de normas: confirmarlos con el fabricante.",
           "a2": "La UPS se alimenta también del grupo: sus cargas suman a las del grupo.", "a3": "Para que el unifilar dibuje la acometida del grupo, cargarla entre las acometidas del tablero (fuente: grupo electrógeno).",
           "a4": "No se dimensiona el combustible, el sincronismo ni el tablero de transferencia.", "missing": "Todavía no hay ningún tablero calculado."},
    "en": {"title": "Generator set and UPS study", "intro": "Essential loads of each board, the generator set that carries them with the start of the hardest motor, the UPS for the ones that admit no break with its battery and the mains / set transfer switch.",
           "summary": "Summary", "board": "Board", "gen_loads": "Generator loads", "ups_loads": "UPS loads", "s_run": "S running (kVA)", "s_start": "S at start (kVA)", "motor": "Motor that starts", "gen": "Set (kVA)",
           "ups": "UPS (kVA)", "battery": "Battery (kWh)", "ats": "Transfer (A)", "autonomy": "Autonomy (min)", "circuits": "Essential circuits", "circuit": "Circuit", "service": "Backup", "kva": "S (kVA)", "top": "Starting",
           "none": "No essential circuits", "assume": "Assumptions", "a1": "The starting multiples, the maximum continuous load of the set, the transient multiple, the UPS reserve and the efficiencies are typical values of the norms page: confirm them with the manufacturer.",
           "a2": "The UPS is also fed by the set: its loads add to the set's.", "a3": "For the single-line to draw the acometida of the set, enter it among the acometidas of the board (source: generator set).",
           "a4": "Fuel, synchronism and the transfer board are not sized.", "missing": "No board has been calculated yet."},
}


def _mark(tag: str, by_tag: Dict[str, dict]) -> str:
    """The backup of a circuit: its own, else the one of the nearest group above it."""
    seen = set()
    while tag in by_tag and tag not in seen:
        seen.add(tag)
        if by_tag[tag].get("backup"):
            return by_tag[tag]["backup"]
        tag = by_tag[tag].get("parent_tag") or ""
    return ""


def essential(saved: dict, rows: List[dict], volts: float) -> List[dict]:
    """The essential leaf circuits of a board: tag, backup, S in kVA, P in kW and the topology it starts with (a group feeder is not counted: the circuits under it are)."""
    by_tag = {c["tag"]: c for c in saved.get("circuits", [])}
    parents = {c.get("parent_tag") for c in by_tag.values() if c.get("parent_tag")}
    out = []
    for r in rows:
        c = by_tag.get(r["tag"], {})
        mark = _mark(r["tag"], by_tag)
        if not mark or r["tag"] in parents:
            continue
        out.append({"tag": r["tag"], "backup": mark, "kva": loadschedule.apparent_kva(r.get("Ib"), volts, c.get("phase", "3F")) or 0.0, "kw": float(r.get("p_kw") or 0.0), "topology": c.get("topology", "single")})
    return out


def study(items: List[dict], volts: float, autonomy_min: float) -> Optional[dict]:
    """The generator set, UPS and transfer switch for the essential circuits `items`; None while there are none."""
    from epc_aea90364 import aea_backup as B
    if not items:
        return None
    on_set = [(i["tag"], i["kva"], i["topology"]) for i in items]                    # the UPS is fed by the set too
    ups_items = [i for i in items if i["backup"] == "ups"]
    g = B.grupo(on_set, volts)
    u = B.ups(sum(i["kva"] for i in ups_items), sum(i["kw"] for i in ups_items), autonomy_min)
    return {"items": items, "gen": g, "ups": u, "ats_a": B.transferencia(g["corriente_a"]), "autonomy_min": autonomy_min}


def _summary(boards: List[dict], w: Dict[str, str]) -> List[str]:
    out = [f"| {w['board']} | {w['gen_loads']} | {w['ups_loads']} | {w['s_run']} | {w['s_start']} | {w['motor']} | {w['gen']} | {w['ups']} | {w['battery']} | {w['ats']} |", "|---|---:|---:|---:|---:|---|---:|---:|---:|---:|"]
    for b in boards:
        s = b["study"]
        if not s:
            out.append(f"| {b['name']} | | | | | | | | | {w['none']} |")
            continue
        g, u = s["gen"], s["ups"]
        n_ups = sum(1 for i in s["items"] if i["backup"] == "ups")
        out.append(f"| {b['name']} | {len(s['items']) - n_ups} | {n_ups} | {_n(g['s_marcha_kva'])} | {_n(g['s_arranque_kva'])} | {g['motor'] or '—'} | {_n(g['grupo_kva'])} | {_n(u['ups_kva'])} | {_n(u['bateria_kwh'])} | {_n(s['ats_a'])} |")
    return out


def _circuits(b: dict, w: Dict[str, str]) -> List[str]:
    s = b["study"]
    rows = [f"## {w['circuits']} · {b['name']} ({w['autonomy']}: {_n(s['autonomy_min'])})", "", f"| {w['circuit']} | {w['service']} | {w['kva']} | {w['top']} |", "|---|---|---:|---|"]
    rows += [f"| {i['tag']} | {i['backup']} | {_n(i['kva'])} | {i['topology']} |" for i in s["items"]]
    return rows + [""]


def backup_text(boards: List[dict], lang: str) -> str:
    """The study as Markdown (`boards`: name, study (see `study`) or None): the summary of every board and the essential circuits of those that have them."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    if not any(b["study"] for b in boards):
        return f"# {w['title']}\n\n{w['none'] if boards else w['missing']}\n"
    parts = [f"# {w['title']}", "", w["intro"], "", f"## {w['summary']}", ""] + _summary(boards, w) + [""]
    for b in boards:
        if b["study"]:
            parts += _circuits(b, w)
    return "\n".join(parts + [f"## {w['assume']}", "", f"- {w['a1']}", f"- {w['a2']}", f"- {w['a3']}", f"- {w['a4']}", ""])


def collect(d: Path) -> List[dict]:
    out = []
    for b in studies.collect(d):
        saved = lengths.apply(d, repository.load_input(d, b["id"]) or {})
        board = saved.get("board") or {}
        rows = results.calculation(d, b["id"])["rows"] if b["memo"] else []
        volts = float(board.get("voltage_v") or 400)
        out.append({"id": b["id"], "name": b["name"], "study": study(essential(saved, rows, volts), volts, float(board.get("ups_minutes") if board.get("ups_minutes") is not None else 15)) if rows else None})
    return out


def publish(d: Path) -> bool:
    """Write the generator set and UPS study of the project; False when no requirement asked for it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    return engineering.publish_backup_study(d, backup_text(collect(d), lang))
