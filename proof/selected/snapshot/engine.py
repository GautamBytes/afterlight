"""Album recovery. Trust the approved manifest, never a candidate filename."""

import hashlib
import io
import json
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from semantics import rank


def digest(b):
    return hashlib.sha256(b).hexdigest()


def photo(data):
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as im:
        if im.width * im.height > 24000000:
            raise ValueError("Image too large")
        return ImageOps.exif_transpose(im).convert("RGB")


def read(p):
    if not p or p.is_symlink() or not p.is_file() or p.stat().st_size > 12582912:
        return None
    return p.read_bytes()


def export(dest, files, record):
    c = Canvas(str(dest), pagesize=(540, 648), invariant=1, pageCompression=1)
    c.setTitle("Afterlight | Album proof")
    for idx, (p, slot) in enumerate(zip(files, record, strict=True)):
        c.setFillColorRGB(0.99, 0.973, 0.939)
        c.rect(0, 0, 540, 648, stroke=0, fill=1)
        c.setFillColorRGB(0.19, 0.12, 0.15)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(32, 615, "A F T E R L I G H T     /     A L B U M   P R O O F")
        c.drawRightString(508, 615, f"{idx + 1:02}    /    {len(record):02}")
        c.setFont("Times-Italic", 23)
        c.drawString(32, 35, slot["title"][:40])
        if p:
            im = photo(read(p))
            im.thumbnail((952, 1032))
            c.drawImage(
                ImageReader(im),
                32,
                75,
                width=476,
                height=516,
                preserveAspectRatio=True,
                anchor="c",
            )
        else:
            c.drawCentredString(270, 300, "Frame unavailable")
        c.showPage()
    c.save()


def renders(path):
    doc = pdfium.PdfDocument(str(path))
    try:
        for page in doc:
            bitmap = page.render(scale=1)
            try:
                layer = page.get_textpage()
                try:
                    im = bitmap.to_pil().convert("RGB").copy()
                    im.info["labels"] = "".join(layer.get_text_bounded().split())
                    yield im
                finally:
                    layer.close()
            finally:
                bitmap.close()
                page.close()
    finally:
        doc.close()


def visual(im):
    # Font rasterization differs between Linux and macOS. Bind text separately.
    if im.size != (540, 648):
        return None
    return digest(im.crop((32, 57, 508, 573)).tobytes() + im.info["labels"].encode())


def inspect_pdf(path, record, previews=None):
    actual = []
    for i, im in enumerate(renders(path)):
        actual.append(visual(im))
        if previews:
            im.save(path.parent / f"{previews}{i}.jpg", quality=88)
    if len(actual) != len(record):
        return [False] * len(record)
    return [a == s["render"] for a, s in zip(actual, record)]


def pixel_key(data):
    im = photo(data)
    return digest(f"RGB {im.width} {im.height}\n".encode() + im.tobytes())


def identity(data):
    if not data:
        raise ValueError("Unreadable source file")
    return dict(
        sha256=digest(data),
        boxSha1=hashlib.sha1(data, usedforsecurity=False).hexdigest(),
        pixels=pixel_key(data),
    )


def approve(files, titles):
    if not files or len(files) > 64:
        raise ValueError("Select 1 to 64 approved photographs")
    record = [
        dict(title=t, **identity(read(p))) for t, p in zip(titles, files, strict=True)
    ]
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "approved.pdf"
        export(pdf, files, record)
        for slot, im in zip(record, renders(pdf), strict=True):
            slot["render"] = visual(im)
    return record


@dataclass(frozen=True)
class Candidate:
    path: Path
    sha: str
    location: str


