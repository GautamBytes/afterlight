import argparse
import json
import secrets
import shutil
import tempfile
from pathlib import Path

from PIL import ImageOps

from engine import approve, digest, photo, recover

BASE = Path(__file__).resolve().parent
SAMPLE = BASE / "sample"
TITLES = [
    "The Couple",
    "The Rings",
    "The Bouquet",
    "The Vows",
    "The Reception",
    "The Cake",
]
ALBUM = {
    "title": "Mira & Jules",
    "photos": [
        {"title": name, "url": f"/sample/{i}.jpg"} for i, name in enumerate(TITLES, 1)
    ],
    "note": "Please double-check the rings and the last edit of the vows.",
}
FILES = [SAMPLE / f"{n}.jpg" for n in range(1, 7)]
FAULTS = {"swap", "stale", "missing", "corrupt", "lost", "ok", "reencode"}


def rehearse(faults, note, out, folder=None, *, reviewed_note=None):
    if (
        not isinstance(faults, list)
        or len(faults) != len(FILES)
        or any(not isinstance(f, str) or f not in FAULTS for f in faults)
    ):
        raise ValueError("Choose one failure per photograph")
    if not isinstance(note, str) or len(note) > 600:
        raise ValueError("Use a short note")
    record = json.loads((SAMPLE / "approval.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        archive = root / "archives"
        mirror = root / "mirror"
        mirror.mkdir()
        if not folder:
            archive.mkdir()
        working = []
        for i, (p, fault) in enumerate(zip(FILES, faults)):
            q = root / p.name
            working.append(q)
            if not folder and fault not in ("lost", "reencode"):
                location = mirror if fault in ("missing", "stale") else archive
                shutil.copyfile(p, location / (secrets.token_hex(4) + ".jpg"))
            if fault == "ok":
                shutil.copyfile(p, q)
            elif fault == "swap":
                other = next(
                    (
                        idx
                        for step in range(1, len(FILES))
                        if faults[idx := (i + step) % len(FILES)] != "lost"
                    ),
                    None,
                )
                if other is None:
                    ImageOps.mirror(photo(p.read_bytes())).save(q, "JPEG")
                else:
                    shutil.copyfile(FILES[other], q)
            elif fault == "reencode":
                raw = p.read_bytes()
                q.write_bytes(raw[:2] + b"\xff\xfe\x00\x06test" + raw[2:])
            elif fault == "stale":
                ImageOps.grayscale(photo(p.read_bytes())).save(q, "JPEG", quality=80)
            elif fault == "corrupt":
                q.write_bytes(p.read_bytes()[:70])
        if not folder:
            ImageOps.grayscale(photo(FILES[0].read_bytes())).save(archive / "draft.jpg")
            return recover(record, working, [archive, mirror], out, note, reviewed_note=reviewed_note)
        from box_source import fetch_box

        present = {digest(p.read_bytes()) for p in working if p.exists()}
        needed = [s for s,f in zip(record,faults) if s["sha256"] not in present and f!='lost']
        wanted = (
            {s["boxSha1"] for s in needed}
            if all("boxSha1" in s for s in needed)
            else None
        )
        audit = {}
        fetch_box(folder, archive, wanted_sha1=wanted, evidence=audit)
        result = recover(record, working, archive, out, note, "Box", reviewed_note=reviewed_note)
        result["transport"] = audit
        (out / "report.json").write_text(json.dumps(result, indent=2))
        return result


def main():
    a = argparse.ArgumentParser(
        description="Recover approved photos into a fresh proof directory."
    )
    sub = a.add_subparsers(dest="command", required=True)
    init = sub.add_parser("approve")
    init.add_argument("folder", type=Path)
    init.add_argument("manifest", type=Path)
    init.add_argument("--allow-identical-pixels", action="store_true")
    run = sub.add_parser("recover")
    run.add_argument("manifest", type=Path)
    run.add_argument("working", type=Path)
    run.add_argument("archive", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--fallback", type=Path, action="append", default=[])
    run.add_argument("--note", default="")
    demo = sub.add_parser("demo")
    demo.add_argument("output", type=Path)
    demo.add_argument("--box-folder")
    demo.add_argument("--fault", choices=sorted(FAULTS), default="swap")
    args = a.parse_args()
    if args.command == "approve":
        files = sorted(
            p
            for p in args.folder.iterdir()
            if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
        )
        rows = approve(files, [p.stem for p in files])
        for row, p in zip(rows, files):
            row.update(file=p.name, allowPixels=args.allow_identical_pixels)
        with args.manifest.open("x") as fp:
            json.dump(rows, fp, indent=2)
        return
    if args.command == "recover":
        rows = json.loads(args.manifest.read_text())
        if any(
            Path(x["file"]).name != x["file"] or x["file"] in ("", ".", "..")
            for x in rows
        ):
            a.error("Unsafe manifest filename")
        result = recover(
            rows,
            [args.working / x["file"] for x in rows],
            [args.archive, *args.fallback],
            args.output,
            args.note,
        )
    else:
        if args.box_folder and args.fault == "lost":
            a.error("Use an archive without matching files to simulate loss on Box")
        result = rehearse(
            [args.fault] + ["ok"] * 5, ALBUM["note"], args.output, args.box_folder
        )
    print(result["summary"])
    if result["status"] == "blocked":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
