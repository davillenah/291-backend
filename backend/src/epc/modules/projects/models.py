from typing import Dict, List, Optional

from pydantic import BaseModel


class NewProject(BaseModel):
    client_name: str
    client_code: str
    project_code: str
    project_name: str = ""
    jurisdiction: str = "AR"
    methodology: str = "pm2"
    locale: Optional[str] = None
    disciplines: List[str] = ["electrical"]
    element_types: Dict[str, Dict[str, List[str]]] = {}   # optional third level: discipline -> subdiscipline -> the element types chosen (empty = all)
    harnesses: List[str] = []       # harness projects: other disciplines to start with (drawings, 3D model, specification...), as `options` lists them
    subdisciplines: Dict[str, List[str]] = {}   # optional scope: discipline -> the subdisciplines chosen in its catalog (empty = all of the discipline)
    phase: str = "IC"
    end_phase: str = "ASB"           # the last phase this project goes through (it may end at basic, detail or execution engineering, with no as-built)
    base_folder: str = ""            # harness projects: another base folder of this computer (empty = the projects folder)
    org: str = ""                    # staff only: organization (slug) that owns the project; customers always create in their own
