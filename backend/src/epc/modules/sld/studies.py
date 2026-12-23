"""The studies of the whole project made from the memos of its boards: the short-circuit study (what each board and each protection withstands, board by board). The numbers are the ones the memo of
each board calculated (single source): this module only puts them together, in the language of the project."""
from pathlib import Path
from typing import Dict, List, Optional

from epc.modules.engineering import public as engineering
from epc.modules.projects import public as projects
from epc.modules.sld import barsicc, cablelist, loadschedule, repository
from epc.modules.sld.results import memo

TEXT: Dict[str, Dict[str, str]] = {
    "es": {
        "title": "Estudio de cortocircuito", "intro": "Resultado, por tablero, de verificar el poder de corte de cada protección frente a la corriente de cortocircuito de las barras y de garantizar el disparo magnético con la corriente mínima al final del circuito.",
        "summary": "Resumen", "board": "Tablero", "system": "Esquema", "icc": "Icc barras (kA)", "circuits": "Circuitos", "icu_bad": "Poder de corte insuficiente", "trip_bad": "Disparo no garantizado", "state": "Estado",
        "ok": "Cumple", "fails": "Revisar", "stale": "Memoria desactualizada", "none": "Sin memoria", "findings": "Hallazgos", "no_findings": "Ninguna protección tiene un poder de corte menor que la Icc de sus barras y todas disparan con la Icc mínima.",
        "detail": "Detalle de", "tag": "TAG", "device": "Dispositivo", "curve": "Curva", "in": "In (A)", "icu": "Icu (kA)", "icc_min": "Icc mín (A)", "kin": "k·In (A)", "trip": "Disparo", "icu_ok": "Poder de corte",
        "yes": "sí", "no": "NO", "unknown": "—", "assume": "Supuestos", "source": "La Icc de las barras de un tablero alimentado por otro se sigue desde las barras de arriba, restando el cable que los une (cobre, X = 0,08 Ω/km); el tablero de cabecera con red o transformador la calcula de ellos (Sk de la red, uk del transformador), y sin esos datos usa la declarada. Máxima: c = 1,05 y cobre a 20 °C; mínima: c = 0,95 y cobre a 70 °C; pico: κ·√2·Ik″. Los factores están por verificar contra la norma.", "chain": "Icc de las barras desde la alimentación", "declared": "Declarada (kA)", "calculated": "Máxima calculada (kA)", "minimum": "Mínima (kA)", "peak": "Pico ip (kA)", "network": "Red / transformador", "feeder": "Alimentado por", "cable": "Cable", "low_declared": "{board}: la Icc declarada ({declared} kA) es menor que la que llega por el cable ({calc} kA): las protecciones se verificaron contra una corriente menor.",
        "missing": "Todavía no hay ningún tablero calculado.", "fail_icu": "poder de corte {icu} kA menor que la Icc {icc} kA", "fail_trip": "Icc mínima {min} A menor que {k}·In = {need} A",
    },
    "en": {
        "title": "Short-circuit study", "intro": "Result, board by board, of checking the breaking capacity of each protection against the short-circuit current at the bars and of guaranteeing the magnetic trip with the minimum current at the end of the circuit.",
        "summary": "Summary", "board": "Board", "system": "System", "icc": "Icc bars (kA)", "circuits": "Circuits", "icu_bad": "Breaking capacity too low", "trip_bad": "Trip not guaranteed", "state": "State",
        "ok": "Complies", "fails": "Review", "stale": "Memo out of date", "none": "No memo", "findings": "Findings", "no_findings": "No protection has a breaking capacity below the Icc of its bars and all of them trip with the minimum Icc.",
        "detail": "Detail of", "tag": "TAG", "device": "Device", "curve": "Curve", "in": "In (A)", "icu": "Icu (kA)", "icc_min": "Icc min (A)", "kin": "k·In (A)", "trip": "Trip", "icu_ok": "Breaking capacity",
        "yes": "yes", "no": "NO", "unknown": "—", "assume": "Assumptions", "source": "The Icc at the bars of a board fed by another one is followed from the bars above, subtracting the cable between them (copper, X = 0.08 Ω/km); a head board with a network or a transformer gets it from them (network Sk, transformer uk), and without those data it uses the declared one. Maximum: c = 1.05 and copper at 20 °C; minimum: c = 0.95 and copper at 70 °C; peak: κ·√2·Ik″. The factors are still to be verified against the standard.", "chain": "Icc at the bars from the supply", "declared": "Declared (kA)", "calculated": "Maximum calculated (kA)", "minimum": "Minimum (kA)", "peak": "Peak ip (kA)", "network": "Network / transformer", "feeder": "Fed from", "cable": "Cable", "low_declared": "{board}: the declared Icc ({declared} kA) is lower than the one that arrives through the cable ({calc} kA): the protections were checked against a smaller current.",
        "missing": "No board has been calculated yet.", "fail_icu": "breaking capacity {icu} kA below the Icc {icc} kA", "fail_trip": "minimum Icc {min} A below {k}·In = {need} A",
    },
}


