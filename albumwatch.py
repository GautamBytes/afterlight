"""A private, session-scoped approval queue. The browser never supplies Box IDs."""

import re
import tempfile
import threading
import time
from pathlib import Path
from uuid import uuid4

from box_source import BoxError, fetch_box
from delivery import deliver
from engine import recover, valid_record
from note_explain import explain
from note_gate import classify
from relay import inventory
from strategy import gather


def blank():
    return dict(
        phase="idle",
        message="Choose an approval reference.",
        active=False,
        checks=0,
        remaining=0,
        run=None,
        total=0,
        matched=0,
        downloaded=0,
        pages=[],
        events=[],
        notePolicy="clear",
        explanation="",
        receipt=None,
        pdf=None,
    )


class Desk:
    def __init__(self, source, destination, lock, interval=15, limit=20):
        ids = source.split()
        if (
            not 1 <= len(ids) <= 8
            or len(set(ids + [destination])) != len(ids) + 1
            or not all(re.fullmatch("[1-9][0-9]{0,23}", v) for v in ids + [destination])
        ):
            raise ValueError(
                "Use one to eight distinct source folders and a separate private destination."
            )
        self.sources = {f"Archive {i + 1}": v for i, v in enumerate(ids)}
        self.destination, self.lock = destination, lock
        self.interval, self.remaining = interval, limit
        self.state = blank()
        self.generation = 0
        self.space = None
        self.out = None
        self.starts = 6

    def update(self, event=None, **kw):
        s = self.state
        log = s["events"] + ([event] if event else [])
        self.state = {**s, **kw, "events": log[-20:], "remaining": self.remaining}
        return self.state

    def stop(self):
        self.generation += 1
        self.out = None
        if self.space:
            self.space.cleanup()
            self.space = None
        self.state = blank()
        return self.state

    def launch(self, data):
        self.stop()
        record = data.get("record")
        note = data.get("note", "")
        if (
            not valid_record(record)
            or len(record) > 12
            or not isinstance(note, str)
            or len(note) > 500
            or not all(
                re.fullmatch("[a-f0-9]{40}", str(s.get("boxSha1", ""))) for s in record
            )
        ):
            raise ValueError("Invalid reference")
        if self.starts <= 0 or self.remaining < 1:
            raise BoxError("Session budget exhausted.")
        self.starts -= 1
        self.record, self.note, self.reviewed = record, note, data.get("reviewedNote")
        policy = classify(note)
        self.update(
            total=len(record), notePolicy=policy, explanation=explain(note, record)
        )
        if policy == "hold" or (policy == "review" and self.reviewed != note):
            return self.update(
                "No archive access requested.",
                phase="blocked",
                message="Resolve the hold or review the note first.",
            )
        self.space = tempfile.TemporaryDirectory()
        self.root = Path(self.space.name)
        self.baseline = None
        self.cache = {}
        self.update(
            "Reference loaded. Monitoring on the Sprite.",
            phase="checking",
            active=True,
            message="Inspecting Box originals…",
        )
        threading.Thread(target=self.loop, args=(self.generation,), daemon=True).start()
        return self.state

    def loop(self, generation):
        while True:
            with self.lock:
                if generation != self.generation or not self.state["active"]:
                    return
                try:
                    self.tick()
                except Exception:
                    self.out = None
                    self.update(
                        "No release allowed.",
                        phase="error",
                        run=None,
                        pdf=None,
                        active=False,
                        message="Archive check failed. Check access and start a fresh watch.",
                    )
                    return
            time.sleep(self.interval)

    def snapshot(self):
        snapshot = {}
        for label, folder in self.sources.items():
            try:
                snapshot[label] = inventory(folder)
            except (BoxError, OSError):
                snapshot[label] = None
        if all(items is None for items in snapshot.values()):
            raise BoxError("No archive inventory available.")
        return snapshot

    def tick(self):
        if self.remaining <= 0:
            self.out = None
            self.update(
                "Session budget reached.",
                phase="expired",
                run=None,
                pdf=None,
                active=False,
                message="Watch ended. Recheck before saving.",
            )
            return
        self.remaining -= 1
        self.update(checks=self.state["checks"] + 1)
        snapshot = self.snapshot()
        if snapshot == self.baseline:
            return
        self.out = None
        reason = (
            "Initial inventory"
            if self.baseline is None
            else "Box changed. Previous approval queue invalidated"
        )
        self.update(
            reason + ".",
            phase="checking",
            message="Rebuilding from the current archive…",
            run=None,
            pdf=None,
            pages=[],
        )
        run = uuid4().hex
        available = {}
        for label, items in snapshot.items():
            if items is None:
                self.update(
                    f"{label} is unavailable. Looking for a verified alternate."
                )
                continue
            hints = {sha for _, sha, _ in items}
            available[label] = {
                i for i, s in enumerate(self.record, 1) if s["boxSha1"] in hints
            }
        present = set().union(*available.values())
        cache = {
            s["sha256"]: self.cache[s["sha256"]]
            for i, s in enumerate(self.record, 1)
            if i in present and s["sha256"] in self.cache
        }
        stats = {"downloaded": 0}

        def fetch(label, pages):
            archive = self.root / uuid4().hex
            counts = {}
            fetch_box(
                self.sources[label],
                archive,
                wanted_sha1={
                    self.record[i - 1]["boxSha1"]: self.record[i - 1]["sha256"]
                    for i in pages
                },
                evidence=counts,
            )
            stats["downloaded"] += counts["downloaded"]
            if counts.get("rejectedCopies") or counts.get("redundantCopies"):
                self.update(
                    f"{label} rejected {counts['rejectedCopies']} invalid copies and "
                    f"skipped {counts['redundantCopies']} verified duplicates."
                )
            return list(archive.iterdir())

        route = gather(self.record, self.note, available, cache, fetch)
        for item in route["trace"]:
            self.update(
                f"{item['source']} · {len(item['accepted'])} accepted, {len(item['rejected'])} rejected. {item['reason']}"
            )
        self.cache = cache
        copies = [cache.get(s["sha256"]) for s in self.record]
        dest = self.root / run
        r = recover(
            self.record, copies, [], dest, self.note, "Box", reviewed_note=self.reviewed
        )
        self.update(
            f"Fetched {stats.get('downloaded', 0)} original(s). Rechecked all {len(copies)} pages.",
            route=route,
            downloaded=self.state["downloaded"] + stats.get("downloaded", 0),
        )
        if self.snapshot() != snapshot:
            self.baseline = None
            self.update("Inventory changed during verification. Retrying.", matched=0)
            return
        self.baseline = (
            None
            if any(t["rejected"] for t in route["trace"]) and not r["afterPdf"]
            else snapshot
        )
        self.out = dest
        count = sum(p["verified"] for p in r["pages"])
        prefix = "/desk-files/" + run + "/"
        pages = [
            dict(
                title=s.get("caption") or p["title"],
                verified=p["verified"],
                before=prefix + p["before"],
                after=prefix + p["after"] if p["after"] else None,
                decision=p["decision"],
            )
            for p, s in zip(r["pages"], self.record)
        ]
        ready = bool(r["afterPdf"])
        event = (
            "All pages match. Waiting for human approval."
            if ready
            else f"{count}/{len(copies)} verified. Waiting for missing originals."
        )
        self.update(
            event,
            phase="queued" if ready else "blocked",
            message=event,
            run=run,
            matched=count,
            pages=pages,
            pdf=prefix + "after.pdf" if ready else None,
        )

    def save(self, key):
        if (
            not key
            or key != self.state["run"]
            or self.state["phase"] != "queued"
            or not self.out
        ):
            raise BoxError("No current verified album queued.")
        if self.snapshot() != self.baseline:
            self.out = None
            self.baseline = None
            self.update(
                "Box changed before approval.",
                phase="checking",
                run=None,
                pdf=None,
                pages=[],
                message="Rechecking the archive.",
            )
            raise BoxError("The archive changed. Review the next proof.")
        result = deliver(self.out, self.destination, records=self.record)
        receipt = dict(
            verified=True,
            files=[
                {k: result[key][k] for k in ("sha256", "size", "reused")}
                for key in ("pdf", "report")
            ],
        )
        return self.update(
            "Private PDF and report verified in Box.",
            receipt=receipt,
            active=False,
            phase="saved",
            message="Saved to Box",
        )
