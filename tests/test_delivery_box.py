"""Exercise private Box delivery with a local multipart parser and real PDF files."""

import hashlib
import json
import shutil
import tempfile
import unittest
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
from unittest.mock import patch

import delivery as d


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        for name in ("after.pdf", "report.json"):
            shutil.copy(
                Path(d.__file__).parent / "proof/selected" / name, self.out / name
            )
        self.changed(notePolicy="clear", noteReviewed=False)
        self.gateway = self.enterContext(
            patch("delivery._gateway", return_value="http://sprite.internal/box/2.0")
        )
        self.http = self.enterContext(
            patch("delivery._request", side_effect=self.request)
        )
        self.files = {}
        self.folder = dict(
            id="42",
            name="Afterlight Delivery 2026",
            parent=dict(id="0"),
            type="folder",
            shared_link=None,
            has_collaborations=False,
        )
        self.break_at = None

    def request(self, url, data=None, mime=None):
        path = url.removeprefix("http://sprite.internal/box").split("?")[0]
        if path == "/2.0/folders":
            self.assertEqual(
                json.loads(data), dict(name=self.folder["name"], parent={"id": "0"})
            )
            return 201, self.folder
        if path == "/2.0/folders/42":
            return 200, self.folder
        if path.startswith("/2.0/files/"):
            return 200, self.files[path.split("/")[-1]][0]
        self.assertEqual(path, "/upload/files/content")
        m = BytesParser(policy=default).parsebytes(
            b"Content-Type: " + mime.encode() + b"\r\n\r\n" + data
        )
        a, f = list(m.iter_parts())
        self.assertEqual(
            a.get_param("name", header="content-disposition"), "attributes"
        )
        name = f.get_filename()
        self.assertEqual(
            json.loads(a.get_payload()), dict(name=name, parent=dict(id="42"))
        )
        b = f.get_payload(decode=True)
        i = "57" if name.endswith(".json") else "58"
        if i in self.files:
            return 409, {
                "code": "item_name_in_use",
                "context_info": {"conflicts": [self.files[i][0]]},
            }
        item = dict(
            id=i,
            type="file",
            name=name,
            sha1=hashlib.sha1(b, usedforsecurity=False).hexdigest(),
            size=len(b),
            parent=dict(id="42"),
            shared_link=None,
        )
        self.files[i] = (item, b)
        if self.break_at == i:
            raise TimeoutError("signed-url-secret")
        return 201, dict(entries=[item])

    def changed(self, **overrides):
        p = self.out / "report.json"
        r = json.loads(p.read_bytes())
        r.update(overrides)
        p.write_text(json.dumps(r))

    def test_upload_and_retry(self):
        self.changed(note="Do not transmit this private note")
        folder = d.create_folder(self.folder["name"])
        first = d.deliver(self.out, folder)
        self.assertTrue(first["verified"])
        self.assertEqual(self.files["58"][1], (self.out / "after.pdf").read_bytes())
        self.assertNotIn(b"private note", self.files["57"][1])
        self.assertEqual(
            json.loads(self.files["57"][1])["pdfSha256"], first["pdf"]["sha256"]
        )
        self.assertFalse(first["pdf"]["reused"])
        second = d.deliver(self.out, folder)
        self.assertTrue(second["report"]["reused"] and second["pdf"]["reused"])
        self.assertEqual(len(self.files), 2)

    def test_timeout_resume(self):
        for file_id in ["57", "58"]:
            self.files.clear()
            self.break_at = file_id
            with self.assertRaises(d.BoxError) as ctx:
                d.deliver(self.out, "42")
            self.assertNotIn("secret", str(ctx.exception))
            self.assertEqual("58" in self.files, file_id == "58")
            self.assertTrue(d.deliver(self.out, "42")["verified"])

    def test_blocked_or_malformed_never_connects(self):
        original = (self.out / "report.json").read_bytes()
        for change in [
            dict(hold=True),
            dict(notePolicy="review", noteReviewed=False),
            dict(notePolicy="hold", noteReviewed=True),
            dict(notePolicy=None),
            dict(hold=None),
            dict(status="blocked"),
            dict(pages=[]),
            dict(requests=["missing"]),
            dict(finalMatches=[True] * 5 + [False]),
            dict(pdfSha256="wrong"),
        ]:
            (self.out / "report.json").write_bytes(original)
            self.changed(**change)
            with self.assertRaises(d.BoxError):
                d.deliver(self.out, "42")
        self.gateway.assert_not_called()

    def test_tampered_render_with_updated_hash(self):
        wrong = (Path(d.__file__).parent / "proof/selected/before.pdf").read_bytes()
        (self.out / "after.pdf").write_bytes(wrong)
        self.changed(pdfSha256=d.digest(wrong))
        with self.assertRaises(d.BoxError):
            d.deliver(self.out, "42")
        self.gateway.assert_not_called()

    def test_shared_or_unscoped_folder(self):
        for bad in ["0", "root", "../1", None]:
            with self.assertRaises(d.BoxError):
                d.deliver(self.out, bad)
        self.folder["has_collaborations"] = True
        with self.assertRaises(d.BoxError):
            d.deliver(self.out, "42")
        self.assertFalse(self.files)

    def test_mismatched_existing_report_never_overwrites(self):
        d.deliver(self.out, "42")
        self.files["57"][0]["sha1"] = "b" * 40
        with self.assertRaises(d.BoxError):
            d.deliver(self.out, "42")
        self.assertEqual(self.files["57"][0]["sha1"], "b" * 40)
