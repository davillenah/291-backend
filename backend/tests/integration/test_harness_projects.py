"""Projects made and calculated by the discipline harnesses. The coordinator and the harness are small stand-ins with the same command lines, so the suite does not need the other repositories."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from epc.core import folders, harness
from epc.core.config import settings
from epc.main import create_app
from epc.modules.harness import pipeline

COORDINATOR = '''
import json, sys
from pathlib import Path
a = [x for x in sys.argv[1:] if x != "--json"]
opt = dict(x[2:].split("=", 1) for x in a if x.startswith("--") and "=" in x)
if a[0] == "new-project":
    base = Path(opt.get("folder") or Path(__file__).parent.parent / "projects")
    d = base / opt["client"] / a[1]
    if a[1] == "REFUSED":
        sys.exit("error: invalid project id")
    lang = a[a.index("--languages") + 1]
    (d / ".harness" / lang).mkdir(parents=True)
    (d / ".harness" / "project.json").write_text(json.dumps({"id": a[1], "kind": "real", "client": opt["client"], "languages": [lang]}))
    for x in ("01_Informacion_de_Entrada", "02_Editables", "03_Entregables"):
        (d / x).mkdir()
    if "folder" in opt:
        (Path(__file__).parent.parent / "projects").mkdir(exist_ok=True)
        (Path(__file__).parent.parent / "projects" / ".projects.json").write_text(json.dumps([str(d)]))
    print(json.dumps({"id": a[1]}))
elif a[0] == "check":
    print(json.dumps({"ok": False, "missing": ["291-hvac-module"], "majors": {}}))
    sys.exit(1)
elif a[0] == "list":
    print(json.dumps([{"id": "291-lv-module", "discipline": "low-voltage", "exists": True, "contract": "1.0", "profiles": []}]))
elif a[0] == "overview":
    print(json.dumps({"id": a[1], "pending": [{"id": "P-001", "title": "Confirmar la tarifa", "body": ""}]}))
elif a[0] == "pipeline":
    d = next((Path(__file__).parent.parent / "projects").rglob(a[1]))
    w = d / ".harness"
    if (w / "locked").exists():
        print("error: documents held open", file=sys.stderr)
        sys.exit(2)
    ready = json.loads((w / "es" / "low-voltage" / "inputs" / "load-schedule.json").read_text(encoding="utf-8"))["main_simultaneity"] is not None
    rel, state = "02_Editables/01_Calculos_y_Memorias/Baja_Tension/MC-01.docx", "draft" if (w / "draft").exists() else "issuable"
    step = dict(language="es", discipline="low-voltage", source="", at="2026-12-27T10:00:00-03:00")
    steps = [dict(step, action="run", state="done" if ready else "failed", detail="" if ready else "error: load-schedule.main_simultaneity: expected a number, got None")]
    if ready:
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_bytes(b"made by the harness")
        (w / "published.json").write_text(json.dumps({"es": {rel: {"discipline": "low-voltage", "kind": "memos", "state": state}}}))
        steps.append(dict(step, action="publish", state="done", detail="1 written", document_state=state, open=0, written=[rel], kept=[]))
    (w / "pipeline.json").write_text(json.dumps({"state": "done" if ready else "failed", "started": "2026-12-27T10:00:00-03:00", "finished": "2026-12-27T10:00:09-03:00", "current": None,
        "disciplines": [{"language": "es", "discipline": "low-voltage"}], "steps": steps, "findings": [], "missing_links": [{"from": "hvac", "to": "low-voltage", "profile": "electrical", "names": [], "loop": False}]}))
    sys.exit(0 if ready else 1)
elif a[0] == "status":
    print(json.dumps({"current": False, "languages": [{"language": "es", "disciplines": [{"discipline": "low-voltage", "state": "stale", "detail": "", "changed": ["load-schedule"]}], "links": []}]}))
    sys.exit(1)
elif a[0] == "link":
    print("linked")
elif a[0] == "ask":
    print(json.dumps([{"asking": "es/low-voltage", "request": "loads.boards", "reason": "", "status": "gap", "harness": "", "profile": "", "candidates": []}]))
    sys.exit(1)
'''
HARNESS = '''
import json, sys
from pathlib import Path
cmd, d = sys.argv[1], Path(sys.argv[2])
if cmd == "new":
    (d / "inputs").mkdir(parents=True)
    (d / "project.json").write_text(json.dumps({"id": "x", "discipline": "low-voltage", "modules": ["load-schedule"]}))
    c = dict.fromkeys(("id", "description", "kind", "power_w", "power_factor", "phases"))
    (d / "inputs" / "load-schedule.json").write_text(json.dumps({"boards": [{"id": None, "name": None, "simultaneity": None, "circuits": [c]}], "main_simultaneity": None}))
    (d / "inputs" / "board-incomers.json").write_text(json.dumps({"incomers": [{"circuit": None, "fed_from": None, "length_m": None, "route": []}]}))
    (d / "inputs" / "feeder-sizing.json").write_text(json.dumps({"feeders": [{"circuit": None, "length_m": None, "route": []}]}))
elif cmd == "run":
    s = json.loads((d / "inputs" / "load-schedule.json").read_text(encoding="utf-8"))
    if s["main_simultaneity"] is None:
        sys.exit("error: load-schedule.main_simultaneity: expected a number, got None")
    b = d / ".lvharness" / "build"
    (b / "load-schedule" / "documents").mkdir(parents=True, exist_ok=True)
    (b / "status.json").write_text(json.dumps({"state": "issuable"}))
    (b / "load-schedule" / "run.json").write_text(json.dumps({"warnings": ["w"], "blockers": []}))
    (b / "load-schedule" / "results.json").write_text(json.dumps({"boards": [x["id"] for x in s["boards"]]}))
    (b / "load-schedule" / "report.md").write_text("# Cargas")
    (b / "load-schedule" / "documents" / "MC-01.md").write_text("# Memoria")
elif cmd == "export":
    (Path(sys.argv[4]) / "MC-01.docx").write_bytes(b"made by the harness")
'''
BODY = {"client_name": "Ford Argentina", "client_code": "FORD", "project_code": "HVAC-1", "project_name": "Arroyo", "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["electrical", "hvac"]}
LOAD = {"description": "Equipo", "load": "10", "unit": "kW", "system": "hvac_power", "length": "25", "board": "TS-AC-01"}
BOARDS = [{"name": "TS-AC-G", "status": "new", "fed_from": "Subestación 5"}, {"name": "TS-AC-01", "status": "new", "fed_from": "TS-AC-G"}]


class HarnessCase(unittest.TestCase):
    KEPT = ("projects_dir", "role", "coordinator_dir", "harness_python", "folder_browser")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.old = {k: getattr(settings, k) for k in self.KEPT}
        env = mock.patch.dict(os.environ)             # the projects folder of this computer is not the one of the tests
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("COORDINATOR_PROJECTS", None)
        for name, code in (("coordinator", COORDINATOR), ("lv", HARNESS)):
            (self.root / name).mkdir()
            (self.root / name / "harness.py").write_text(code, encoding="utf-8")
        (self.root / "coordinator" / "harnesses.json").write_text(json.dumps({"workspace": "..", "projects": "../projects", "harnesses": {
            "291-lv-module": {"discipline": "low-voltage", "path": "lv"}, "291-hvac-module": {"discipline": "hvac", "path": "not-here"}}}))
        settings.projects_dir, settings.role, settings.folder_browser = self.root / "native", "admin", True
        settings.coordinator_dir, settings.harness_python = self.root / "coordinator", sys.executable
        self.c = TestClient(create_app())

    def tearDown(self):
        for t in [*pipeline._active.values(), *pipeline._asking.values()]:
            t.join()
        for k, v in self.old.items():
            setattr(settings, k, v)
        self.tmp.cleanup()

    def create(self, **changes):
        return self.c.post("/api/projects", json={**BODY, **changes})

    @property
    def d(self):
        return self.root / "projects" / "FORD" / "HVAC-1"

    def inputs(self, name):
        return json.loads((self.d / ".harness" / "es" / "low-voltage" / "inputs" / f"{name}.json").read_text(encoding="utf-8"))

    def put_loads(self, rows, boards=None):
        return self.c.put("/api/app/projects/FORD/HVAC-1/inputs/loads", json={"rows": rows, "boards": boards})


class TestCreate(HarnessCase):
    def test_the_coordinator_makes_one_folder_with_the_internal_data_hidden(self):
        r = self.create()
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["id"], "FORD/HVAC-1")
        self.assertEqual([(x["discipline"], x["started"]) for x in r.json()["harness"]], [("low-voltage", True), ("hvac", False)])
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), [".harness", "01_Informacion_de_Entrada", "02_Editables", "03_Entregables"])
        self.assertTrue((self.d / ".harness" / "platform" / "workspace" / "00-setup").is_dir())
        self.assertFalse((self.root / "native").exists())
        shown = self.c.get("/api/app/projects/FORD/HVAC-1").json()
        self.assertEqual((shown["name"], shown["client"]), ("Arroyo", "Ford Argentina"))
        self.assertEqual(self.create().status_code, 409)
        self.assertEqual(self.create(client_code="OTHER").status_code, 409)              # the coordinator finds a project by its code alone

    def test_it_can_start_with_disciplines_the_catalog_does_not_have(self):
        file = self.root / "coordinator" / "harnesses.json"
        data = json.loads(file.read_text())
        data["harnesses"]["291-spec-module"] = {"discipline": "tender-specification", "path": "lv"}
        file.write_text(json.dumps(data) + " ")
        self.assertEqual(self.c.get("/api/projects/options").json()["harnesses"], ["tender-specification"])
        made = self.create(disciplines=["electrical"], harnesses=["tender-specification", "low-voltage"]).json()["harness"]
        self.assertEqual([(x["discipline"], x["started"]) for x in made], [("low-voltage", True), ("tender-specification", True)])

    def test_another_base_folder(self):
        base = self.root / "documents"
        self.assertEqual(self.create(base_folder=str(base)).status_code, 201)
        self.assertTrue(folders.is_harness(base / "FORD" / "HVAC-1"))
        self.assertIn("FORD/HVAC-1", [p["id"] for p in self.c.get("/api/projects").json()])
        self.assertEqual(self.create(project_code="B", base_folder="relative").json()["detail"]["errors"].keys(), {"base_folder"})
        settings.folder_browser = False
        self.assertEqual(self.create(project_code="B", base_folder=str(base)).status_code, 422)

    def test_a_refusal_of_the_coordinator_is_an_answer(self):
        r = self.create(project_code="REFUSED")
        self.assertEqual((r.status_code, r.json()["detail"]["errors"]), (422, {"project_code": "invalid project id"}))

    def test_a_project_the_platform_did_not_make_is_shown_and_not_written(self):
        d = self.root / "projects" / "old.one"
        (d / ".harness" / "es" / "low-voltage").mkdir(parents=True)
        (d / ".harness" / "project.json").write_text(json.dumps({"id": "old.one", "kind": "real", "languages": ["es"]}))
        (d / ".harness" / "es" / "low-voltage" / "project.json").write_text("{}")
        before = sorted(d.rglob("*"))
        self.assertIn("SIN-CLIENTE/old.one", [p["id"] for p in self.c.get("/api/app/portfolio").json()["projects"]])
        self.assertEqual(self.c.get("/api/app/projects/SIN-CLIENTE/old.one").json()["disciplines"], ["electrical"])
        self.assertEqual(sorted(d.rglob("*")), before)

    def test_a_discipline_that_hides_its_data(self):
        self.create()
        lv = self.d / ".harness" / "es" / "low-voltage"
        (lv / ".x").mkdir()
        for name in ("project.json", "inputs"):
            (lv / name).rename(lv / ".x" / name)
        shown = self.c.get("/api/projects/FORD/HVAC-1/harness").json()["disciplines"][0]
        self.assertEqual((shown["discipline"], shown["modules"]), ("low-voltage", 1))
        self.assertGreater(shown["missing"], 0)

    def test_without_a_coordinator_projects_are_the_native_ones(self):
        settings.coordinator_dir = None
        self.assertEqual(self.create().json()["harness"], [])
        self.assertTrue((self.root / "native" / "FORD" / "HVAC-1" / "workspace").is_dir())
        self.assertEqual(self.c.get("/api/projects/FORD/HVAC-1/harness").status_code, 404)

    def test_folders_of_the_computer(self):
        (self.root / "projects" / "ACME").mkdir(parents=True)
        r = self.c.get("/api/folders").json()
        self.assertEqual((r["default"], [x["name"] for x in r["folders"]]), (str(self.root / "projects"), ["ACME"]))
        self.assertEqual(self.c.get("/api/folders", params={"path": "\\\\server\\x"}).status_code, 422)
        self.assertEqual(self.c.get("/api/folders", params={"path": str(self.root / "nothing")}).status_code, 404)
        settings.folder_browser = False
        self.assertEqual(self.c.get("/api/folders", params={"path": str(self.root)}).json()["folders"], [])


class TestInputs(HarnessCase):
    URL = "/api/projects/FORD/HVAC-1/harness/low-voltage/inputs/load-schedule"

    def setUp(self):
        super().setUp()
        self.create()
        schemas = self.root / "lv" / "schemas" / "inputs"
        schemas.mkdir(parents=True)
        (schemas / "load-schedule.schema.json").write_text(json.dumps({"type": "object", "additionalProperties": False, "properties": {
            "boards": {"type": "array", "items": {"type": "object"}}, "main_simultaneity": {"type": "number"}}}))

    def test_what_is_missing_is_named_and_completed(self):
        seen = self.c.get(self.URL).json()
        self.assertIn("main_simultaneity", seen["missing"])
        self.assertIn("boards[0].circuits[0].power_w", seen["missing"])
        r = self.c.put(self.URL, json={"version": seen["version"], "data": {**seen["data"], "main_simultaneity": 0.8}})          # the values left empty are not an error
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn("main_simultaneity", r.json()["missing"])
        self.assertIn("load-schedule", self.c.get("/api/projects/FORD/HVAC-1/harness/low-voltage/missing").json()["inputs"])          # complete or not, it can be opened
        self.assertEqual(self.inputs("load-schedule")["main_simultaneity"], 0.8)
        self.assertTrue(self.c.post("/api/projects/FORD/HVAC-1/harness/low-voltage/run").json()["ok"])

    def test_what_changed_since_is_not_overwritten(self):
        seen = self.c.get(self.URL).json()
        body = {"version": seen["version"], "data": {**seen["data"], "main_simultaneity": 0.8}}
        self.assertEqual([self.c.put(self.URL, json=body).status_code for _ in range(2)], [200, 409])

    def test_what_does_not_fit_is_said_by_its_path_and_not_saved(self):
        seen = self.c.get(self.URL).json()
        r = self.c.put(self.URL, json={"version": seen["version"], "data": {**seen["data"], "main_simultaneity": "a lot"}})
        self.assertEqual((r.status_code, list(r.json()["detail"]["errors"])), (422, ["main_simultaneity"]))
        self.assertIsNone(self.inputs("load-schedule")["main_simultaneity"])
        for other in ("nothing", "..%2Fproject", "project"):
            self.assertEqual(self.c.get(self.URL.replace("load-schedule", other)).status_code, 404)


class TestLoads(HarnessCase):
    def setUp(self):
        super().setUp()
        self.create()

    def test_the_list_goes_to_the_inputs_of_the_harness(self):
        self.assertEqual(self.put_loads([LOAD], BOARDS).status_code, 200)
        boards = self.inputs("load-schedule")["boards"]
        self.assertEqual([b["id"] for b in boards], ["TS-AC-G", "TS-AC-01"])
        c = boards[1]["circuits"][0]
        self.assertEqual((c["id"], c["kind"], c["power_w"], c["power_factor"]), ("H-01", "hvac", 10000, None))              # nothing is assumed
        self.assertEqual([(x["circuit"], x["fed_from"]) for x in self.inputs("board-incomers")["incomers"]], [("TS-AC-G", ""), ("TS-AC-01", "TS-AC-G")])
        self.assertEqual([(x["circuit"], x["length_m"]) for x in self.inputs("feeder-sizing")["feeders"]], [("H-01", 25)])
        self.assertEqual(self.c.get("/api/app/projects/FORD/HVAC-1/inputs/loads").json()["boards"], BOARDS)

    def test_what_the_engineer_completed_stays_and_what_left_the_list_goes(self):
        self.put_loads([LOAD, {**LOAD, "description": "Otro"}], BOARDS)
        f = self.d / ".harness" / "es" / "low-voltage" / "inputs" / "load-schedule.json"
        data = self.inputs("load-schedule")
        data["boards"][1]["circuits"][0]["power_factor"] = 0.8
        data["boards"][1]["circuits"].append({"id": "R-01", "power_w": 5})
        f.write_text(json.dumps(data), encoding="utf-8")
        self.put_loads([{**LOAD, "tag": "H-01", "load": "20", "unit": "kVA"}], BOARDS)
        circuits = {c["id"]: c for c in self.inputs("load-schedule")["boards"][1]["circuits"]}
        self.assertEqual(sorted(circuits), ["H-01", "R-01"])
        self.assertEqual((circuits["H-01"]["power_w"], circuits["H-01"]["power_factor"]), (16000, 0.8))
        self.put_loads([{**LOAD, "tag": "H-01", "load": "20", "unit": "A"}], BOARDS)
        self.assertIsNone(self.inputs("load-schedule")["boards"][1]["circuits"][0]["power_w"])          # a power that no longer follows is not left behind

    def test_a_source_taken_out_of_the_list_is_to_be_filled_in_again(self):
        self.put_loads([LOAD], BOARDS)
        without = [{"name": b["name"], "status": "new"} for b in BOARDS]
        self.put_loads([LOAD], without)
        self.assertEqual([x["fed_from"] for x in self.inputs("board-incomers")["incomers"]], [None, None])
        f = self.d / ".harness" / "es" / "low-voltage" / "inputs" / "board-incomers.json"
        data = self.inputs("board-incomers")
        data["incomers"][1]["fed_from"] = "TS-AC-G"
        f.write_text(json.dumps(data), encoding="utf-8")
        self.put_loads([LOAD], without)
        self.assertEqual(self.inputs("board-incomers")["incomers"][1]["fed_from"], "TS-AC-G")          # what the engineer wrote in the harness stays

    def test_a_load_without_length_adds_no_feeder(self):
        self.put_loads([{**LOAD, "length": "0"}], BOARDS)
        self.assertEqual(self.inputs("feeder-sizing")["feeders"], [])

    def test_a_board_is_not_fed_from_itself(self):
        r = self.put_loads([LOAD], [{"name": "TS-AC-G", "status": "new", "fed_from": "TS-AC-01"}, BOARDS[1]])
        self.assertEqual((r.status_code, set(r.json()["detail"]["errors"])), (422, {"board:1.fed_from", "board:2.fed_from"}))

    def test_what_the_harness_already_has_is_the_list(self):
        f = self.d / ".harness" / "es" / "low-voltage" / "inputs" / "load-schedule.json"
        f.write_text(json.dumps({"boards": [{"id": "T1", "name": "T1", "circuits": [{"id": "C1", "description": "Bomba", "kind": "motor", "power_w": 1500}]}]}), encoding="utf-8")
        got = self.c.get("/api/app/projects/FORD/HVAC-1/inputs/loads").json()
        self.assertEqual([(r["tag"], r["load"], r["unit"], r["system"], r["board"]) for r in got["rows"]], [("C1", "1500", "W", "power", "T1")])


class TestCalculate(HarnessCase):
    URL = "/api/projects/FORD/HVAC-1/harness"

    def setUp(self):
        super().setUp()
        self.create()
        self.put_loads([LOAD], BOARDS)

    def run_ready(self):
        f = self.d / ".harness" / "es" / "low-voltage" / "inputs" / "load-schedule.json"
        f.write_text(json.dumps({**self.inputs("load-schedule"), "main_simultaneity": 1}), encoding="utf-8")
        return self.c.post(f"{self.URL}/low-voltage/run").json()

    def test_a_value_still_to_be_filled_in_is_an_answer(self):
        r = self.c.post(f"{self.URL}/low-voltage/run")
        self.assertEqual((r.status_code, r.json()["ok"], r.json()["detail"]), (200, False, "load-schedule.main_simultaneity: expected a number, got None"))
        self.assertGreater(self.c.get(f"{self.URL}/low-voltage/missing").json()["total"], 0)

    def test_run_and_read(self):
        r = self.run_ready()
        self.assertEqual((r["ok"], r["state"], r["results"][0]["warnings"]), (True, "issuable", ["w"]))
        m = self.c.get(f"{self.URL}/low-voltage/results/load-schedule").json()
        self.assertEqual((m["results"], m["report"]), ({"boards": ["TS-AC-G", "TS-AC-01"]}, "# Cargas"))
        self.assertEqual(self.c.get(f"{self.URL}/low-voltage/documents/MC-01.md").json()["text"], "# Memoria")
        self.assertEqual(self.c.get(f"{self.URL}/low-voltage/results/other").status_code, 404)
        self.assertEqual(self.c.get(self.URL).json()["disciplines"][0]["last_run"]["ok"], True)

    def ready(self):
        f = self.d / ".harness" / "es" / "low-voltage" / "inputs" / "load-schedule.json"
        f.write_text(json.dumps({**self.inputs("load-schedule"), "main_simultaneity": 1}), encoding="utf-8")

    def wait(self, path, done):
        """What is worked out apart, asked for until it is ready."""
        for _ in range(200):
            got = self.c.get(f"{self.URL}/{path}").json()
            if done(got):
                return got
            time.sleep(0.05)
        self.fail(f"{path}: {got}")

    def run_all(self):
        r = self.c.post(f"{self.URL}/pipeline")
        self.assertEqual(r.status_code, 202, r.text)
        return self.wait("pipeline", lambda x: x["state"] != "running")

    def test_everything_runs_and_the_documents_are_delivered(self):
        self.assertEqual(self.c.get(f"{self.URL}/pipeline").json()["state"], "never-run")
        self.ready()
        got = self.run_all()
        row = got["disciplines"][0]
        self.assertEqual((got["state"], row["run"], row["publish"], row["document_state"]), ("done", "done", "done", "issuable"))
        self.assertEqual(self.c.get(f"{self.URL}/file", params={"path": row["written"][0]}).content, b"made by the harness")
        self.assertEqual(self.c.get(self.URL).json()["disciplines"][0]["last_run"]["ok"], True)

    def test_what_stops_a_discipline_is_said_with_the_value(self):
        got = self.run_all()
        self.assertEqual((got["state"], got["disciplines"][0]["run"]), ("failed", "failed"))
        self.assertEqual(self.c.get(self.URL).json()["disciplines"][0]["last_run"]["detail"], "load-schedule.main_simultaneity: expected a number, got None")

    def test_a_refusal_of_the_coordinator_is_told(self):
        (self.d / ".harness" / "locked").write_text("")
        got = self.run_all()
        self.assertEqual((got["state"], got["error"]), ("refused", "documents held open"))

    def test_one_at_a_time_and_a_silent_run_was_interrupted(self):
        f = self.d / ".harness" / "pipeline.json"
        f.write_text(json.dumps({"state": "running", "steps": []}))
        self.assertEqual(self.c.post(f"{self.URL}/pipeline").status_code, 409)
        old = time.time() - 60
        os.utime(f, (old, old))
        self.assertEqual(self.c.get(f"{self.URL}/pipeline").json()["state"], "interrupted")

    def test_data_cannot_be_saved_or_calculated_twice_while_a_folder_is_held(self):
        guard = harness.lock(self.d / ".harness" / "es" / "low-voltage")
        with guard:
            self.assertEqual(self.c.post(f"{self.URL}/pipeline").status_code, 409)
        self.assertEqual(self.run_all()["state"], "failed")                       # and what was held is free again

    def test_a_project_without_disciplines_has_nothing_to_run(self):
        self.create(project_code="EMPTY", disciplines=["civil"])
        self.assertEqual(self.c.post("/api/projects/FORD/EMPTY/harness/pipeline").status_code, 409)

    def test_the_state_is_kept_by_itself(self):
        first = self.c.get(f"{self.URL}/status").json()
        self.assertTrue(first["checking"])
        got = self.wait("status", lambda x: not x["checking"])
        self.assertEqual((got["current"], got["disciplines"][0]["state"], got["disciplines"][0]["changed"]), (False, "stale", ["load-schedule"]))
        self.ready()
        self.assertTrue(self.c.get(f"{self.URL}/status").json()["checking"])         # a file changed: it is asked again

    def test_a_discipline_that_waits_for_data_is_not_up_to_date(self):
        told = {"languages": [{"language": "es", "disciplines": [{"discipline": x, "state": "current", "changed": []} for x in ("hvac", "low-voltage")], "links": [{"source": "hvac", "target": "low-voltage", "state": "not-delivered"}]}]}
        self.assertEqual([x["state"] for x in pipeline._states(told)], ["current", "stale"])

    def test_only_a_proposed_link_is_declared(self):
        self.ready()
        self.run_all()
        link = {"source": "hvac", "target": "low-voltage", "profile": "electrical"}
        self.assertEqual(self.c.post(f"{self.URL}/links", json={**link, "profile": "other"}).status_code, 422)
        self.assertEqual(self.c.post(f"{self.URL}/links", json=link).json()["missing_links"], [])

    def test_the_hidden_folder_is_not_served(self):
        for path in (".harness/project.json", "02_Editables/../.harness/project.json", "../HVAC-1/.harness/project.json"):
            self.assertEqual(self.c.get(f"{self.URL}/file", params={"path": path}).status_code, 404, path)

    def test_a_published_document_can_be_issued_to_the_folder_in_view(self):
        self.ready()
        (self.d / ".harness" / "draft").write_text("")
        self.run_all()
        shown = lambda: [c["id"] for c in self.c.get("/api/projects/FORD/HVAC-1/issuing").json()["candidates"] if c["id"].startswith("harness/")]
        self.assertEqual(shown(), [])                                                 # a draft is not offered
        (self.d / ".harness" / "draft").unlink()
        self.run_all()
        self.assertEqual(shown(), ["harness/es/low-voltage/MC-01"])
        r = self.c.post("/api/projects/FORD/HVAC-1/issuing", json={"emission": "ifa", "client_rev": "00", "internal_rev": "00.0.1", "notes": "", "items": [{"source": "harness/es/low-voltage/MC-01", "name": "Memoria"}]})
        self.assertIn(r.status_code, (200, 201), r.text)
        self.assertEqual(len(list((self.d / "03_Entregables").rglob("*.docx"))), 1)
        self.assertEqual(list((self.d / "03_Entregables").rglob("*.json")), [])

    def test_start_another_discipline(self):
        self.assertEqual(self.c.post(f"{self.URL}/disciplines", json={"discipline": "hvac"}).status_code, 409)
        self.assertEqual(self.c.post(f"{self.URL}/disciplines", json={"discipline": "none"}).status_code, 422)


class TestGuidance(HarnessCase):
    URL = "/api/projects/FORD/HVAC-1/harness"

    def setUp(self):
        super().setUp()
        self.create()
        (self.root / "coordinator" / "knowledge").mkdir()
        (self.root / "coordinator" / "knowledge" / "requirements.json").write_text(json.dumps({"harnesses": {"291-lv-module": {"discipline": "low-voltage", "modules": [
            {"id": "load-schedule", "title": "Load schedule", "requires": ["loads.circuits", "site.project"]}, {"id": "voltage-drop", "requires": ["loads.circuits"]}]}}}))

    def test_the_harnesses_of_the_installation(self):
        got = self.c.get("/api/harnesses").json()
        self.assertEqual((got["enabled"], got["ok"], got["missing"], [h["id"] for h in got["harnesses"]]), (True, False, ["291-hvac-module"], ["291-lv-module"]))
        settings.role = "user"
        self.assertEqual(self.c.get("/api/harnesses").status_code, 403)
        settings.role, settings.coordinator_dir = "admin", None
        self.assertEqual(self.c.get("/api/harnesses").json()["enabled"], False)

    def test_the_questions_between_disciplines_are_an_answer_and_not_a_failure(self):
        got = self.c.get(f"{self.URL}/questions").json()
        self.assertEqual(([q["request"] for q in got["questions"]], [p["title"] for p in got["pending"]]), (["loads.boards"], ["Confirmar la tarifa"]))

    def test_the_data_plan_says_what_each_module_waits_for(self):
        got = self.c.get(f"{self.URL}/low-voltage/plan").json()
        self.assertEqual([(g["group"], g["status"]) for g in got["groups"]], [("loads.circuits", "pending"), ("site.project", "pending")])
        r = self.c.put(f"{self.URL}/low-voltage/plan/loads.circuits", json={"status": "received", "note": "Planilla del cliente"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([(m["id"], m["waiting"]) for m in r.json()["modules"]], [("load-schedule", ["site.project"]), ("voltage-drop", [])])
        self.assertEqual(self.c.get(f"{self.URL}/low-voltage/plan").json()["groups"][0]["note"], "Planilla del cliente")

    def test_what_is_not_in_the_plan_is_refused(self):
        for group, body, field in (("other.thing", {"status": "received"}, "group"), ("site.project", {"status": "maybe"}, "status"), ("site.project", {"status": "received", "note": "x" * 301}, "note")):
            r = self.c.put(f"{self.URL}/low-voltage/plan/{group}", json=body)
            self.assertEqual((r.status_code, list(r.json()["detail"]["errors"])), (422, [field]))
        self.assertEqual(self.c.get(f"{self.URL}/hvac/plan").status_code, 404)


if __name__ == "__main__":
    unittest.main()
