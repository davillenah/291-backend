"""What the calculation of a board gave: the table, the upstream board it hangs from and the memo."""

from pathlib import Path
from typing import Optional

from epc.core.fsutil import read_json
from epc.core.hashing import sha256_json
from epc.modules.sld import lengths, repository
from epc.modules.sld.boards import _resolve


def _status(d: Path, bid: str) -> dict:
    """How the last run of the board ended, even while its studies are being made from it."""
    return repository.load_status(d, bid) if bid else {}


def _description(tag: str, saved: dict, detail: dict) -> str:
    """The description of a circuit: the one in the saved data, or the one the calculation carried (a group the standard solutions added has none saved)."""
    return saved.get(tag) or detail.get(tag, {}).get("descripcion", "")


def _feeders(base: Path, name: str) -> list:
    """The acometidas of the last calculation (none when the board has none or it was calculated before they existed)."""
    return read_json(base / f"{name}_acometidas.json", []) or []


def _why(section, d: dict) -> dict:
    """What decided the section of a circuit: the thermal one (Iz >= In), the minimum of its kind of circuit, or the voltage drop (a section larger than both)."""
    thermal, minimum = d.get("s_termica_mm2"), d.get("seccion_min_mm2")
    floor = max(x for x in (thermal, minimum, 0) if x is not None)
    governs = "voltage_drop" if section and section > floor else "minimum" if minimum is not None and minimum > (thermal or 0) else "thermal"
    return {"governs": governs, "thermal_mm2": thermal, "minimum_mm2": minimum, "in_a": d.get("in_a"), "iz_a": d.get("iz_a"), "limit_pct": d.get("limite_pct"), "du_pct": d.get("du_propia_pct")}


def cable_text(section, d: dict, cable_type: str = "tetra_sep") -> str:
    """The cable of a circuit the way the single-line diagram writes it: `3x150/75 mm² + PE 75 mm²` (phases, neutral and protective conductor by the type of cable); empty while the calculation has no section."""
    if not section:
        return ""
    pe = "–" if d.get("pe_mm2") is None else f"{d['pe_mm2']:g}"
    neutral = "–" if d.get("neutro_mm2") is None else d["neutro_mm2"]
    if d.get("fases") == 1:
        return {"tetra_inc": f"2x{section} mm²"}.get(cable_type, f"2x{section} + PE {pe} mm²")
    forms = {"unifilar": f"3x1x{section} + 1x{neutral} + PE {pe} mm²", "tetra_inc": f"3x{section}/2x{pe} mm²"}
    return forms.get(cable_type, f"3x{section}/{neutral} mm² + PE {pe} mm²")


def _write_cables(rows: list, detail: dict, saved: dict) -> None:
    """Put on each row the cable written the way the diagram writes it (the type of cable is a datum of the circuit)."""
    types = {c["tag"]: c.get("cable_type") or "tetra_sep" for c in saved.get("circuits", [])}
    for r in rows:
        r["cable"] = cable_text(r.get("S"), detail.get(r["tag"], {}), types.get(r["tag"], "tetra_sep"))


def calculation(d: Path, bid: str = "") -> dict:
    """Result of the last calculation: one row per circuit (what the diagram was drawn from) and the criteria that governed it."""
    bid = _resolve(d, bid)
    st = _status(d, bid)
    name = st.get("name")
    base = repository.pkg(d) / "calc"
    calc = read_json(base / f"{name}_dimensionado.json", None) if name else None
    if not calc:
        return {"rows": [], "criteria": None}
    detail = read_json(base / f"{name}_dimensionado_detalle.json", {}) or {}
    crit = read_json(base / f"{name}_criterios.json", {}) or {}
    saved = (repository.load_input(d, bid) if bid else None) or {"circuits": []}
    desc = {c["tag"]: c.get("description", "") for c in saved.get("circuits", [])}
    rows = [{"tag": t, "description": _description(t, desc, detail), **v, **{k: detail.get(t, {}).get(k) for k in ("tipo", "limite_pct", "du_propia_pct", "iz_a", "cumple", "metodo", "material", "aislacion", "cadena", "p_kw", "fp", "padre", "largo_m", "fases")}, "why": _why(v.get("S"), detail.get(t, {}))} for t, v in calc.items()]
    _write_cables(rows, detail, saved)
    return {"rows": rows, "feeders": _feeders(base, name),
            "criteria": {"limits_pct": crit.get("limites_pct"), "conductor": crit.get("conductor"), "rcd_ma": crit.get("rcd_ma")}}


