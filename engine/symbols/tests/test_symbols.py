import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from epc_symbols import KINDS, library_dir  # noqa: E402


def symbol_file(folder: Path, sid: str):
    """Symbols are named <id>.svg (old) or 291_E_LV_SLD_IEC60617_<id without lv_>.svg (library >= 0.4.14)."""
    for name in (sid + ".svg", f"291_E_LV_SLD_IEC60617_{sid[3:] if sid.startswith('lv_') else sid}.svg"):
        if (folder / name).exists():
            return folder / name
    return None


class TestSymbolLibrary(unittest.TestCase):
    def test_main_libraries_have_a_catalog(self):
        for k in ("sld-lv-symbol", "sld-mv-symbol", "mld-lv-symbol"):
            self.assertTrue((library_dir(k) / "_catalog.json").exists(), k)

    def test_every_sld_lv_catalog_id_resolves_to_a_file(self):
        folder = library_dir("sld-lv-symbol")
        cat = json.loads((folder / "_catalog.json").read_text(encoding="utf-8-sig"))["symbols"]
        missing = [s["id"] for s in cat if symbol_file(folder, s["id"]) is None]
        # The catalog says the file of lv_acb_basic, which is named ..._acb.svg.
        self.assertEqual([m for m in missing if m != "lv_acb_basic"], [])

    def test_the_mccb_family_is_complete_and_each_file_draws_its_own_symbol(self):
        folder = library_dir("sld-lv-symbol")
        ids = {s["id"] for s in json.loads((folder / "_catalog.json").read_text(encoding="utf-8-sig"))["symbols"]}
        for trip in ("basic", "lsig"):
            for variant in ("", "_drawout", "_motorized", "_motorized_drawout"):
                sid = f"lv_mccb_{trip}{variant}"
                svg = symbol_file(folder, sid).read_text(encoding="utf-8")
                self.assertIn(sid, ids)
                self.assertIn(f'id="{sid}"', svg)
                self.assertTrue(symbol_file(folder, sid).with_suffix(".dxf").exists(), sid)

    def test_every_symbol_has_its_drawing_its_block_and_its_own_identifier(self):
        for kind in ("sld-lv-symbol", "mld-lv-symbol", "sld-mv-symbol"):
            folder = library_dir(kind)
            sheet = (folder / "_library.svg").read_text(encoding="utf-8")
            for s in json.loads((folder / "_catalog.json").read_text(encoding="utf-8-sig"))["symbols"]:
                svg = (folder / s["file"]).read_text(encoding="utf-8")
                self.assertIn(f'<g id="{s["id"]}"', svg)
                self.assertTrue((folder / s["file"]).with_suffix(".dxf").exists(), s["id"])
                self.assertIn(f'<symbol id="{s["id"]}"', sheet)
                for slot in s["label_slots"]:
                    self.assertIn(f'data-key="{slot["key"]}"', svg, s["id"])

    def test_the_lead_of_a_breaker_reaches_its_upper_connection_point(self):
        breakers = {"sld-lv-symbol": ("acb", "acb_lsig", "acb_motorized", "acb_lsig_motorized", "mccb_lsig", "mccb_basic_motorized", "mccb_lsig_motorized"),
                    "mld-lv-symbol": [f"{kind}_{n}p" for kind in ("acb_motorized", "acb_lsig_motorized") for n in (1, 2, 3, 4)] + ["mccb_motorized_4p"]}
        for folder, names in breakers.items():
            for name in names:
                with self.subTest(symbol=name):
                    drawing = next(library_dir(folder).glob(f"291_*_IEC60617_{name}.svg")).read_text(encoding="utf-8")
                    points = re.findall(r'<circle id="port_[^"]+" cx="([^"]+)" cy="0"', drawing)
                    starts = [float(x) for x in re.findall(r'<line x1="([^"]+)" y1="0" ', drawing)]
                    self.assertTrue(points)
                    for x in points:
                        self.assertTrue(any(abs(float(x) - start) < 0.05 for start in starts), x)

    def test_the_emergency_stop_is_a_contact_that_opens_and_keeps_its_ports(self):
        folder = library_dir("sld-lv-symbol")
        rows = {s["id"]: s for s in json.loads((folder / "_catalog.json").read_text(encoding="utf-8-sig"))["symbols"]}
        self.assertEqual(rows["lv_emergency_stop"]["fixed_texts"], ["E-STOP"])
        self.assertEqual([(p["id"], p["y"]) for p in rows["lv_emergency_stop"]["ports"]], [("top", 0.0), ("bottom", 25.0)])
        for sid, text in (("lv_emergency_stop", "E-STOP"), ("lv_fuse_switch_disconnector_nh00", "NH00"), ("lv_single_phase_marker", "1PH")):
            self.assertIn(f">{text}<", (folder / rows[sid]["file"]).read_text(encoding="utf-8"))
            self.assertGreaterEqual(rows[sid]["label_slots"][0]["x"] - rows[sid]["viewBox"]["x"], 10, sid)

    def test_the_bars_are_drawn_thicker_than_the_conductors(self):
        """The DXF masters carry no line weight: an SVG made again from them loses it."""
        for kind, name in (("sld-lv-symbol", "LV_SLD_IEC60617_busbar_node"), ("sld-lv-symbol", "LV_SLD_IEC60617_busbar_coupler"), ("sld-lv-symbol", "LV_SLD_IEC60617_earth_bar"),
                           ("sld-mv-symbol", "MV_SLD_IEC60617_busbar_coupler")):
            svg = (library_dir(kind) / f"291_E_{name}.svg").read_text(encoding="utf-8")
            self.assertGreater(max(float(w) for w in re.findall(r'stroke-width="([0-9.]+)"', svg)), 0.25, name)

    def test_unknown_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            library_dir("nope")


if __name__ == "__main__":
    unittest.main()
