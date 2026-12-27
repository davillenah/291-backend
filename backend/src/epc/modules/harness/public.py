"""Public interface of the harness module."""
from pathlib import Path
from typing import Callable, List, Optional

from epc.core import folders, harness
from epc.modules.harness import loads, service
from epc.modules.harness.pipeline import connect, progress, status
from epc.modules.harness.pipeline import start as start_pipeline
from epc.modules.harness.service import file_in_view, missing, module_inputs, module_result, overview, require, results, save_module_inputs, start


def note(d: Path, kind: str, title: str, body: str) -> None:
    """Write an entry in the log of the project (`note` or `pending`)."""
    require(d)
    harness.command("log", d.name, "add", kind, title, "--body", body)


def low_voltage_folder(d: Path) -> Optional[Path]:
    """The low-voltage project of a harness project; None when it has none (or it is a native project)."""
    if not (harness.enabled() and folders.is_harness(d)):
        return None
    found = harness.disciplines(d).get(service.LOW_VOLTAGE)
    return found[0]["folder"] if found else None


def write_loads(d: Path, folder: Path, boards: List[dict], rows: List[dict]) -> dict:
    return loads.write(d, folder, boards, rows)


def read_loads(folder: Path) -> dict:
    return loads.read(folder)


def register_feed(discipline: str, feed: Callable) -> None:
    service.register_feed(discipline, feed)


__all__ = ["low_voltage_folder", "write_loads", "read_loads", "register_feed", "note", "connect", "progress", "status", "start_pipeline", "file_in_view", "missing", "module_inputs",
           "module_result", "overview", "require", "results", "save_module_inputs", "start"]
