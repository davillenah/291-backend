"""The state of a project: active, issued for tender (waiting for the client) and closed."""
import json

from epc.core.config import settings
from epc.modules.projects import repository
from tests.integration.test_planning_api import Base


class TestState(Base):
    def put(self, **body):
        return self.c.put(f"{self.base}/state", json=body)

    def test_a_project_issued_for_tender_waits_and_is_not_closed(self):
        r = self.put(state="waiting_client", sent_on="2026-01-15", revision=" 0 ", note="Pliego y planilla")
        self.assertEqual(r.status_code, 200, r.text)
        sent = {"sent_on": "2026-01-15", "revision": "0", "note": "Pliego y planilla"}
        self.assertEqual((r.json()["state"], r.json()["tender"]), ("waiting_client", sent))
        kpis = self.c.get("/api/app/portfolio").json()["kpis"]
        self.assertEqual([kpis[k] for k in ("total", "active", "waiting", "closed", "on_track")], [1, 0, 1, 0, 0])
        told = json.loads(self.file("project-status.json").read_text(encoding="utf-8"))
        self.assertEqual((told["state"], told["phase"], told["health"]), ("waiting_client", "IC", "on_track"))          # the rest stays
        back = self.put(state="active").json()
        self.assertEqual((back["state"], back["tender"]), ("active", sent))                                           # what was sent stays written
        self.assertEqual(self.put(state="closed").json()["state"], "closed")
        self.assertEqual(self.c.get("/api/app/portfolio").json()["kpis"]["closed"], 1)

    def test_what_is_wrong_is_refused_and_changes_nothing(self):
        before = self.file("project-status.json").read_bytes()
        for body in ({"state": "waiting_client"}, {"state": "waiting_client", "sent_on": "2999-01-01"}, {"state": "waiting_client", "sent_on": "ayer"}, {"state": "paused"}):
            self.assertEqual(self.put(**body).status_code, 422, body)
        self.assertEqual(self.file("project-status.json").read_bytes(), before)
        self.assertEqual(self.c.put("/api/projects/ACME/NO/state", json={"state": "active"}).status_code, 404)

    def test_who_only_reads_cannot_change_it(self):
        settings.role = "auditor"
        self.assertEqual(self.put(state="closed").status_code, 403)

    def test_active_projects_go_first_then_the_ones_that_wait(self):
        for code, state in (("P-2", "closed"), ("P-3", "waiting_client")):
            made = self.c.post("/api/projects", json={"client_name": "Acme SA", "client_code": "ACME", "project_code": code, "project_name": code, "jurisdiction": "AR",
                                                      "methodology": "pm2", "disciplines": ["electrical"]})
            self.assertEqual(made.status_code, 201, made.text)
            self.c.put(f"/api/projects/ACME/{code}/state", json={"state": state, "sent_on": "2026-01-15"})
        self.assertEqual([p["code"] for p in self.c.get("/api/app/portfolio").json()["projects"]], ["P-1", "P-3", "P-2"])

    def test_a_harness_project_proposes_the_last_revision_issued(self):
        self.assertIsNone(self.c.get(self.user_base).json()["last_issue"])
        d = self.root / "ACME" / "H-1"
        (d / ".harness").mkdir(parents=True)
        (d / ".harness" / "project.json").write_text(json.dumps({"id": "H-1", "client": "ACME"}), encoding="utf-8")
        self.assertIsNone(repository.last_issue(d))
        issue = lambda revision, date, *names: {"revision": revision, "date": date, "names": list(names)}
        (d / ".harness" / "issued.json").write_text(json.dumps({"es": {"low-voltage": issue("1", "2026-02-01", "a", "b"), "drawing": issue("1", "2026-02-01", "c"),
                                                                       "hvac": issue("0", "2026-01-01", "d")}}), encoding="utf-8")
        self.assertEqual(repository.last_issue(d), {"revision": "1", "date": "2026-02-01", "documents": 3})
