"""Exercise the audit with real browser file inputs, network disconnected."""

import hashlib
import json
import threading
import unittest
from http.server import ThreadingHTTPServer

from afterlight import SAMPLE
from server import Studio

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None


class QuietStudio(Studio):
    def log_message(self, *args):
        pass


@unittest.skipUnless(sync_playwright, "Requires Playwright and Chrome")
class PersonalAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), QuietStudio)
        cls.addClassCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.shutdown)
        cls.url = f"http://127.0.0.1:{server.server_port}/personal.html"
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(channel="chrome", headless=True)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 375, "height": 800})
        self.addCleanup(self.page.close)
        self.page.goto(self.url)
        self.page.context.set_offline(True)
        self.calls = []
        self.page.on("request", lambda req: self.calls.append(req.url))
        self.q = self.page.locator
        self.q("#manifest").set_input_files(
            dict(
                name="proof.json",
                mimeType="application/json",
                buffer=json.dumps(
                    [
                        dict(
                            file=f"{n}.jpg",
                            sha256=hashlib.sha256(
                                (SAMPLE / f"{n}.jpg").read_bytes()
                            ).hexdigest(),
                        )
                        for n in range(1, 5)
                    ]
                ).encode(),
            )
        )
        expect(self.q("#message")).to_have_text("Reference loaded.")

    def test_renamed_duplicate_wrong_and_missing(self):
        def jpeg(name, n):
            return dict(
                name=name,
                mimeType="image/jpeg",
                buffer=(SAMPLE / f"{n}.jpg").read_bytes(),
            )

        self.q("#working").set_input_files(
            [jpeg("renamed.jpg", 1), jpeg("2.jpg", 2), jpeg("4.jpg", 1)]
        )
        self.q("#archive").set_input_files(
            [jpeg("2.jpg", 2), jpeg("other.jpg", 3), jpeg("4.jpg", 5)]
        )
        expect(self.q("#audit")).to_have_count(1, timeout=600)
        self.q("#audit").press("Enter")
        expect(self.q("#auditRows li")).to_have_count(4)
        for index, state in enumerate(
            ["Working only", "Both sets", "Backup only", "Missing"]
        ):
            expect(self.q("#auditRows li").nth(index)).to_contain_text(state)
        expect(self.q("#auditRows li").first).to_contain_text("renamed.jpg")
        with self.page.expect_download() as file:
            self.q("#checklist").click()
        text = file.value.path().read_text()
        self.assertIn("renamed.jpg", text)
        self.assertIn("Locate 4.jpg", text)
        self.assertIn("2 of 4", text)
        self.assertEqual(self.calls, [])
        for width in (320, 390, 770, 1300):
            self.page.set_viewport_size({"width": width, "height": 800})
            self.assertTrue(
                self.page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            )
        self.q("#archive").set_input_files([SAMPLE / f"{n}.jpg" for n in range(1, 5)])
        expect(self.q("#auditReport")).to_be_hidden()
        self.q("#audit").click()
        expect(self.q("#auditTotal")).to_contain_text("4 of 4")
        self.assertEqual(self.calls, [])

    def test_bad_reference(self):
        self.q("#manifest").set_input_files(
            dict(
                name="invalid.json",
                mimeType="application/json",
                buffer=b'[{"file":"edited.jpg","sha256":"wrong"}]',
            )
        )
        expect(self.q("#message")).to_contain_text("valid reference", timeout=1000)
        expect(self.q("#auditReport")).to_be_hidden()
        self.assertEqual(self.calls, [])
