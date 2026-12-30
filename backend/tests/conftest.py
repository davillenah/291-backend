"""Every test process has a database of its own. Without this, the processes of the gate created the same local/epc.db at the same time
in a new checkout ("table organizations already exists"), and the tests wrote in the development database."""
import atexit
import os
import shutil
import tempfile
from pathlib import Path

_folder = Path(tempfile.mkdtemp(prefix="claude-temp-epc-db-"))
os.environ["EPC_DATABASE_URL"] = "sqlite:///" + (_folder / "epc.db").as_posix()      # before the settings are read


def _clean():
    from epc.core import db
    db.dispose()
    shutil.rmtree(_folder, ignore_errors=True)


atexit.register(_clean)
