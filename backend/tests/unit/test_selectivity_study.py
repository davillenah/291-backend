"""The protection coordination study: how the pairs of the memos of the boards are put together (no engine, no files)."""
import unittest

from epc.modules.sld.selectivity import selectivity_text


def _pair(up, down, result, nota="Nota."):
    return {"aguas_arriba": up, "aguas_abajo": down, "In_arriba": 63.0, "In_abajo": 16.0, "relacion_termica": 3.94, "is_a": 630.0, "icc_a": 10000.0, "resultado": result, "nota": nota}


def _board(name, pairs, stale=False):
    return {"id": name, "name": name, "stale": stale, "memo": {"selectividad": pairs}}


class TestSelectivityStudy(unittest.TestCase):
    def test_no_memo_says_so(self):
        self.assertIn("Todavía no hay ningún tablero calculado.", selectivity_text([{"id": "a", "name": "A", "memo": None, "stale": False}], "es"))
        self.assertIn("No board has been calculated yet.", selectivity_text([], "en"))

    def test_what_is_not_total_is_named_with_its_pair(self):
        text = selectivity_text([_board("TGBT", [_pair("ACOM", "C01", "total"), _pair("C04", "C04-01", "parcial", "Confirmar."), _pair("C04", "C04-02", "revisar")])], "es")
        self.assertIn("| TGBT | 3 | 1 | 1 | 1 | Revisar |", text)
        self.assertIn("**TGBT · C04 → C04-01** (parcial): Confirmar.", text)
        self.assertNotIn("**TGBT · ACOM → C01**", text)
        self.assertIn("| ACOM | C01 | 63 / 16 | 3.9 | 630 | 10000 | total |", text)

    def test_all_total_and_the_language(self):
        text = selectivity_text([_board("TS1", [_pair("A", "B", "total")])], "en")
        self.assertIn("| TS1 | 1 | 1 | 0 | 0 | Complies |", text)
        self.assertIn("All the pairs have total selectivity.", text)

    def test_a_board_without_pairs_has_no_detail_and_a_stale_one_is_marked(self):
        text = selectivity_text([_board("TS1", [], stale=True)], "es")
        self.assertIn("Memoria desactualizada", text)
        self.assertNotIn("Detalle de TS1", text)


if __name__ == "__main__":
    unittest.main()
