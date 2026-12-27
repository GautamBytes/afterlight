"""Create the judge's offline evidence viewer from the downloaded Sprite results."""

import base64
import io
import json
from pathlib import Path

from engine import digest, inspect_pdf, renders

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "proof/selected"


def load(name):
    return json.loads((DEST / (name + ".json")).read_text())


def small_page(image):
    stream = io.BytesIO()
    image.save(stream, "JPEG", quality=86)
    return "data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode()


def build():
    record = json.loads((ROOT / "sample/approval.json").read_text())
    proof = load("report")
    receipt = load("receipt")
    selective = load("selective")
    strict = load("strict")

    def check(test, reason):
        if not test:
            raise ValueError(reason)

    check(
        receipt["connector"] == "Box" and selective["connector"] == "Box",
        "Unexpected connector",
    )
    check(selective["startPages"] == [2, 3, 4, 5, 6], "Unexpected starting files")
    check(
        set(selective["source"])
        == {
            "afterlight.py",
            "engine.py",
            "semantics.py",
            "box_source.py",
            "sample/approval.json",
            "selective_check.py",
        },
        "Source list mismatch",
    )
    for name, value in selective["source"].items():
        check(
            digest((DEST / "snapshot" / name).read_bytes()) == value,
            "Changed live-run source: " + name,
        )
    sizes = [(ROOT / f"sample/{n}.jpg").stat().st_size for n in range(1, 7)]
    for n, row in enumerate(record, 1):
        check(
            digest((ROOT / "sample" / f"{n}.jpg").read_bytes()) == row["sha256"],
            "Sample photo changed",
        )
    check(
        proof["status"] == "restored"
        and proof["pdfSha256"] == selective["pdf"]["after"],
        "PDF fingerprint does not match cloud report",
    )
    check(
        proof["inspectionOrder"][0] == 6 and bool(proof["noteRanking"]),
        "The agent did not prioritize dessert",
    )
    t = selective["transport"]
    check(
        t == proof["transport"]
        and t["listed"] == 6
        and t["selected"] == t["downloaded"] == 1
        and t["skipped"] == 5,
        "Invalid download count",
    )
    check(
        t["bytes"] == sizes[0] and t["avoidedBytes"] == sum(sizes[1:]),
        "Transfer size differs from actual files",
    )
    check(
        [c["sha256"] for c in proof["candidates"]] == [record[0]["sha256"]],
        "Candidate identity mismatch",
    )
    check(
        proof["pages"][0]["location"] == "Box"
        and proof["initialMatches"] == [False] + [True] * 5,
        "Wrong recovered page",
    )
    check(
        strict["initialMatches"] == [True]
        and strict["status"] == "blocked"
        and strict["afterPdf"] is None
        and strict["transport"] == selective["strict"]
        and strict["transport"]["downloaded"] == 0,
        "Strict test failed",
    )
    check(
        selective["intactResult"] == "verified"
        and not any(selective["intact"].values()),
        "Intact case used connector",
    )
    check(
        receipt["downloads"] == 6
        and {r["case"]: r["result"] for r in receipt["trials"]}
        == {"same-name": "restored", "old-edit": "restored", "no-source": "blocked"},
        "Wrong blind results",
    )
    for kind in ["before", "after"]:
        p = DEST / (kind + ".pdf")
        check(digest(p.read_bytes()) == selective["pdf"][kind], "Changed PDF")
        matches = inspect_pdf(p, record)
        expected = proof["initialMatches" if kind == "before" else "finalMatches"]
        if matches != expected or sum(matches) != (5 if kind == "before" else 6):
            raise ValueError("PDF mismatches receipt")
        for row, im in zip(proof["pages"], renders(p), strict=True):
            row[kind] = small_page(im)
    for trial in receipt["trials"]:
        r = load(trial["case"])
        if (
            r["status"] != trial["result"]
            or sum(r["finalMatches"]) != trial["matches"]
            or r["initialMatches"][trial["page"] - 1]
        ):
            raise ValueError("Mismatched trial " + trial["case"])
    out = {
        "transfer": selective["transport"],
        "utc": selective["utc"],
        "pages": proof["pages"],
        "trials": receipt["trials"],
        "date": receipt["utc"][:10],
        "pdf": {
            k: digest((DEST / (k + ".pdf")).read_bytes()) for k in ("before", "after")
        },
    }
    template = (ROOT / "web/selected.html").read_text()
    (DEST / "index.html").write_text(
        template.replace("__EVIDENCE__", json.dumps(out).replace("<", r"\u003c"))
    )
    print(
        "Verified source, selective transfer, PDFs, strict and intact controls and three blind outcomes."
    )


if __name__ == "__main__":
    build()
