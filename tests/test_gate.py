import base64
import unittest
from pathlib import Path

from note_gate import classify
from personal import DuplicateUpload, personal


class ClientNotePolicy(unittest.TestCase):
    def test_narrow_inspection_grammar(self):
        for text in (
            "",
            "  ",
            "Check dessert",
            "Double check the dessert please.",
            "Review the dessert photo before delivery.",
            "Please double-check the rings and the last edit of the vows.",
            "Check the cake please",
            "Please check the dessert photo first.",
            "Check the ceremony first",
            "Review page 6",
        ):
            with self.subTest(text=text):
                self.assertEqual(classify(text), "clear")

    def test_hold_beats_benign_prefix(self):
        for text in (
            "Hold off on sending",
            "Wait before delivering, we may change page 2",
            "Hold off until Monday — please use the brighter version of the portrait instead.",
            "Check the cake please. Don’t send this to them yet.",
            "Please replace the portrait.",
            "STOP",
            "ＨＯＬＤ   delivery",
            "This is on hold.",
        ):
            with self.subTest(text=text):
                self.assertEqual(classify(text), "hold")

    def test_unknowns_require_exact_confirmation(self):
        for text in (
            "Maybe after Monday?",
            "Check dessert and release now",
            "Please reconsider page 2.",
            "Später bitte",
            "⏳",
        ):
            with self.subTest(text=text):
                self.assertEqual(classify(text), "review")


class PersonalGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (Path(__file__).resolve().parents[1] / "sample" / "2.jpg").read_bytes()
        cls.item = dict(name="rings.jpg", data=base64.b64encode(data).decode())
        cls.reference = personal(dict(action="approve", photos=[cls.item]))["record"]

    def run_case(self, note, reviewed=None):
        return personal(
            dict(
                action="recover",
                working=[self.item],
                archive=[],
                record=self.reference,
                note=note,
                reviewedNote=reviewed,
            )
        )

    def test_opus_no_pdf_even_with_ack(self):
        for note in (
            "Hold off on sending",
            "Wait before delivering, we may change page 2",
        ):
            r = self.run_case(note, note)
            self.assertEqual(r["report"]["status"], "blocked")
            self.assertIsNone(r["pdf"])
            self.assertIsNone(r["proof"])

    def test_review_expires_after_change(self):
        text = "Are we ready?"
        ambiguous = self.run_case(text)
        self.assertIsNone(ambiguous["pdf"])
        self.assertIsNone(ambiguous["proof"])
        released = self.run_case(text, text)
        self.assertTrue(base64.b64decode(released["pdf"]).startswith(b"%PDF-"))
        self.assertIsNone(self.run_case(text + " Maybe?", text)["pdf"])

    def test_duplicate_and_alias_rejected(self):
        for a, b in (
            ("a.jpg", "a.jpg"),
            ("A.JPG", "a.jpg"),
            ("café.jpg", "cafe\u0301.jpg"),
        ):
            for target in ("working", "archive"):
                inputs = dict(
                    action="recover", record=self.reference, working=[], archive=[]
                )
                inputs[target] = [dict(self.item, name=a), dict(self.item, name=b)]
                with self.assertRaisesRegex(DuplicateUpload, "Duplicate filename"):
                    personal(inputs)
