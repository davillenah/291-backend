from typing import Dict

from fastapi import APIRouter, Header, Request, Response
from pydantic import BaseModel

from epc.modules.assistant import service
from epc.modules.projects import public as projects

# The chat of a project (engineering roles, like the rest of /api/projects).
router = APIRouter(prefix="/api/projects/{client}/{code}/assistant")
door = APIRouter()
DOOR = "/api/assistant/actions"


class MessageIn(BaseModel):
    text: str


class OptionsIn(BaseModel):
    options: Dict[str, bool]


@router.get("")
def conversation(client: str, code: str):
    return service.view(projects.get_project_dir(client, code))


@router.post("", status_code=202)
def ask(client: str, code: str, body: MessageIn, request: Request):
    port = (request.scope.get("server") or ("", 8202))[1]
    return service.ask(projects.get_project_dir(client, code), body.text, f"http://127.0.0.1:{port}{DOOR}")


@router.put("/options")
def options(client: str, code: str, body: OptionsIn):
    return service.set_options(projects.get_project_dir(client, code), body.options)


@router.post("/stop")
def stop(client: str, code: str):
    return service.stop(projects.get_project_dir(client, code))


@router.delete("")
def forget(client: str, code: str):
    return service.forget(projects.get_project_dir(client, code))


@door.post(DOOR)
def actions(request: dict, authorization: str = Header(default="")):
    """The actions of the assistant, for Claude Code only while it answers (its key lasts one message)."""
    answer = service.serve(authorization.removeprefix("Bearer "), request)
    return answer if answer is not None else Response(status_code=202)
