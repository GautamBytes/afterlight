"""Run with the read-only demo connector in an isolated working directory."""

import json
from datetime import datetime, timezone
from pathlib import Path
import sys
import tempfile

from engine import approve, digest, inspect_pdf, recover
from afterlight import rehearse, FILES, SAMPLE
from box_source import fetch_box


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def run(folder, out):
    rows = json.loads((SAMPLE / "approval.json").read_text())
    require(not FILES[0].exists(), "Remove first source from rehearsal package.")
    require(
        all(digest(p.read_bytes()) == r["sha256"] for p, r in zip(FILES[1:], rows[1:])),
        "Working set differs.",
    )
    proof = rehearse(
        ["swap"] + ["ok"] * 5, "Review the dessert photo before delivery.", out, folder
    )
    counts = proof["transport"]
    require(
        proof["initialMatches"] == [False] + [True] * 5
        and proof["status"] == "restored",
        "Unexpected decision",
    )
    require(
        proof["pages"][0]["location"] == "Box"
        and proof["pages"][0]["basis"] == "bytes",
        "Missing source evidence",
    )
    require(
        counts["downloaded"] == 1 and counts["skipped"] == 5 and counts["listed"] == 6,
        "Unexpected transfer",
    )
    require(all(inspect_pdf(out / "after.pdf", rows)), "Render mismatch")
    require(
        proof["inspectionOrder"][0] == 6 and proof["noteRanking"],
        "Note prioritization failed",
    )
    print("LIVE SELECTIVE", counts, flush=True)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        # Approve an exact file variant never uploaded to Box. Same visible pixels.
        variant = t / "revision.jpg"
        raw = FILES[1].read_bytes()
        variant.write_bytes(raw[:2] + b"\xff\xfe\x00\x06v003" + raw[2:])
        negative = approve([variant], ["The Rings"])
        variant.unlink()
        miss = {}
        fetch_box(
            folder, t / "archive", wanted_sha1={negative[0]["boxSha1"]}, evidence=miss
        )
        withheld = recover(
            negative, [FILES[1]], t / "archive", t / "blocked", origin="Box"
        )
        require(
            miss["downloaded"] == 0
            and miss["listed"] == 6
            and withheld["initialMatches"] == [True]
            and withheld["status"] == "blocked"
            and not (t / "blocked/after.pdf").exists(),
            "Unapproved variant released",
        )
        withheld["transport"] = miss
        (out / "strict.json").write_text(json.dumps(withheld, indent=2))
        print("LIVE STRICT", miss, "blocked", flush=True)
        idle = {}
        fetch_box(folder, t / "empty", wanted_sha1=set(), evidence=idle)
        require(not any(idle.values()), "Unnecessary request")
        intact_rows = approve(FILES[1:], [r["title"] for r in rows[1:]])
        complete = recover(intact_rows, FILES[1:], t / "empty", t / "intact", origin="Box")
        require(complete["status"] == "verified", "Valid originals failed")
    files = [
        "engine.py",
        "afterlight.py",
        "box_source.py",
        "semantics.py",
        "selective_check.py",
        "sample/approval.json",
    ]
    receipt = dict(
        utc=datetime.now(timezone.utc).isoformat(),
        connector="Box",
        startPages=[2, 3, 4, 5, 6],
        transport=counts,
        strict=miss,
        intact=idle,
        strictResult=withheld["status"],
        intactResult=complete["status"],
        pdf={k: digest((out / (k + ".pdf")).read_bytes()) for k in ["before", "after"]},
        source={f: digest(Path(f).read_bytes()) for f in files},
    )
    (out / "selective.json").write_text(json.dumps(receipt, indent=2))
    print("LIVE INTACT verified, no connector downloads")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
