"""The load list is an input of the project (electrical); the analysis says where each load goes; from both the boards and circuits are made and everything is generated in chain."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app
from epc.modules.sld import chain

LOADS = [{"description": "Extractor", "load": "11", "unit": "kW", "system": "power"}, {"description": "Tomas oficina 01", "load": "2,5", "unit": "kW", "system": "receptacles"},
         {"description": "Tomas oficina 02", "load": "2.2", "unit": "kW", "system": "receptacles"}, {"description": "Iluminación pasillo", "load": "1.5", "unit": "kW", "system": "lighting"}]
ANALYSIS = "tag;board;circuit;parent;topology\nM-01;TGBT;M-01;;dol\nG-01;TGBT;G-01;;single\nG-02;TGBT;G-01;;single\nL-01;TGBT;L-01;;single\n"


class TestLoadChain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role, settings.data_dir)
        settings.projects_dir, settings.role, settings.data_dir = self.root, "admin", self.root / "_data"
        self.c = TestClient(create_app())
        self.c.post("/api/projects", json={"client_name": "Acme SA", "client_code": "ACME", "project_code": "P-1", "project_name": "Planta",
                                           "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["electrical"]})
        self.base = "/api/app/projects/ACME/P-1"
        self.loads = self.base + "/inputs/loads"
        self.eng = "/api/projects/ACME/P-1/engineering/documents"
        self.d = self.root / "ACME" / "P-1"
        self.c.post(self.base + "/requirements", json={"statement": "Unifilar", "type": "documental", "discipline": "electrical", "documents": ["sld"]})
        self.rows = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def analysis(self, text=None, ready=None):
        url = f"{self.eng}/{self.rows['load_analysis']['id']}/source"
        return self.c.get(url) if text is None else self.c.put(url, json={"text": text, "ready": ready})

    def test_the_load_list_is_not_a_deliverable(self):
        self.assertNotIn("load_list", self.rows)
        self.assertEqual(self.rows["load_analysis"]["blocked_by"], [])

    def test_the_loads_are_saved_with_a_tag_of_their_kind(self):
        r = self.c.put(self.loads, json={"rows": LOADS})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([x["tag"] for x in r.json()["rows"]], ["M-01", "G-01", "G-02", "L-01"])
        text = (self.d / "workspace" / "01-input" / "loads.csv").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[:2], ["tag;description;load;unit;system", "M-01;Extractor;11;kW;power"])
        self.assertEqual(self.c.get(self.loads).json()["rows"][1]["load"], "2.5")
        again = self.c.put(self.loads, json={"rows": [*self.c.get(self.loads).json()["rows"], {"description": "Otra bomba", "load": "5", "unit": "HP", "system": "power"}]})
        self.assertEqual(again.json()["rows"][-1]["tag"], "M-02")                          # the ones it had keep their tag

    def test_what_is_wrong_in_the_loads_is_said(self):
        r = self.c.put(self.loads, json={"rows": [{"description": "", "load": "x", "unit": "N", "system": "other"}]})
        self.assertEqual(r.status_code, 422)
        for key in ("row:1.description", "row:1.load", "row:1.unit", "row:1.system"):
            self.assertIn(key, r.text)

    def test_the_analysis_starts_with_every_load_in_a_circuit_of_its_own(self):
        self.c.put(self.loads, json={"rows": LOADS})
        lines = self.analysis().json()["text"].splitlines()
        self.assertEqual(lines[:3], ["tag;board;circuit;parent;topology", "M-01;TGBT;M-01;;dol", "G-01;TGBT;G-01;;single"])
        self.assertEqual(len(lines), 5)

    def test_loads_sharing_a_circuit_are_added_and_a_parent_is_made_without_load(self):
        loads = [{"tag": "A", "description": "a", "load": "2,5", "unit": "kW", "system": "power"}, {"tag": "B", "description": "b", "load": "2", "unit": "kW", "system": "power"}]
        made, errors = chain.plan(loads, [{"tag": "A", "board": "TGBT", "circuit": "G-02", "parent": "C-01", "topology": "single"}, {"tag": "B", "board": "TGBT", "circuit": "G-02", "parent": "C-01", "topology": "single"}])
        self.assertEqual(errors, {})
        by_tag = {c["tag"]: c for c in made["TGBT"]}
        self.assertEqual((by_tag["G-02"]["load"], by_tag["G-02"]["parent_tag"], by_tag["C-01"]["load"], by_tag["G-02"]["phase"]), (4.5, "C-01", None, "3F"))

    def test_what_is_missing_is_said(self):
        loads = [{"tag": "A", "description": "a", "load": "2", "unit": "kW", "system": "power"}, {"tag": "B", "description": "b", "load": "x", "unit": "kW", "system": "power"}]
        _, errors = chain.plan(loads, [{"tag": "B", "board": "TGBT", "circuit": "B", "parent": "", "topology": "single"}, {"tag": "Z", "board": "TGBT", "circuit": "Z", "parent": "", "topology": "single"}])
        self.assertEqual(set(errors), {"analysis:A", "analysis:Z", "load:B.load"})

    def test_the_chain_makes_the_boards_and_generates_the_calculation_the_memos_and_the_diagrams(self):
        self.c.put(self.loads, json={"rows": LOADS})
        self.analysis(ANALYSIS, ready=True)
        res = chain.run(self.d, wait=True)
        self.assertTrue(res["started"])
        board = self.c.get(f"/api/projects/ACME/P-1/sld?board={res['boards'][0]}").json()
        self.assertEqual(sorted(c["tag"] for c in board["input"]["circuits"]), ["G-01", "L-01", "M-01"])
        self.assertEqual(next(c for c in board["input"]["circuits"] if c["tag"] == "G-01")["load"], 4.7)
        self.assertEqual(board["status"]["state"], "done", board["status"])
        self.assertTrue(self.c.get(f"/api/projects/ACME/P-1/sld/memo?board={res['boards'][0]}").json()["available"])
        self.assertEqual(chain.run(self.d, wait=True)["boards"], res["boards"])                    # a second time keeps the same board

    def test_the_chain_stops_with_what_is_wrong(self):
        self.assertEqual(self.c.post("/api/projects/ACME/P-1/sld/chain").status_code, 422)          # no loads yet
        self.c.put(self.loads, json={"rows": LOADS})
        self.analysis("tag;board;circuit;parent;topology\nM-01;TGBT;M-01;;single\n", ready=True)
        r = self.c.post("/api/projects/ACME/P-1/sld/chain")
        self.assertEqual(r.status_code, 422)
        self.assertIn("analysis:L-01", r.text)
