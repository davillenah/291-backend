"""The cable of a circuit is written in the circuit list the way the single-line diagram writes it."""
import unittest

from epc.modules.sld.results import cable_text


class TestCableText(unittest.TestCase):
    def test_it_is_written_by_type_of_cable_and_phases(self):
        three = {"fases": 3, "pe_mm2": 75, "neutro_mm2": 75}
        self.assertEqual(cable_text(150, three), "3x150/75 mm² + PE 75 mm²")
        self.assertEqual(cable_text(150, three, "tetra_inc"), "3x150/2x75 mm²")
        self.assertEqual(cable_text(150, three, "unifilar"), "3x1x150 + 1x75 + PE 75 mm²")
        one = {"fases": 1, "pe_mm2": 2.5, "neutro_mm2": 1.5}
        self.assertEqual(cable_text(2.5, one), "2x2.5 + PE 2.5 mm²")
        self.assertEqual(cable_text(2.5, one, "tetra_inc"), "2x2.5 mm²")

    def test_it_is_empty_until_the_calculation_gives_a_section(self):
        self.assertEqual(cable_text(None, {}), "")

    def test_it_is_the_same_text_as_the_diagram(self):
        try:
            from epc_sld.sld_generator import _leg_text
        except ImportError:                                                  # the engine is not on the path of this run
            self.skipTest("the single-line generator is not importable here")
        for ph, tipo in ((3, "tetra_sep"), (3, "tetra_inc"), (3, "unifilar"), (1, "tetra_sep"), (1, "tetra_inc")):
            detail = {"fases": ph, "pe_mm2": 16, "neutro_mm2": 25}
            self.assertEqual(cable_text(35, detail, tipo), _leg_text({"S": 35, "PE": 16, "N": 25, "ph": ph}, tipo), (ph, tipo))


if __name__ == "__main__":
    unittest.main()
