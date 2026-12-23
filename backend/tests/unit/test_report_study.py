"""The electrical technical report: scope, criteria, one row per board and the observations (what does not comply, what is not calculated or out of date)."""
import unittest

from epc.modules.sld.report import report_text

BOARDS = [{"id": "a", "name": "TGBT", "stale": False}, {"id": "b", "name": "TS1", "stale": True}, {"id": "c", "name": "TS2", "stale": False}]
ROWS = {"a": [{"tag": "C1", "S": 16, "p_kw": 10.0, "cumple": True}, {"tag": "C2", "S": 35, "p_kw": 5.0, "cumple": False}],
        "b": [{"tag": "L1", "S": 2.5, "p_kw": 1.0, "cumple": True}], "c": []}
CRIT = {"limits_pct": [1, 3, 5], "conductor": "Cu", "rcd_ma": 30}


class TestReport(unittest.TestCase):
    def test_summary_row_per_board_and_observations(self):
        t = report_text(BOARDS, ROWS, CRIT, "es")
        self.assertIn("# Informe técnico eléctrico", t)
        self.assertIn("3 tablero(s) y 3 circuito(s)", t)
        self.assertIn("| TGBT | 2 | 15 | 35 | 1/2 | Calculado |", t)
        self.assertIn("| TS1 | 1 | 1 | 2,5 | 1/1 | Desactualizado |", t.replace("2.5", "2,5"))
        self.assertIn("| TS2 | 0 | 0 | – | 0/0 | Sin calcular |", t)
        self.assertIn("El circuito C2 del tablero TGBT no cumple.", t)
        self.assertIn("El tablero TS2 no está calculado.", t)
        self.assertIn("El tablero TS1 cambió después", t)

    def test_clean_project_and_empty_project(self):
        ok = report_text(BOARDS[:1], {"a": ROWS["a"][:1]}, CRIT, "en")
        self.assertIn("No observations.", ok)
        self.assertIn("There is no board yet.", report_text([], {}, {}, "en"))


if __name__ == "__main__":
    unittest.main()
