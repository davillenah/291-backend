"""What the assistant can do in a project: the actions of the platform, one by one, and nothing else.

It has no shell, no editor and no files of its own: it cannot write a script nor touch a document. Each action goes through the same use cases as
the screens, so the same rules hold (the shape of the data, what another person changed, one calculation at a time)."""
import json
import re
import time
from pathlib import Path
from typing import Callable, Dict, List, NamedTuple

from epc.core.errors import DomainError, Invalid, NotFound
from epc.modules.assistant import files
from epc.modules.harness import public as harness

WRITE, RUN, EXTERNAL = "write", "run", "external"          # the options a person turns on or off
MOST_TEXT = 60_000
WAIT_S = 50
_STEP = re.compile(r"([^.\[\]]+)|\[(\d+)\]")


class Turn(NamedTuple):
    """The project a message is about and what the person allowed in it."""
    project: Path
    options: Dict[str, bool]


class Tool(NamedTuple):
    run: Callable
    needs: str
    description: str
    properties: dict
    required: List[str]


def _place(at, step, path: str) -> None:
    """Check that `step` exists in `at`; a list may grow by one row."""
    if isinstance(step, int) != isinstance(at, list) or not isinstance(at, (list, dict)):
        raise Invalid({path: "no such place in these data"})
    if isinstance(at, list):
        if step > len(at):
            raise Invalid({path: "a list grows one row at a time"})
        if step == len(at):
            at.append(None)
    else:
        at.setdefault(step, None)


def _put(data, path: str, value) -> None:
    """Set the value of `boards[0].name`. A name that does not exist is refused by the shape of the data when it is saved."""
    steps = [int(i) if i else name for name, i in _STEP.findall(path)]
    if not steps:
        raise Invalid({"path": "empty"})
    at = data
    for step, following in zip(steps, steps[1:]):
        _place(at, step, path)
        if at[step] is None:
            at[step] = [] if isinstance(following, int) else {}
        at = at[step]
    _place(at, steps[-1], path)
    at[steps[-1]] = value


def _state(turn: Turn) -> dict:
    seen = harness.overview(turn.project)
    return {"disciplines": seen["disciplines"], "can_be_added": seen["available"], "last_run": harness.progress(turn.project), "results": harness.status(turn.project),
            "files": [{"folder": f["name"], "files": [x["path"] for x in f["files"][:200]]} for f in seen["in_view"]]}


def _missing(turn: Turn, discipline: str) -> dict:
    return harness.missing(turn.project, discipline)


def _read_inputs(turn: Turn, discipline: str, module: str) -> dict:
    return harness.module_inputs(turn.project, discipline, module)


def _write_values(turn: Turn, discipline: str, module: str, changes: list, source: str) -> dict:
    if not source.strip():
        raise Invalid({"source": "say where the values come from: the person's words, or the file"})
    view = harness.module_inputs(turn.project, discipline, module)
    for change in changes:
        _put(view["data"], change["path"], change["value"])
    saved = harness.save_module_inputs(turn.project, discipline, module, view["version"], view["data"])
    harness.note(turn.project, "note", f"Datos cargados por el asistente: {discipline}/{module}"[:120],
                 "Origen: " + source.strip() + "\n\n" + "\n".join(f"- {c['path']} = {json.dumps(c['value'], ensure_ascii=False)}" for c in changes))
    return {"saved": len(changes), "still_empty": saved["missing"]}


def _start(turn: Turn, discipline: str) -> dict:
    return harness.start(turn.project, discipline)


def _calculate(turn: Turn) -> dict:
    harness.start_pipeline(turn.project, offline=not turn.options.get(EXTERNAL))
    return _wait(turn)


def _wait(turn: Turn) -> dict:
    """How the run goes, after waiting for it a while."""
    end = time.monotonic() + WAIT_S
    while True:
        told = harness.progress(turn.project)
        if told["state"] != "running" or time.monotonic() > end:
            return told
        time.sleep(1)


def _connect(turn: Turn, source: str, target: str, profile: str) -> dict:
    return harness.connect(turn.project, source, target, profile)


