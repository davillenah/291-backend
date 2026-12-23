"""The sheets of an organization: the IRAM sheet of each format as it changed it (frame, pens, text heights, the title block element by element) and the pens and text heights of its drawings."""
import copy
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app
from epc.modules.sheets import public as sheets


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role, settings.data_dir)
        settings.projects_dir, settings.role, settings.data_dir = self.root / "projects", "admin", self.root / "data"
        self.c = TestClient(create_app())

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()


class TestSheetSettings(Base):
    def test_every_format_starts_as_the_standard_with_its_title_block_element_by_element(self):
        o = self.c.get("/api/data/sheet-settings").json()
        self.assertEqual([f["format"] for f in o["formats"]], ["A0", "A1", "A2", "A3", "A4"])
        self.assertFalse(any(f["custom"] for f in o["formats"]))
        v = self.c.get("/api/data/sheet-settings/A1").json()
        self.assertFalse(v["custom"])
        self.assertEqual(v["config"], v["standard"])
        self.assertGreater(len(v["config"]["block"]["elements"]), 60)
        self.assertIn("PROYECTADO POR:", v["svg"])
        self.assertIn("EMPRESA S.A.", v["svg"])                                    # sample values, to see the text sizes
        self.assertEqual(v["geometry"]["size"], [841, 594])
        self.assertEqual(self.c.get("/api/data/sheet-settings/A9").status_code, 422)

    def test_a_change_is_kept_for_the_organization_and_the_format_and_can_be_undone(self):
        v = self.c.get("/api/data/sheet-settings/A1").json()
        config = copy.deepcopy(v["config"])
        config["pens"]["frame"] = 1.4
        config["frame"]["margin"] = 12
        line = next(e for e in config["block"]["elements"] if e["kind"] == "line")
        line.update(x1=10, x2=30, y1=6, y2=6, w=0.9)
        r = self.c.put("/api/data/sheet-settings/A1", json={"config": config})
        self.assertEqual(r.status_code, 200, r.text)
        out = r.json()
        self.assertTrue(out["custom"])
        self.assertIn('stroke-width="1.4"', out["svg"])
        self.assertIn('<line x1="10" y1="6" x2="30" y2="6" stroke-width="0.9"/>', out["svg"])
        self.assertEqual(self.c.get("/api/data/sheet-settings/A1").json()["config"]["frame"]["margin"], 12)
        self.assertFalse(self.c.get("/api/data/sheet-settings/A3").json()["custom"])        # the other formats are the standard
        self.assertTrue(next(f for f in self.c.get("/api/data/sheet-settings").json()["formats"] if f["format"] == "A1")["custom"])
        reset = self.c.delete("/api/data/sheet-settings/A1").json()
        self.assertFalse(reset["custom"])
        self.assertEqual(reset["config"], reset["standard"])

    def test_the_standard_is_not_kept_and_a_change_that_is_not_valid_is_refused(self):
        v = self.c.get("/api/data/sheet-settings/A3").json()
        self.assertFalse(self.c.put("/api/data/sheet-settings/A3", json={"config": v["standard"]}).json()["custom"])
        bad = copy.deepcopy(v["config"])
        bad["pens"]["cell"] = 9
        first = next(i for i, e in enumerate(bad["block"]["elements"]) if e["kind"] == "line")
        bad["block"]["elements"][first]["x1"] = "far"
        r = self.c.put("/api/data/sheet-settings/A3", json={"config": bad})
        self.assertEqual(r.status_code, 422)
        body = str(r.json())
        self.assertIn("config.pens.cell", body)
        self.assertIn(f"config.block.elements[{first}].x1", body)
        self.assertFalse(self.c.get("/api/data/sheet-settings/A3").json()["custom"])

    def test_the_preview_draws_a_change_without_saving_it(self):
        v = self.c.get("/api/data/sheet-settings/A4").json()
        config = copy.deepcopy(v["config"])
        config["pens"]["frame"] = 1.6
        p = self.c.post("/api/data/sheet-settings/A4/preview", json={"config": config})
        self.assertEqual(p.status_code, 200, p.text[:300])
        self.assertTrue(p.json()["svg"] != v["svg"])
        self.assertIn('stroke-width="1.6"', p.json()["svg"])
        self.assertFalse(self.c.get("/api/data/sheet-settings/A4").json()["custom"])

    def test_what_the_engines_read_is_what_the_organization_saved(self):
        self.assertEqual(sheets.sheet_config(""), {})
        config = copy.deepcopy(self.c.get("/api/data/sheet-settings/A1").json()["config"])
        config["pens"]["zone"] = 0.6
        self.c.put("/api/data/sheet-settings/A1", json={"config": config})
        self.assertEqual(list(sheets.sheet_config("")), ["A1"])
        self.assertEqual(sheets.sheet_config("")["A1"]["pens"]["zone"], 0.6)


class TestDrawingStyle(Base):
    def test_pens_and_text_heights_start_as_the_standard_and_a_change_is_kept_as_a_difference(self):
        v = self.c.get("/api/data/drawing-style").json()
        self.assertFalse(v["custom"])
        self.assertEqual(v["style"], v["standard"])
        self.assertIn("pen_050", v["style"]["pens"])
        r = self.c.put("/api/data/drawing-style", json={"pens": {**v["style"]["pens"], "pen_050": 0.7}, "text_styles": v["style"]["text_styles"], "layer_pens": v["style"]["layer_pens"]})
        self.assertEqual(r.status_code, 200, r.text)
        out = r.json()
        self.assertTrue(out["custom"])
        self.assertEqual(out["style"]["pens"]["pen_050"], 0.7)
        self.assertEqual(out["style"]["pens"]["pen_025"], v["style"]["pens"]["pen_025"])
        self.assertEqual(sheets.drawing_style(""), {"pens": {"pen_050": 0.7}})              # only what it changed
        self.assertFalse(self.c.delete("/api/data/drawing-style").json()["custom"])
        self.assertIsNone(sheets.drawing_style(""))

    def test_a_pen_or_a_text_height_out_of_range_is_refused(self):
        r = self.c.put("/api/data/drawing-style", json={"pens": {"pen_050": 9}, "text_styles": {"TXT_25": 0.1}})
        self.assertEqual(r.status_code, 422)
        body = str(r.json())
        self.assertIn("style.pens.pen_050", body)
        self.assertIn("style.text_styles.TXT_25", body)


if __name__ == "__main__":
    unittest.main()
