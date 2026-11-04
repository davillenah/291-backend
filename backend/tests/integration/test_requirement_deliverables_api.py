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
        self.assertIn("floor_plan", [x["key"] for x in cat["architecture"]])
        self.assertTrue(all({"key", "es", "en", "format", "tool", "group"} <= set(x) for docs in cat.values() for x in docs))

    def test_each_document_picked_is_one_planned_deliverable_linked_to_the_requirement(self):
        r = self.req(documents=["floor_plan", "sections"])
        self.assertEqual(r.status_code, 201, r.text)
        rows = self.listed()
        self.assertEqual(sorted(x["doc"] for x in rows), ["floor_plan", "sections"])
        self.assertTrue(all(x["requirement"] == "REQ-001" and x["status"] == "planned" and x["discipline"] == "architecture" for x in rows))
        self.assertEqual(len({x["code"] for x in rows}), 2)
        self.assertEqual(len({x["id"] for x in rows}), 2)

    def test_saving_again_does_not_duplicate_and_unpicking_removes_the_planned_one(self):
        rid = self.req(documents=["floor_plan", "sections"]).json()["id"]
        self.c.put(f"{self.base}/requirements/{rid}", json={"documents": ["floor_plan", "sections"]})
        self.assertEqual(len(self.listed()), 2)
        self.c.put(f"{self.base}/requirements/{rid}", json={"documents": ["floor_plan"]})
        self.assertEqual([x["doc"] for x in self.listed()], ["floor_plan"])

    def test_what_has_been_worked_on_stays_when_unpicked_or_the_requirement_is_deleted(self):
        rid = self.req(documents=["floor_plan", "sections"]).json()["id"]
        f = self.root / "ACME" / "P-1" / "workspace" / "05-management" / "deliverables.json"
        items = json.loads(f.read_text(encoding="utf-8"))
        items[0]["status"] = "in_progress"
        f.write_text(json.dumps(items), encoding="utf-8")
        self.assertEqual(self.c.delete(f"{self.base}/requirements/{rid}").status_code, 204)
        self.assertEqual([x["status"] for x in self.listed()], ["in_progress"])

    def test_only_a_deliverable_requirement_asks_for_documents_and_only_of_its_discipline(self):
        errors = lambda **b: self.req(**b).json()["detail"]["errors"]
        self.assertIn("documents", errors(documents=["sld"]))
        self.assertIn("documents", errors(documents=["nope"]))
        self.req(type="funcional", documents=["floor_plan"])
        self.assertEqual(self.listed(), [])