def plan(note, record):
    terms = set(re.findall("[a-z]+", note.lower())) - {
        "the",
        "and",
        "a",
        "of",
        "is",
        "to",
        "at",
    }
    direct = [
        i
        for i, s in enumerate(record)
        if terms.intersection(re.findall("[a-z]+", s["title"].lower()))
    ]
    scores = rank(note, record)
    priority = direct[:]
    if scores and scores[0][1] >= 0.28 and scores[0][0] not in priority:
        priority.append(scores[0][0])
    order = list(dict.fromkeys(priority + list(range(len(record)))))
    notes = ["Priority review: " + record[i]["title"] for i in priority]
    if scores:
        notes.append(
            "Local MiniLM compares the note with captions. It cannot approve a replacement."
        )
    if note.strip() and not priority:
        notes.append("No page identified confidently. Review the note manually.")
    hold = bool(
        re.search(
            r"\b(?:do not|don['’]?t|never|cannot|can['’]?t|not yet|not ready to)\s+(?:\w+\s+){0,2}(?:send|deliver|share|publish|export|release|print)\b|\b(?:hold|pause|stop|delay|cancel|withhold)\s+(?:(?:the|this|all)\s+)?(?:order|album|export|delivery|release|printing|publication)\b|\bon hold\b",
            note,
            re.I,
        )
    )
    if hold:
        notes.insert(
            0, "Delivery hold detected. Get explicit clearance before a new run."
        )
    changes = bool(
        re.search(
            r"\b(?:replace|remove|omit|exclude|swap|substitute|delete|retouch|recrop|crop out|do not include|don['’]?t include)\b",
            note,
            re.I,
        )
    )
    if changes:
        notes.insert(
            0,
            "Possible change to the approved selection. Review the request and save a new reference before release.",
        )
    return scores, order, notes, hold or changes


def valid_record(record):
    return (
        isinstance(record, list)
        and 1 <= len(record) <= 64
        and all(
            isinstance(s, dict)
            and isinstance(s.get("title"), str)
            and 0 < len(s["title"]) <= 180
            and all(
                isinstance(s.get(k), str) and re.fullmatch("[a-f0-9]{64}", s[k])
                for k in ("render", "sha256")
            )
            and isinstance(s.get("allowPixels", False), bool)
            and (
                not s.get("allowPixels")
                or re.fullmatch("[a-f0-9]{64}", str(s.get("pixels", "")))
            )
            and isinstance(s.get("caption", ""), str)
            and len(s.get("caption", "")) <= 500
            for s in record
        )
    )


