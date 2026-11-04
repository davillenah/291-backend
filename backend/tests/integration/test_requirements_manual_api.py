"""Requirements written by hand, and the manual analysis of an input (not leaving it to Claude): create, edit, delete, and mark an input as analyzed."""
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app


class TestManualRequirements(unittest.TestCase):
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
        self.c.post(self.base + "/inputs", data={"kind": "voice_of_customer", "title": "Continuidad", "text": "No podemos parar la línea."})

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def file(self):
        f = self.root / "ACME" / "P-1" / "workspace" / "00-setup" / "requirements.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []

    def test_a_requirement_is_written_by_hand_with_its_description_checklist_and_questions(self):
        r = self.c.post(self.base + "/requirements", json={
            "statement": "Memoria de cálculo de la instalación eléctrica", "type": "documental", "deliverable": "calculation", "priority": "alta", "discipline": "electrical",
            "description": "Según AEA 90364.", "acceptance": ["Firmada por el matriculado"], "checklist": [{"text": "Cargas", "done": True}, {"text": "Caída de tensión"}],
            "open_questions": ["¿Qué tablero se verifica?"], "source_intake": ["INT-0001"]})
        self.assertEqual(r.status_code, 201, r.text)
        req = r.json()
        self.assertEqual((req["id"], req["origin"], req["status"], req["deliverable"]), ("REQ-001", "manual", "abierto", "calculation"))
        self.assertEqual(req["checklist"], [{"text": "Cargas", "done": True}, {"text": "Caída de tensión", "done": False}])
        self.assertEqual(req["source_titles"], ["Continuidad"])
        self.assertEqual(self.file()[0]["created_by"] != "", True)
        self.assertEqual(self.c.post(self.base + "/requirements", json={"statement": "Otro"}).json()["id"], "REQ-002")

    def test_what_is_wrong_is_said_field_by_field(self):
        errors = lambda body: self.c.post(self.base + "/requirements", json=body).json()["detail"]["errors"]
        self.assertIn("statement", errors({"statement": "  "}))
        self.assertIn("type", errors({"statement": "x", "type": "otra"}))
        self.assertIn("discipline", errors({"statement": "x", "discipline": "hvac"}))                     # the project does not have it
        self.assertIn("deliverable", errors({"statement": "x", "type": "documental", "deliverable": "magic"}))
        self.assertIn("source_intake", errors({"statement": "x", "source_intake": ["INT-9999"]}))

    def test_a_deliverable_kind_only_counts_on_a_deliverable_requirement(self):
        r = self.c.post(self.base + "/requirements", json={"statement": "x", "type": "funcional", "deliverable": "drawings"}).json()
        self.assertEqual(r["deliverable"], "")

    def draft(self, **fields):
        """A requirement as the analysis writes it: not a baseline yet, so it can still be edited and deleted."""
        f = self.root / "ACME" / "P-1" / "workspace" / "00-setup" / "requirements.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        reqs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        reqs.append({"id": f"REQ-{len(reqs) + 1:03d}", "type": "funcional", "priority": "media", "discipline": "general", "acceptance": [], "open_questions": [], "status": "definido", "origin": "claude", **fields})
        f.write_text(json.dumps(reqs), encoding="utf-8")

    def test_a_requirement_is_edited_and_what_is_not_sent_stays(self):
        self.draft(statement="Primero", priority="baja", open_questions=["¿Cuál?"], status="abierto")
        r = self.c.put(self.base + "/requirements/REQ-001", json={"priority": "alta", "checklist": [{"text": "Hecho", "done": True}]}).json()
        self.assertEqual((r["statement"], r["priority"], r["status"]), ("Primero", "alta", "abierto"))
        self.assertEqual(self.c.put(self.base + "/requirements/REQ-001", json={"open_questions": []}).json()["status"], "definido")      # no open question left
        self.assertEqual(self.c.put(self.base + "/requirements/REQ-009", json={"priority": "alta"}).status_code, 404)

    def test_an_open_question_can_still_be_answered_and_a_requirement_deleted(self):
        self.draft(statement="Con duda", open_questions=["¿Cuánto?"], status="abierto")
        a = self.c.post(self.base + "/requirements/REQ-001/answer", json={"question": "¿Cuánto?", "answer": "Diez."})
        self.assertEqual((a.status_code, a.json()["status"]), (200, "definido"))
        self.assertEqual(self.c.delete(self.base + "/requirements/REQ-001").status_code, 204)
        self.assertEqual(self.c.get(self.base + "/requirements").json(), [])
        self.assertEqual(self.c.delete(self.base + "/requirements/REQ-001").status_code, 404)

    def test_an_input_is_marked_as_analyzed_by_hand_and_back_to_pending(self):
        status = lambda s: self.c.post(self.base + "/inputs/INT-0001/status", json={"status": s})
        self.assertEqual(status("structured").json()["status"], "structured")
        self.assertEqual(self.c.get(self.base + "/inputs").json()[0]["status"], "structured")
        self.assertEqual(status("received").json()["status"], "received")
        self.assertEqual(status("otro").status_code, 422)
        self.assertEqual(self.c.post(self.base + "/inputs/INT-0099/status", json={"status": "structured"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
