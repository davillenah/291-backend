"""Public interface of the engineering module."""
from pathlib import Path
from typing import Any, Optional

from epc.core import folders
from epc.modules.engineering import repository, service


def criterion_value(project_dir: Path, key: str, discipline: str = "electrical") -> Optional[Any]:
    """Current value of a design criterion of the project (override or base value); None when it does not exist."""
    try:
        return next((i["value"] for i in service.criteria_view(project_dir, discipline)["items"] if i["id"] == key), None)
    except Exception:                                    # noqa: BLE001 - no catalog for this jurisdiction/discipline
        return None




def criteria_values(project_dir: Path, discipline: str = "electrical") -> dict:
    """Current design criteria of the project as {criterion id: value} (overrides applied over the base values); {} when there is no catalog."""
    try:
        return {i["id"]: i["value"] for i in service.criteria_view(project_dir, discipline)["items"]}
    except Exception:                                    # noqa: BLE001
        return {}


def criteria_validated(project_dir: Path, discipline: str = "electrical") -> bool:
    """True when the base values of the design criteria were validated against the standards (False when pending or when there is no catalog)."""
    try:
        return bool(service.criteria_view(project_dir, discipline)["validated"])
    except Exception:                                    # noqa: BLE001
        return False


def issuable(project_dir: Path) -> list:
    """Sources that can be issued: [{id, name, discipline, package, kind: drawing|document, files: {format: Path or make(dst)}}]."""
    return repository.issuable(project_dir)


def register_issuable(provider) -> None:
    """A module offers what it can issue: `provider(project_dir)` gives candidates; a file may be a function that makes it when the transmittal is issued."""
    repository.register_issuable(provider)


__all__ = ["criterion_value", "criteria_values", "criteria_validated", "issuable", "register_issuable"]


def circuits(project_dir: Path) -> list:
    """The circuits that come out of the load list and its analysis, in order: [{circuit, parent, description, load, unit, group, topology, length_m, tag, system}]; the engine's name of a topology is `engine_topology`."""
    from epc.modules.engineering import analysis
    return analysis.circuits(project_dir)


def engine_topology(value: str) -> str:
    from epc.modules.engineering import tables
    return tables.engine_topology(value)


def add_engineering_loads(project_dir: Path, rows: list) -> list:
    """Add loads the engineering adds (not the client's list): they go through the analysis, the circuit list, the calculation and the memos like the others."""
    from epc.modules.engineering import extra_loads
    return extra_loads.append(project_dir, rows)


def engineering_loads(project_dir: Path) -> list:
    """The loads the engineering added, as they were saved."""
    from epc.modules.engineering import extra_loads
    return extra_loads.read(project_dir)


def next_engineering_tags(project_dir: Path, count: int) -> list:
    from epc.modules.engineering import extra_loads
    return extra_loads.next_tags(project_dir, count)


def change_files(project_dir: Path) -> list:
    """The files (paths of the project) a change of the loads touches: what a snapshot keeps to undo it."""
    from epc.modules.engineering import extra_loads, sources
    analysis = sources.path_of(project_dir, "load_analysis")
    rels = [extra_loads.file_of(project_dir), folders.workspace(project_dir) / "01-input" / "boards.csv"] + ([analysis] if analysis else [])
    return [p.relative_to(project_dir).as_posix() for p in rels]


def documents_ready(project_dir: Path, keys) -> bool:
    """Whether every document of `keys` (electrical) is registered in the project and ready to issue."""
    from epc.modules.engineering import sources
    return all(sources.is_ready(project_dir, k) for k in keys)


def publish_circuit_list(project_dir: Path) -> bool:
    """Write the circuit list (a document the platform makes from the analysis, each circuit naming its board) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import analysis, sources, tables
    return sources.write_generated(project_dir, "circuit_list", tables.template("circuit_list", analysis.circuit_list(project_dir)))


def publish_short_circuit_study(project_dir: Path, text: str) -> bool:
    """Write the short-circuit study (a document the platform makes from the memos of the boards) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources
    return sources.write_generated(project_dir, "short_circuit_study", text)


def publish_earthing_study(project_dir: Path, text: str) -> bool:
    """Write the earthing study (made from the memos of the boards and their earth data) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources
    return sources.write_generated(project_dir, "earthing_study", text)


def publish_reactive_study(project_dir: Path, text: str) -> bool:
    """Write the reactive power compensation study (made from the calculation of the boards) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources
    return sources.write_generated(project_dir, "reactive_study", text)


def publish_backup_study(project_dir: Path, text: str) -> bool:
    """Write the generator set and UPS study (made from the essential circuits of the boards) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources
    return sources.write_generated(project_dir, "backup_study", text)


def publish_electrical_report(project_dir: Path, text: str) -> bool:
    """Write the electrical technical report (made from the calculation of the boards) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources
    return sources.write_generated(project_dir, "electrical_report", text)


def publish_power_study(project_dir: Path, text: str) -> bool:
    """Write the motor power study (made from the motor circuits of the boards) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources
    return sources.write_generated(project_dir, "power_study", text)


def publish_selectivity_study(project_dir: Path, text: str) -> bool:
    """Write the protection coordination study (made from the memos of the boards) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources
    return sources.write_generated(project_dir, "selectivity_study", text)


def cable_list_header() -> list:
    from epc.modules.engineering import tables
    return list(tables.CABLE_HEADER)


def cable_list_text(rows: list) -> str:
    """A cable list as the document is written: the header and a line per cable (`rows`: dicts with the columns of the header)."""
    from epc.modules.engineering import tables
    return tables.template("cable_list", [[r.get(k, "") for k in tables.CABLE_HEADER] for r in rows])


def load_schedule_header() -> list:
    from epc.modules.engineering import tables
    return list(tables.LOAD_SCHEDULE_HEADER)


def load_schedule_text(rows: list) -> str:
    """The load schedule as the document is written: the header and a line per circuit (`rows`: dicts with the columns of the header)."""
    from epc.modules.engineering import tables
    return tables.template("load_schedule", [[r.get(k, "") for k in tables.LOAD_SCHEDULE_HEADER] for r in rows])


def publish_generated(project_dir: Path, doc_key: str, text: str) -> bool:
    """Write a document the platform makes and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources
    return sources.write_generated(project_dir, doc_key, text)


def publish_board_list(project_dir: Path, rows: list) -> bool:
    """Write the board list (the boards with the circuits each one has) and say it is ready; False when no requirement asked for it."""
    from epc.modules.engineering import sources, tables
    return sources.write_generated(project_dir, "board_list", tables.template("board_list", rows))
