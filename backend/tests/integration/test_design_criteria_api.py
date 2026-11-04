"""Design criteria of the organization: view, quick edit (client requirement), reset, history and generated report; the projects of the organization use them."""
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc_aea90364 import norm_data
from epc.core.config import settings
from epc.main import create_app


def catalog() -> dict:
    """The real catalog: the tests follow its current state (the norm reviewer corrects and validates it), they do not freeze its values."""
    return json.loads((norm_data.criteria_file("electrical")).read_text(encoding="utf-8"))


class TestDesignCriteria(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role, settings.data_dir)
        settings.projects_dir, settings.role, settings.data_dir = self.root, "admin", self.root / "_data"
        self.c = TestClient(create_app())
        r = self.c.post("/api/projects", json={"client_name": "Acme SA", "client_code": "ACME", "project_code": "P-1", "project_name": "Planta",
                                                "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["electrical"]})
        self.assertEqual(r.status_code, 201, r.text)
        self.base = "/api/data/design-criteria"
        self.file = self.root / "_data" / "design-criteria.json"                       # the organization's (here, the platform team's own)
        self.project = self.root / "ACME" / "P-1"

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def item(self, view, key):
        return next(i for i in view["items"] if i["id"] == key)

    def test_defaults_come_from_the_catalog(self):
        v = self.c.get(self.base).json()
        self.assertEqual((v["jurisdiction"], v["discipline"], v["validated"], v["changed"]), ("AR", "electrical", catalog()["validated"], 0))
        s = self.item(v, "socket_height_m")
        self.assertEqual((s["value"], s["default"], s["overridden"], s["source"]), (0.3, 0.3, False, "default"))
        self.assertTrue(s["label"]["es"] and s["group"]["en"])

    def test_change_socket_height_for_the_client(self):
        r = self.c.put(self.base + "/socket_height_m", json={"value": 1, "source": "client", "note": "Pedido por el cliente en reunión del 20/10"})
        self.assertEqual(r.status_code, 200, r.text)
        s = self.item(r.json(), "socket_height_m")
        self.assertEqual((s["value"], s["overridden"], s["source"]), (1.0, True, "client"))
        self.assertEqual(r.json()["changed"], 1)
        self.assertEqual(r.json()["history"][0]["from"], 0.3)
        saved = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual(saved["overrides"]["AR"]["electrical"]["socket_height_m"]["value"], 1.0)

    def test_choice_and_validation(self):
        ok = self.c.put(self.base + "/rcd_sensitivity_ma", json={"value": "300", "source": "organization"})
        self.assertEqual(self.item(ok.json(), "rcd_sensitivity_ma")["value"], 300)         # normalized to the catalog option
        for key, body in [("socket_height_m", {"value": 9}), ("socket_height_m", {"value": "abc"}), ("rcd_sensitivity_ma", {"value": 25}),
                          ("socket_height_m", {"value": 1, "source": "boss"}), ("socket_height_m", {"value": 1, "note": "x" * 301})]:
            r = self.c.put(f"{self.base}/{key}", json=body)
            self.assertEqual(r.status_code, 422, body)
        self.assertEqual(self.c.put(self.base + "/nope", json={"value": 1}).status_code, 404)
        self.assertEqual(self.c.get(self.base, params={"discipline": "hvac"}).status_code, 404)
        self.assertEqual(self.c.get(self.base, params={"discipline": "../x"}).status_code, 422)

    def test_reset_and_history(self):
        self.c.put(self.base + "/socket_height_m", json={"value": 1, "source": "client"})
        v = self.c.delete(self.base + "/socket_height_m").json()
        self.assertEqual((self.item(v, "socket_height_m")["value"], v["changed"]), (0.3, 0))
        self.assertEqual([(h["from"], h["to"]) for h in v["history"]], [(1.0, 0.3), (0.3, 1.0)])      # newest first
        self.assertEqual(self.c.delete(self.base + "/socket_height_m").status_code, 200)            # idempotent

    def test_report_lists_changes_in_the_language_asked(self):
        self.c.put(self.base + "/socket_height_m", json={"value": 1, "source": "client", "note": "Pedido del cliente"})
        es = self.c.get(self.base + "/report").json()["markdown"]
        self.assertIn("Altura de tomacorrientes**: 1.0 m (pedido del cliente) - Pedido del cliente", es)
        self.assertEqual("sin validar" in es, not catalog()["validated"])        # the report warns only while the catalog is not validated
        en = self.c.get(self.base + "/report", params={"lang": "en"}).json()["markdown"]
        self.assertIn("Socket outlets height**: 1.0 m (client requirement)", en)

    def test_the_catalogs_the_organization_can_set(self):
        self.assertIn({"jurisdiction": "AR", "discipline": "electrical"}, self.c.get(self.base + "/catalogs").json())

    def test_the_projects_of_the_organization_use_its_criteria_and_have_none_of_their_own(self):
        from epc.modules.engineering import public as engineering
        self.assertEqual(engineering.criterion_value(self.project, "socket_height_m"), 0.3)
        self.c.put(self.base + "/socket_height_m", json={"value": 1, "source": "client"})
        self.assertEqual(engineering.criterion_value(self.project, "socket_height_m"), 1.0)
        self.assertEqual(engineering.criteria_values(self.project)["socket_height_m"], 1.0)
        self.assertEqual(self.c.get("/api/projects/ACME/P-1/engineering/criteria").status_code, 404)           # the project has no screen nor file of its own
        self.assertFalse((self.project / "workspace" / "00-setup" / "design-criteria.json").exists())

    def test_users_cannot_edit(self):
        settings.role = "auditor"            # reviews only: the engineering is for the engineering team and the organization that owns the project
        self.assertEqual(self.c.get(self.base).status_code, 403)
        self.assertEqual(self.c.put(self.base + "/socket_height_m", json={"value": 1}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