def recover(record, working, archive, out, note="", origin="Local archive"):
    if not valid_record(record) or len(record) != len(working):
        raise ValueError(
            "Provide a valid approval and one working slot per approved page"
        )
    out.mkdir(mode=0o700, exist_ok=False)
    scores, order, notes, hold = plan(note, record)
    events = [f"Loaded {len(record)} approved page fingerprints."]
    pages, current, pool = [], [], []
    for i, (slot, p) in enumerate(zip(record, working)):
        b = read(p)
        reason = "Missing or unreadable source."
        if b:
            try:
                photo(b)
                reason = "Source bytes differ from the approved file."
            except (OSError, ValueError, Image.DecompressionBombError):
                b = None
                reason = "The working file could not be decoded."
        sha = digest(b) if b else None
        if sha:
            pool.append(Candidate(p, sha, f"Working page {i + 1}"))
        current.append(p if b else None)
        pages.append(
            dict(
                title=slot["title"],
                before=f"b{i}.jpg",
                after=None,
                source=None,
                decision="Checking",
                trace=["Approved source present." if sha == slot["sha256"] else reason],
                verified=False,
                observed=sha,
                expected=slot["sha256"],
                basis=None,
            )
        )
    before = out / "before.pdf"
    export(before, current, record)
    initial = inspect_pdf(before, record, "b")
    events.append(
        f"Initial PDF opened. {sum(initial)} of {len(record)} pages match the approved render."
    )
    chosen = [None] * len(pages)
    attempts = []
    inspected = []

    def step(label):
        attempts.append(
            dict(label=label, matches=sum(bool(c) for c in chosen), total=len(chosen))
        )

    def choose(i, c, basis):
        chosen[i] = c
        page = pages[i]
        page.update(source=c.path.name, basis=basis, location=c.location)
        page["trace"].append(
            f"{c.location} · {c.path.name} · "
            + (
                "exact bytes"
                if basis == "bytes"
                else "exact RGB, dimensions and orientation after decoding"
            )
        )
        if basis == "pixels":
            page["decision"] = (
                "File bytes changed. The approval permits identical decoded pixels."
            )
        elif current[i] == c.path:
            page["decision"] = "Approved source retained."
        else:
            page["decision"] = "Recovered the exact original from " + c.location + "."

    def pending():
        return [i for i in order if chosen[i] is None]

    for i in order:
        if pages[i]["observed"] == record[i]["sha256"]:
            choose(i, next(c for c in pool if c.path == current[i]), "bytes")
    step("Working files")

    def search(candidates, label):
        index = {c.sha: c for c in candidates}
        for i in pending():
            c = index.get(record[i]["sha256"])
            if c:
                choose(i, c, "bytes")
            else:
                pages[i]["trace"].append(
                    f"{label}: no original among {len(candidates)} files."
                )

    search(pool, "Other pages")
    if sum(bool(c) for c in chosen) > attempts[0]["matches"]:
        step("Relinked within album")
    archives = list(archive) if isinstance(archive, (list, tuple)) else [archive]
    for number, folder in enumerate(archives, 1):
        if not pending():
            break
        label = origin if len(archives) == 1 else f"{origin} {number}"
        batch = []
        for p in sorted(folder.iterdir()):
            if p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            data = read(p)
            if not data:
                continue
            if len(inspected) >= 256:
                raise ValueError("Use at most 256 archive files")
            sha = digest(data)
            inspected.append(dict(file=p.name, sha256=sha, location=label))
            batch.append(Candidate(p, sha, label))
        pool.extend(batch)
        search(batch, label)
        step(label)
        events.append(
            f"{label}: searched {len(batch)} files, {len(pending())} pages unresolved."
        )
    missing = pending()
    if any(record[i].get("allowPixels") for i in missing):
        pixels = {}
        for c in pool:
            try:
                pixels.setdefault(pixel_key(read(c.path)), c)
            except (OSError, ValueError, Image.DecompressionBombError):
                continue
        for i in missing:
            s = record[i]
            if s.get("allowPixels") and s["pixels"] in pixels:
                choose(i, pixels[s["pixels"]], "pixels")
        step("Approved lossless fallback")
    for i, c in enumerate(chosen):
        if c:
            pages[i]["after"] = f"a{i}.jpg"
        else:
            pages[i]["decision"] = "No approved replacement found."
    review = out / "review.pdf"
    export(review, [c.path if c else None for c in chosen], record)
    checks = inspect_pdf(review, record, "a")
    for i, (page, c) in enumerate(zip(pages, chosen)):
        b = read(c.path) if c else None
        page["verified"] = bool(b and checks[i] and digest(b) == c.sha)
        page["trace"].append(
            "PDF image and text match." if checks[i] else "Rendered proof differs."
        )
        if c and not page["verified"]:
            page["decision"] = "Final proof failed. Manual review required."
        page["nextStep"] = (
            (
                "Confirm the client lifted the hold before release."
                if hold
                else "Ready for proof review."
            )
            if page["verified"]
            else (
                "Recheck the layout or source file."
                if c
                else "Request the approved original or add another archive."
            )
        )
    count = sum(p["verified"] for p in pages)
    ok = count == len(record) and not hold
    changed = not all(initial) or any(p["observed"] != p["expected"] for p in pages)
    if ok:
        review.rename(out / "after.pdf")
    else:
        review.unlink()
    events.extend(
        f"Page {i + 1}: " + pages[i]["decision"]
        for i in order
        if not initial[i] or pages[i]["observed"] != pages[i]["expected"]
    )
    events.append(
        f"Checked {len(record)} output pages. "
        + ("Proof ready." if ok else "No final PDF released.")
    )
    requests = {}
    for i, page in enumerate(pages):
        if page["verified"]:
            continue
        key = page["expected"]
        if key not in requests:
            requests[key] = dict(
                reference=record[i].get("file", page["title"]),
                sha256=key,
                pages=[],
                action="Review layout" if chosen[i] else "Locate original",
            )
        requests[key]["pages"].append(i + 1)
    result = dict(
        id=out.name,
        requests=list(requests.values()),
        pdfSha256=digest((out / "after.pdf").read_bytes()) if ok else None,
        noteRanking=scores,
        inspectionOrder=[i + 1 for i in order],
        hold=hold,
        strategy=" → ".join(a["label"] for a in attempts),
        attempts=attempts,
        verification="Approved source bytes or explicitly permitted decoded RGB match plus PDF panel and text",
        approvedRenders=[s["render"] for s in record],
        initialMatches=initial,
        finalMatches=checks,
        status=("restored" if changed else "verified") if ok else "blocked",
        summary=f"{count} of {len(record)} pages verified. "
        + (
            "Client hold. Delivery withheld."
            if hold
            else "The album matches the approved proof."
            if ok
            else "Delivery withheld."
        ),
        beforePdf=before.name,
        afterPdf="after.pdf" if ok else None,
        report="report.json",
        pages=pages,
        events=events,
        notes=notes,
        candidates=inspected,
        origin=origin,
    )
    (out / "report.json").write_text(json.dumps(result, indent=2))
    return result
