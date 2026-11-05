"""The standardized circuits are the catalog of the organization: the platform's are the starting point, the organization adds, changes or removes its own, and the drawing of a project offers the ones in force."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.core.fsutil import read_json, write_json
from epc.main import create_app
from epc.modules.catalogs import public as catalogs
from epc.modules.identity import public as identity
from epc.modules.projects import public as projects

PROJECT = "/api/projects/ACME/P-1"
OWN = {"name": {"es": "Fila de 6 luminarias", "en": "Row of 6 luminaires"}, "count": 6, "max": 12, "parent": {"description": {"es": "Fila", "en": "Row"}},
       "child": {"description": {"es": "Luminaria", "en": "Luminaire"}, "system": "lighting", "topology": "SINGLE", "load": 0.2, "unit": "kW", "length_m": 8}}


class TestTypicalCircuits(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role, settings.data_dir)
        settings.projects_dir, settings.role, settings.data_dir = self.root, "admin", self.root / "_data"
        self.c = TestClient(create_app())
        self.c.post("/api/projects", json={"client_name": "Acme SA", "client_code": "ACME", "project_code": "P-1", "project_name": "Planta",
                                           "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["electrical"]})
        self.d = projects.get_project_dir("ACME", "P-1")
        meta = self.d / ".epc" / "project.json"
        write_json(meta, {**read_json(meta, {}), "org": "acme-co"})
        patcher = mock.patch.object(identity, "active_org_slug", return_value="acme-co")
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def test_the_platforms_typicals_are_the_starting_point(self):
        view = self.c.get("/api/data/typical-circuits").json()
        self.assertEqual(sorted(view["typicals"]), ["group-differential", "motor-dol", "single-mcb"])
        self.assertEqual((view["changed"], view["inherits"]), ([], "the platform"))
        self.assertEqual(view["typicals"]["group-differential"]["count"], 10)                            # a differential and ten breakers, as it is standardized

    def test_the_organization_adds_changes_and_removes_its_own_and_the_project_offers_them(self):
        saved = self.c.put("/api/data/typical-circuits", json={"typicals": {"fila-6": OWN, "motor-dol": None, "single-mcb": {**copy.deepcopy(catalogs.typicals(self.d)["single-mcb"]), "count": 2}}}).json()
        self.assertEqual(sorted(saved["changed"]), ["fila-6", "motor-dol", "single-mcb"])
        offered = {x["id"]: x for x in self.c.get(f"{PROJECT}/sld/typicals").json()}
        self.assertEqual(sorted(offered), ["fila-6", "group-differential", "single-mcb"])                  # the removed one is gone, the new one is there
        self.assertEqual((offered["fila-6"]["count"], offered["fila-6"]["load"], offered["fila-6"]["group"], offered["single-mcb"]["count"]), (6, 0.2, True, 2))
        own_file = Path(settings.data_dir) / "orgs" / "acme-co" / "typical-circuits.json"
        self.assertEqual(sorted(read_json(own_file, {})["typicals"]), ["fila-6", "motor-dol", "single-mcb"])          # only what the organization changed is kept
        self.assertEqual(self.c.delete("/api/data/typical-circuits").json()["changed"], [])               # back to the platform's
        self.assertEqual(sorted(x["id"] for x in self.c.get(f"{PROJECT}/sld/typicals").json()), ["group-differential", "motor-dol", "single-mcb"])

    def test_a_typical_with_something_wrong_is_refused_field_by_field(self):
        bad = {**copy.deepcopy(OWN), "count": 50, "child": {**OWN["child"], "load": 0, "unit": "kVAr", "system": "other", "topology": "ZZ"}}
        r = self.c.put("/api/data/typical-circuits", json={"typicals": {"fila-6": bad}})
        self.assertEqual(r.status_code, 422)
        errors = r.json()["detail"]["errors"]
        for key in ("typicals.fila-6.count", "typicals.fila-6.child.load", "typicals.fila-6.child.unit", "typicals.fila-6.child.system", "typicals.fila-6.child.topology"):
            self.assertIn(key, errors)
        self.assertEqual(self.c.put("/api/data/typical-circuits", json={"typicals": {"Mala Clave!": OWN}}).status_code, 422)
        self.assertEqual(sorted(self.c.get("/api/data/typical-circuits").json()["changed"]), [])            # nothing was kept


if __name__ == "__main__":
    unittest.main()
