from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, Form, UploadFile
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
    rows: List[Dict[str, Any]]             # each: {tag (optional), description, load, unit, system}


@router.get("/loads")
def get_loads(client: str, code: str):
    """The load list of the electrical discipline: [{tag, description, load, unit, system}]."""
    return {"rows": loads.read(projects.get_project_dir(client, code)), "units": loads.UNITS, "systems": loads.SYSTEMS}


@router.put("/loads")
def put_loads(client: str, code: str, body: LoadsIn):
    return {"rows": loads.save(projects.get_project_dir(client, code), body.rows), "units": loads.UNITS, "systems": loads.SYSTEMS}


class StatusIn(BaseModel):
    status: str                     # structured (analyzed) | received (pending again)


@router.post("/{intake_id}/status")
def set_status(client: str, code: str, intake_id: str, body: StatusIn):
    """Mark an input as analyzed, or pending again, by hand."""
    return service.set_status(projects.get_project_dir(client, code), intake_id, body.status)
