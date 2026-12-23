"""The earthing study of the project, made from the memos of the boards (the scheme, the differential and the cables are single-source there) and the earth data of the head board
(the resistance of the earth electrode, or the resistivity of the soil to propose one). The calculation is the engine's (`epc_aea90364.aea_earthing`); this module only puts it together."""
import math
from pathlib import Path
from typing import Dict, List, Optional

from epc.modules.engineering import public as engineering
from epc.modules.projects import public as projects
from epc.modules.sld import repository, studies
from epc.modules.sld.studies import _n

ROD_LENGTH_M, ROD_DIAMETER_M = 2.4, 0.016            # the electrode proposed when only the soil is known: one 2.4 m rod of 16 mm (a typical commercial one), rods far enough apart not to disturb each other

TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Estudio de puesta a tierra", "intro": "Esquema de conexión a tierra de cada tablero, tiempos máximos de desconexión, resistencia de la toma de tierra que exige el diferencial y conductores de protección (PE) de los circuitos.",
           "scheme": "Esquema y desconexión", "board": "Tablero", "system": "Esquema", "un": "U0 (V)", "t_max": "Desconexión máx. (s)", "t_sec": "Seccionales máx. (s)", "rcd": "Diferencial (mA)", "ra": "Ra máx. (Ω)",
           "na": "no aplica", "it": "IT: la primera falla no desconecta; se vigila con un monitor de aislación y la segunda falla se verifica como un TN o un TT según la puesta a tierra de las masas.",
           "electrode": "Toma de tierra", "earth": "Resistencia de la toma (Ω)", "rho": "Resistividad del suelo (Ω·m)", "result": "Resultado", "complies": "Cumple", "fails": "No cumple: baja la resistencia de la toma",
           "proposal": "Propuesta: {n} jabalinas de {l} m × Ø{d} mm en paralelo (una sola da {r} Ω)", "pending": "Sin dato: cargar en el tablero la resistencia de la toma o la resistividad del suelo",
           "not_tt": "En {s} la resistencia de la toma no fija la desconexión: se mide igual y debe ser baja", "pe": "Conductores de protección (PE)", "circuit": "Circuito", "phase": "Fase (mm²)", "pe_s": "PE (mm²)",
           "equi": "Equipotencialidad", "equi_text": "El conductor de equipotencialidad principal se dimensiona con el PE más grande de la instalación ({pe} mm², tablero {board}) según la regla de la norma: la mitad del PE, no menos de {lo} mm² ni más de {hi} mm². Conductor de equipotencialidad principal: {eq} mm² de cobre (valores típicos, a confirmar en la página de normas).",
           "assume": "Supuestos", "a1": "El PE es del mismo material que la fase (cobre); con otro material se corrige con la relación de k.", "a2": "Las jabalinas propuestas están a más de dos veces su largo entre sí (sin interferencia).",
           "a3": "La resistencia de la toma tiene que medirse en obra: aquí se usa la que se carga en el tablero.", "missing": "Todavía no hay ningún tablero calculado."},
    "en": {"title": "Earthing study", "intro": "Earthing scheme of each board, maximum disconnection times, the earth electrode resistance the differential asks for and the protective conductors (PE) of the circuits.",
           "scheme": "Scheme and disconnection", "board": "Board", "system": "Scheme", "un": "U0 (V)", "t_max": "Max. disconnection (s)", "t_sec": "Sectional max. (s)", "rcd": "Differential (mA)", "ra": "Max. Ra (Ω)",
           "na": "n/a", "it": "IT: the first fault does not disconnect; it is watched by an insulation monitor and the second fault is checked like a TN or a TT depending on how the exposed parts are earthed.",
           "electrode": "Earth electrode", "earth": "Electrode resistance (Ω)", "rho": "Soil resistivity (Ω·m)", "result": "Result", "complies": "Complies", "fails": "Does not comply: lower the electrode resistance",
           "proposal": "Proposal: {n} rods of {l} m × Ø{d} mm in parallel (one alone gives {r} Ω)", "pending": "No data: enter the electrode resistance or the soil resistivity on the board",
           "not_tt": "In {s} the electrode resistance does not set the disconnection: it is measured all the same and must be low", "pe": "Protective conductors (PE)", "circuit": "Circuit", "phase": "Phase (mm²)", "pe_s": "PE (mm²)",
           "equi": "Equipotential bonding", "equi_text": "The main bonding conductor is sized from the largest PE of the installation ({pe} mm², board {board}) by the rule of the standard: half of the PE, not less than {lo} mm² nor more than {hi} mm². Main bonding conductor: {eq} mm² of copper (typical values, to confirm on the norms page).",
           "assume": "Assumptions", "a1": "The PE is of the same material as the phase (copper); another material is corrected with the k ratio.", "a2": "The proposed rods are more than twice their length apart (no interference).",
           "a3": "The electrode resistance has to be measured on site: the one entered on the board is used here.", "missing": "No board has been calculated yet."},
}


def _scheme(system: str) -> Optional[str]:
    """The table of the standard a scheme uses: TN (TN-S, TN-C-S) or TT; None for IT."""
    return "TT" if system == "TT" else "TN" if system.startswith("TN") else None


def _phase_volts(board: dict) -> float:
    v = float(board.get("voltage_v") or 380)
    return round(v / math.sqrt(3.0))


def _times(scheme: Optional[str], u0: float) -> tuple:
    from epc_aea90364 import aea_earthing as E
    if scheme is None:
        return None, None
    try:
        return E.tiempo_desconexion_max_s(scheme, max(u0, 50.0)), E.tiempo_seccional_max_s(scheme)
    except ValueError:
        return None, E.tiempo_seccional_max_s(scheme)               # a voltage outside the table: only the sectional time