def _n(x) -> str:
    """A number as the study writes it: no decimals for whole values, one comma-free decimal otherwise; a dash when unknown."""
    if x is None:
        return "—"
    v = round(float(x), 3)
    return str(int(v)) if v == int(v) else f"{v:.1f}"


def _yes(flag, w: Dict[str, str]) -> str:
    return w["unknown"] if flag is None else w["yes"] if flag else w["no"]


def _checks(circuits: List[dict]) -> List[tuple]:
    """(circuit, protection) of the circuits that fail in breaking capacity or in magnetic trip."""
    return [(c, c["proteccion"]) for c in circuits if not c["proteccion"]["icu_ok"] or c["proteccion"]["disparo_ok"] is False]


def _board_rows(boards: List[dict], w: Dict[str, str]) -> List[str]:
    rows = [f"| {w['board']} | {w['system']} | {w['icc']} | {w['circuits']} | {w['icu_bad']} | {w['trip_bad']} | {w['state']} |", "|---|---|---:|---:|---:|---:|---|"]
    for b in boards:
        m = b["memo"]
        if not m:
            rows.append(f"| {b['name']} | | | | | | {w['none']} |")
            continue
        bad = _checks(m["circuits"])
        icu = sum(1 for _, p in bad if not p["icu_ok"])
        trip = sum(1 for _, p in bad if p["disparo_ok"] is False)
        state = w["stale"] if b["stale"] else w["ok"] if not bad else w["fails"]
        rows.append(f"| {b['name']} | {m['board']['system']} | {_n(m['board']['icc_ka'])} | {len(m['circuits'])} | {icu} | {trip} | {state} |")
    return rows


def _findings(boards: List[dict], w: Dict[str, str]) -> List[str]:
    out = []
    for b in boards:
        for c, p in _checks(b["memo"]["circuits"] if b["memo"] else []):
            why = []
            if not p["icu_ok"]:
                why.append(w["fail_icu"].format(icu=_n(p["icu_ka"]), icc=_n(p["icc_a"] / 1000)))
            if p["disparo_ok"] is False:
                why.append(w["fail_trip"].format(min=_n(p["icc_min_a"]), k=_n(p["k_max"]), need=_n(p["k_max"] * p["In"])))
            out.append(f"- **{b['name']} · {c['tag']}**: " + "; ".join(why) + ".")
    return out


def _detail(b: dict, w: Dict[str, str]) -> List[str]:
    rows = [f"| {w['tag']} | {w['device']} | {w['curve']} | {w['in']} | {w['icu']} | {w['icu_ok']} | {w['icc_min']} | {w['kin']} | {w['trip']} |", "|---|---|---|---:|---:|---|---:|---:|---|"]
    for c in b["memo"]["circuits"]:
        p = c["proteccion"]
        rows.append(f"| {c['tag']} | {p['disp']} | {p['curva']} | {_n(p['In'])} | {_n(p['icu_ka'])} | {_yes(p['icu_ok'], w)} | {_n(p['icc_min_a'])} | {_n(p['k_max'] * p['In'])} | {_yes(p['disparo_ok'], w)} |")
    return [f"## {w['detail']} {b['name']}", "", f"{w['icc']}: {_n(b['memo']['board']['icc_ka'])}", ""] + rows + [""]


