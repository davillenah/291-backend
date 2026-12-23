"""A generation cut by a restart is said to have failed: the board can be made again or removed."""
import tempfile
import unittest
from pathlib import Path

from epc.modules.sld import repository


class TestInterruptedRun(unittest.TestCase):
    def test_a_run_nobody_is_running_is_not_running_for_ever(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            repository.generating(d, "TG", True)
            repository.save_status(d, "TG", {"state": "running", "name": "TG", "outputs": ["a.svg"], "log": []})
            self.assertEqual(repository.load_status(d, "TG")["state"], "running")
            repository.save_status(d, "TG", {"state": "done", "name": "TG", "outputs": ["a.svg"], "log": []})
            self.assertEqual((repository.load_status(d, "TG")["state"], repository.seen_status(d, "TG")["state"]), ("done", "running"))          # its studies are still being made
            repository.save_status(d, "TG", {"state": "running", "name": "TG", "outputs": ["a.svg"], "log": []})
            repository.generating(d, "TG", False)                                    # the process that was making it is gone
            st = repository.load_status(d, "TG")
            self.assertEqual((st["state"], st["error"], st["outputs"]), ("failed", repository.INTERRUPTED, ["a.svg"]))


if __name__ == "__main__":
    unittest.main()
