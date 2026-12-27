"""Exercise the real watcher, transfer checks, planner and PDF with local Box responses."""
import json
import threading
import unittest
from unittest.mock import patch

from afterlight import BASE, SAMPLE
from albumwatch import BoxError, Desk
from engine import inspect_pdf


class AdaptiveWatch(unittest.TestCase):
    def setUp(self):
        self.reference = json.loads((BASE / "proof/watch/reference.json").read_text())
        self.photos = [(SAMPLE / f"{n}.jpg").read_bytes() for n in (5, 1, 3)]
        self.folders = {"91": [0, 1, 2], "92": [1]}
        self.bad = {"912"}
        self.attempts = []
        self.enterContext(patch("box_source._gateway", return_value="http://sprite.internal"))
        self.enterContext(patch("relay._gateway", return_value="http://sprite.internal"))
        self.enterContext(patch("box_source._request", side_effect=self.respond))
        self.enterContext(patch("albumwatch.threading.Thread.start"))
        self.desk = Desk("91 92", "93", threading.Lock())
        self.addCleanup(self.desk.stop)
        self.desk.launch({"record": self.reference})

    def respond(self, url, size, deadline, download):
        key = url.split("/")[-2]
        if download:
            self.attempts.append(key)
            photo = self.photos[self.folders[key[:2]][int(key[2:]) - 1]]
            return photo[:-1] + b"!" if key in self.bad else photo
        entries = [
            dict(id=key + str(i), type="file", name=f"copy{i}.jpg",
                 size=len(self.photos[n]), sha1=self.reference[n]["boxSha1"])
            for i, n in enumerate(self.folders[key], 1)
        ]
        return json.dumps(dict(entries=entries)).encode()

    def test_keep_valid_siblings_and_fetch_only_failed_page_elsewhere(self):
        self.desk.tick()
        self.assertEqual(self.attempts, ["911", "912", "913", "921"])
        trace = self.desk.state["route"]["trace"]
        self.assertEqual([item["accepted"] for item in trace], [[1, 3], [2]])
        self.assertEqual(self.desk.state["phase"], "queued")
        self.assertIsNone(self.desk.state["receipt"])
        self.assertEqual(inspect_pdf(self.desk.out / "after.pdf", self.reference), [True] * 3)

    def test_try_local_duplicate_then_stop(self):
        self.folders["91"].extend([1, 1])
        self.desk.tick()
        self.assertEqual(self.attempts, ["911", "912", "913", "914"])
        self.assertEqual(self.desk.state["downloaded"], 4)
        self.assertEqual(self.desk.state["phase"], "queued")
        self.assertTrue(any("skipped 1" in e for e in self.desk.state["events"]))

    def test_no_alternate_then_retry_only_unresolved_page(self):
        self.folders["92"] = []
        self.desk.tick()
        self.assertEqual(self.desk.state["matched"], 2)
        self.assertEqual(self.desk.state["phase"], "blocked")
        previous = self.desk.state["run"]
        with self.assertRaises(BoxError):
            self.desk.save(previous)
        self.bad.clear()
        self.desk.tick()
        self.assertEqual(self.attempts, ["911", "912", "913", "912"])
        self.assertEqual(self.desk.state["phase"], "queued")
        with self.assertRaises(BoxError):
            self.desk.save(previous)

    def test_valid_box_metadata_cannot_override_approved_digest(self):
        self.bad.clear()
        self.reference[1]["sha256"] = "0" * 64
        self.desk.launch({"record": self.reference})
        self.desk.tick()
        self.assertEqual(self.desk.state["phase"], "blocked")
        self.assertIsNone(self.desk.state["pdf"])
        self.assertEqual(self.desk.state["matched"], 2)
        self.assertTrue(any("rejected 1" in e for e in self.desk.state["events"]))

    def test_changed_inventory_cancels_approval_after_repair(self):
        self.desk.tick()
        self.assertEqual(self.desk.state["phase"], "queued")
        self.folders["92"].clear()
        with self.assertRaises(BoxError):
            self.desk.save(self.desk.state["run"])
        self.assertIsNone(self.desk.state["pdf"])
        self.assertIsNone(self.desk.state["receipt"])
