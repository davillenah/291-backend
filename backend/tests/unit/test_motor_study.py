"""The motor power study: which circuits are motors, how they start and how the study is written (the calculation is the engine's)."""
import unittest

from epc.modules.sld.motors import motor_text, motors

SAVED = {"circuits": [{"tag": "M1", "topology": "dol"}, {"tag": "M2", "topology": "vfd"}, {"tag": "L1", "topology": "single"}]}
ROWS = [{"tag": "M1", "Ib": 20.0, "S": 6, "largo_m": 250.0, "p_kw": 11.0, "material": "cu", "fases": 3},
        {"tag": "M2", "Ib": 20.0, "S": 6, "largo_m": 250.0, "p_kw": 11.0, "material": "cu", "fases": 3},
        {"tag": "L1", "Ib": 10.0, "S": 2.5, "largo_m": 20.0, "p_kw": 2.0}]


class TestMotorStudy(unittest.TestCase):
    def test_only_the_motor_circuits_are_studied(self):
        ms = motors(SAVED, ROWS)
        self.assertEqual([m["tag"] for m in ms], ["M1", "M2"])
        self.assertFalse(ms[0]["cumple"])                                          # direct start in 6 mm² over 250 m
        self.assertTrue(ms[1]["cumple"])                                           # the drive keeps the current low

    def test_the_text_names_the_motors_that_fail(self):
        t = motor_text([{"name": "TGBT", "motors": motors(SAVED, ROWS)}], "es")
        self.assertIn("# Estudio de fuerza motriz", t)
        self.assertIn("| TGBT | M1 | dol |", t)
        self.assertIn("No cumple", t)
        self.assertIn("El motor M1 del tablero TGBT supera", t)
        self.assertIn("Every motor complies.", motor_text([{"name": "A", "motors": motors(SAVED, ROWS[1:2])}], "en"))
        self.assertIn("No motors", motor_text([{"name": "A", "motors": []}], "en"))
        self.assertIn("No board has been calculated yet.", motor_text([], "en"))


if __name__ == "__main__":
    unittest.main()
