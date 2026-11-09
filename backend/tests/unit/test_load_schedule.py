"""The apparent power of a circuit of the load schedule, from its design current."""
import unittest

from epc.modules.sld.loadschedule import _with_totals, apparent_kva


class TestLoadSchedule(unittest.TestCase):
    def test_three_phase_and_single_phase_apparent_power(self):
        self.assertAlmostEqual(apparent_kva(10, 400, "3F"), 6.928, places=3)       # √3·400·10
        self.assertAlmostEqual(apparent_kva(10, 400, "1F"), 2.309, places=3)       # 230.9 V·10
        self.assertIsNone(apparent_kva(None, 400, "3F"))
        self.assertIsNone(apparent_kva(10, None, "3F"))

    def test_the_total_adds_the_circuits_that_carry_loads_not_the_feeder_of_a_group(self):
        rows = [{"board": "TG", "circuit": "C01", "_feeder": True, "_kva": 5.0}, {"board": "TG", "circuit": "C01-01", "_feeder": False, "_kva": 2.0},
                {"board": "TG", "circuit": "C01-02", "_feeder": False, "_kva": 3.0}, {"board": "TG", "circuit": "C02", "_feeder": False, "_kva": 1.5}]
        total = _with_totals(rows)[-1]
        self.assertEqual((total["circuit"], total["kva"]), ("TOTAL", "6.50"))
        self.assertEqual(_with_totals([]), [])


if __name__ == "__main__":
    unittest.main()
