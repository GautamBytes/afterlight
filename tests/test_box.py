"""Exercise connector discovery, HTTP framing and actual local publication offline."""
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import box_source as box

JPEG = b"\xff\xd8\xff\x01sample\xff\xd9"
API = "http://sprite.internal/v1/gateway/box"


def item(name="Portrait.jpg", file_id="31"):
    return dict(type="file", name=name, id=file_id, size=len(JPEG),
                sha1=hashlib.sha1(JPEG, usedforsecurity=False).hexdigest())


def listing(*entries, marker=None):
    return json.dumps(dict(entries=entries, next_marker=marker)).encode()


class Response(io.BytesIO):
    def __init__(self, body=b"", status=200, location=None):
        super().__init__(body)
        self.status = status
        self.location = location

    def getheader(self, name):
        return self.location if name == "Location" else None


class BoxTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dest = Path(directory.name) / "new"
        self.discovery = self.enterContext(patch("box_source.subprocess.run"))
        self.connect(API)
        self.gateway = self.enterContext(patch("box_source.http.client.HTTPConnection"))
        self.cdn = self.enterContext(patch("box_source.http.client.HTTPSConnection"))

    def connect(self, base, match="connected"):
        self.discovery.return_value.stdout = json.dumps(
            dict(match=match, connector={"gateway_base_url": base}))

    def responses(self, *responses):
        self.gateway.return_value.getresponse.side_effect = responses

    def reject(self, folder="98"):
        with self.assertRaises(box.BoxError) as error:
            box.fetch_box(folder, self.dest)
        self.assertEqual(list(self.dest.parent.iterdir()), [])
        self.assertNotIn("signed_secret", str(error.exception))

    def test_two_pages_and_box_redirect(self):
        self.responses(
            Response(listing(item(), {"type": "folder"}, marker="a&b")),
            Response(listing(item("B.jpeg", "32"), item("notes.txt"))),
            Response(status=302, location="https://dl.boxcloud.com/d/1/signed_secret/download"),
            Response(JPEG))
        self.cdn.return_value.getresponse.return_value = Response(JPEG)
        self.assertEqual(box.fetch_box("98", self.dest), ["B.jpeg", "Portrait.jpg"])
        for name in ["Portrait.jpg", "B.jpeg"]:
            self.assertEqual((self.dest / name).read_bytes(), JPEG)
        requests = self.gateway.return_value.request.call_args_list
        self.assertIn("/2.0/folders/98/items?", requests[0].args[1])
        self.assertIn("marker=a%26b", requests[1].args[1])
        self.assertEqual(requests[2].args, ("GET", "/v1/gateway/box/2.0/files/31/content"))
        self.cdn.return_value.request.assert_called_once_with("GET", "/d/1/signed_secret/download")

    def test_unsafe_ids(self):
        for folder in ("0", "3/../5", "2?x=1", " 74"):
            self.reject(folder)
        self.discovery.assert_not_called()

    def test_preserves_existing_destination(self):
        self.dest.mkdir()
        with self.assertRaises(box.BoxError):
            box.fetch_box("98", self.dest)
        self.assertTrue(self.dest.is_dir())
        self.discovery.assert_not_called()

    def test_untrusted_metadata_and_boundaries(self):
        for rows in [[], [item("../x.jpg")], [item("ok.jpg", "../1")],
                     [item("a.jpg"), item("A.jpg")], [dict(item(), size=box.MAX_FILE + 1)],
                     [dict(item(str(i)+".jpg"), size=box.MAX_FILE) for i in range(6)]]:
            self.responses(Response(listing(*rows)))
            self.reject()

    def test_unsafe_redirects(self):
        for host in ("http://dl.boxcloud.com", "https://dl.boxcloud.com.example.org",
                     "https://user@dl.boxcloud.com", "https://127.0.0.1", "file://"):
            self.responses(Response(listing(item())),
                           Response(status=302, location=host + "/d/1/signed_secret"))
            self.reject()
        self.cdn.assert_not_called()

    def test_privacy_and_partial_batches(self):
        for bad in (Response(status=403), Response(JPEG[:-1]), Response(JPEG+b"more"),
                    Response(JPEG[:-2]+b"xx"), OSError("signed_secret")):
            self.responses(Response(listing(item(), item("other.jpg","32"))),
                           Response(JPEG), bad)
            self.reject()

    def test_restricted_or_foreign_gateway(self):
        self.connect(API, "restricted")
        self.reject()
        self.connect("https://example.org")
        self.reject()
        self.gateway.assert_not_called()

    def test_only_wanted_bodies_are_downloaded(self):
        matched = item()
        other = dict(item("unrelated.jpg", "23"), sha1="b"*40, size=45231)
        self.responses(Response(listing(other, marker="second")), Response(listing(matched)), Response(JPEG))
        evidence = {}
        result = box.fetch_box("98", self.dest, wanted_sha1={matched["sha1"].upper()}, evidence=evidence)
        self.assertEqual(result, ["Portrait.jpg"])
        self.assertEqual((self.dest / "Portrait.jpg").read_bytes(), JPEG)
        self.assertEqual(evidence, {"listed": 2, "selected": 1, "downloaded": 1, "skipped": 1,
                                    "avoidedBytes": 45231, "bytes": len(JPEG), "retries": 0})
        self.assertEqual([c.args[1] for c in self.gateway.return_value.request.call_args_list
                          if "/files/" in c.args[1]], ["/v1/gateway/box/2.0/files/31/content"])

    def test_no_matching_metadata_does_not_download_unrelated_data(self):
        self.responses(Response(listing(item())))
        self.assertEqual(box.fetch_box("98", self.dest, wanted_sha1={"a"*40}), [])
        self.assertEqual(list(self.dest.iterdir()), [])
        self.assertEqual(self.gateway.return_value.request.call_count, 1)

    def test_no_wanted_files_skips_discovery(self):
        self.assertEqual(box.fetch_box("98", self.dest, wanted_sha1=set()), [])
        self.assertTrue(self.dest.is_dir())
        self.discovery.assert_not_called()

    def test_invalid_filter_avoids_discovery(self):
        for wanted in ({"bad"}, {12}, {"a"*41}, "x", []):
            with self.assertRaises(box.BoxError):
                box.fetch_box("98", self.dest, wanted_sha1=wanted)
        self.discovery.assert_not_called()

    @patch("box_source.time.sleep")
    def test_throttled_listing_and_interrupted_download(self, sleep):
        throttle = Response(status=429)
        throttle.getheader = lambda name: "2" if name=="Retry-After" else None
        self.responses(throttle, Response(listing(item())), Response(status=503), Response(JPEG))
        evidence = {}
        self.assertEqual(box.fetch_box("98", self.dest, evidence=evidence), ["Portrait.jpg"])
        self.assertEqual(evidence["retries"], 2)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [2, 1])

    @patch("box_source.time.sleep")
    def test_failure_closes_batch_and_preserves_privacy(self, sleep):
        self.responses(Response(listing(item())), Response(b"signed_secret", status=502),
                       Response(b"signed_secret", status=502))
        self.reject()
        self.assertEqual(self.gateway.return_value.request.call_count, 3)
        self.assertEqual(sleep.call_count, 1)

    @patch("box_source.time.sleep")
    def test_excessive_retry_after_stops_without_retry(self, sleep):
        throttle = Response(status=429)
        throttle.getheader = lambda name: "3600"
        self.responses(throttle)
        self.reject()
        self.assertEqual(self.gateway.return_value.request.call_count, 1)
        sleep.assert_not_called()

    @patch("box_source.time.sleep")
    def test_retry_budget_covers_entire_batch(self, sleep):
        responses = []
        for i in range(4):
            responses.extend([Response(status=503), Response(listing(item(str(i)+".jpg", str(i+1)), marker=str(i)))])
        self.responses(*responses)
        self.reject()
        self.assertEqual(sleep.call_count, 3)
        self.assertEqual(self.gateway.return_value.request.call_count, 7)

    def test_repeated_page_marker_aborts_before_download(self):
        self.responses(*(Response(listing(marker=m)) for m in ("A","B","A")))
        self.reject()
        self.assertEqual(self.gateway.return_value.request.call_count, 3)

    def test_corrupt_metadata_aborts_before_download(self):
        self.responses(Response(listing(dict(item(),sha1="signed_secret"))))
        self.reject()
        self.assertEqual(self.gateway.return_value.request.call_count, 1)

    def test_offline_box_rehearsal(self):
        from cloud_check import check
        from semantics import load

        if load() is None:
            self.skipTest("This rehearsal requires the local MiniLM files.")
        source = Path(__file__).resolve().parents[1] / "sample"
        sample = self.dest.parent / "manifest"
        sample.mkdir()
        manifest = json.loads((source / "approval.json").read_text())
        entries = [dict(item("unrelated.jpg", "404"), sha1="a"*40)]
        bodies = []
        for idx,row in enumerate(manifest,1):
            data = (source / f"{idx}.jpg").read_bytes()
            row["boxSha1"] = hashlib.sha1(data, usedforsecurity=False).hexdigest()
            entries.append(dict(item(f"sample-{idx}.jpg", str(idx)), sha1=row["boxSha1"], size=len(data)))
            bodies.append(Response(data))
        (sample / "approval.json").write_text(json.dumps(manifest))
        self.responses(Response(listing(*entries)), *bodies)
        with patch("socket.create_connection", side_effect=AssertionError("Unexpected network call")):
            check("98", self.dest, sample=sample, offline_test=True)
        receipt = json.loads((self.dest / "receipt.json").read_text())
        self.assertEqual(receipt["connector"], "Mock Box")
        self.assertEqual(receipt["downloads"], 6)
        self.assertEqual(receipt["transfer"]["skipped"], 1)
        self.assertEqual(self.gateway.return_value.request.call_count, 7)
        for trial in receipt["trials"]:
            report = json.loads((self.dest / (trial["case"] + ".json")).read_text())
            self.assertEqual(report["origin"], "Mock Box copy")
            self.assertNotIn("sample-", json.dumps(report))
            self.assertEqual(trial["result"], "blocked" if trial["case"]=="no-source" else "restored")

    def test_demo_recovers_one_missing_original_from_six_with_two_gets(self):
        import afterlight
        from engine import inspect_pdf

        manifest = json.loads((afterlight.SAMPLE / "approval.json").read_text())
        entries = [dict(item(path.name, str(idx)), sha1=row["boxSha1"], size=path.stat().st_size)
                   for idx, (path, row) in enumerate(zip(afterlight.FILES, manifest, strict=True), 1)]
        self.responses(Response(listing(*entries)), Response(afterlight.FILES[0].read_bytes()))
        isolated = [self.dest.parent / "absent.jpg", *afterlight.FILES[1:]]
        with patch.object(afterlight, "FILES", isolated):
            result = afterlight.rehearse(["swap"] + ["ok"] * 5, "", self.dest, "98")
        self.assertEqual(result["status"], "restored")
        self.assertEqual(result["initialMatches"], [False] + [True] * 5)
        self.assertEqual(inspect_pdf(self.dest / "after.pdf", manifest), [True] * 6)
        self.assertEqual(self.gateway.return_value.request.call_count, 2)
        stats = result["transport"]
        self.assertEqual(stats["avoidedBytes"], sum(e["size"] for e in entries[1:]))
        self.assertEqual((stats["downloaded"], stats["skipped"]), (1, 5))

    @patch("box_source.time.sleep")
    def test_gateway_timeout_recovers_once(self, sleep):
        self.responses(TimeoutError("signed_secret"), Response(listing(item())), Response(JPEG))
        evidence = {}
        box.fetch_box("98", self.dest, evidence=evidence)
        self.assertEqual(evidence["retries"], 1)
        self.assertNotIn("signed_secret", json.dumps(evidence))
        self.assertEqual((self.dest / "Portrait.jpg").read_bytes(), JPEG)

    @patch("box_source.time.sleep")
    def test_retry_never_overruns_remaining_budget(self, sleep):
        self.responses(Response(status=503))
        with patch("box_source.time.monotonic", side_effect=[0, 89.6, 89.6]):
            self.reject()
        sleep.assert_not_called()
