from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel

from epc.modules.harness import guidance, pipeline, service
from epc.modules.projects import public as projects

# The disciplines of a project calculated by their harnesses (engineering roles, like the rest of /api/projects).
router = APIRouter(prefix="/api/projects/{client}/{code}/harness")
computer = APIRouter()


class StartIn(BaseModel):
    discipline: str


class RunIn(BaseModel):
    offline: bool = True            # without it, a harness may ask outside services for data (climate, for instance)


class LinkIn(BaseModel):
    source: str
    target: str
    profile: str


class InputsIn(BaseModel):
    version: str                    # the one that was read: what changed since is not overwritten
    data: dict


class DataIn(BaseModel):
    status: str                     # pending, received or not_applicable
    note: str = ""


@computer.get("/api/folders")
def computer_folders(path: str = ""):
    """The folders of this computer, to choose where a project is created."""
    return service.computer_folders(path)


@computer.get("/api/harnesses")
def installed_harnesses():
    """The harnesses of this installation (technical console)."""
    return guidance.installed()


@router.get("")
def harness_overview(client: str, code: str):
    return service.overview(projects.get_project_dir(client, code))


@router.get("/file")
def file_in_view(client: str, code: str, path: str):
    p = service.file_in_view(projects.get_project_dir(client, code), path)
    return FileResponse(p, filename=p.name, headers={"X-Content-Type-Options": "nosniff"})


@router.post("/disciplines", status_code=201)
def start_discipline(client: str, code: str, body: StartIn):
    return service.start(projects.get_project_dir(client, code), body.discipline)


@router.post("/{discipline}/run")
def run_discipline(client: str, code: str, discipline: str, body: RunIn = RunIn()):
    return service.run(projects.get_project_dir(client, code), discipline, body.offline)


@router.get("/pipeline")
def pipeline_progress(client: str, code: str):
    return pipeline.progress(projects.get_project_dir(client, code))


@router.post("/pipeline", status_code=202)
def start_pipeline(client: str, code: str, body: RunIn = RunIn()):
    """Calculate every discipline and deliver its documents as each one ends."""
    return pipeline.start(projects.get_project_dir(client, code), body.offline)


@router.get("/status")
def results_status(client: str, code: str):
    return pipeline.status(projects.get_project_dir(client, code))


@router.post("/links", status_code=201)
def connect_disciplines(client: str, code: str, body: LinkIn):
    return pipeline.connect(projects.get_project_dir(client, code), body.source, body.target, body.profile)


@router.get("/questions")
def open_questions(client: str, code: str):
    return guidance.questions(projects.get_project_dir(client, code))


@router.get("/{discipline}/plan")
def data_plan(client: str, code: str, discipline: str):
    return guidance.plan(projects.get_project_dir(client, code), discipline)


@router.put("/{discipline}/plan/{group}")
def record_data(client: str, code: str, discipline: str, group: str, body: DataIn):
    return guidance.record(projects.get_project_dir(client, code), discipline, group, body.status, body.note)


@router.get("/{discipline}/missing")
def missing_values(client: str, code: str, discipline: str):
    return service.missing(projects.get_project_dir(client, code), discipline)


@router.get("/{discipline}/inputs/{module}")
def module_inputs(client: str, code: str, discipline: str, module: str):
    return service.module_inputs(projects.get_project_dir(client, code), discipline, module)


@router.put("/{discipline}/inputs/{module}")
def save_module_inputs(client: str, code: str, discipline: str, module: str, body: InputsIn):
    return service.save_module_inputs(projects.get_project_dir(client, code), discipline, module, body.version, body.data)


@router.get("/{discipline}/results")
def discipline_results(client: str, code: str, discipline: str):
    return service.results(projects.get_project_dir(client, code), discipline)


@router.get("/{discipline}/results/{module}")
def module_result(client: str, code: str, discipline: str, module: str):
    return service.module_result(projects.get_project_dir(client, code), discipline, module)


@router.get("/{discipline}/documents/{name}")
def harness_document(client: str, code: str, discipline: str, name: str):
    return service.document(projects.get_project_dir(client, code), discipline, name)