def _ra_max(rcd_ma) -> Optional[float]:
    from epc_aea90364 import aea_earthing as E
    return round(E.ra_maxima(float(rcd_ma) / 1000.0)["adoptada"], 1) if rcd_ma else None


def _scheme_rows(boards: List[dict], w: Dict[str, str]) -> List[str]:
    rows = [f"| {w['board']} | {w['system']} | {w['un']} | {w['t_max']} | {w['t_sec']} | {w['rcd']} | {w['ra']} |", "|---|---|---:|---:|---:|---:|---:|"]
    for b in boards:
        m = b["memo"]
        scheme, u0 = _scheme(m["board"]["system"]), _phase_volts(m["board"])
        t_max, t_sec = _times(scheme, u0)
        rcd = m["criteria"].get("rcd_ma")
        ra = _ra_max(rcd) if scheme == "TT" else None
        rows.append(f"| {b['name']} | {m['board']['system']} | {_n(u0)} | {_n(t_max) if t_max is not None else w['na']} | {_n(t_sec) if t_sec is not None else w['na']} | {_n(rcd)} | {_n(ra) if ra is not None else w['na']} |")
    return rows


def _rods(rho: float, ra: float) -> Optional[dict]:
    """How many rods in parallel bring the electrode under `ra` (None when the soil is not known)."""
    from epc_aea90364 import aea_earthing as E
    if rho <= 0 or ra <= 0:
        return None
    one = E.resistance_rod(rho, ROD_LENGTH_M, ROD_DIAMETER_M)
    return {"n": max(1, math.ceil(one / ra)), "one": round(one, 1)}


def _electrode_line(b: dict, w: Dict[str, str]) -> str:
    m = b["memo"]
    scheme, ra = _scheme(m["board"]["system"]), _ra_max(m["criteria"].get("rcd_ma"))
    earth, rho = float(b["earth_ohm"] or 0), float(b["soil_rho"] or 0)
    if scheme != "TT" or ra is None:
        return w["not_tt"].format(s=m["board"]["system"]) + (f" ({w['earth']}: {_n(earth)})" if earth else "")
    if earth > 0:
        return f"{w['earth']}: {_n(earth)} ≤ {_n(ra)} → " + (w["complies"] if earth <= ra else w["fails"])
    rods = _rods(rho, ra)
    return w["proposal"].format(n=rods["n"], l=_n(ROD_LENGTH_M), d=_n(ROD_DIAMETER_M * 1000), r=_n(rods["one"])) if rods else w["pending"]


def _electrodes(boards: List[dict], w: Dict[str, str]) -> List[str]:
    return [f"- **{b['name']}**: {_electrode_line(b, w)}" for b in boards]


def _pe(section) -> Optional[float]:
    from epc_aea90364 import aea_earthing as E
    return None if not section else float(E.seccion_pe_mm2(float(section)))


def _pe_rows(boards: List[dict], w: Dict[str, str]) -> List[str]:
    rows = [f"| {w['board']} | {w['circuit']} | {w['phase']} | {w['pe_s']} |", "|---|---|---:|---:|"]
    for b in boards:
        for c in b["memo"]["circuits"]:
            s = (c.get("externo") or {}).get("S_mm2")
            rows.append(f"| {b['name']} | {c['tag']} | {_n(s)} | {_n(_pe(s))} |")
    return rows


def _largest_pe(boards: List[dict]) -> Optional[tuple]:
    found = [(_pe((c.get("externo") or {}).get("S_mm2")) or 0.0, b["name"]) for b in boards for c in b["memo"]["circuits"]]
    return max(found, default=None)


def _equi(w: Dict[str, str], big: Optional[tuple]) -> str:
    """The main bonding conductor from the largest PE (engine's rule); the missing text while there is no PE."""
    from epc_aea90364 import aea_earthing as E
    from epc_aea90364 import aea_tables as T
    if not big or not big[0]:
        return w["missing"]
    c = T.constante("equipotencialidad_principal")
    return w["equi_text"].format(pe=_n(big[0]), board=big[1], lo=_n(c["minimo_mm2"]), hi=_n(c["maximo_mm2"]), eq=_n(E.seccion_equipotencial_principal_mm2(big[0])))


def earthing_text(boards: List[dict], lang: str) -> str:
    """The study as Markdown (`boards`: name, memo (or None), earth_ohm, soil_rho): scheme and times, the electrode against the differential, the PE of every circuit and the bonding."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    done = [b for b in boards if b["memo"]]
    if not done:
        return f"# {w['title']}\n\n{w['missing']}\n"
    parts = [f"# {w['title']}", "", w["intro"], "", f"## {w['scheme']}", ""] + _scheme_rows(done, w) + [""]
    if any(_scheme(b["memo"]["board"]["system"]) is None for b in done):
        parts += [w["it"], ""]
    parts += [f"## {w['electrode']}", ""] + _electrodes(done, w) + ["", f"## {w['pe']}", ""] + _pe_rows(done, w) + [""]
    big = _largest_pe(done)
    parts += [f"## {w['equi']}", "", _equi(w, big), "", f"## {w['assume']}", "", f"- {w['a1']}", f"- {w['a2']}", f"- {w['a3']}", ""]
    return "\n".join(parts)


def collect(d: Path) -> List[dict]:
    """The boards of the project with their memo and the earth data they hold."""
    out = []
    for b in studies.collect(d):
        board = (repository.load_input(d, b["id"]) or {}).get("board") or {}
        out.append({**b, "earth_ohm": board.get("earth_ohm") or 0, "soil_rho": board.get("soil_rho") or 0})
    return out


def publish(d: Path) -> bool:
    """Write the earthing study of the project; False when no requirement asked for it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    return engineering.publish_earthing_study(d, earthing_text(collect(d), lang))
