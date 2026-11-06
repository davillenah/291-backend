from typing import List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from epc.modules.projects import public as projects
from epc.modules.requirements import changes, service

router = APIRouter(prefix="/api/app/projects/{client}/{code}/requirements")


class AnswerIn(BaseModel):
    question: str
    answer: str


class ChecklistItem(BaseModel):
    text: str
    done: bool = False


class RequirementIn(BaseModel):
    """A requirement written by hand; on an update, what is not sent stays as it is."""
    statement: Optional[str] = None
    type: Optional[str] = None
    priority: Optional[str] = None
    discipline: Optional[str] = None
    deliverable: Optional[str] = None            # what a deliverable (documental) requirement asks for: analysis, drawings, calculation, specification, report, other
    documents: Optional[List[str]] = None        # the documents a deliverable requirement asks for (keys of the discipline's catalog): each is one deliverable
    floors: Optional[int] = None                 # how many floors the plans are drawn for: each plan document is one per floor
    description: Optional[str] = None
    acceptance: Optional[List[str]] = None       # how it is verified
    checklist: Optional[List[ChecklistItem]] = None
    open_questions: Optional[List[str]] = None
    source_intake: Optional[List[str]] = None


class ChangeIn(BaseModel):
    """A request to change a baseline requirement: what it would say and why."""
    patch: RequirementIn
    justification: str = ""


class DecisionIn(BaseModel):
    decision: str                 # approved, rejected, deferred
    note: str = ""


class CheckIn(BaseModel):
    index: int
    done: bool


@router.get("")
def list_requirements(client: str, code: str):
    return service.list_requirements(projects.get_project_dir(client, code))


@router.post("/{req_id}/answer")
def answer_question(client: str, code: str, req_id: str, body: AnswerIn):
    """Answer an open question: the answer is stored with who answered and when."""
    return service.answer_question(projects.get_project_dir(client, code), req_id, body.question, body.answer)


@router.post("", status_code=201)
def create_requirement(client: str, code: str, body: RequirementIn):
    """Write a requirement by hand (when the analysis is not left to Claude)."""
    return service.create(projects.get_project_dir(client, code), body.model_dump())


@router.put("/{req_id}")
def update_requirement(client: str, code: str, req_id: str, body: RequirementIn):
    return service.update(projects.get_project_dir(client, code), req_id, body.model_dump())


@router.post("/{req_id}/baseline")
def baseline_requirement(client: str, code: str, req_id: str):
    """A draft (written by the analysis) becomes the baseline once a person has checked it."""
    return service.baseline(projects.get_project_dir(client, code), req_id)


@router.post("/{req_id}/checklist")
def check_item(client: str, code: str, req_id: str, body: CheckIn):
    return service.check(projects.get_project_dir(client, code), req_id, body.index, body.done)


@router.post("/{req_id}/changes", status_code=201)
def request_change(client: str, code: str, req_id: str, body: ChangeIn):
    """Ask to change a baseline requirement: it opens a request for change (RFC) in the change register."""
    return changes.request(projects.get_project_dir(client, code), req_id, body.patch.model_dump(), body.justification)


@router.post("/{req_id}/changes/{rfc_id}/decision")
def decide_change(client: str, code: str, req_id: str, rfc_id: str, body: DecisionIn):
    return changes.decide(projects.get_project_dir(client, code), req_id, rfc_id, body.decision, body.note)


@router.delete("/{req_id}", status_code=204)
def delete_requirement(client: str, code: str, req_id: str):
    service.delete(projects.get_project_dir(client, code), req_id)
