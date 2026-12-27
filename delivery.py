"""Create-only delivery of a verified sample album to a private Box folder."""

import hashlib
import http.client
import json
import re
import secrets
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from box_source import BoxError, _gateway, _ID
from engine import digest, inspect_pdf, valid_record

MANIFEST = Path(__file__).resolve().parent / "sample" / "approval.json"
FOLDER = re.compile(r"Afterlight Delivery(?:[ _-][a-zA-Z0-9 _-]{1,80})?", re.I)


def _require(ok, reason="Box returned an unexpected response. Delivery unconfirmed."):
    if not ok:
        raise BoxError(reason)


def _request(url, data=None, mime="application/json"):
    target = urlsplit(url)
    _require(
        target.scheme == "http"
        and target.netloc == "sprite.internal"
        and not target.fragment
    )
    conn = http.client.HTTPConnection("sprite.internal", timeout=35)
    try:
        path = target.path + ("?" + target.query if target.query else "")
        conn.request(
            "POST" if data is not None else "GET", path, data, {"Content-Type": mime}
        )
        with conn.getresponse() as res:
            if res.status not in (200, 201, 409):
                raise BoxError(f"Box delivery failed (HTTP {res.status}).")
            body = json.loads(res.read(131073))
            _require(isinstance(body, dict))
            return res.status, body
    finally:
        conn.close()


def _gateway_url():
    try:
        return _gateway()
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ):
        raise BoxError("Cannot locate the dedicated Box connector.") from None


def _object_id(status, response, kind, name):
    if status == 409:
        _require(response.get("code") == "item_name_in_use")
        existing = response["context_info"]["conflicts"]
        if isinstance(existing, list):
            _require(len(existing) == 1)
            existing = existing[0]
        item = existing
    else:
        _require(status == 201)
        if kind == "file":
            _require(len(response["entries"]) == 1)
            item = response["entries"][0]
        else:
            item = response
    _require(
        item["type"] == kind and item["name"] == name and _ID.fullmatch(item["id"])
    )
    return item["id"]


def _folder(base, folder, name=None):
    status, obj = _request(
        f"{base}/folders/{folder}?fields=id,name,parent,shared_link,has_collaborations"
    )
    _require(
        status == 200
        and obj["id"] == folder
        and obj["parent"]["id"] == "0"
        and FOLDER.fullmatch(obj["name"])
        and (name is None or name == obj["name"])
        and obj["shared_link"] is None
        and obj["has_collaborations"] is False,
        "Select a private Afterlight Delivery folder in the Box root.",
    )


def create_folder(name: str) -> str:
    _require(
        isinstance(name, str) and FOLDER.fullmatch(name),
        "Choose an Afterlight Delivery folder name.",
    )
    base = _gateway_url()
    try:
        status, obj = _request(
            base + "/folders",
            json.dumps({"name": name, "parent": {"id": "0"}}).encode(),
        )
        folder = _object_id(status, obj, "folder", name)
        _folder(base, folder, name)
        return folder
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OSError,
        http.client.HTTPException,
    ):
        raise BoxError(
            "Cannot confirm private delivery folder. Retry with the same name."
        ) from None


def _upload(base, folder, name, body, mime):
    boundary = secrets.token_hex(24)
    attrs = json.dumps(dict(name=name, parent=dict(id=folder)))
    packet = (
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="attributes"\r\n\r\n{attrs}\r\n'
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        ).encode()
        + body
        + f"\r\n--{boundary}--\r\n".encode()
    )
    status, response = _request(
        base.removesuffix("/2.0") + "/upload/files/content",
        packet,
        "multipart/form-data; boundary=" + boundary,
    )
    file_id = _object_id(status, response, "file", name)
    code, meta = _request(
        f"{base}/files/{file_id}?fields=id,name,parent,size,sha1,shared_link"
    )
    expected = hashlib.sha1(body, usedforsecurity=False).hexdigest()
    _require(
        code == 200
        and meta["id"] == file_id
        and meta["name"] == name
        and meta["parent"]["id"] == folder
        and meta["sha1"].lower() == expected
        and meta["size"] == len(body)
        and meta["shared_link"] is None,
        "Box file differs from approved bytes or destination. Nothing was overwritten.",
    )
    return dict(
        id=file_id,
        name=name,
        size=len(body),
        sha1=expected,
        sha256=digest(body),
        reused=status == 409,
    )


def _payload(out, records=None):
    pdf = out / "after.pdf"
    report = out / "report.json"
    for path, limit in [(report, 512 * 1024), (pdf, 16 * 1024 * 1024)]:
        _require(
            not path.is_symlink()
            and path.is_file()
            and 0 < path.stat().st_size <= limit,
            "A verified local proof and report are required.",
        )
    data = pdf.read_bytes()
    r = json.loads(report.read_bytes())
    if records is None:
        records = json.loads(MANIFEST.read_bytes())
    _require(valid_record(records), "Invalid trusted reference.")
    _require(
        r["hold"] is False
        and (
            (r["notePolicy"] == "clear" and r["noteReviewed"] is False)
            or (r["notePolicy"] == "review" and r["noteReviewed"] is True)
        )
        and r["status"] in ("restored", "verified")
        and r["requests"] == []
        and r["afterPdf"] == "after.pdf"
        and r["pdfSha256"] == digest(data)
        and len(records) == len(r["pages"]) == len(r["finalMatches"])
        and all(x is True for x in r["finalMatches"])
        and r["approvedRenders"] == [x["render"] for x in records]
        and all(
            p["verified"] is True
            and p["expected"] == s["sha256"]
            and p["basis"] in ("bytes", "pixels")
            and (p["basis"] == "bytes" or s.get("allowPixels") is True)
            for p, s in zip(r["pages"], records)
        ),
        "Only a fully verified, unheld album can be delivered.",
    )
    with tempfile.TemporaryDirectory() as td:
        copy = Path(td) / "proof.pdf"
        copy.write_bytes(data)
        _require(all(inspect_pdf(copy, records)), "PDF render differs from approval.")
    clean = dict(
        status=r["status"],
        hold=False,
        notePolicy=r["notePolicy"],
        noteReviewed=r["noteReviewed"],
        pdfSha256=digest(data),
        verifiedPages=len(records),
        pages=[
            dict(
                page=i,
                verified=True,
                approvedSha256=row["sha256"],
                render=row["render"],
                basis=p["basis"],
            )
            for i, (p, row) in enumerate(zip(r["pages"], records), 1)
        ],
    )
    return data, json.dumps(clean, indent=2, sort_keys=True).encode()


def deliver(out: Path, destination: str, *, records=None) -> dict:
    _require(
        isinstance(destination, str) and _ID.fullmatch(destination),
        "Invalid Box delivery folder.",
    )
    try:
        pdf, report = _payload(Path(out), records)
        base = _gateway_url()
        _folder(base, destination)
        prefix = "Afterlight-" + digest(report)[:24]
        # Publish the report first, so an interrupted run cannot expose a PDF without its report.
        receipt = _upload(
            base, destination, prefix + ".json", report, "application/json"
        )
        album = _upload(base, destination, prefix + ".pdf", pdf, "application/pdf")
        return dict(folderId=destination, report=receipt, pdf=album, verified=True)
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OSError,
        http.client.HTTPException,
    ):
        raise BoxError(
            "Delivery unconfirmed. Retry this run unchanged to reconcile the pair."
        ) from None
