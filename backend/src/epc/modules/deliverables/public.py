"""Public interface of the deliverables module."""
from pathlib import Path
from typing import Optional

from epc.modules.deliverables import service


def counts(project_dir: Path) -> dict:
    """{total, delivered, overdue} deliverables of a project."""
    return service.counts(project_dir)


def due_soon(project_dir: Path, limit_iso: str) -> int:
    """Undelivered deliverables due on or before `limit_iso` (overdue included)."""
    return service.due_soon(project_dir, limit_iso)


def format_policy() -> dict:
    """Which formats may leave the workspace (shared/schemas/deliverable-policy.json)."""
    return service.format_policy()


def add_items(project_dir: Path, new_items: list) -> list:
    """Register deliverables (ENT ids are assigned) and return them."""
    return service.add_items(project_dir, new_items)


def next_code_number(project_dir: Path, prefix: str) -> int:
    return service.next_code_number(project_dir, prefix)


def set_delivered(project_dir: Path, item_ids: list, date_iso: str) -> None:
    service.set_delivered(project_dir, item_ids, date_iso)


def list_items(project_dir: Path) -> list:
    """Deliverables with their status, due date and overdue flag."""
    return service.list_items(project_dir)


def set_work(project_dir: Path, item_id: str, status: str) -> dict:
    """Set a deliverable as being written (in_progress) or ready to issue (in_review)."""
    return service.set_work(project_dir, item_id, status)


def catalog() -> dict:
    """The documents each discipline delivers: {discipline: {code, systems, documents}}."""
    return service.catalog()


def close_documents(discipline: str, picked: list) -> list:
    """The documents a requirement asks for together with what each one comes after, in the order of the catalog."""
    return service.close_documents(discipline, picked)


def sync_requirement(project_dir: Path, requirement: dict, rfc: str = "") -> None:
    """The deliverables of a requirement become the documents it picks; the new ones carry the change (`rfc`) that brought them."""
    service.sync_requirement(project_dir, requirement, rfc)


def registered_for(project_dir: Path, discipline: str, doc_type: str, taken: set) -> Optional[dict]:
    """The deliverable a requirement registered for what is being issued, if there is one."""
    return service.registered_for(project_dir, discipline, doc_type, taken)


def drop_requirement(project_dir: Path, req_id: str) -> None:
    service.drop_requirement(project_dir, req_id)


READY = service.READY

__all__ = ["READY", "set_work", "counts", "due_soon", "format_policy", "add_items", "next_code_number", "set_delivered", "list_items", "catalog", "sync_requirement", "drop_requirement", "registered_for", "close_documents"]
