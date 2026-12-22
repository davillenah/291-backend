#!/usr/bin/env python3
"""Quality gate: the test battery that must be green before a branch is merged into dev.

  python tools/ci/run_gate.py

Checks
  registry          plugin registry (plugins, skills, agents, engine areas)
  skill-conflicts   duplicate / orphan skills (production rules)
  single-source     no two versioned files hold the same content (one source of truth per datum)
  dev-credentials   no development credential (the MASTER account) is versioned: it can never reach main
  coverage          each area keeps at least its measured coverage (tools/ci/coverage_floor.json); the suites run under `coverage`
  complexity        no function becomes more complex than its baseline; a new function stays at or below 10 (tools/ci/complexity_baseline.json)
  board             planning/BOARD.md is up to date
  api               API tests (user surface, role guard, uploads, project creation)
  engine-aea90364   AEA 90364 norm engine tests (calculation, rules, data)
  engine-rules      rules engine tests
  engine-standards  standards ingestion and promotion tests
  engine-lighting   lighting engine tests (luminaire count, layout, point illuminance)
  engine-receptacles  receptacles engine tests (socket outlets per room, layout, mounting height)
  engine-drawing    symbol library tests
  engine-documents  document verifiers, CCPM, exporters (environment-dependent tests are skipped)
  intake            customer-input pipeline tests
  sld-smoke         single-line diagram generated from the example through the engine, no warnings
  marketplace       plugins assembled in Claude Code's layout, validated with `claude plugin validate --strict`
The engine packages are put on PYTHONPATH, so no installation is needed. Exit code 0 only when every check passes.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def first(*paths):
    for p in paths:
        if p and Path(p).exists():
            return Path(p)
    return None


PYTHON = first(REPO / ".venv" / "Scripts" / "python.exe", REPO / ".venv" / "bin" / "python") or Path(sys.executable)
PLUGINS = REPO / "claude" / "plugins"
ENGINE = REPO / "engine"
AREAS = ("aea90364", "rules", "standards", "dxf", "symbols", "titleblock", "plan", "arch", "lighting", "receptacles", "sld", "mld", "drawing", "documents")
BUILD = first(REPO / "tools" / "build" / "epc_build.py")
CONFLICTS = first(REPO / "tools" / "ci" / "check_skill_conflicts.py")
BOARD = first(REPO / "tools" / "planning" / "board.py")
RESULTS = []
HEAVY = ("arch", "drawing")                      # the engine suites worth splitting among processes
WORKERS = max(2, min(10, (os.cpu_count() or 2) - 2))        # two processors are left for the person at the computer
COV_DIR = REPO / ".cov"
ENGINE_ENV = {"PYTHONPATH": os.pathsep.join([str(ENGINE / a / "src") for a in AREAS if (ENGINE / a / "src").is_dir()] + [os.environ.get("PYTHONPATH", "")])}


def suite(name, py, source, cwd, env, workers=1):
    """A test suite, among `workers` processes, under coverage (its data go to .cov/ and are combined by check_coverage.py)."""
    split = ["-n", str(workers), "--dist", "worksteal"] if workers > 1 else []
    return run(name, [py, "-m", "pytest", "tests", "-q", *split, f"--cov={source}", "--cov-report="], cwd, env=dict(env, COVERAGE_FILE=str(COV_DIR / f".coverage.{name}")))


def engine_suites(py):
    """The suites of the engines do not depend on each other: the heavy ones are split and the rest run side by side."""
    areas = [a for a in AREAS if (ENGINE / a / "tests").is_dir()]
    with ThreadPoolExecutor(3) as pool:
        for a in sorted(areas, key=lambda a: a not in HEAVY):
            pool.submit(suite, f"engine-{a}", py, ENGINE / a / "src", ENGINE / a, ENGINE_ENV, max(2, WORKERS // 2 - 1) if a in HEAVY else 1)


def keep_failure(name, ok, out):
    """The summary shows three lines of a failed check; its whole output is kept in .cov/ for diagnosis."""
    if not ok:
        COV_DIR.mkdir(exist_ok=True)
        (COV_DIR / f"failed-{name}.txt").write_text(out, encoding="utf-8")


def run(name, cmd, cwd, must_not_contain=None, env=None):
    t0 = time.time()
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, **(env or {})))
    out = (p.stdout or "") + (p.stderr or "")
    ok = p.returncode == 0 and not (must_not_contain and must_not_contain in out)
    RESULTS.append((name, ok, round(time.time() - t0, 1), out.strip().splitlines()[-3:] if not ok else []))
    keep_failure(name, ok, out)
    return ok


def refused(claude, target):
    """What Claude Code says is wrong with an assembled plugin (empty when it accepts it)."""
    p = subprocess.run([claude, "plugin", "validate", "--strict", str(target)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode == 0 and "Validation passed" in p.stdout:
        return ""
    return target.name + ": " + ((p.stdout + p.stderr).strip().splitlines() or ["no message"])[-1][:120]


def main():
    argparse.ArgumentParser(description="The checks of the backend (the ones of the screens are in 291-frontend)").parse_args()
    py = str(PYTHON)
    shutil.rmtree(COV_DIR, ignore_errors=True)
    COV_DIR.mkdir(exist_ok=True)

    run("registry", [py, str(BUILD), "registry", "--check"], REPO)
    run("skill-conflicts", [py, str(CONFLICTS), "--env", "production"], REPO)
    if BOARD:
        run("board", [py, str(BOARD), "--check"], REPO)
    backend = REPO / "backend"
    benv = dict(ENGINE_ENV, PYTHONPATH=os.pathsep.join([str(backend / "src"), ENGINE_ENV["PYTHONPATH"]]))
    run("ignored-sources", [py, str(REPO / "tools" / "ci" / "check_ignored_sources.py")], REPO)
    run("single-source", [py, str(REPO / "tools" / "ci" / "check_single_source.py")], REPO)
    run("dev-credentials", [py, str(REPO / "tools" / "ci" / "check_dev_credentials.py")], REPO)
    run("complexity", [py, str(REPO / "tools" / "ci" / "check_complexity.py")], REPO)
    run("importlinter-config", [py, str(REPO / "tools" / "ci" / "gen_importlinter.py"), "--check"], REPO)
    run("backend-contracts", [py, "-c", "from importlinter.cli import lint_imports_command as m; m()", "--config", str(backend / ".importlinter")], backend, env=benv)
    suite("backend", py, backend / "src" / "epc", backend, benv, WORKERS)
    if (REPO / "database" / "alembic.ini").exists():
        run("database", [py, "-m", "unittest", "discover", "-s", "tests", "-t", "."], REPO / "database")
    run("infra", [py, str(REPO / "tools" / "ci" / "check_infra.py")], REPO)
    engine_suites(py)
    run("coverage", [py, str(REPO / "tools" / "ci" / "check_coverage.py")], REPO)
    intake = PLUGINS / "intake-analysis" / "scripts"
    if intake.is_dir():
        run("intake", [py, "-m", "unittest", "test_intake"], intake)

    run("impact-map", [py, str(REPO / "tools" / "build" / "impact_map.py"), "--check"], REPO)
    run("plugins-generated", [py, str(REPO / "tools" / "build" / "regen_plugins.py"), "--check"], REPO)

    example = ENGINE / "sld" / "examples" / "sld"
    if example.is_dir():
        out = Path(tempfile.mkdtemp(prefix="gate_sld_"))
        run("sld-smoke", [py, "-m", "epc_drawing.board_design", "--xlsx", str(example / "input_for_sld_V1.xlsx"), "--out", str(out), "--name", "SLD_V1"],
            REPO, must_not_contain="AVISO", env=ENGINE_ENV)

    claude = shutil.which("claude")
    if claude and BUILD:
        market = REPO / "dist" / "marketplace"
        if run("marketplace-build", [py, str(BUILD), "marketplace"], REPO) and market.exists():
            targets = [market] + sorted(p for p in (market / "plugins").iterdir() if p.is_dir())
            t0 = time.time()
            with ThreadPoolExecutor(4) as pool:
                bad = [x for x in pool.map(lambda tgt: refused(claude, tgt), targets) if x]
            RESULTS.append(("claude-validate", not bad, round(time.time() - t0, 1), bad[:3]))
    else:
        print("note: claude CLI not found, skipping official plugin validation")

    width = max(len(r[0]) for r in RESULTS)
    for name, ok, secs, tail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {secs:>5}s")
        for line in tail:
            print("      |", line)
    failed = [r[0] for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed" + (f"  FAILED: {', '.join(failed)}" if failed else "  GATE GREEN"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
