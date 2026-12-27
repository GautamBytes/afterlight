import json, tempfile, shutil, unittest, threading
from pathlib import Path
from unittest.mock import patch
from albumwatch import Desk, BoxError
from afterlight import SAMPLE, BASE
from delivery import _payload


class TestDesk(unittest.TestCase):
    def setUp(self):
        self.ids = [5, 1]
        self.r = json.loads((BASE / "proof/watch/reference.json").read_text())
        self.agent = Desk("123", "456", threading.Lock())
        self.addCleanup(self.agent.stop)
        self.enterContext(
            patch(
                "albumwatch.inventory",
                side_effect=lambda _: [
                    (i, s["boxSha1"], 1)
                    for i, s in zip([5, 1, 3], self.r)
                    if i in self.ids
                ],
            )
        )
        self.enterContext(patch("albumwatch.threading.Thread.start"))
        self.get = self.enterContext(
            patch("albumwatch.fetch_box", side_effect=self.fetch)
        )
        self.agent.launch({"record": self.r, "note": "Check the portrait"})

    def fetch(self, folder, path, *, wanted_sha1, evidence):
        path.mkdir()
        for i in self.ids:
            f = SAMPLE / f"{i}.jpg"
            import hashlib

            if (
                hashlib.sha1(f.read_bytes(), usedforsecurity=False).hexdigest()
                in wanted_sha1
            ):
                shutil.copy(f, path / f"renamed{i}.jpg")
        evidence["downloaded"] = len(list(path.iterdir()))

    def test_repair(self):
        a = self.agent
        a.tick()
        self.assertEqual(a.state["matched"], 2)
        self.assertEqual(a.state["phase"], "blocked")
        old = a.state["run"]
        with self.assertRaises(BoxError):
            a.save(old)
        a.tick()
        self.assertEqual(self.get.call_count, 1)
        self.ids.append(3)
        a.tick()
        self.assertEqual(a.state["phase"], "queued")
        self.assertEqual(a.state["downloaded"], 3)
        self.assertEqual(len(self.get.call_args.kwargs["wanted_sha1"]), 1)
        self.assertEqual(json.loads(_payload(a.out, self.r)[1])["verifiedPages"], 3)
        with self.assertRaises(BoxError):
            a.save(old)
        self.ids.pop()
        with self.assertRaises(BoxError):
            a.save(a.state["run"])
        a.tick()
        self.assertEqual(a.state["matched"], 2)

    def test_review(self):
        a = self.agent
        s = a.launch({"record": self.r, "note": "Maybe after the weekend?"})
        self.assertFalse(s["active"])
        self.assertTrue(s["explanation"])
        self.assertFalse(
            a.launch(
                {"record": self.r, "note": "Hold off", "reviewedNote": "Hold off"}
            )["active"]
        )
        self.assertTrue(
            a.launch(
                {
                    "record": self.r,
                    "note": "Are we ready?",
                    "reviewedNote": "Are we ready?",
                }
            )["active"]
        )

    def test_expiry(self):
        a = self.agent
        a.remaining = 1
        a.tick()
        a.tick()
        self.assertFalse(a.state["active"])
        self.assertEqual(a.state["phase"], "expired")


class LiveEvidence(unittest.TestCase):
    def test_first_delivery(self):
        from engine import digest, inspect_pdf

        base = BASE / "proof/watch"
        rows = json.loads((base / "reference.json").read_text())

        def load(n):
            return json.loads((base / "session" / (n + ".json")).read_text())

        old, queue, saved, receipt = map(load, ("blocked", "away", "saved", "readback"))
        self.assertEqual(
            (old["matched"], old["downloaded"], old["phase"]), (2, 2, "blocked")
        )
        self.assertIsNone(old["pdf"])
        self.assertEqual(
            (queue["matched"], queue["downloaded"], queue["phase"]), (3, 3, "queued")
        )
        self.assertNotEqual(old["run"], queue["run"])
        self.assertEqual(queue["run"], saved["run"])
        self.assertIsNone(queue["receipt"])
        self.assertTrue(saved["receipt"]["verified"])
        for f, name in zip(saved["receipt"]["files"], ["pdf", "json"], strict=True):
            self.assertFalse(f["reused"])
            self.assertEqual(
                (f["size"], f["sha256"]),
                (receipt[name]["size"], receipt[name]["sha256"]),
            )
        pdf = base / "session/album.pdf"
        self.assertEqual(receipt["pdf"]["sha256"], digest(pdf.read_bytes()))
        self.assertEqual(inspect_pdf(pdf, rows), [True] * 3)
        self.assertEqual(receipt["renders"], [True] * 3)
        t = load("timing")
        self.assertTrue(
            t["left"] < t["added"] < t["ready"] < t["visible"] < t["save"] < t["saved"]
        )
        self.assertEqual([n["notePolicy"] for n in load("notes")], ["review", "hold"])
