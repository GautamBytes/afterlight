import tempfile
import unittest
from pathlib import Path

from strategy import choose_route, lab


class Planner(unittest.TestCase):
    def test_avoid_greedy_trap(self):
        available = {"A": {1, 2, 3, 4}, "B": {1, 2, 5}, "C": {3, 4, 6}}
        self.assertEqual(set(choose_route(available, set(range(1, 7)), 1)), {"B", "C"})

    def run_case(self, note, scenario):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "out"
        result = lab(note, scenario, root)
        self.assertEqual((root / "after.pdf").exists(), result["status"] != "blocked")
        return result

    def test_intent_affects_real_reads(self):
        try:
            from semantics import load
        except ImportError:
            self.skipTest("no model")
        if not load():
            self.skipTest("no model")
        a = self.run_case("Check the dessert first.", "healthy")
        b = self.run_case("Check the jewelry first.", "healthy")
        self.assertEqual([a["priority"], b["priority"]], [6, 2])
        self.assertNotEqual(a["trace"][0]["source"], b["trace"][0]["source"])
        for r in [a, b]:
            self.assertEqual(r["matched"], 6)
            self.assertEqual(len(r["trace"]), 2)
            self.assertIn(r["priority"], r["trace"][0]["accepted"])
            self.assertEqual(sum(len(t["accepted"]) for t in r["trace"]), 6)

    def test_replan(self):
        r = self.run_case("Check the portrait first.", "damaged")
        self.assertEqual(r["matched"], 6)
        key = r["trace"][0]["rejected"][0]
        self.assertIn(key, [i for t in r["trace"][1:] for i in t["accepted"]])
        self.assertGreater(len(r["trace"]), 1)

    def test_no_guess(self):
        r = self.run_case("", "missing")
        self.assertEqual(r["matched"], 5)
        self.assertEqual(r["status"], "blocked")

    def test_no_read_on_hold(self):
        for text in ["Wait before delivering", "Are we ready?"]:
            r = self.run_case(text, "healthy")
            self.assertEqual(r["trace"], [])
            self.assertEqual(r["status"], "blocked")


class WatchDecisions(unittest.TestCase):
    def test_multi_source_retry_and_invalidation(self):
        import json
        import shutil
        import threading
        from unittest.mock import patch

        from afterlight import BASE, SAMPLE
        from albumwatch import BoxError, Desk

        record = json.loads((BASE / "proof/watch/reference.json").read_text())
        ids = ["35", "36", "37"]
        files = {"35": [0, 1], "36": [1, 2], "37": [0, 2]}

        def inventory(folder):
            return [(str(i + 1), record[i]["boxSha1"], 1) for i in files[folder]]

        calls = []

        def fetch(folder, path, *, wanted_sha1, evidence):
            calls.append(folder)
            if len(calls) == 1:
                raise BoxError("Unavailable")
            path.mkdir()
            for i in files[folder]:
                if record[i]["boxSha1"] in wanted_sha1:
                    shutil.copyfile(SAMPLE / f"{[5, 1, 3][i]}.jpg", path / f"{i}.jpg")
            evidence["downloaded"] = len(list(path.iterdir()))

        with (
            patch("albumwatch.inventory", side_effect=inventory),
            patch("albumwatch.fetch_box", side_effect=fetch),
            patch("albumwatch.threading.Thread.start"),
        ):
            desk = Desk(" ".join(ids), "38", threading.Lock())
            self.addCleanup(desk.stop)
            desk.launch(dict(record=record, note="Check the flowers first."))
            desk.tick()
            self.assertEqual(desk.state["phase"], "queued")
            self.assertEqual(desk.state["downloaded"], 3)
            self.assertEqual(len(calls), 3)
            self.assertTrue(desk.state["route"]["trace"][0]["rejected"])
            files["35"] = []
            with self.assertRaises(BoxError):
                desk.save(desk.state["run"])
            desk.tick()
            self.assertEqual(len(calls), 3)
            self.assertEqual(desk.state["matched"], 3)
            files["37"] = []
            desk.tick()
            self.assertEqual(desk.state["phase"], "blocked")
            self.assertEqual(desk.state["matched"], 2)

    def test_conflicting_configuration(self):
        import threading

        from albumwatch import Desk

        for ids in ["1 1", "1 2", "1 bad", ""]:
            with self.assertRaises(ValueError):
                Desk(ids, "2", threading.Lock())
