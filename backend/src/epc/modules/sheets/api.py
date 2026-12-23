from typing import Any, Dict

from fastapi import APIRouter
from pydantic import BaseModel

from epc.modules.sheets import service

# The sheets of an organization sit with its master data (office configuration): the role guard that covers /api/data covers these.
router = APIRouter(prefix="/api/data")


class SheetIn(BaseModel):
    config: Dict[str, Any]


class StyleIn(BaseModel):
    pens: Dict[str, float] = {}
    layer_pens: Dict[str, str] = {}
    text_styles: Dict[str, float] = {}


@router.get("/sheet-settings")
def overview():
    return service.overview()


@router.get("/sheet-settings/{fmt}")
def get_format(fmt: str):
    return service.view(fmt)


@router.put("/sheet-settings/{fmt}")
def put_format(fmt: str, body: SheetIn):
    return service.save(fmt, body.config)


@router.delete("/sheet-settings/{fmt}")
def delete_format(fmt: str):
    return service.reset(fmt)


@router.post("/sheet-settings/{fmt}/preview")
def preview(fmt: str, body: SheetIn):
    return service.preview(fmt, body.config)


@router.get("/drawing-style")
def get_style():
    return service.style_view()


@router.put("/drawing-style")
def put_style(body: StyleIn):
    return service.style_save(body.model_dump())


@router.delete("/drawing-style")
def delete_style():
    return service.style_reset()
