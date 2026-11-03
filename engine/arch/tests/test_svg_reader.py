"""The SVG reader: strokes become lines, `A` arcs become arcs, fills are not read, the written scale gives metres, and a plan exported by the v2 drawing reads back as the same plan."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE))

from epc_arch import Options, recognize                          # noqa: E402
from epc_arch.drawing import build_drawing                        # noqa: E402
from epc_arch.export.export_raster import to_pdf                  # noqa: E402
from epc_arch.export.export_svg import to_svg                     # noqa: E402
from epc_arch.model import Options as Opts                         # noqa: E402
from epc_arch.sources import detect_kind, read                    # noqa: E402
import helpers                                                    # noqa: E402

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210"><title>Planta 1:100</title>'
       '<g transform="translate(10 20)"><line x1="0" y1="0" x2="50" y2="0" stroke="#000" stroke-width="0.5"/>'
       '<rect x="0" y="0" width="10" height="10" fill="#ccc" stroke="none"/>'
       '<path d="M0 0 A10 10 0 0 1 10 10" fill="none" stroke="#000" stroke-width="0.2"/></g></svg>')


class TestSvgReader(unittest.TestCase):
    def test_a_stroke_is_a_line_and_a_fill_is_not_read(self):
        p = read(SVG.encode(), "x.svg", Opts())
        self.assertEqual(len(p.lines), 1)
        self.assertEqual((p.lines[0].a, p.lines[0].b), ((10.0, 20.0), (60.0, 20.0)))

    def test_an_arc_command_is_an_arc_in_the_group_frame(self):
        a = read(SVG.encode(), "x.svg", Opts()).arcs[0]
        self.assertAlmostEqual(a.r, 10.0)
        self.assertEqual((round(a.c[0]), round(a.c[1])), (10, 30))
        self.assertEqual((round(a.start), round(a.end)), (270, 0))

    def test_the_written_scale_and_the_paper_size_give_the_units(self):
        p = read(SVG.encode(), "x.svg", Opts())
        self.assertEqual(p.scale, 100)
        self.assertAlmostEqual(p.units_per_metre, 10.0)               # 1 unit = 1 mm of paper = 0.1 m of the building

    def test_the_kind_is_svg(self):
        self.assertEqual(detect_kind(SVG.encode(), "x.svg"), "svg")

    def test_a_plan_exported_as_svg_reads_back_the_same(self):
        arch = recognize(helpers.room_dxf(), "flat.dxf", Options()).architecture
        d = build_drawing(arch, sheet="A4")                               # a small room on a big sheet would not be a view of it
        back = recognize(to_svg(d).encode(), "x.svg", Options()).architecture
        self.assertEqual(back.counts(), arch.counts())
        self.assertTrue(back.units_per_metre)

    def test_the_same_plan_as_pdf_reads_in_metres_with_its_walls(self):
        """Known gap (PRD R3): the doors and windows of a small PDF are not all found yet; the walls and the scale are."""
        arch = recognize(helpers.room_dxf(), "flat.dxf", Options()).architecture
        back = recognize(to_pdf(build_drawing(arch, sheet="A4")), "x.pdf", Options()).architecture
        self.assertGreaterEqual(back.counts()["walls"], 5)
        self.assertTrue(back.units_per_metre)

class TestScaleHint(unittest.TestCase):
    def test_a_confident_hint_gives_units_to_a_plan_that_has_none(self):
        from epc_arch.model import Architecture
        from epc_arch.pipeline import _adopt_hint
        arch = Architecture(source="image", size=(100.0, 100.0), units_per_metre=None, scale_hint={"units_per_metre": 120.0, "basis": "5 door leaves taken as 0.9 m", "confidence": 0.65}, wall_thickness=None)
        _adopt_hint(arch, None)
        self.assertEqual(arch.units_per_metre, 120.0)
        self.assertTrue(any("were not known" in w for w in arch.warnings))

    def test_a_weak_hint_is_not_applied(self):
        from epc_arch.model import Architecture
        from epc_arch.pipeline import _adopt_hint
        arch = Architecture(source="image", size=(100.0, 100.0), units_per_metre=None, scale_hint={"units_per_metre": 120.0, "basis": "2 door leaves taken as 0.9 m", "confidence": 0.45}, wall_thickness=None)
        _adopt_hint(arch, None)
        self.assertIsNone(arch.units_per_metre)


if __name__ == "__main__":
    unittest.main()
