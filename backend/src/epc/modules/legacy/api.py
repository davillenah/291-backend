from fastapi import APIRouter
from fastapi.responses import FileResponse, PlainTextResponse

from epc.modules.legacy import service

router = APIRouter(prefix="/api/legacy/projects")


@router.get("")
def list_legacy():
    """Projects in the old folder layout, read-only. Empty unless EPC_LEGACY_PROJECTS is set."""
    return service.projects()


@router.get("/{name}")
def legacy_overview(name: str):
    return service.overview(name)


@router.get("/{name}/log")
def legacy_log(name: str, path: str):
    return service.read_log(name, path)


@router.get("/{name}/files")
def legacy_files(name: str, stage: str, folder: str = ""):
    return service.list_files(name, stage, folder)


@router.get("/{name}/file")
def legacy_file(name: str, path: str, download: bool = False):
    p = service.file_for(name, path, download)
    if download:
        return FileResponse(p, filename=p.name, headers={"X-Content-Type-Options": "nosniff"})
    with p.open("rb") as f:
        text = f.read(service.LOG_LIMIT).decode("utf-8", errors="replace")
    return PlainTextResponse(text, media_type="text/plain; charset=utf-8",
                             headers={"X-Content-Type-Options": "nosniff"})
