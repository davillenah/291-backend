"""A deliverable requirement picks the documents of its discipline; each pick is one deliverable (however many sheets it has), planned, linked to the requirement."""
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app


class TestRequirementDeliverables(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role, settings.data_dir)
        settings.projects_dir, settings.role, settings.data_dir = self.root, "admin", self.root / "_data"
        self.c = TestClient(create_app())
        r = self.c.post("/api/projects", json={"client_name": "Acme SA", "client_code": "ACME", "project_code": "P-1", "project_name": "Planta",
                                                "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["architecture", "electrical"]})
        self.assertEqual(r.status_code, 201, r.text)
        self.base = "/api/app/projects/ACME/P-1"

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def req(self, **body):
        return self.c.post(self.base + "/requirements", json={"statement": "Plano de planta", "type": "documental", "discipline": "architecture", **body})

    def listed(self):
        return self.c.get(self.base + "/deliverables").json()

    def test_the_catalog_has_the_documents_of_each_discipline(self):
        cat = self.c.get("/api/app/document-catalog").json()
        self.assertIn("floor_plan", [x["key"] for x in cat["architecture"]["documents"]])
        self.assertEqual((cat["architecture"]["code"], cat["electrical"]["code"]), ("A", "E"))
        self.assertTrue(all({"key", "system", "type", "es", "en", "format", "tool", "group", "after"} <= set(x) for v in cat.values() for x in v["documents"]))
        self.assertTrue(all(x["system"] in {s["key"] for s in v["systems"]} and all(a in {y["key"] for y in v["documents"]} for a in x["after"]) for v in cat.values() for x in v["documents"]))

    def test_each_document_picked_is_one_planned_deliverable_linked_to_the_requirement(self):
        r = self.req(documents=["floor_plan", "sections"])
        self.assertEqual(r.status_code, 201, r.text)
        rows = self.listed()
        self.assertEqual(sorted(x["doc"] for x in rows), ["floor_plan", "sections"])
        self.assertTrue(all(x["requirement"] == "REQ-001" and x["status"] == "planned" and x["discipline"] == "architecture" for x in rows))
        self.assertEqual(sorted(x["code"] for x in rows), ["P-1-A-GN-PLN-001", "P-1-A-GN-SEC-001"])          # <project>-<discipline>-<system>-<type>-<number>
        self.assertEqual(len({x["id"] for x in rows}), 2)

    def test_a_plan_is_one_deliverable_per_floor_and_the_floors_are_validated(self):
        r = self.req(documents=["floor_plan", "sections"], floors=3)
        self.assertEqual(r.status_code, 201, r.text)
        rows = self.listed()
        plans = sorted((x["level"], x["code"]) for x in rows if x["doc"] == "floor_plan")
        self.assertEqual(plans, [("L0", "P-1-A-GN-PLN-001"), ("L1", "P-1-A-GN-PLN-002"), ("L2", "P-1-A-GN-PLN-003")])          # one plan per floor, one code each
        self.assertEqual(len([x for x in rows if x["doc"] == "sections"]), 1)          # the other documents are one
        self.assertEqual(self.req(documents=["floor_plan"], floors=0).status_code, 422)

    def test_saving_again_does_not_duplicate_and_unpicking_removes_the_planned_one(self):
        rid = self.req(documents=["floor_plan", "sections"]).json()["id"]
        self.assertEqual(len(self.listed()), 2)
        self.c.post(f"{self.base}/requirements/{rid}/changes", json={"patch": {"documents": ["floor_plan"]}, "justification": "Sin cortes"})
        self.assertEqual(len(self.listed()), 2)                                  # a baseline changes when the change is approved
        self.c.post(f"{self.base}/requirements/{rid}/changes/RFC-001/decision", json={"decision": "approved"})
        self.assertEqual([x["doc"] for x in self.listed()], ["floor_plan"])

    def test_what_has_been_worked_on_stays_when_a_change_unpicks_it(self):
        rid = self.req(documents=["floor_plan", "sections"]).json()["id"]
        f = self.root / "ACME" / "P-1" / "workspace" / "05-management" / "deliverables.json"
        items = json.loads(f.read_text(encoding="utf-8"))
        items[0]["status"] = "in_progress"
        f.write_text(json.dumps(items), encoding="utf-8")
        self.assertEqual(self.c.delete(f"{self.base}/requirements/{rid}").status_code, 409)                  # a baseline is not deleted: it is changed with an RFC
        self.c.post(f"{self.base}/requirements/{rid}/changes", json={"patch": {"documents": []}, "justification": "Ya no se piden"})
        self.c.post(f"{self.base}/requirements/{rid}/changes/RFC-001/decision", json={"decision": "approved"})
        self.assertEqual([x["status"] for x in self.listed()], ["in_progress"])

    def test_only_a_deliverable_requirement_asks_for_documents_and_only_of_its_discipline(self):
        errors = lambda **b: self.req(**b).json()["detail"]["errors"]
        self.assertIn("documents", errors(documents=["sld"]))
        self.assertIn("documents", errors(documents=["nope"]))
        self.req(type="funcional", documents=["floor_plan"])
        self.assertEqual(self.listed(), [])

    def test_a_document_brings_what_it_comes_after_and_waits_for_it(self):
        self.req(discipline="electrical", documents=["lighting_trays"])
        rows = {x["doc"]: x for x in self.listed()}
        self.assertEqual(set(rows), {"load_analysis", "board_list", "circuit_list", "calc_memo", "tray_plan", "lighting_study", "lighting_calc", "lighting_plan", "lighting_trays"})
        self.assertEqual(rows["lighting_calc"]["code"], "P-1-E-LG-CAL-001")
        self.assertEqual(rows["tray_plan"]["code"], "P-1-E-GN-PLN-001")
        self.assertEqual([a["code"] for a in rows["lighting_trays"]["blocked_by"]], ["P-1-E-GN-PLN-001", "P-1-E-LG-PLN-001"])
        self.assertEqual(rows["load_analysis"]["blocked_by"], [])

    def test_a_trunk_document_two_requirements_ask_for_is_one_deliverable(self):
        self.req(discipline="electrical", documents=["lighting_trays"])
        self.req(discipline="electrical", documents=["receptacles_trays"])
        docs = [x["doc"] for x in self.listed()]
        self.assertEqual(len(docs), len(set(docs)))
        self.assertEqual(docs.count("tray_plan"), 1)
        self.assertIn("receptacles_calc", docs)

    def test_a_unifilar_comes_after_the_calculation_memo(self):
        self.req(discipline="electrical", documents=["sld"])
        rows = {x["doc"]: x for x in self.listed()}
        self.assertEqual(set(rows), {"load_analysis", "board_list", "circuit_list", "calc_memo", "sld"})
        self.assertEqual([a["name"] for a in rows["sld"]["blocked_by"]], ["Memoria de cálculo"])
