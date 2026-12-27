import random
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine import approve, inspect_pdf, recover


class StrategyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.arch = self.root / "archive"
        self.arch.mkdir()
        self.p = []
        for i, color in enumerate(["red", "navy", "yellow"]):
            f = self.root / f"{i}.jpg"
            Image.new("RGB", (70, 60), color).save(f)
            self.p.append(f)
        self.r = approve(self.p, ["Portrait", "Ceremony", "Flowers"])

    def test_relinks_permutation(self):
        r = recover(self.r, self.p[::-1], self.arch, self.root / "result")
        self.assertEqual(r["status"], "restored")
        self.assertEqual(r["candidates"], [])
        self.assertEqual(
            inspect_pdf(self.root / "result/after.pdf", self.r), [True] * 3
        )

    def test_can_hold_even_perfect_album(self):
        for i, note in enumerate(
            [
                "Do not deliver until I confirm",
                "Please hold delivery",
                "Don’t send the album",
            ]
        ):
            dest = self.root / str(i)
            r = recover(self.r, self.p, self.arch, dest, note)
            self.assertEqual(r["status"], "blocked")
            self.assertTrue(all(r["finalMatches"]))
            self.assertFalse((dest / "after.pdf").exists())

    def test_tiered_archive(self):
        second = self.root / "second"
        second.mkdir()
        self.p[0].rename(second / "renamed.jpg")
        self.p[1].rename(self.arch / "1.jpg")
        r = recover(self.r, self.p, [self.arch, second], self.root / "result")
        self.assertEqual(r["status"], "restored")
        self.assertEqual([t["matches"] for t in r["attempts"]], [1, 2, 3])

    def test_lossless_policy_requires_explicit_permission(self):
        archive = self.arch / "converted.png"
        with Image.open(self.p[0]) as src:
            src.save(archive)
        working = [None, *self.p[1:]]
        r = recover(self.r, working, self.arch, self.root / "strict")
        self.assertEqual(r["status"], "blocked")
        self.r[0]["allowPixels"] = True
        r = recover(self.r, working, self.arch, self.root / "equiv")
        self.assertEqual(r["status"], "restored")
        self.assertEqual(r["pages"][0]["basis"], "pixels")
        with Image.open(archive) as src:
            src.putpixel((0, 0), (3, 4, 5))
            src.save(archive)
        self.assertEqual(
            recover(self.r, working, self.arch, self.root / "off")["status"], "blocked"
        )

    def test_no_render_bypass(self):
        self.r[0]["render"] = self.r[1]["render"]
        r = recover(self.r, self.p, self.arch, self.root / "out")
        self.assertFalse(r["afterPdf"])
        self.assertFalse(r["pages"][0]["verified"])

    def test_unseen_permutations_and_gaps(self):
        rng = random.Random(1271)
        for n in range(32):
            paths = self.p.copy()
            rng.shuffle(paths)
            available = [bool(rng.getrandbits(1)) for _ in paths]
            sources = {p for i, p in enumerate(paths) if available[i]}
            vault = self.root / f"vault-{n}"
            vault.mkdir()
            for p in self.p:
                if rng.getrandbits(1):
                    shutil.copy(p, vault / f"{rng.getrandbits(80)}.jpg")
                    sources.add(p)
            output = self.root / f"attempt-{n}"
            result = recover(
                self.r,
                [p if available[i] else None for i, p in enumerate(paths)],
                vault,
                output,
            )
            self.assertEqual(result["finalMatches"], [p in sources for p in self.p])
            self.assertEqual((output / "after.pdf").exists(), len(sources) == 3)
            self.assertEqual(len(result["requests"]), 3 - len(sources))

    def test_revision_request_requires_review(self):
        r = recover(
            self.r,
            self.p,
            self.arch,
            self.root / "hold",
            "Please replace the portrait.",
        )
        self.assertTrue(r["hold"])
        self.assertEqual(r["status"], "blocked")
        self.assertFalse((self.root / "hold/after.pdf").exists())
