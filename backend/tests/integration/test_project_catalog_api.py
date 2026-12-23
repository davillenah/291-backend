"""Project catalog, subdisciplines and element types (projects module) through the HTTP API."""
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app


class _Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role)
        settings.projects_dir, settings.role = self.root, "admin"
        self.c = TestClient(create_app())

    def tearDown(self):
        settings.projects_dir, settings.role = self._old
        self.tmp.cleanup()

    def body(self, **extra):
        base = {"client_name": "Ford Argentina", "client_code": "FORD", "project_code": "PRJ-001", "project_name": "Planta",
                "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["electrical"]}
        base.update(extra)
        return base

    def meta(self) -> dict:
        return json.loads((self.root / "FORD" / "PRJ-001" / ".epc" / "project.json").read_text(encoding="utf-8"))


class TestProjectCatalog(_Base):
    def test_the_catalog_lists_the_subdisciplines_the_engine_declares(self):
        r = self.c.get("/api/projects/catalog")
        self.assertEqual(r.status_code, 200, r.text)
        by = {d["discipline"]: d for d in r.json()}
        self.assertTrue({"electrical", "fire", "civil"} <= set(by))
        ids = {s["id"] for s in by["electrical"]["subdisciplines"]}
        self.assertTrue({"distribucion_bt", "distribucion_mt", "iluminacion"} <= ids)
        self.assertEqual(by["electrical"]["name"]["es"], "Eléctrica")

    def test_every_discipline_of_the_jurisdiction_appears_even_without_subdisciplines(self):
        by = {d["discipline"]: d for d in self.c.get("/api/projects/catalog").json()}
        jur = next(j for j in self.c.get("/api/projects/options").json()["jurisdictions"] if j["id"] == "AR")
        self.assertEqual(set(by), set(jur["disciplines"]))
        self.assertEqual(by["architecture"]["subdisciplines"], [])

    def test_an_unknown_jurisdiction_is_refused(self):
        self.assertEqual(self.c.get("/api/projects/catalog", params={"jurisdiction": "ZZ"}).status_code, 404)

    def test_a_project_stores_the_scope_chosen_for_its_discipline(self):
        r = self.c.post("/api/projects", json=self.body(subdisciplines={"electrical": ["distribucion_bt", "iluminacion", "iluminacion"]}))
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(self.meta()["subdisciplines"], {"electrical": ["distribucion_bt", "iluminacion"]})

    def test_a_project_without_scope_is_created_as_before(self):
        r = self.c.post("/api/projects", json=self.body())
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(self.meta()["subdisciplines"], {})
        self.assertEqual(self.meta()["element_types"], {})

    def test_an_unknown_subdiscipline_is_refused_with_the_field_named(self):
        r = self.c.post("/api/projects", json=self.body(subdisciplines={"electrical": ["inventada"]}))
        self.assertEqual(r.status_code, 422, r.text)
        self.assertIn("subdisciplines", json.dumps(r.json()))

    def test_a_scope_for_a_discipline_not_in_the_project_is_refused(self):
        r = self.c.post("/api/projects", json=self.body(subdisciplines={"fire": ["x"]}))
        self.assertEqual(r.status_code, 422, r.text)


class TestElementTypes(_Base):
    def test_a_subdiscipline_lists_its_element_types_with_their_names(self):
        by = {d["discipline"]: d for d in self.c.get("/api/projects/catalog").json()}
        lighting = next(s for s in by["electrical"]["subdisciplines"] if s["id"] == "iluminacion")
        names = {t["id"]: t["name"]["es"] for t in lighting["types"]}
        self.assertIn("LU", names)
        self.assertTrue(names["LU"])

    def test_the_element_types_chosen_are_stored_with_the_project(self):
        r = self.c.post("/api/projects", json=self.body(subdisciplines={"electrical": ["iluminacion"]},
                                                         element_types={"electrical": {"iluminacion": ["LU", "LU", "LE"]}}))
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(self.meta()["element_types"], {"electrical": {"iluminacion": ["LE", "LU"]}})

    def test_an_element_type_outside_its_subdiscipline_is_refused(self):
        r = self.c.post("/api/projects", json=self.body(subdisciplines={"electrical": ["iluminacion"]},
                                                         element_types={"electrical": {"iluminacion": ["NO-EXISTE"]}}))
        self.assertEqual(r.status_code, 422, r.text)

    def test_element_types_need_their_subdiscipline_to_be_chosen(self):
        r = self.c.post("/api/projects", json=self.body(element_types={"electrical": {"iluminacion": ["LU"]}}))
        self.assertEqual(r.status_code, 422, r.text)


if __name__ == "__main__":
    unittest.main()
