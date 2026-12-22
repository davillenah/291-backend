"""Read-only view of projects kept in the old folder layout (EDITABLE / ENTREGABLE / SUPERADO).

Such a project has no `.epc/project.json`, so the projects module does not list it. This module shows it as it
is, and never writes to it. The root is the folder given by the environment variable EPC_LEGACY_PROJECTS; without
it the feature is off and the list is empty. Paths are confined to the project folder, and only a few file types
are served.
"""
import datetime as dt
import os
from pathlib import Path
from typing import List, Optional

from epc.core.errors import DomainError, NotFound

STAGES = ("EDITABLE", "ENTREGABLE", "SUPERADO")
LOGS = ("estado-del-proyecto.md", "errores-encontrados.log", "mejoras-harness-y-formulario-inicial.log", "hallazgo.log")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}
PREVIEW_EXT = {".md", ".txt", ".log", ".json", ".csv"}
DOWNLOAD_EXT = PREVIEW_EXT | {".pdf", ".docx", ".xlsx", ".odt"}
LOG_LIMIT = 400_000        # bytes read from a log, so a huge file cannot fill the page
LIST_LIMIT = 500           # files returned per request


def root() -> Optional[Path]:
    value = os.environ.get("EPC_LEGACY_PROJECTS", "").strip()
    return Path(value) if value else None


def _is_project(d: Path) -> bool:
    return d.is_dir() and any((d / s).is_dir() for s in STAGES)


def projects() -> List[dict]:
    r = root()
    if r is None or not r.is_dir():
        return []
    out = []
    for d in sorted(r.iterdir(), key=lambda p: p.name.lower()):
        if d.name.startswith((".", "_")) or not _is_project(d):
            continue
        out.append({"name": d.name, "stages": [s for s in STAGES if (d / s).is_dir()], "files": _count(d)})
    return out


def project(name: str) -> Path:
    r = root()
    if r is None:
        raise NotFound("the legacy projects are not configured")
    if not name or name.startswith((".", "_")) or "/" in name or "\\" in name:
        raise NotFound("project not found")
    d = (r / name).resolve()
    if d.parent != r.resolve() or not _is_project(d):
        raise NotFound("project not found")
    return d


def _count(folder: Path) -> int:
    n = 0
    for _dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
        n += len(filenames)
    return n


def _size(folder: Path) -> int:
    total = 0
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
        total += sum((Path(dirpath) / f).stat().st_size for f in filenames if not (Path(dirpath) / f).is_symlink())
    return total


def overview(name: str) -> dict:
    d = project(name)
    stages = []
    for s in STAGES:
        sd = d / s
        if not sd.is_dir():
            continue
        subs = sorted((x for x in sd.iterdir() if x.is_dir() and x.name not in SKIP_DIRS), key=lambda p: p.name.lower())
        stages.append({
            "name": s, "files": _count(sd), "bytes": _size(sd),
            "folders": [{"name": x.name, "files": _count(x)} for x in subs],
            "loose_files": sum(1 for x in sd.iterdir() if x.is_file()),
        })
    logs = []
    for rel in LOGS:
        p = d / "EDITABLE" / rel
        if p.is_file():
            logs.append({"path": p.relative_to(d).as_posix(), "bytes": p.stat().st_size})
    return {"name": d.name, "stages": stages, "logs": logs, "files_total": _count(d)}


def read_log(name: str, rel: str) -> dict:
    d = project(name)
    p = _confined(d, rel)
    if p.name not in LOGS:
        raise NotFound("not a status log")
    if not p.is_file():
        raise NotFound("file not found")
    size = p.stat().st_size
    with p.open("rb") as f:
        raw = f.read(LOG_LIMIT)
    return {"path": p.relative_to(d).as_posix(), "bytes": size, "truncated": size > LOG_LIMIT,
            "text": raw.decode("utf-8", errors="replace")}


def list_files(name: str, stage: str, sub: str = "") -> dict:
    d = project(name)
    if stage not in STAGES:
        raise NotFound("unknown stage")
    base = _confined(d, f"{stage}/{sub}".rstrip("/")) if sub else d / stage
    if not base.is_dir():
        raise NotFound("folder not found")
    items, total = [], 0
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(x for x in dirnames if x not in SKIP_DIRS)
        for f in sorted(filenames):
            p = Path(dirpath) / f
            if p.is_symlink():
                continue
            total += 1
            if len(items) < LIST_LIMIT:
                st = p.stat()
                items.append({"path": p.relative_to(d).as_posix(), "bytes": st.st_size,
                              "modified": dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="minutes"),
                              "ext": p.suffix.lower(), "previewable": p.suffix.lower() in PREVIEW_EXT,
                              "downloadable": p.suffix.lower() in DOWNLOAD_EXT})
    return {"stage": stage, "folder": sub, "total": total, "shown": len(items), "files": items}


def _confined(d: Path, rel: str) -> Path:
    if not rel or rel.startswith(("/", "\\")) or ".." in Path(rel).parts or ":" in rel:
        raise DomainError("invalid path")
    p = (d / rel)
    resolved = p.resolve()
    if d.resolve() not in resolved.parents:
        raise DomainError("invalid path")
    if p.is_symlink():
        raise DomainError("invalid path")
    return resolved


def file_for(name: str, rel: str, download: bool) -> Path:
    d = project(name)
    p = _confined(d, rel)
    if not p.is_file():
        raise NotFound("file not found")
    allowed = DOWNLOAD_EXT if download else PREVIEW_EXT
    if p.suffix.lower() not in allowed:
        raise DomainError("this file type is not served")
    return p
