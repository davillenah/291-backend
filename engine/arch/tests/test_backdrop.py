"""A vector PDF can be shown as the page itself: the page is tied to the plan space by the texts that both have, once each."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from epc_arch.backdrop import fit                                  # noqa: E402
from epc_arch.model import Text                                    # noqa: E402

K, TX, TY = 2.5, -40.0, 900.0


def _page(values):
    return [Text(v, (100.0 + 70 * i, 50.0 + 33 * i * (-1) ** i)) for i, v in enumerate(values)]


def _plan(page):
    return [Text(t.value, (K * t.at[0] + TX, TY - K * t.at[1])) for t in page]


class TestBackdrop(unittest.TestCase):
    def test_the_page_is_tied_to_the_plan_by_the_texts_written_once(self):
        page = _page(["20,30", "A", "B", "C", "ESC. 1:100", "8,00"])
        tie = fit(page, _plan(page), 3000.0)
        self.assertIsNotNone(tie)
        k, tx, ty = tie
        self.assertAlmostEqual(k, K, places=6)
        self.assertAlmostEqual(tx, TX, places=4)
        self.assertAlmostEqual(ty, TY, places=4)

    def test_a_text_written_more_than_once_is_not_used(self):
        page = _page(["M-01", "M-01", "M-01", "A", "B", "C"])
        self.assertIsNone(fit(page, _plan(page), 3000.0))                  # only three are unique: not enough to tie

    def test_texts_that_do_not_agree_give_no_tie(self):
        page = _page(["a1", "b2", "c3", "d4", "e5"])
        plan = _plan(page)
        plan[2] = Text("c3", (plan[2].at[0] + 400.0, plan[2].at[1] - 300.0))
        self.assertIsNone(fit(page, plan, 3000.0))

    def test_without_the_option_the_pdf_is_drawn_by_the_engine(self):
        import helpers
        from epc_arch import Options, recognize
        res = recognize(helpers.room_pdf(), "flat.pdf", Options())
        self.assertNotIn("ARQ-ORIGINAL", res.svg)


if __name__ == "__main__":
    unittest.main()
