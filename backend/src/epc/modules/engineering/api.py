from fastapi import APIRouter
from fastapi.responses import FileResponse

from epc.modules.engineering import analysis, service, sources
from epc.modules.engineering.models import AnalysisIn, CriterionIn, SourceIn
from epc.modules.projects import public as projects

# Internal workspace content (SVG previews, calculation lists): admin/engineer role only, never under /api/app.
router = APIRouter(prefix="/api/projects/{client}/{code}/engineering")

# SVG is previewed through <img>; the sandbox policy also stops scripts if the file is opened directly.
SVG_HEADERS = {"Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'", "X-Content-Type-Options": "nosniff"}


@router.get("")
def engineering_overview(client: str, code: str, technical: bool = False):
    return service.overview(projects.get_project_dir(client, code), technical)


@router.get("/svg")
def engineering_svg(client: str, code: str, path: str):
    return FileResponse(service.svg_file(projects.get_project_dir(client, code), path), media_type="image/svg+xml", headers=SVG_HEADERS)


@router.get("/pdf")
def engineering_pdf(client: str, code: str, path: str):
    """A document of the workspace that is a PDF, shown as it is."""
    return FileResponse(service.pdf_file(projects.get_project_dir(client, code), path), media_type="application/pdf", headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff"})


@router.get("/text")
def engineering_text(client: str, code: str, path: str, technical: bool = False):
    return service.text_view(projects.get_project_dir(client, code), path, technical)


@router.get("/calculation")
def engineering_calculation(client: str, code: str, path: str):
    return service.calculation_view(projects.get_project_dir(client, code), path)


@router.get("/analysis")
def load_analysis(client: str, code: str):
    """The loads with their group, their topology and the circuit each one came out as."""
    return analysis.view(projects.get_project_dir(client, code))


@router.put("/analysis")
def save_load_analysis(client: str, code: str, body: AnalysisIn):
    return analysis.save(projects.get_project_dir(client, code), body.rows, body.ready)


@router.get("/documents/{item_id}/source")
def document_source(client: str, code: str, item_id: str):
    """The editable source (Markdown or CSV) of a document of the discipline."""
    return sources.read(projects.get_project_dir(client, code), item_id)


@router.put("/documents/{item_id}/source")
def save_document_source(client: str, code: str, item_id: str, body: SourceIn):
    return sources.write(projects.get_project_dir(client, code), item_id, body.text, body.ready)


# ---- design criteria: set by the organization (office configuration: the role guard that covers /api/data covers these) ----
org_router = APIRouter(prefix="/api/data/design-criteria")


@org_router.get("/catalogs")
def criteria_catalogs():
    """The jurisdictions and disciplines that have a catalog of design criteria."""
    return service.available()


@org_router.get("")
def criteria(discipline: str = "electrical", jurisdiction: str = "AR"):
    return service.view_for(service.org_slug(), jurisdiction, discipline)


@org_router.get("/report")
def criteria_report(discipline: str = "electrical", jurisdiction: str = "AR", lang: str = "es"):
    return service.report_for(service.org_slug(), jurisdiction, discipline, lang)


@org_router.put("/{key}")
def set_criterion(key: str, body: CriterionIn, discipline: str = "electrical", jurisdiction: str = "AR"):
    return service.set_criterion(service.org_slug(), jurisdiction, discipline, key, body)


@org_router.delete("/{key}")
def reset_criterion(key: str, discipline: str = "electrical", jurisdiction: str = "AR"):
    return service.reset_criterion(service.org_slug(), jurisdiction, discipline, key)
