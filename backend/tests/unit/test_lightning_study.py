"""The lightning protection study: when a board has the data for it, what the engine evaluates and how the study is written."""
import unittest

from epc.modules.sld.lightning import evaluate, lightning_text, structure

BOARD = {"lightning_l_m": 60, "lightning_w_m": 40, "lightning_h_m": 25, "lightning_ng": 8, "lightning_content": "valor_alto", "lightning_consequences": "con_continuidad_de_servicio"}


class TestLightningStudy(unittest.TestCase):
    def test_the_structure_needs_its_size_and_ng(self):
        self.assertIsNone(structure({}))
        self.assertIsNone(structure({**BOARD, "lightning_ng": 0}))
        s = structure(BOARD)
        self.assertEqual((s["lightning_env"], s["lightning_content"]), ("aislada", "valor_alto"))     # defaults where nothing was given

    def test_a_large_critical_structure_gets_a_level_with_its_parameters(self):
        s = structure(BOARD)
        self.assertIn(evaluate(s)["nivel"], ("I", "I+"))
        t = lightning_text(s, "es")
        self.assertIn("# Estudio de protección contra descargas atmosféricas", t)
        self.assertIn("Esfera rodante (m)", t)
        self.assertIn("sin revisar", t)

    def test_a_small_sheltered_one_needs_nothing_and_missing_data_is_said(self):
        small = structure({"lightning_l_m": 5, "lightning_w_m": 5, "lightning_h_m": 3, "lightning_ng": 1, "lightning_env": "rodeada_mas_alta"})
        self.assertIn("No protection needed", lightning_text(small, "en"))
        self.assertIn("No data: enter the size", lightning_text(None, "en"))
        self.assertIn("A value is not valid: boom", lightning_text(small, "en", "boom"))


if __name__ == "__main__":
    unittest.main()
