"""Bring-your-own album requests are local, bounded and temporary."""

import base64
import re
import tempfile
import unicodedata
from pathlib import Path

from engine import approve, recover, valid_record
from note_gate import classify


class DuplicateUpload(ValueError):
    def __init__(self):
        super().__init__(
            "Duplicate filename. Rename files in the same selection and try again."
        )


def put(items, folder):
    if not isinstance(items, list) or len(items) > 32:
        raise ValueError
    folder.mkdir()
    files = {}
    seen = set()
    for item in items:
        name = item["name"]
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"[^/\\\x00-\x1f]{1,140}\.(?:png|jpe?g)", name, re.I)
            or name.startswith(".")
            or not isinstance(item["data"], str)
        ):
            raise ValueError
        key = unicodedata.normalize("NFC", name).casefold()
        if key in seen:
            raise DuplicateUpload()
        seen.add(key)
        data = base64.b64decode(item["data"], validate=True)
        if not 0 < len(data) <= 12582912:
            raise ValueError
        p = folder / name
        try:
            with p.open("xb") as dest:
                dest.write(data)
        except FileExistsError:
            raise DuplicateUpload() from None
        files[name] = p
    return files


def personal(data):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if data["action"] == "approve":
            files = put(data["photos"], root / "approved")
            if not 1 <= len(files) <= 12:
                raise ValueError
            names = sorted(files)
            rows = approve(
                [files[k] for k in names],
                [f"Frame {i + 1:02}" for i in range(len(names))],
            )
            for s, k in zip(rows, names):
                s.update(
                    file=k, caption=Path(k).stem, allowPixels=data.get("pixels") is True
                )
            return dict(record=rows)
        rows = data["record"]
        if data["action"] != "recover" or not valid_record(rows) or len(rows) > 12:
            raise ValueError
        names = [s["file"] for s in rows]
        if any(
            not isinstance(k, str) or not k or Path(k).name != k for k in names
        ) or len(set(names)) != len(names):
            raise ValueError
        working = put(data["working"], root / "studio")
        archive = put(data["archive"], root / "vault")
        # Renamed photos are recovery candidates, never implicit approvals.
        overflow = root / "renamed"
        overflow.mkdir()
        for key, p in working.items():
            if key not in names:
                p.rename(overflow / key)
        note = data.get("note", "")
        if not isinstance(note, str) or len(note) > 500:
            raise ValueError
        dest = root / "out"
        r = recover(
            rows,
            [working.get(k) for k in names],
            [overflow, root / "vault"],
            dest,
            note,
            reviewed_note=data.get("reviewedNote"),
        )

        def encode(name):
            return (
                base64.b64encode((dest / name).read_bytes()).decode() if name else None
            )

        r.setdefault("notePolicy", classify(note))
        return dict(
            report=r,
            pdf=encode(r["afterPdf"]),
            proof=None if r["hold"] else encode(r["beforePdf"]),
        )
