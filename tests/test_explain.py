import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from afterlight import SAMPLE, rehearse
from note_explain import explain, similarities

rows = json.loads((SAMPLE / "approval.json").read_text())


class NoteExplanations(unittest.TestCase):
    def test_offline_model(self):
        if not similarities("dessert", rows):
            self.skipTest("MiniLM is optional")
        result = explain("Could we pick another dessert photo?", rows)
        self.assertIn("page 6", result)
        self.assertIn("Possible edit", result)
        self.assertIn("timing condition", explain("Maybe after the weekend?", rows))
        self.assertIn("page 2", explain("Check the jewelry", rows))

    @patch("note_explain.rank", return_value=[])
    def test_without_model(self, _):
        self.assertIn("Page 2", explain("Please check the rings", rows))
        self.assertIn("Page 5", explain("Inspect frame 5", rows))
        self.assertIn("Check the page number", explain("Review page 7", rows))
        self.assertIn("Clarify", explain("Maybe later?", rows))

    @patch("note_explain.rank", return_value=[(4, 0.99), (1, 0.1)])
    def test_inspection_hint_cannot_clear_review(self, _):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "review"
            result = rehearse(["ok"] * 6, "We should discuss this.", dest)
            self.assertTrue(result["hold"])
            self.assertIn("Possible inspection", result["explanation"])
            self.assertIn(result["explanation"], result["notes"])
            self.assertEqual(
                json.loads((dest / "report.json").read_text())["explanation"],
                result["explanation"],
            )
            self.assertFalse((dest / "after.pdf").exists())
