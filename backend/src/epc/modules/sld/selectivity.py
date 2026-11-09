"""The protection coordination (selectivity) study of the project, made from the pairs of protections in series that the memo of each board already checked (single source): it only puts them together."""
from typing import Dict, List

from epc.modules.sld.studies import _n

TEXT: Dict[str, Dict[str, str]] = {
    "es": {"title": "Estudio de selectividad de protecciones", "intro": "Resultado, por tablero, de coordinar las protecciones en serie: relación térmica entre calibres y selectividad magnética hasta la Icc de las barras.",
           "summary": "Resumen", "board": "Tablero", "pairs": "Pares", "total": "Total", "partial": "Parcial", "review": "Revisar", "state": "Estado", "ok": "Cumple", "fails": "Revisar", "none": "Sin memoria",
           "stale": "Memoria desactualizada", "findings": "Hallazgos", "no_findings": "Todos los pares tienen selectividad total.", "detail": "Detalle de", "up": "Aguas arriba", "down": "Aguas abajo",
           "in": "In (A)", "ratio": "Relación", "until": "Selectiva hasta (A)", "icc": "Icc (A)", "result": "Resultado", "assume": "Supuestos", "missing": "Todavía no hay ningún tablero calculado.",
           "rule": "La relación térmica mínima entre calibres y el valor de disparo magnético de la protección de arriba salen de las bandas normativas; el fabricante puede ser más estrecho. La selectividad parcial se confirma con las tablas del fabricante."},
    "en": {"title": "Protection coordination study", "intro": "Result, board by board, of coordinating the protections in series: thermal ratio between ratings and magnetic selectivity up to the Icc of the bars.",
           "summary": "Summary", "board": "Board", "pairs": "Pairs", "total": "Total", "partial": "Partial", "review": "Review", "state": "State", "ok": "Complies", "fails": "Review", "none": "No memo",
           "stale": "Memo out of date", "findings": "Findings", "no_findings": "All the pairs have total selectivity.", "detail": "Detail of", "up": "Upstream", "down": "Downstream",
           "in": "In (A)", "ratio": "Ratio", "until": "Selective up to (A)", "icc": "Icc (A)", "result": "Result", "assume": "Assumptions", "missing": "No board has been calculated yet.",
           "rule": "The minimum thermal ratio between ratings and the magnetic trip value of the upstream protection come from the normative bands; the manufacturer may be narrower. Partial selectivity is confirmed with the manufacturer tables."},
}


def _counts(pairs: List[dict]) -> Dict[str, int]:
    return {k: sum(1 for p in pairs if p["resultado"] == k) for k in ("total", "parcial", "revisar")}


def _summary(boards: List[dict], w: Dict[str, str]) -> List[str]:
    rows = [f"| {w['board']} | {w['pairs']} | {w['total']} | {w['partial']} | {w['review']} | {w['state']} |", "|---|---:|---:|---:|---:|---|"]
    for b in boards:
        if not b["memo"]:
            rows.append(f"| {b['name']} | | | | | {w['none']} |")
            continue
        pairs = b["memo"].get("selectividad") or []
        c = _counts(pairs)
        state = w["stale"] if b["stale"] else w["ok"] if not c["revisar"] else w["fails"]
        rows.append(f"| {b['name']} | {len(pairs)} | {c['total']} | {c['parcial']} | {c['revisar']} | {state} |")
    return rows


def _findings(boards: List[dict], w: Dict[str, str]) -> List[str]:
    out = [f"- **{b['name']} · {p['aguas_arriba']} → {p['aguas_abajo']}** ({p['resultado']}): {p['nota']}" for b in boards for p in b["memo"].get("selectividad") or [] if p["resultado"] != "total"]
    return out or [w["no_findings"]]


def _detail(b: dict, w: Dict[str, str]) -> List[str]:
    pairs = b["memo"].get("selectividad") or []
    if not pairs:
        return []
    rows = [f"| {w['up']} | {w['down']} | {w['in']} | {w['ratio']} | {w['until']} | {w['icc']} | {w['result']} |", "|---|---|---|---:|---:|---:|---|"]
    for p in pairs:
        rows.append(f"| {p['aguas_arriba']} | {p['aguas_abajo']} | {_n(p['In_arriba'])} / {_n(p['In_abajo'])} | {_n(p['relacion_termica'])} | {_n(p['is_a'])} | {_n(p['icc_a'])} | {p['resultado']} |")
    return [f"## {w['detail']} {b['name']}", ""] + rows + [""]


def selectivity_text(boards: List[dict], lang: str) -> str:
    """The study as Markdown (`boards`: name, memo (or None), stale): summary by board, what is not total, and the pairs of each board."""
    w = TEXT["es" if str(lang).startswith("es") else "en"]
    done = [b for b in boards if b["memo"]]
    if not done:
        return f"# {w['title']}\n\n{w['missing']}\n"
    parts = [f"# {w['title']}", "", w["intro"], "", f"## {w['summary']}", ""] + _summary(boards, w) + ["", f"## {w['findings']}", ""] + _findings(done, w) + [""]
    for b in done:
        parts += _detail(b, w)
    return "\n".join(parts + [f"## {w['assume']}", "", f"- {w['rule']}"]) + "\n"
