"""Plan over source inventories. Only approved image bytes may enter the proof."""

import json
import shutil
import tempfile
from itertools import combinations
from pathlib import Path

from afterlight import FILES, SAMPLE
from box_source import BoxError
from engine import digest, plan, read, recover


def choose_route(available, needed, priority):
    """Minimum distinct sources covering all reachable missing identities."""
    if len(available) > 8:
        raise ValueError("At most eight archives per watch")
    cover = {
        k: needed.intersection(v)
        for k, v in available.items()
        if needed.intersection(v)
    }
    target = set().union(*cover.values())
    if not target:
        return ()
    ordered = sorted(cover, key=lambda k: (priority not in cover[k], -len(cover[k]), k))
    for size in range(1, len(ordered) + 1):
        for group in combinations(ordered, size):
            if set().union(*(cover[k] for k in group)) == target:
                return group
    return ()


def source_priority(record, note):
    scores, order, notes, policy = plan(note, record)
    if scores and scores[0][1] >= 0.28 and scores[0][0] == order[0]:
        return order[0] + 1, "MiniLM matched the note to page " + str(
            order[0] + 1
        ) + "."
    if any(n.startswith("Priority review") for n in notes):
        return order[0] + 1, "A title in the note identifies page " + str(
            order[0] + 1
        ) + "."
    return (
        None,
        "No confident match. Prefer the route covering more missing pages first.",
    )


def gather(record, note, available, cache, fetch):
    priority, why = source_priority(record, note)
    keys = {i: s["sha256"] for i, s in enumerate(record, 1)}
    trace = []
    left = {k: set(pages) for k, pages in available.items()}
    while left:
        missing = {i for i, key in keys.items() if key not in cache}
        route = choose_route(left, missing, priority)
        if not route:
            break
        source = route[0]
        want = left.pop(source) & missing
        reason = "One archive can fill the available gaps." if len(route)==1 else f"At least {len(route)} archives are needed."
        if priority in want:
            reason += f" Start with requested page {priority}."
        if trace and trace[-1]["rejected"]:
            reason = "Replanned after a rejected copy. " + reason
        try:
            files = fetch(source, want)
        except (BoxError, OSError):
            reason += " Source unavailable. No bytes accepted."
            files = []
        accepted = set()
        for file in files:
            b = read(file)
            if not b:
                continue
            h = digest(b)
            matches = {i for i in want if keys[i] == h}
            if matches:
                cache[h] = file
                accepted.update(matches)
        trace.append(
            dict(
                source=source,
                reason=reason,
                accepted=sorted(accepted),
                rejected=sorted(want - accepted),
            )
        )
    return dict(
        priority=priority,
        priorityReason=why,
        trace=trace,
        sources=[dict(name=k, pages=sorted(v)) for k, v in available.items()],
    )


def lab(note, scenario, out):
    if (
        scenario not in ("healthy", "damaged", "missing")
        or not isinstance(note, str)
        or len(note) > 500
    ):
        raise ValueError("Invalid rehearsal settings.")
    rows = json.loads((SAMPLE / "approval.json").read_text())
    catalog = {
        "Camera card": {1, 2, 3, 4},
        "Editing drive": {3, 4, 5, 6},
        "Studio vault": {1, 2, 5, 6},
    }
    if scenario == "missing":
        for pages in catalog.values():
            pages.discard(6)
    with tempfile.TemporaryDirectory() as tmp:
        cache = {}
        priority, _ = source_priority(rows, note)
        damaged = scenario == "damaged"

        def fetch(label, pages):
            nonlocal damaged
            files = []
            for i in sorted(pages):
                f = Path(tmp) / (label + str(i) + ".jpg")
                if damaged and i == (priority if priority in pages else min(pages)):
                    f.write_bytes(b"corrupt original")
                    damaged = False
                else:
                    shutil.copyfile(FILES[i - 1], f)
                files.append(f)
            return files

        from note_gate import classify

        permitted = classify(note) == "clear"
        if not permitted:
            info = dict(
                priority=None,
                priorityReason="Review the note first.",
                trace=[],
                sources=[],
            )
        else:
            info = gather(rows, note, catalog, cache, fetch)
        result = recover(
            rows,
            [cache.get(r["sha256"]) for r in rows],
            [],
            out,
            note,
            "Local simulation",
        )
        result.update(
            info,
            matched=sum(result["finalMatches"]),
            total=len(rows),
            scenario=scenario,
        )
        if result["status"] == "verified":
            result["status"] = "restored"
        (out / "report.json").write_text(json.dumps(result, indent=2))
        result["pdf"] = (
            "/runs/" + out.name + "/after.pdf" if result["afterPdf"] else None
        )
        result["report"] = "/runs/" + out.name + "/report.json"
        return result