def _calculated(data: dict) -> dict:
    """What the calculation is made from: the data of the board without where its drawings were moved to by hand (that does not change what is calculated)."""
    return {k: v for k, v in data.items() if k != "layout"}


def _hash(d: Path, data: dict) -> str:
    """Fingerprint of what a calculation was made from: the board data and the document of standard solutions in force for the project (a change in either makes the memo stale)."""
    return sha256_json([_calculated(data), repository.solutions_digest(d)])[:16]


def _upstream(d: Path, board: dict) -> Optional[dict]:
    """The circuit of the upstream board that feeds this one (its cable, protection and drop), when that board was already calculated."""
    up, tag = (board.get("supplied_from") or "").strip(), (board.get("supply_tag") or "").strip()
    if not up or up not in repository.board_ids(d):
        return None
    data = repository.load_input(d, up) or {}
    name = ((data.get("board") or {}).get("name")) or up
    info = {"board": name, "tag": tag, "length_m": None}
    st = repository.load_status(d, up)
    calc = read_json(repository.pkg(d) / "calc" / f"{st.get('name')}_dimensionado.json", {}) if st.get("name") else {}
    detail = read_json(repository.pkg(d) / "calc" / f"{st.get('name')}_dimensionado_detalle.json", {}) if st.get("name") else {}
    if tag and tag in calc:
        circ = next((c for c in data.get("circuits", []) if c["tag"] == tag), {})
        info.update(calc[tag], length_m=circ.get("length_m"), ruta=(detail.get(tag) or {}).get("ruta") or [], ruta_limitante=(detail.get(tag) or {}).get("ruta_limitante"))
    return info


def _outdated(st: dict, d: Path, saved: Optional[dict]) -> bool:
    """Whether the last generation (memo or diagram) was made from other data than the board has now. It does not depend on the memo file being there: files generated before the memo existed are told apart too."""
    return bool(saved) and st.get("state") == "done" and bool(st.get("input_hash")) and st["input_hash"] != _hash(d, lengths.apply(d, saved))


def _engineering_paths(files: list) -> list:
    """Where the engineering viewer finds the memo files (relative to the engineering workspace)."""
    return [f"{repository.DISCIPLINE}/{repository.PACKAGE}/{f}" for f in files]


def memo(d: Path, bid: str = "") -> dict:
    """Calculation memo and summary of the board (what the last calculation produced) and whether the data changed since."""
    bid = _resolve(d, bid)
    st = _status(d, bid)
    saved = repository.load_input(d, bid) if bid else None
    base = repository.pkg(d) / "calc"
    m = read_json(base / f"{st.get('name')}_memoria.json", None) if st.get("name") and st.get("state") == "done" else None
    if not m or not saved:
        return {"available": False, "stale": False, "outdated": _outdated(st, d, saved), "memo": None, "files": []}
    stale = st.get("input_hash") != _hash(d, lengths.apply(d, saved))                # a change in the plan that alters a length makes the memo stale
    files = [f for f in (f"docs/{st['name']}_MC.md", f"docs/{st['name']}_SP.md") if (repository.pkg(d) / f).is_file()]
    return {"available": True, "stale": stale, "outdated": stale, "memo": m, "files": files, "paths": _engineering_paths(files), "finished": st.get("finished")}
