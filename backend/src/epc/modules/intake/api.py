from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from epc.modules.intake import loads, service
from epc.modules.projects import public as projects

router = APIRouter(prefix="/api/app/projects/{client}/{code}/inputs")


@router.get("")
def list_inputs(client: str, code: str):
    return service.list_inputs(projects.get_project_dir(client, code))


@router.post("", status_code=201)
async def add_input(client: str, code: str, kind: str = Form(...), title: str = Form(...), text: str = Form(""),
                    source: str = Form(""), files: Optional[List[UploadFile]] = File(None)):
    d = projects.get_project_dir(client, code)
    payload = [(f.filename, await f.read()) for f in (files or []) if f.filename]
    return service.add_input(d, kind, title, text, source, payload)


class LoadsIn(BaseModel):
    rows: List[Dict[str, Any]]             # each: {tag (optional), description, load, unit, system, length, board}
    boards: Optional[List[Dict[str, Any]]] = None          # the boards the loads hang from, each {name, status: new | existing}; none: they stay as they were


@router.get("/loads")
def get_loads(client: str, code: str):
    """The load list of the electrical discipline: [{tag, description, load, unit, system}]."""
    d = projects.get_project_dir(client, code)
    return {"rows": loads.read(d), "boards": loads.boards(d), "units": loads.UNITS, "systems": loads.SYSTEMS, "board_status": loads.BOARD_STATUS}


@router.put("/loads")
def put_loads(client: str, code: str, body: LoadsIn):
    d = projects.get_project_dir(client, code)
    return {"rows": loads.save(d, body.rows, body.boards), "boards": loads.boards(d), "units": loads.UNITS, "systems": loads.SYSTEMS, "board_status": loads.BOARD_STATUS}


class StatusIn(BaseModel):
    status: str                     # structured (analyzed) | received (pending again)


@router.post("/{intake_id}/status")
def set_status(client: str, code: str, intake_id: str, body: StatusIn):
    """Mark an input as analyzed, or pending again, by hand."""
    return service.set_status(projects.get_project_dir(client, code), intake_id, body.status)


class CommentIn(BaseModel):
    text: str


@router.post("/{intake_id}/comments", status_code=201)
def add_comment(client: str, code: str, intake_id: str, body: CommentIn):
    return service.comment(projects.get_project_dir(client, code), intake_id, body.text)


@router.get("/{intake_id}/files/{name}")
def get_attachment(client: str, code: str, intake_id: str, name: str):
    """A file the client attached, always as a download: it is never shown inside the platform."""
    path = service.attachment(projects.get_project_dir(client, code), intake_id, name)
    return FileResponse(path, filename=path.name, media_type="application/octet-stream", headers={"X-Content-Type-Options": "nosniff"})
