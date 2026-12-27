import unittest
from unittest.mock import patch

import verify_live


class TestReceipt(unittest.TestCase):
    def test_reject_changed_download_count(self):
        original = verify_live.load

        def altered(name):
            value = original(name)
            if name == "selective":
                value["transport"]["downloaded"] = 6
            return value

        with patch.object(verify_live, "load", altered):
            with self.assertRaisesRegex(ValueError, "Invalid download count"):
                verify_live.build()

    def test_control(self):
        self.assertTrue(verify_live.load("strict")["initialMatches"][0])
        self.assertFalse(verify_live.load("strict")["pages"][0]["verified"])
        self.assertEqual(verify_live.load("strict")["transport"]["downloaded"], 0)

    def test_inconsistent_copy(self):
        original = verify_live.load

        def altered(name):
            value = original(name)
            if name == "selective":
                value["pdf"]["before"] = value["pdf"]["after"]
            return value

        with patch.object(verify_live, "load", altered):
            with self.assertRaisesRegex(ValueError, "Changed PDF"):
                verify_live.build()
