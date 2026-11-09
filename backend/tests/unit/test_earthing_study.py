"""The earthing study: scheme and times, the electrode against the differential and the PE of every circuit (no files; the calculation is the engine's)."""
import unittest

from epc.modules.sld.earthing import earthing_text


def _board(name="TGBT", system="TT", rcd=30, earth=0.0, rho=0.0, sections=(2.5, 25, 70), memo=True):
    circuits = [{"tag": f"C{i}", "externo": {"S_mm2": s}} for i, s in enumerate(sections, 1)]
    m = {"board": {"system": system, "voltage_v": 380}, "criteria": {"rcd_ma": rcd}, "circuits": circuits} if memo else None
    return {"id": name, "name": name, "memo": m, "stale": False, "earth_ohm": earth, "soil_rho": rho}


class TestEarthingStudy(unittest.TestCase):
    def test_without_boards_it_says_so(self):
        self.assertIn("Todavía no hay ningún tablero calculado.", earthing_text([_board(memo=False)], "es"))
        self.assertIn("No board has been calculated yet.", earthing_text([], "en"))

    def test_a_tt_board_gets_the_resistance_the_differential_asks_for_and_the_times(self):
        text = earthing_text([_board()], "es")
        self.assertIn("| TGBT | TT | 219 | 0.1 | 1 | 30 | 40 |", text)             # 30 mA: min(0,5·24/0,03, 40 ohm) = 40 ohm; 219 V is in the 230 V row (0,1 s in TT); sectional TT 1 s
        self.assertIn("Sin dato", text)                                              # neither the resistance nor the soil: it says what to enter

    def test_the_electrode_is_checked_when_its_resistance_is_known_and_proposed_from_the_soil_when_not(self):
        self.assertIn("Resistencia de la toma (Ω): 25 ≤ 40 → Cumple", earthing_text([_board(earth=25)], "es"))
        self.assertIn("No cumple", earthing_text([_board(earth=60)], "es"))
        proposal = earthing_text([_board(rho=100)], "en")
        self.assertIn("Proposal: ", proposal)
        self.assertIn("rods of 2.4 m", proposal.replace("2,4", "2.4"))
        low, high = earthing_text([_board(rho=50)], "en"), earthing_text([_board(rho=500)], "en")
        n = lambda t: int(t.split("Proposal: ")[1].split(" ")[0])
        self.assertGreater(n(high), n(low))                                          # a worse soil needs more rods

    def test_a_tn_board_has_no_electrode_resistance_to_comply_with(self):
        text = earthing_text([_board(system="TN-S")], "en")
        self.assertIn("**TGBT**: In TN-S the electrode resistance does not set the disconnection", text)
        self.assertIn("| TGBT | TN-S |", text)

    def test_the_pe_of_every_circuit_follows_the_phase_section(self):
        text = earthing_text([_board()], "es")
        for row in ("| TGBT | C1 | 2.5 | 2.5 |", "| TGBT | C2 | 25 | 16 |", "| TGBT | C3 | 70 | 35 |"):
            self.assertIn(row, text)                                                  # S ≤ 16: S; 16 < S ≤ 35: 16; S > 35: S/2
        self.assertIn("PE más grande de la instalación (35 mm², tablero TGBT)", text)
        self.assertIn("equipotencialidad principal: 17.5 mm² de cobre", text)

    def test_an_it_board_is_explained(self):
        text = earthing_text([_board(system="IT")], "es")
        self.assertIn("IT: la primera falla no desconecta", text)
        self.assertIn("| TGBT | IT | 219 | no aplica | no aplica |", text)


if __name__ == "__main__":
    unittest.main()
