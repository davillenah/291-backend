"""A requirement is a baseline from its first save: it is not edited nor deleted, every change goes through a request for change (RFC) that is decided, and it all stays in the trail."""
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app


class TestRequirementBaseline(unittest.TestCase):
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
        self.req = self.c.post(self.base + "/requirements", json={"statement": "Plano de planta", "type": "documental", "discipline": "architecture", "documents": ["floor_plan"],
                                                                    "checklist": [{"text": "Aprobado por el cliente"}], "open_questions": ["¿Escala?"]}).json()

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def ask(self, patch, why="El cliente lo pidió"):
        return self.c.post(f"{self.base}/requirements/REQ-001/changes", json={"patch": patch, "justification": why})

    def test_it_is_a_baseline_from_the_first_save_and_it_is_not_edited_nor_deleted(self):
        self.assertEqual(self.req["baseline"]["version"], 1)
        self.assertEqual([h["action"] for h in self.req["history"]], ["baselined"])
        put = self.c.put(self.base + "/requirements/REQ-001", json={"priority": "alta"})
        self.assertEqual(put.status_code, 409, put.text)
        self.assertIn("RFC", str(put.json()))
        self.assertEqual(self.c.delete(self.base + "/requirements/REQ-001").status_code, 409)
        self.assertEqual(self.c.get(self.base + "/requirements").json()[0]["priority"], "media")

    def test_what_is_verification_goes_on_and_is_recorded(self):
        a = self.c.post(self.base + "/requirements/REQ-001/answer", json={"question": "¿Escala?", "answer": "1:100"}).json()
        self.assertEqual(a["status"], "definido")
        c = self.c.post(self.base + "/requirements/REQ-001/checklist", json={"index": 0, "done": True}).json()
        self.assertTrue(c["checklist"][0]["done"])
        self.assertEqual([h["action"] for h in c["history"]], ["baselined", "answered", "checked"])
        self.assertEqual(self.c.post(self.base + "/requirements/REQ-001/checklist", json={"index": 5, "done": True}).status_code, 404)

    def test_a_change_is_asked_for_with_its_reason_and_opens_an_rfc(self):
        self.assertEqual(self.ask({"priority": "alta"}, "").status_code, 422)                  # why is required
        self.assertEqual(self.ask({"priority": "media"}).status_code, 422)                       # nothing changes
        self.assertEqual(self.ask({"discipline": "hvac"}).status_code, 422)                      # as invalid as it would be when saved
        r = self.ask({"priority": "alta", "documents": ["floor_plan", "sections"]})
        self.assertEqual(r.status_code, 201, r.text)
        req = r.json()
        self.assertEqual((req["priority"], req["baseline"]["version"]), ("media", 1))            # nothing changes until it is approved
        cr = req["change_requests"][0]
        self.assertEqual((cr["rfc"], cr["status"]), ("RFC-001", "open"))
        rfc = self.c.get("/api/projects/ACME/P-1/registers/change").json()[0]
        self.assertEqual((rfc["id"], rfc["status"], rfc["impact_scope"], rfc["justification"]), ("RFC-001", "open", "REQ-001", "El cliente lo pidió"))
        self.assertIn("priority: media -> alta", rfc["description"])
        self.assertEqual(req["history"][-1]["action"], "change_requested")
        self.assertEqual([x["doc"] for x in self.c.get(self.base + "/deliverables").json()], ["floor_plan"])

    def decide(self, decision, note="Evaluado"):
        return self.c.post(f"{self.base}/requirements/REQ-001/changes/RFC-001/decision", json={"decision": decision, "note": note})

    def test_approving_applies_the_change_to_a_new_version_of_the_baseline_and_to_the_deliverables(self):
        self.ask({"priority": "alta", "documents": ["floor_plan", "sections"]})
        r = self.decide("approved")
        self.assertEqual(r.status_code, 200, r.text)
        req = r.json()
        self.assertEqual((req["priority"], req["baseline"]["version"], req["change_requests"][0]["status"]), ("alta", 2, "approved"))
        self.assertEqual([h["action"] for h in req["history"]][-3:], ["change_requested", "baselined", "change_approved"])
        rows = self.c.get(self.base + "/deliverables").json()
        self.assertEqual(sorted(x["doc"] for x in rows), ["floor_plan", "sections"])
        self.assertEqual({x["doc"]: x.get("rfc") for x in rows}, {"floor_plan": None, "sections": "RFC-001"})          # the new one carries the change that brought it
        rfc = self.c.get("/api/projects/ACME/P-1/registers/change").json()[0]
        self.assertEqual((rfc["status"], rfc["decided_on"] != ""), ("approved", True))
        self.assertEqual(self.decide("approved").status_code, 409)                                  # it was decided once

    def test_rejecting_or_deferring_leaves_the_requirement_as_it_is(self):
        self.ask({"priority": "alta"})
        req = self.decide("rejected", "No aplica").json()
        self.assertEqual((req["priority"], req["baseline"]["version"], req["change_requests"][0]["status"]), ("media", 1, "rejected"))
        self.assertEqual(req["history"][-1]["action"], "change_rejected")
        self.assertEqual(self.c.get("/api/projects/ACME/P-1/registers/change").json()[0]["status"], "rejected")
        self.assertEqual(self.decide("quizás").status_code, 422)

    def test_a_draft_written_by_the_analysis_becomes_the_baseline_when_a_person_says_so(self):
        f = self.root / "ACME" / "P-1" / "workspace" / "00-setup" / "requirements.json"
        reqs = json.loads(f.read_text(encoding="utf-8"))
        reqs.append({"id": "REQ-002", "statement": "Borrador", "type": "funcional", "priority": "baja", "discipline": "general", "acceptance": [], "open_questions": [], "status": "definido", "origin": "claude"})
        f.write_text(json.dumps(reqs), encoding="utf-8")
        self.assertIsNone([r for r in self.c.get(self.base + "/requirements").json() if r["id"] == "REQ-002"][0]["baseline"])
        self.assertEqual(self.c.put(self.base + "/requirements/REQ-002", json={"priority": "alta"}).status_code, 200)
        self.assertEqual(self.c.post(self.base + "/requirements/REQ-002/changes", json={"patch": {"priority": "media"}, "justification": "x"}).status_code, 409)
        b = self.c.post(self.base + "/requirements/REQ-002/baseline").json()
        self.assertEqual(b["baseline"]["version"], 1)
        self.assertEqual(self.c.post(self.base + "/requirements/REQ-002/baseline").status_code, 409)


if __name__ == "__main__":
    unittest.main()
