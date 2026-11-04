"""The architecture plan the person uploaded, made as a DXF and a PDF on the organization's sheet: the engine (`epc_arch.cli_v2`) is given the pens and text heights the organization set, the sheet of the format
as it drew it and the fields of the project for the title block."""
import json
import shutil
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

from epc.core import engine
from epc.core.errors import Invalid

FORMATS = ("A0", "A1", "A2", "A3", "A4")
KINDS = (".dxf", ".pdf")


def title_fields(titleblock: dict, project_name: str) -> Dict[str, str]:
    """The fields of the title block the project knows (company, client, who drew, checked and approved, dates), by the names the sheet gives them."""
    from epc_titleblock import service
    common = service.project_request(titleblock)["common"]
    return {k: v for k, v in {**common, "proyecto": project_name}.items() if v}


def _json_args(tmp: Path, options: Dict[str, Optional[dict]]) -> list:
    args = []
    for flag, content in options.items():
        if content:
            path = tmp / (flag.lstrip("-") + ".json")
            path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
            args += [flag, path]
    return args


def run(src: Path, out: Path, sheet_format: str, style: Optional[dict], sheet_config: Optional[dict], fields: Dict[str, str], scale: Optional[int]) -> List[str]:
    """Make the DXF and the PDF of the plan in `out` (what was there is replaced) and say their names."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        args = [src, "--out", out, "--formats", "dxf,pdf", "--sheet", sheet_format, *_json_args(Path(tmp), {"--style": style, "--sheet-config": sheet_config})]
        for key, value in fields.items():
            args += ["--field", f"{key}={value}"]
        res = engine.run_module("epc_arch.cli_v2", args + (["--scale", scale] if scale else []), timeout=300)
    if res.returncode != 0:
        raise Invalid({"file": engine.tail(res, 300) or "the plan could not be made"})
    return sorted(p.name for p in out.iterdir() if p.suffix in KINDS)
