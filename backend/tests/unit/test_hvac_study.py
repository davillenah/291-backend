"""The HVAC power study: which circuits are air-conditioning equipment, their start and how the study is written."""
import unittest

from epc.modules.sld.hvac import equipment, hvac_text

ROWS = [{"tag": "AC1", "Ib": 20.0, "In": 25, "p_kw": 11.0, "cable": "3x6", "dU": 2.1, "cumple": True},
        {"tag": "AC2", "Ib": 10.0, "In": 16, "p_kw": 5.0, "cumple": False},
        {"tag": "L1", "Ib": 5.0, "In": 10, "p_kw": 1.0, "cumple": True}]
SYSTEMS = {"AC1": "hvac_power", "AC2": "hvac_power", "L1": "lighting"}
STARTS = {"AC1": {"i_arranque_a": 120.0, "caida_pct": 17.5, "cumple": False}}


class TestHvacStudy(unittest.TestCase):
    def test_only_the_hvac_circuits_are_listed_with_their_start(self):
        eq = equipment(ROWS, SYSTEMS, STARTS)
        self.assertEqual([e["tag"] for e in eq], ["AC1", "AC2"])
        self.assertEqual((eq[0]["iarr"], eq[0]["start_ok"]), (120.0, False))
        self.assertIsNone(eq[1]["iarr"])

    def test_the_text_sums_the_power_and_names_what_fails(self):
        t = hvac_text([{"name": "TGBT", "equipment": equipment(ROWS, SYSTEMS, STARTS)}], "es")
        self.assertIn("# Análisis de climatización", t)
        self.assertIn("| TGBT | 2 | 16 |", t)
        self.assertIn("Potencia instalada de climatización: 16 kW", t)
        self.assertIn("El equipo AC2 del tablero TGBT no cumple.", t)
        self.assertIn("El equipo AC1 del tablero TGBT supera la caída máxima en el arranque.", t)
        self.assertIn("No HVAC equipment", hvac_text([{"name": "A", "equipment": []}], "en"))
        self.assertIn("No board has been calculated yet.", hvac_text([], "en"))


if __name__ == "__main__":
    unittest.main()
