"""Fetch approved Box originals once, then rehearse failures in temporary copies."""

from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import shutil
import sys
import tempfile

from PIL import ImageEnhance

from box_source import fetch_box
from engine import digest, inspect_pdf, photo, recover


def _trial(rows, originals, root, case, expected, out, source):
    target = secrets.randbelow(len(rows))
    copies = root / case
    copies.mkdir()
    for j, original in enumerate(originals):
        if case != "no-source" or j != target:
            shutil.copyfile(original, copies / (secrets.token_hex(6) + ".jpg"))

    working = originals.copy()
    damaged = copies.parent / (case + "-working") / originals[target].name
    damaged.parent.mkdir()
    if case == "same-name":
        shutil.copyfile(originals[(target + 1) % len(rows)], damaged)
    elif case == "old-edit":
        ImageEnhance.Brightness(photo(originals[target].read_bytes())).enhance(
            0.6
        ).save(damaged)
    else:
        damaged.write_bytes(b"unavailable")
    working[target] = damaged
    dest = root / ("trial-" + case)
    result = recover(
        rows, working, copies, dest, "Double check the dessert please.", source
    )
    if result["status"] != expected or result["initialMatches"] != [
        i != target for i in range(len(rows))
    ]:
        raise ValueError("Unexpected recovery decision")
    if expected == "blocked":
        if (dest / "after.pdf").exists() or result["pages"][target]["verified"]:
            raise ValueError("False release")
    elif not all(inspect_pdf(dest / "after.pdf", rows)):
        raise ValueError("Unexpected export")
    if result["inspectionOrder"][0] != 6 or not result["noteRanking"]:
        raise ValueError("Local model did not prioritize the cake")
    shutil.copyfile(dest / "report.json", out / (case + ".json"))
    return {
        "case": case,
        "page": target + 1,
        "result": result["status"],
        "matches": sum(result["finalMatches"]),
    }


def check(folder, out, *, sample=Path("sample"), offline_test=False):
    rows = json.loads((sample / "approval.json").read_text())
    if any(p.suffix.lower() in {".jpg", ".jpeg", ".png"} for p in sample.iterdir()):
        raise ValueError(
            "Run this check in an isolated copy without the sample photos."
        )
    if len(rows) != 6 or len({row["sha256"] for row in rows}) != 6:
        raise ValueError("This rehearsal requires six distinct approved photos.")
    out.mkdir(exist_ok=False)
    transfer = {}
    wanted = {r["boxSha1"] for r in rows} if all("boxSha1" in r for r in rows) else None
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        remote = root / "download"
        fetched = fetch_box(folder, remote, wanted_sha1=wanted, evidence=transfer)
        sources = {digest(p.read_bytes()): p for p in remote.iterdir()}
        if any(row["sha256"] not in sources for row in rows):
            raise ValueError(
                "Missing approved source in Box. Cannot establish the rehearsal baseline."
            )
        originals = []
        for i, row in enumerate(rows, 1):
            alias = root / f"approved-page-{i}.jpg"
            shutil.copyfile(sources[row["sha256"]], alias)
            originals.append(alias)
        source = "Mock Box copy" if offline_test else "Box copy"
        receipt = {
            "utc": datetime.now(timezone.utc).isoformat(),
            "connector": "Mock Box" if offline_test else "Box",
            "downloads": len(fetched),
            "transfer": transfer,
            "trials": [],
        }
        for case, expected in (
            ("same-name", "restored"),
            ("old-edit", "restored"),
            ("no-source", "blocked"),
        ):
            trial = _trial(rows, originals, root, case, expected, out, source)
            receipt["trials"].append(trial)
            print(case, trial["page"], trial["result"], flush=True)
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    check(sys.argv[1], Path(sys.argv[2]))
