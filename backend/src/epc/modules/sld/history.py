"""The history of what is changed from the drawing of a board, kept like commits: every change (a circuit added, a symbol or a cable changed, a drawing moved) leaves a snapshot of what was there before it, so the last one can be
undone; the changes that were made are pending until the person confirms them with a message (what was changed and why), and a confirmed batch is one entry of the history. When the project works with git locally (the folder
of the project is a repository) the confirmation is also a commit with that message; nothing is ever pushed. The history is plain text in the package of the board (a text a git follows)."""
import json
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from epc.core import clock, folders
from epc.core.errors import Invalid, NotFound
from epc.modules.sld import repository
from epc.modules.sld.boards import _resolve

MIN_MESSAGE, MAX_MESSAGE = 3, 300
KEEP = 50                                                # confirmed entries the screen lists


def _dir(d: Path, bid: str) -> Path:
    return repository.pkg(d) / "history" / bid


def _index(d: Path, bid: str) -> List[dict]:
    f = _dir(d, bid) / "index.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []


def _write(d: Path, bid: str, entries: List[dict]) -> None:
    folder = _dir(d, bid)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.json").write_text(json.dumps(entries, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def _read_files(d: Path, rels: Sequence[str]) -> Dict[str, Optional[str]]:
    return {r: (d / r).read_text(encoding="utf-8") if (d / r).is_file() else None for r in rels}


def snapshot(d: Path, bid: str, kind: str, summary: str, extra: Sequence[str] = ()) -> dict:
    """Keep what the board (and the other files a change touches, as paths of the project) has now, before a change: it is what Undo gives back. The change is pending until it is confirmed."""
    bid = _resolve(d, bid)
    entries = _index(d, bid)
    n = max([e["n"] for e in entries] or [0]) + 1
    own = repository.input_file(d, bid)
    files = {"board": own.read_text(encoding="utf-8") if own.is_file() else None, "extra": _read_files(d, list(extra))}
    folder = _dir(d, bid)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"before-{n:04d}.json").write_text(json.dumps(files, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    entry = {"n": n, "at": clock.now_local(), "kind": kind, "summary": summary, "committed": False, "message": "", "commit": ""}
    _write(d, bid, entries + [entry])
    return entry


def view(d: Path, bid: str = "") -> dict:
    """{pending: [entries not confirmed yet], done: [the last confirmed ones, newest first], git: whether a confirmation is also a commit}."""
    bid = _resolve(d, bid)
    entries = _index(d, bid) if bid else []
    return {"pending": [e for e in entries if not e["committed"]], "done": [e for e in reversed(entries) if e["committed"]][:KEEP], "git": uses_git(d)}


def _put(target: Path, text: Optional[str]) -> None:
    """Give a file back as it was (or remove it when it did not exist)."""
    if text is None:
        target.unlink(missing_ok=True)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")


def _restore(d: Path, bid: str, files: dict) -> None:
    """The board and the other files of a snapshot, given back."""
    _put(repository.input_file(d, bid), files["board"])
    for rel, text in files["extra"].items():
        _put(d / rel, text)


def undo(d: Path, bid: str = "") -> dict:
    """Give back what the board had before the last pending change (and forget that change). Confirmed changes are not undone here: they are in the history (and in git)."""
    bid = _resolve(d, bid)
    entries = _index(d, bid) if bid else []
    pending = [e for e in entries if not e["committed"]]
    if not pending:
        raise NotFound("there is nothing to undo")
    last = pending[-1]
    snap = _dir(d, bid) / f"before-{last['n']:04d}.json"
    files = json.loads(snap.read_text(encoding="utf-8"))
    _restore(d, bid, files)
    snap.unlink(missing_ok=True)
    _write(d, bid, [e for e in entries if e["n"] != last["n"]])
    if files["extra"]:
        _lists_again(d)
    return {"undone": last, "left": len(pending) - 1}


def _lists_again(d: Path) -> None:
    """The circuit list and the board list are made again from the loads that were given back."""
    from epc.modules.sld import chain
    try:
        chain.prepare(d)
    except Invalid:
        pass                                                              # without loads there is nothing to make


def uses_git(d: Path) -> bool:
    """Whether the folder of the project is itself a git repository (and git is there): a project kept inside another repository is not committed to from here."""
    return (d / ".git").exists() and shutil.which("git") is not None


def _commit(d: Path, message: str) -> str:
    """Commit what the engineering of the project has (nothing is pushed); the short id of the commit, or empty when git had nothing to commit or failed."""
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(d), *args], capture_output=True, text=True, timeout=60)
    git("add", "-A", folders.inside(d, folders.workspace(d)))
    done = git("commit", "-m", message)
    return git("rev-parse", "--short", "HEAD").stdout.strip() if done.returncode == 0 else ""


def confirm(d: Path, message: str, bid: str = "") -> dict:
    """Confirm the pending changes with a message (what was changed and why): they become one entry of the history and, with git in the project, a commit."""
    message = (message or "").strip()
    if not MIN_MESSAGE <= len(message) <= MAX_MESSAGE:
        raise Invalid({"message": f"say what was changed and why ({MIN_MESSAGE} to {MAX_MESSAGE} characters)"})
    bid = _resolve(d, bid)
    entries = _index(d, bid) if bid else []
    pending = [e for e in entries if not e["committed"]]
    if not pending:
        raise NotFound("there is nothing to confirm")
    body = message + "\n\n" + "\n".join(f"- {e['summary']}" for e in pending)
    sha = _commit(d, body) if uses_git(d) else ""
    for e in pending:
        e.update(committed=True, message=message, commit=sha, confirmed=clock.now_local())
        (_dir(d, bid) / f"before-{e['n']:04d}.json").unlink(missing_ok=True)                  # a confirmed change is not undone from here: its snapshot is not needed
    _write(d, bid, entries)
    return {"confirmed": len(pending), "commit": sha}
