"""The generator set and UPS study: which circuits are essential, how the set is sized with them and how it is written (the calculation is the engine's)."""
import unittest

from epc.modules.sld.backup import backup_text, essential, study

SAVED = {"circuits": [
    {"tag": "G1", "parent_tag": "", "phase": "3F", "topology": "single", "backup": "gen"},      # a group marked essential: the circuits under it are
    {"tag": "G1-A", "parent_tag": "G1", "phase": "3F", "topology": "single"},
    {"tag": "M1", "parent_tag": "", "phase": "3F", "topology": "dol", "backup": "gen"},
    {"tag": "S1", "parent_tag": "", "phase": "3F", "topology": "single", "backup": "ups"},
    {"tag": "X1", "parent_tag": "", "phase": "3F", "topology": "single"},
]}
ROWS = [{"tag": t, "Ib": ib, "p_kw": p} for t, ib, p in (("G1", 100.0, 60.0), ("G1-A", 100.0, 60.0), ("M1", 40.0, 22.0), ("S1", 10.0, 6.0), ("X1", 50.0, 30.0))]


class TestBackupStudy(unittest.TestCase):
    def test_a_circuit_takes_the_mark_of_the_group_above_and_a_group_feeder_is_not_counted(self):
        items = essential(SAVED, ROWS, 400.0)
        self.assertEqual(sorted(i["tag"] for i in items), ["G1-A", "M1", "S1"])      # X1 is not essential; G1 is a group: its child counts
        self.assertEqual({i["tag"]: i["backup"] for i in items}, {"G1-A": "gen", "M1": "gen", "S1": "ups"})
        self.assertAlmostEqual(next(i["kva"] for i in items if i["tag"] == "S1"), 3 ** 0.5 * 400 * 10 / 1000, places=3)

    def test_the_set_carries_the_ups_loads_too_and_the_motor_start_is_named(self):
        s = study(essential(SAVED, ROWS, 400.0), 400.0, 20)
        self.assertEqual(s["gen"]["motor"], "M1")                                    # the only motor
        self.assertGreater(s["gen"]["s_arranque_kva"], s["gen"]["s_marcha_kva"])
        self.assertGreaterEqual(s["gen"]["grupo_kva"] * 0.8, s["gen"]["s_marcha_kva"] - 1e-9)
        self.assertGreater(s["ups"]["ups_kva"], 6.9)                                 # 10 A at 400 V three-phase = 6,9 kVA plus the reserve
        self.assertGreater(s["ats_a"], s["gen"]["corriente_a"])                      # the transfer switch has a margin over the set
        self.assertIsNone(study([], 400.0, 15))

    def test_the_text_has_the_summary_the_circuits_and_the_assumptions(self):
        text = backup_text([{"name": "TGBT", "study": study(essential(SAVED, ROWS, 400.0), 400.0, 20)}, {"name": "TS1", "study": None}], "es")
        self.assertIn("# Estudio de grupo electrógeno y UPS", text)
        self.assertIn("| TGBT | 2 | 1 |", text)
        self.assertIn("| TS1 | | | | | | | | | Sin circuitos esenciales |", text)
        self.assertIn("## Circuitos esenciales · TGBT (Autonomía (min): 20)", text)
        self.assertIn("| S1 | ups |", text)
        self.assertIn("No board has been calculated yet.", backup_text([], "en"))
        self.assertIn("No essential circuits", backup_text([{"name": "A", "study": None}], "en"))


if __name__ == "__main__":
    unittest.main()
