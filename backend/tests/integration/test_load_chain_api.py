"""The electrical work starts with the load list; the analysis says where each load goes; from both the boards and circuits are made and everything is generated in chain."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app
from epc.modules.sld import chain

LOADS = "tag;description;load;unit;phase\nM-01;Extractor;11;kW;3F\nG-02-A;Tomas oficina 01;2,5;kW;3F\nG-02-B;Tomas oficina 02;2.2;kW;3F\nL-01;Iluminación pasillo;1.5;kW;1F\n"
ANALYSIS = "tag;board;circuit;parent;topology\nM-01;TGBT;M-01;;dol\nG-02-A;TGBT;G-02;;single\nG-02-B;TGBT;G-02;;single\nL-01;TGBT;L-01;;single\n"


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
        self.eng = "/api/projects/ACME/P-1/engineering/documents"
        self.d = self.root / "ACME" / "P-1"
        self.c.post(self.base + "/requirements", json={"statement": "Unifilar", "type": "documental", "discipline": "electrical", "documents": ["sld"]})
        self.rows = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def source(self, doc, text=None, ready=None):
        url = f"{self.eng}/{self.rows[doc]['id']}/source"
        return self.c.get(url) if text is None else self.c.put(url, json={"text": text, "ready": ready})

    def test_the_load_list_comes_first_and_the_analysis_after_it(self):
        self.assertEqual(self.rows["load_list"]["blocked_by"], [])
        self.assertEqual([x["name"] for x in self.rows["load_analysis"]["blocked_by"]], ["Listado de cargas"])
        self.assertEqual(self.source("load_analysis", "x").status_code, 409)
        got = self.source("load_list").json()
        self.assertEqual((got["kind"], got["text"]), ("csv", "tag;description;load;unit;phase\n"))

    def test_the_analysis_starts_with_every_load_in_a_circuit_of_its_own(self):
        self.assertEqual(self.source("load_list", LOADS, ready=True).status_code, 200)
        text = self.source("load_analysis").json()["text"]
        self.assertEqual(text.splitlines()[:2], ["tag;board;circuit;parent;topology", "M-01;TGBT;M-01;;single"])
        self.assertEqual(len(text.splitlines()), 5)

    def test_loads_sharing_a_circuit_are_added_and_a_parent_is_made_without_load(self):
        loads = [{"tag": "A", "description": "a", "load": "2,5", "unit": "kW", "phase": "3F"}, {"tag": "B", "description": "b", "load": "2", "unit": "kW", "phase": "3F"}]
        made, errors = chain.plan(loads, [{"tag": "A", "board": "TGBT", "circuit": "G-02", "parent": "C-01", "topology": "single"}, {"tag": "B", "board": "TGBT", "circuit": "G-02", "parent": "C-01", "topology": "single"}])
        self.assertEqual(errors, {})
        by_tag = {c["tag"]: c for c in made["TGBT"]}
        self.assertEqual((by_tag["G-02"]["load"], by_tag["G-02"]["parent_tag"], by_tag["C-01"]["load"]), (4.5, "C-01", None))

    def test_what_is_missing_is_said(self):
        loads = [{"tag": "A", "description": "a", "load": "2", "unit": "kW", "phase": "3F"}, {"tag": "B", "description": "b", "load": "x", "unit": "kW", "phase": "3F"}]
        _, errors = chain.plan(loads, [{"tag": "B", "board": "TGBT", "circuit": "B", "parent": "", "topology": "single"}, {"tag": "Z", "board": "TGBT", "circuit": "Z", "parent": "", "topology": "single"}])
        self.assertEqual(set(errors), {"analysis:A", "analysis:Z", "load:B.load"})

    def test_the_chain_makes_the_boards_and_generates_the_calculation_the_memos_and_the_diagrams(self):
        self.source("load_list", LOADS, ready=True)
        self.source("load_analysis", ANALYSIS, ready=True)
        res = chain.run(self.d, wait=True)
        self.assertTrue(res["started"])
        board = self.c.get(f"/api/projects/ACME/P-1/sld?board={res['boards'][0]}").json()
        self.assertEqual(sorted(c["tag"] for c in board["input"]["circuits"]), ["G-02", "L-01", "M-01"])
        self.assertEqual(next(c for c in board["input"]["circuits"] if c["tag"] == "G-02")["load"], 4.7)
        self.assertEqual(board["status"]["state"], "done", board["status"])
        self.assertTrue(self.c.get(f"/api/projects/ACME/P-1/sld/memo?board={res['boards'][0]}").json()["available"])
        again = chain.run(self.d, wait=True)                                          # a second time keeps the same board
        self.assertEqual(again["boards"], res["boards"])

    def test_the_chain_stops_with_what_is_wrong(self):
        self.assertEqual(self.c.post("/api/projects/ACME/P-1/sld/chain").status_code, 422)          # no load list yet
        self.source("load_list", LOADS, ready=True)
        self.source("load_analysis", "tag;board;circuit;parent;topology\nM-01;TGBT;M-01;;single\n", ready=True)
        r = self.c.post("/api/projects/ACME/P-1/sld/chain")
        self.assertEqual(r.status_code, 422)
        self.assertIn("analysis:L-01", r.text)
