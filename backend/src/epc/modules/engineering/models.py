from typing import Any

from pydantic import BaseModel


class CriterionIn(BaseModel):
    value: Any
    source: str = "organization"          # client | standard | organization
    note: str = ""
