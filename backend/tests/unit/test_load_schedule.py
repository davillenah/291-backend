"""The load schedule of the project: the apparent power of a circuit, the phase balance and the totals of a board."""
import unittest

from epc.modules.sld.loadschedule import _with_totals, apparent_kva, balance


def _row(circuit, kva, phases="1F", feeder=False, board="TG"):
    return {"board": board, "circuit": circuit, "phases": phases, "_feeder": feeder, "_kva": kva}


class TestLoadSchedule(unittest.TestCase):
    def test_three_phase_and_single_phase_apparent_power(self):
        self.assertAlmostEqual(apparent_kva(10, 400, "3F"), 6.928, places=3)       # √3·400·10
        self.assertAlmostEqual(apparent_kva(10, 400, "1F"), 2.309, places=3)       # 230.9 V·10
        self.assertIsNone(apparent_kva(None, 400, "3F"))
        self.assertIsNone(apparent_kva(10, None, "3F"))

    def test_the_single_phase_circuits_are_spread_over_the_three_phases(self):
        rows = [_row("A", 3.0), _row("B", 3.0), _row("C", 3.0), _row("D", 1.0), _row("F", 9.0, feeder=True)]
        split = balance(rows)
        self.assertNotIn("F", split)                                               # the feeder of a group carries no load of its own
        self.assertEqual(sorted(sum(v[k] for v in split.values()) for k in range(3)), [3.0, 3.0, 4.0])          # 3, 3, 3 and the 1 on the first phase
        three = balance([_row("M", 6.0, "3F")])["M"]
        self.assertEqual(three, [2.0, 2.0, 2.0])                                   # a three-phase circuit is a third on each phase

    def test_the_total_has_the_phases_the_unbalance_and_the_demand(self):
        rows = [_row("C01", 5.0, feeder=True), _row("C01-01", 2.0), _row("C01-02", 3.0), _row("C02", 1.5)]
        out = _with_totals(rows, 0.8)
        total, demand = out[-2], out[-1]
        self.assertEqual((total["circuit"], total["kva"]), ("TOTAL", "6.50"))      # 2 + 3 + 1.5: the feeder is not added
        self.assertEqual((total["r_kva"], total["s_kva"], total["t_kva"]), ("3.00", "2.00", "1.50"))
        self.assertIn("unbalance 50.0 %", total["description"])
        self.assertTrue(total["description"].endswith("REVIEW"))                   # over the 30 % of the norm
        self.assertEqual((demand["circuit"], demand["kva"]), ("DEMAND", "5.20"))   # 6.5 x 0.8
        self.assertEqual(_with_totals([]), [])


if __name__ == "__main__":
    unittest.main()
