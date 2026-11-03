"""The naming of the documents of a client, set in its data, with the fields the project gives (task, area, order): the code of a new document follows it."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.core.errors import Invalid
from epc.core.fsutil import read_json, write_json
from epc.main import create_app
from epc.modules.identity import public as identity
from epc.modules.masterdata import public as masterdata
from epc.modules.projects import public as projects

NAMING = {"template": "{task}-{area}-{so}-{disc}-{type}-{number}_{description}", "number_digits": 3}
FORD = {"id": "FORD", "name": "Ford Argentina S.A.C.", "tax_id": "30-67851968-1"}


class TestNaming(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role, settings.data_dir)
        settings.projects_dir, settings.role, settings.data_dir = self.root, "admin", self.root / "_data"
        patcher = mock.patch.object(identity, "active_org_slug", return_value="acme-co")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.c = TestClient(create_app())

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def project(self, naming=NAMING):
        self.assertEqual(self.c.post("/api/data/clients", json={**FORD, "naming": naming}).status_code, 201)
        r = self.c.post("/api/projects", json={"client_name": FORD["name"], "client_code": "FORD", "project_code": "P-1", "project_name": "Planta",
                                                "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["electrical"]})
        self.assertEqual(r.status_code, 201, r.text)
        self.d = projects.get_project_dir("FORD", "P-1")
        meta = self.d / ".epc" / "project.json"
        write_json(meta, {**read_json(meta, {}), "org": "acme-co"})                   # the project belongs to the organization whose client it is
        return "/api/projects/FORD/P-1/naming"

    def test_a_client_has_the_default_naming_until_it_sets_its_own(self):
        self.c.post("/api/data/clients", json=FORD)
        c = self.c.get("/api/data/clients").json()[0]
        self.assertEqual((c["naming_custom"], c["naming"]["template"]), (False, "{task}-{area}-{so}-{disc}-{type}-{number}_{description}"))
        self.assertEqual(c["naming_example"], "2015-111-SO657523-E-SLD-001_CONEXIONES_DE_LUMINARIAS")

    def test_a_client_sets_its_template_and_codes_and_a_wrong_one_is_refused_field_by_field(self):
        self.c.post("/api/data/clients", json=FORD)
        ok = self.c.put("/api/data/clients/FORD", json={**FORD, "naming": {"template": "{task}-{disc}-{number}", "disciplines": {"electrical": "ELE"}}})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual((ok.json()["naming_custom"], ok.json()["naming_example"]), (True, "2015-ELE-001"))
        bad = self.c.put("/api/data/clients/FORD", json={**FORD, "naming": {"template": "{task}-{nope}"}})
        self.assertEqual(bad.status_code, 422)
        self.assertIn("naming.template", bad.json()["detail"]["errors"])
        cleared = self.c.put("/api/data/clients/FORD", json={**FORD, "naming": None}).json()
        self.assertFalse(cleared["naming_custom"])

    def test_the_project_gives_its_task_area_and_order_and_says_what_is_missing(self):
        url = self.project()
        v = self.c.get(url).json()
        self.assertEqual((v["custom"], v["fields"], v["missing"]), (True, ["task", "area", "so"], ["task", "area", "so"]))
        saved = self.c.put(url, json={"values": {"task": "2015", "area": "111", "so": "SO657523"}}).json()
        self.assertEqual((saved["missing"], saved["example"]), ([], "2015-111-SO657523-E-SLD-001_CONEXIONES_DE_LUMINARIAS"))
        self.assertEqual(self.c.put(url, json={"values": {"task": "x" * 50}}).status_code, 422)

    def test_a_new_document_takes_its_code_from_the_naming_of_the_client(self):
        url = self.project()
        self.c.put(url, json={"values": {"task": "2015", "area": "111", "so": "SO657523"}})
        first = masterdata.document_code(self.d, "electrical", "sld", "Conexiones de luminarias", [])
        self.assertEqual(first, "2015-111-SO657523-E-SLD-001_CONEXIONES_DE_LUMINARIAS")
        second = masterdata.document_code(self.d, "electrical", "sld", "Tablero principal", [first])
        self.assertEqual(second, "2015-111-SO657523-E-SLD-002_TABLERO_PRINCIPAL")
        self.assertEqual(masterdata.document_code(self.d, "electrical", "memo", "Calculo", [first, second]), "2015-111-SO657523-E-MC-001_CALCULO")

    def test_a_document_cannot_be_named_while_the_project_lacks_what_the_template_asks(self):
        self.project()
        with self.assertRaises(Invalid):
            masterdata.document_code(self.d, "electrical", "sld", "x", [])

    def test_a_client_without_its_own_naming_keeps_the_code_of_the_platform(self):
        self.c.post("/api/data/clients", json=FORD)
        self.c.post("/api/projects", json={"client_name": FORD["name"], "client_code": "FORD", "project_code": "P-2", "project_name": "x", "jurisdiction": "AR",
                                           "methodology": "pm2", "disciplines": ["electrical"]})
        d = projects.get_project_dir("FORD", "P-2")
        meta = d / ".epc" / "project.json"
        write_json(meta, {**read_json(meta, {}), "org": "acme-co"})
        self.assertIsNone(masterdata.document_code(d, "electrical", "sld", "x", []))


if __name__ == "__main__":
    unittest.main()
