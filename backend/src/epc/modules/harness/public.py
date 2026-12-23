"""Public interface of the harness module."""
from pathlib import Path
from typing import Callable, List, Optional

from epc.core import folders, harness
from epc.modules.harness import loads, service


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


__all__ = ["low_voltage_folder", "write_loads", "read_loads", "register_feed"]
