"""The editable source of a document of a discipline: plain text git can follow, kept in the engineering workspace; ready documents unblock the ones that come after."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app


class TestDocumentSource(unittest.TestCase):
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
        self.c.post(self.base + "/requirements", json={"statement": "Memoria", "type": "documental", "discipline": "electrical", "documents": ["calc_memo"]})
        self.rows = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def test_a_document_is_edited_as_text_and_marked_ready(self):
        first = next(x for x in self.rows.values() if not x["blocked_by"] and x["format"] in ("pdf", "xlsx"))
        got = self.c.get(f"{self.eng}/{first['id']}/source").json()
        self.assertIn(got["kind"], ("markdown", "csv"))
        r = self.c.put(f"{self.eng}/{first['id']}/source", json={"text": "# Cargas\r\nuno"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue((self.root / "ACME" / "P-1" / "workspace" / "02-engineering" / "electrical" / "documents" / "docs" / (first["code"] + (".md" if got["kind"] == "markdown" else ".csv"))).is_file())
        self.assertEqual(self.c.get(f"{self.eng}/{first['id']}/source").json()["text"], "# Cargas\nuno")
        self.assertFalse(r.json()["ready"])
        self.assertTrue(self.c.put(f"{self.eng}/{first['id']}/source", json={"text": "x", "ready": True}).json()["ready"])
        row = next(x for x in self.c.get(self.base + "/deliverables").json() if x["id"] == first["id"])
        self.assertEqual(row["status"], "in_review")

    def test_a_document_that_waits_for_another_cannot_be_written(self):
        waiting = next(x for x in self.rows.values() if x["blocked_by"])
        self.assertEqual(self.c.put(f"{self.eng}/{waiting['id']}/source", json={"text": "x"}).status_code, 409)

    def test_a_drawing_has_no_text_source(self):
        drawing = next(x for x in self.rows.values() if x["format"] == "dxf") if any(x["format"] == "dxf" for x in self.rows.values()) else None
        if drawing:
            self.assertEqual(self.c.get(f"{self.eng}/{drawing['id']}/source").json()["kind"], "")
        self.assertEqual(self.c.get(f"{self.eng}/ENT-999/source").status_code, 404)
