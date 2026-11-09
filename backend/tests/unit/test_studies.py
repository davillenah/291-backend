"""The short-circuit study of the project: how the memos of the boards are put together (no engine, no files)."""
import unittest

from epc.modules.sld.studies import short_circuit_text


def _circuit(tag, icu_ok=True, disparo_ok=True):
    return {"tag": tag, "proteccion": {"disp": "MCB", "curva": "C", "In": 16.0, "icu_ka": 6.0, "icu_ok": icu_ok, "icc_a": 10000.0, "icc_min_a": 120.0, "k_max": 10, "disparo_ok": disparo_ok}}


def _board(name, circuits, stale=False):
    return {"id": name, "name": name, "stale": stale, "memo": {"board": {"system": "TN-S", "icc_ka": 10}, "circuits": circuits, "supuestos": ["Supuesto del motor."]}}


class TestShortCircuitStudy(unittest.TestCase):
    def test_a_project_with_no_memo_says_so(self):
        self.assertIn("Todavía no hay ningún tablero calculado.", short_circuit_text([{"id": "a", "name": "A", "memo": None, "stale": False}], "es"))
        self.assertIn("No board has been calculated yet.", short_circuit_text([], "en"))

    def test_what_fails_is_named_by_board_and_circuit(self):
        text = short_circuit_text([_board("TGBT", [_circuit("C01"), _circuit("C02", icu_ok=False), _circuit("C03", disparo_ok=False)])], "es")
        self.assertIn("**TGBT · C02**: poder de corte 6 kA menor que la Icc 10 kA.", text)
        self.assertIn("**TGBT · C03**: Icc mínima 120 A menor que 10·In = 160 A.", text)
        self.assertNotIn("**TGBT · C01**", text)
        self.assertIn("| TGBT | TN-S | 10 | 3 | 1 | 1 | Revisar |", text)

    def test_a_board_that_complies_and_the_language_of_the_project(self):
        text = short_circuit_text([_board("TS1", [_circuit("C01")])], "en")
        self.assertIn("| TS1 | TN-S | 10 | 1 | 0 | 0 | Complies |", text)
        self.assertIn("No protection has a breaking capacity below the Icc of its bars", text)
        self.assertIn("- Supuesto del motor.", text)

    def test_the_icc_followed_from_the_supply_is_compared_with_the_declared_one(self):
        fed = {**_board("TS1", [_circuit("C01")]), "id": "ts1"}
        text = short_circuit_text([fed], "es", {"ts1": {"declared_ka": 10, "calculated_ka": 12.5, "min_ka": 4.1, "peak_ka": 24.9, "from": "TGBT", "section_mm2": 95.0, "length_m": 40.0}})
        self.assertIn("| TS1 | TGBT | 95 mm² × 40 m | 10 | 12.5 | 4.1 | 24.9 |", text)
        self.assertIn("TS1: la Icc declarada (10 kA) es menor que la que llega por el cable (12.5 kA)", text)
        self.assertNotIn("Ninguna protección tiene", text)                                            # there is a finding: it does not say there is none
        ok = short_circuit_text([fed], "en", {"ts1": {"declared_ka": 10, "calculated_ka": 6.1, "from": "TGBT", "section_mm2": 95.0, "length_m": 40.0}})
        self.assertIn("| 10 | 6.1 |", ok)
        self.assertIn("No protection has a breaking capacity below", ok)                                 # a lower calculated Icc is no finding
        head = short_circuit_text([fed], "en", {"ts1": {"declared_ka": 20, "calculated_ka": 22.0, "min_ka": 18.2, "peak_ka": 44.0, "from": "source", "section_mm2": None, "length_m": None}})
        self.assertIn("| TS1 | Network / transformer | — | 20 | 22 | 18.2 | 44 |", head)                    # a head board is fed by the network and its transformer, no cable
        self.assertNotIn("Icc at the bars from the supply", short_circuit_text([fed], "en", {"ts1": {"declared_ka": 10, "calculated_ka": None}}))

    def test_a_board_whose_memo_is_behind_the_data_is_marked(self):
        self.assertIn("Memoria desactualizada", short_circuit_text([_board("TS1", [_circuit("C01")], stale=True)], "es"))


if __name__ == "__main__":
    unittest.main()
