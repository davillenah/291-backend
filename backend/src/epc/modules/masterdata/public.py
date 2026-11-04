"""Public interface of the masterdata module: what other modules (SLD, issuing...) may read about the office, the clients and who signs a project."""
from pathlib import Path
from typing import Optional

from typing import List

from epc.modules.masterdata import parties, project_naming, service


def organization() -> dict:
    """The default issuing company (legal name, tax id, contact, has_logo)."""
    return service.organization()


def client(client_id: str) -> Optional[dict]:
    """Saved client by code (case-insensitive) or None."""
    return service.client(client_id)


def people() -> list:
    return service.people()


def logo_path(kind: str) -> Optional[Path]:
    """File of the logo of 'organization' (default issuer), 'issuer-<id>' or 'client-<ID>', None when there is none."""
    try:
        return service.logo_file(kind)
    except Exception:                        # noqa: BLE001 - no logo / unknown client
        return None


def project_parties(project_dir: Path) -> dict:
    """Issuer, client and per-discipline team of a project (resolved)."""
    return parties.view(project_dir)


def titleblock(project_dir: Path, discipline: str = "electrical", sheets_of_the_organization: bool = False) -> dict:
    """Company, client and people of the title block for a discipline of the project; with `sheets_of_the_organization`, also the sheets as the organization drew them (to draw them)."""
    return parties.titleblock(project_dir, discipline, sheets_of_the_organization)


def logos(project_dir: Path) -> dict:
    """{"provider": issuer logo or None, "client": client logo or None} for the project."""
    return parties.logos(project_dir)


def issuer_name(project_dir: Path) -> str:
    return parties.issuer_name(project_dir)


def document_code(project_dir: Path, discipline: str, doc_type: str, description: str, codes: List[str]) -> Optional[str]:
    """The code of a new document by the client's naming (template of fields), or None when the client has none: the platform's own code is then used. `codes` are those already given in the project."""
    return project_naming.document_code(project_dir, discipline, doc_type, description, codes)


__all__ = ["organization", "client", "people", "logo_path", "project_parties", "titleblock", "logos", "issuer_name", "document_code"]
