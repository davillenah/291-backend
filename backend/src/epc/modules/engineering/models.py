from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class CriterionIn(BaseModel):
    value: Any
    source: str = "organization"          # client | standard | organization
    note: str = ""


class AnalysisIn(BaseModel):
    rows: List[Dict[str, Any]]            # each: {tag, group, topology}
    ready: Optional[bool] = None


class SourceIn(BaseModel):
    text: str = ""
    ready: Optional[bool] = None          # true: ready to issue; false: being written; none: as it is