def _results(turn: Turn, discipline: str, module: str = "") -> dict:
    return harness.module_result(turn.project, discipline, module) if module else harness.results(turn.project, discipline)


def _file(turn: Turn, path: str) -> dict:
    return {"path": path, "text": files.text_of(harness.file_in_view(turn.project, path))}


def _gap(turn: Turn, title: str, detail: str) -> dict:
    harness.note(turn.project, "pending", " ".join(title.split())[:120], detail)
    return {"recorded": True}


_TEXT, _DISC, _MOD = {"type": "string"}, {"type": "string", "description": "id, as in project_state"}, {"type": "string", "description": "id of the module"}
TOOLS: Dict[str, Tool] = {
    "project_state": Tool(_state, "", "The whole project: disciplines, empty values, state of the results, last run, links not declared, and the files in view. Call it first.", {}, []),
    "missing_values": Tool(_missing, "", "How many values are empty in each module of a discipline.", {"discipline": _DISC}, ["discipline"]),
    "read_inputs": Tool(_read_inputs, "", "The data of a module, its shape (schema) and the paths still empty.", {"discipline": _DISC, "module": _MOD}, ["discipline", "module"]),
    "read_results": Tool(_results, "", "The modules calculated of a discipline with their warnings and open matters; with a module, its values and its report.", {"discipline": _DISC, "module": _MOD}, ["discipline"]),
    "read_file": Tool(_file, "", "The text of a file of the project in view (txt, md, csv, xlsx, docx, pdf).", {"path": _TEXT}, ["path"]),
    "write_values": Tool(_write_values, WRITE, "Write values in the data of a module. Only values the person gave or that are in a file of the project; never one you suppose. `source` says where they come from.",
                         {"discipline": _DISC, "module": _MOD, "source": _TEXT, "changes": {"type": "array", "items": {"type": "object", "properties": {
                             "path": {"type": "string", "description": "as in `missing`: boards[0].name"}, "value": {}}, "required": ["path", "value"]}}}, ["discipline", "module", "changes", "source"]),
    "start_discipline": Tool(_start, WRITE, "Add a discipline to the project, with every value empty.", {"discipline": _DISC}, ["discipline"]),
    "connect_disciplines": Tool(_connect, WRITE, "Declare one of the links listed in last_run.missing_links, so the data of a discipline reach another.", {"source": _DISC, "target": _DISC, "profile": _TEXT},
                                ["source", "target", "profile"]),
    "calculate_everything": Tool(_calculate, RUN, "Run the complete pipeline: every discipline is calculated and its documents delivered. Waits a while and tells how it goes.", {}, []),
    "wait_for_calculation": Tool(_wait, "", "Wait for the run in progress and tell how it goes.", {}, []),
    "record_gap": Tool(_gap, "", "Record in the project what the harnesses cannot do, for whoever develops them. Use it instead of looking for a way around.", {"title": _TEXT, "detail": _TEXT}, ["title", "detail"]),
}
OFF = {WRITE: "the person turned off changing data: say what you would change and ask to turn it on", RUN: "the person turned off calculating: ask to turn it on"}


def listed() -> List[dict]:
    return [{"name": n, "description": t.description, "inputSchema": {"type": "object", "properties": t.properties, "required": t.required, "additionalProperties": False}} for n, t in TOOLS.items()]


def call(turn: Turn, name: str, arguments: dict) -> dict:
    """`{text, error}`: a refusal is an answer the assistant can explain."""
    tool = TOOLS.get(name)
    if tool is None:
        return {"text": "no such action", "error": True}
    if tool.needs and not turn.options.get(tool.needs):
        return {"text": OFF[tool.needs], "error": True}
    try:
        text = json.dumps(tool.run(turn, **arguments), ensure_ascii=False, default=str)
    except (DomainError, NotFound) as exc:
        return {"text": json.dumps(exc.detail, ensure_ascii=False, default=str), "error": True}
    except (TypeError, KeyError, AttributeError) as exc:
        return {"text": f"the arguments do not fit: {exc}", "error": True}
    return {"text": text if len(text) <= MOST_TEXT else text[:MOST_TEXT] + "… (cut: ask for less)", "error": False}
