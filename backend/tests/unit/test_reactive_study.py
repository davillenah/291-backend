"""The reactive power compensation study: the power factor of the loads of a board, the bank that closes it and how it is written (the calculation is the engine's)."""
import unittest

from epc.modules.sld.reactive import compensation_text, study


def _board(rows, pf_target=0, volts=400, icc=25):
    return {"name": "TGBT", "voltage_v": volts, "icc_ka": icc, "pf_target": pf_target, "rows": rows}


ROWS = [{"tag": "M1", "p_kw": 80.0, "fp": 0.8, "padre": ""}, {"tag": "L1", "p_kw": 20.0, "fp": 1.0, "padre": ""}, {"tag": "L1-A", "p_kw": 20.0, "fp": 0.5, "padre": "L1"}]


class TestReactiveStudy(unittest.TestCase):
    def test_only_the_circuits_that_hang_from_no_other_count_and_the_bank_closes_the_gap(self):
        s = study(_board(ROWS))
        self.assertAlmostEqual(s["p_kw"], 100.0)
        self.assertAlmostEqual(s["q_kvar"], 60.0, places=3)                          # 80 kW at 0,8 carry 60 kvar; the child of L1 is inside L1
        self.assertAlmostEqual(s["fp"], 100 / (100 ** 2 + 60 ** 2) ** 0.5, places=4)
        self.assertGreater(s["qc_kvar"], 0)
        self.assertGreaterEqual(s["bank"]["instalado_kvar"], s["qc_kvar"])
        self.assertTrue(s["cable"]["S"])                                              # the cable and the protection of the bank are sized
        self.assertIsNone(study(_board([])))                                          # no loads, no study

    def test_a_board_that_already_meets_the_target_needs_no_bank(self):
        s = study(_board([{"tag": "L1", "p_kw": 50.0, "fp": 0.98, "padre": ""}]))
        self.assertEqual((s["qc_kvar"], s["bank"]["escalones"], s["cable"]), (0.0, 0, None))
        self.assertIn("No hace falta", compensation_text([{"name": "TGBT", "study": s}], "es"))

    def test_the_target_of_the_board_wins_over_the_default(self):
        self.assertGreater(study(_board(ROWS, pf_target=0.99))["qc_kvar"], study(_board(ROWS))["qc_kvar"])

    def test_the_text_has_the_summary_the_bank_and_the_assumptions(self):
        text = compensation_text([{"name": "TGBT", "study": study(_board(ROWS))}, {"name": "TS1", "study": None}], "es")
        self.assertIn("# Estudio de compensación de energía reactiva", text)
        self.assertIn("| TGBT | 100 | 60 | 116.6 |", text)
        self.assertIn("Compensar", text)
        self.assertIn("## Banco propuesto · TGBT", text)
        self.assertIn("| TS1 | | | | | | | Sin memoria o sin cargas |", text)
        self.assertIn("## Supuestos", text)
        self.assertIn("No board has been calculated yet.", compensation_text([{"name": "A", "study": None}], "en"))


if __name__ == "__main__":
    unittest.main()
