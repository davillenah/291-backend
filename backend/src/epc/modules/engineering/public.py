"""Public interface of the engineering module."""
from pathlib import Path
from typing import Any, Optional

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


def table_rows(project_dir: Path, doc_key: str, discipline: str = "electrical") -> list:
    """The rows of a table document of the work (the load list, the analysis of loads) as they were saved: [{column: value}]."""
    from epc.modules.engineering import sources
    return sources.rows(project_dir, doc_key, discipline)