def _chain_rows(boards: List[dict], chain: Dict[str, dict], w: Dict[str, str]) -> List[str]:
    """The table of the boards fed by another one: the Icc declared, the one that arrives through the cable and the cable."""
    fed = [(b, chain[b["id"]]) for b in boards if chain.get(b["id"], {}).get("calculated_ka")]
    if not fed:
        return []
    rows = [f"| {w['board']} | {w['feeder']} | {w['cable']} | {w['declared']} | {w['calculated']} | {w['minimum']} | {w['peak']} |", "|---|---|---|---:|---:|---:|---:|"]
    for b, c in fed:
        cable = f"{_n(c['section_mm2'])} mm² × {_n(c['length_m'])} m" if c.get("section_mm2") else "—"
        rows.append(f"| {b['name']} | {w['network'] if c['from'] == 'source' else c['from']} | {cable} | {_n(c['declared_ka'])} | {_n(c['calculated_ka'])} | {_n(c.get('min_ka'))} | {_n(c.get('peak_ka'))} |")
    return [f"## {w['chain']}", ""] + rows + [""]


def _chain_findings(boards: List[dict], chain: Dict[str, dict], w: Dict[str, str]) -> List[str]:
    """The boards whose declared Icc is lower than the one the supply gives them."""
    out = []
    for b in boards:
        c = chain.get(b["id"], {})
        if c.get("calculated_ka") and c.get("declared_ka") is not None and float(c["declared_ka"]) < float(c["calculated_ka"]):
            out.append("- " + w["low_declared"].format(board=b["name"], declared=_n(c["declared_ka"]), calc=_n(c["calculated_ka"])))
    return out


def short_circuit_text(boards: List[dict], lang: str, chain: Optional[Dict[str, dict]] = None) -> str:
    """The study as Markdown: the summary by board, the Icc followed from the supply, what fails, and the table of each board (`boards`: id, name, memo (or None), stale; `chain`: `barsicc.follow`)."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    done = [b for b in boards if b["memo"]]
    if not done:
        return f"# {w['title']}\n\n{w['missing']}\n"
    chain = chain or {}
    found = _chain_findings(boards, chain, w)
    parts = [f"# {w['title']}", "", w["intro"], "", f"## {w['summary']}", ""] + _board_rows(boards, w) + [""] + _chain_rows(boards, chain, w) + [f"## {w['findings']}", ""] + ((found + _findings(done, w)) or [w["no_findings"]]) + [""]
    for b in done:
        parts += _detail(b, w)
    parts += [f"## {w['assume']}", ""] + [f"- {s}" for s in [w["source"]] + list(done[0]["memo"].get("supuestos", []))]
    return "\n".join(parts) + "\n"


def collect(d: Path) -> List[dict]:
    """The boards of the project with the memo each one has now."""
    out = []
    for bid in repository.board_ids(d):
        m = memo(d, bid)
        name = ((repository.load_input(d, bid) or {}).get("board") or {}).get("name") or bid
        out.append({"id": bid, "name": name, "memo": m["memo"] if m["available"] else None, "stale": bool(m.get("stale"))})
    return out


def publish_short_circuit(d: Path) -> bool:
    """Write the short-circuit study of the project from the memos of its boards; False when no requirement asked for it."""
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    return engineering.publish_short_circuit_study(d, short_circuit_text(collect(d), lang, barsicc.follow(d)))


def publish_selectivity(d: Path) -> bool:
    """Write the protection coordination study of the project from the memos of its boards; False when no requirement asked for it."""
    from epc.modules.sld.selectivity import selectivity_text
    lang = "es" if str(projects.read_meta(d).get("locale", "es")).startswith("es") else "en"
    return engineering.publish_selectivity_study(d, selectivity_text(collect(d), lang))


def publish_all(d: Path) -> List[str]:
    """Make every document of the project that comes from the memos of the boards again; the documents written (the ones no requirement asked for are not)."""
    from epc.modules.sld import backup, earthing, reactive, report, motors, hvac, lightning
    made = [("short_circuit_study", publish_short_circuit(d)), ("selectivity_study", publish_selectivity(d)), ("earthing_study", earthing.publish(d)), ("reactive_study", reactive.publish(d)), ("backup_study", backup.publish(d)), ("electrical_report", report.publish(d)), ("power_study", motors.publish(d)), ("hvac_power_study", hvac.publish(d)), ("lightning_study", lightning.publish(d)), ("load_schedule", loadschedule.publish(d))]
    return [k for k, ok in made if ok] + cablelist.publish(d)


def refresh(d: Path, status: dict, diagrams: str) -> None:
    """Make the studies of the project again from the memos of its boards, when a run that makes memos has just finished well (a calculation alone does not)."""
    if status.get("state") == "done" and diagrams != "calc":
        publish_all(d)
