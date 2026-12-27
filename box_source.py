"""Read one dedicated flat Box archive through the Sprites 2 gateway."""

import hashlib
import http.client
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlencode, urlsplit

MAX_FILES = 64
MAX_FILE = 12 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
_ID = re.compile(r"[1-9][0-9]{0,23}")


class BoxError(RuntimeError):
    """Safe message for the caller. Keep URLs and provider responses private."""


def _gateway():
    result = subprocess.run(
        ["sprite-env", "connectors", "find", "box"],
        capture_output=True,
        check=True,
        timeout=8,
    )
    discovery = json.loads(result.stdout)
    if discovery["match"] != "connected" or len(discovery.get("candidates") or []) > 1:
        raise BoxError("Select one connected Box account on this Sprite.")
    gateway = discovery["connector"]["gateway_base_url"].rstrip("/")
    url = urlsplit(gateway)
    if (
        url.scheme != "http"
        or url.netloc != "sprite.internal"
        or url.query
        or url.fragment
        or ".." in url.path.split("/")
    ):
        raise BoxError("Unexpected Sprites gateway address.")
    return gateway if gateway.endswith("/2.0") else gateway + "/2.0"


class _File(NamedTuple):
    name: str
    file_id: str
    size: int
    checksum: str


class _Retry(Exception):
    pass


def _get(url, size, deadline, counts, *, download=False):
    for attempt in range(2):
        try:
            return _request(url, size, deadline, download)
        except _Retry as response:
            delay = response.args[0]
        except (TimeoutError, ConnectionResetError, http.client.RemoteDisconnected):
            delay = 1
        if attempt or counts["retries"] >= 3 or time.monotonic() + delay >= deadline:
            raise BoxError("Box is temporarily unavailable. Retry the import later.")
        counts["retries"] += 1
        time.sleep(delay)


def _request(url, size, deadline, download):
    for hop in range(2):
        target = urlsplit(url)
        if hop and (
            target.scheme != "https"
            or target.netloc != "dl.boxcloud.com"
            or target.fragment
            or not target.path.startswith("/d/")
        ):
            raise BoxError("Untrusted Box download redirect.")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise BoxError("Box import timed out.")
        connection = http.client.HTTPSConnection if hop else http.client.HTTPConnection
        client = connection(target.hostname, timeout=min(15, remaining))
        try:
            client.request(
                "GET", target.path + ("?" + target.query if target.query else "")
            )
            with client.getresponse() as response:
                if download and not hop and response.status == 302:
                    url = response.getheader("Location")
                    if not url:
                        raise BoxError("Box omitted its download location.")
                    continue
                if response.status in (408, 429, 500, 502, 503, 504):
                    delay = response.getheader("Retry-After")
                    if delay is not None and not re.fullmatch("[0-5]", delay):
                        raise BoxError("Box requested a pause. Retry the import later.")
                    raise _Retry(max(1, int(delay or 1)))
                if response.status != 200:
                    raise BoxError(f"Box request failed (HTTP {response.status}).")
                data = bytearray()
                while True:
                    if time.monotonic() >= deadline:
                        raise BoxError("Box import timed out.")
                    chunk = response.read1(min(65536, size + 1 - len(data)))
                    if not chunk:
                        return data
                    data.extend(chunk)
                    if len(data) > size:
                        raise BoxError("Box response exceeded its size limit.")
        finally:
            client.close()


def _items(base, folder_id, deadline, wanted, counts):
    params = {"fields": "id,type,name,size,sha1", "limit": 100, "usemarker": "true"}
    seen = set()
    total = 0
    markers = set()
    for _ in range(5):
        url = f"{base}/folders/{folder_id}/items?{urlencode(params)}"
        page = json.loads(_get(url, 256 * 1024, deadline, counts))
        if not isinstance(page["entries"], list):
            raise BoxError("Invalid Box folder listing.")
        for item in page["entries"]:
            if item["type"] != "file" or not item["name"].lower().endswith(
                (".jpg", ".jpeg")
            ):
                continue
            name, file_id, size = item["name"], item["id"], item["size"]
            if (
                not _ID.fullmatch(file_id)
                or not re.fullmatch(r"[\w][\w. ()-]{0,149}", name)
                or len(name.encode()) > 240
                or name.casefold() in seen
            ):
                raise BoxError("Unsafe or duplicate Box filename or ID.")
            if type(size) is not int or not 0 < size <= MAX_FILE:
                raise BoxError("Unsupported Box file size.")
            seen.add(name.casefold())
            checksum = item["sha1"].lower()
            if not re.fullmatch("[0-9a-f]{40}", checksum):
                raise BoxError("Invalid Box file checksum.")
            counts["listed"] += 1
            if counts["listed"] > MAX_FILES:
                raise BoxError("Box folder exceeds the file budget.")
            if wanted is not None and checksum not in wanted:
                counts["skipped"] += 1
                counts["avoidedBytes"] += size
                continue
            total += size
            if total > MAX_TOTAL:
                raise BoxError("Selected photos exceed the import budget.")
            counts["selected"] += 1
            yield _File(name, file_id, size, checksum)
        marker = page.get("next_marker")
        if marker is None:
            return
        if (
            not isinstance(marker, str)
            or not 1 <= len(marker) <= 2048
            or marker in markers
        ):
            raise BoxError("Invalid Box pagination.")
        markers.add(marker)
        params["marker"] = marker
    raise BoxError("Too many Box listing pages.")


def fetch_box(
    folder_id: str,
    destination: Path,
    *,
    wanted_sha1: set[str] | dict[str, str] | None = None,
    evidence: dict[str, int] | None = None,
) -> list[str]:
    """Import atomically, or isolate rejected copies for a watch with approved digests.

    A watch maps each Box SHA-1 hint to its required SHA-256 fingerprint.
    Ordinary imports provide a set of hints or no filter and remain all-or-nothing.
    """
    if not isinstance(folder_id, str) or not _ID.fullmatch(folder_id):
        raise BoxError("Specify a dedicated non-root Box folder ID.")
    approved = None
    if isinstance(wanted_sha1, dict):
        if not all(
            isinstance(hint, str) and re.fullmatch("[0-9a-f]{40}", hint)
            and isinstance(key, str) and re.fullmatch("[0-9a-f]{64}", key)
            for hint, key in wanted_sha1.items()
        ):
            raise BoxError("Invalid approved photo fingerprints.")
        approved = wanted_sha1
        wanted_sha1 = set(approved)
    if wanted_sha1 is not None:
        if not isinstance(wanted_sha1, (set, frozenset)) or not all(
            isinstance(h, str) and re.fullmatch(r"[0-9A-Fa-f]{40}", h)
            for h in wanted_sha1
        ):
            raise BoxError("Expected a set of 40-character Box checksums.")
        wanted_sha1 = {h.lower() for h in wanted_sha1}
    counts = dict(
        listed=0,
        selected=0,
        skipped=0,
        downloaded=0,
        bytes=0,
        avoidedBytes=0,
        retries=0,
    )
    accepted = []
    verified = set()
    if approved is not None:
        counts.update(rejectedCopies=0, redundantCopies=0)
    try:
        if destination.exists() or destination.is_symlink():
            raise BoxError("Box import needs a new directory.")
        base = _gateway() if wanted_sha1 is None or wanted_sha1 else None
        deadline = time.monotonic() + 90
        items = (
            list(_items(base, folder_id, deadline, wanted_sha1, counts)) if base else []
        )
        if not items and wanted_sha1 is None:
            raise BoxError("No JPEG candidates in the selected Box folder.")
        with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
            stage = Path(scratch) / "candidates"
            stage.mkdir(mode=0o700)
            for name, file_id, size, checksum in items:
                if checksum in verified:
                    counts["redundantCopies"] += 1
                    counts["avoidedBytes"] += size
                    continue
                data = _get(
                    f"{base}/files/{file_id}/content",
                    size,
                    deadline,
                    counts,
                    download=True,
                )
                counts["downloaded"] += 1
                counts["bytes"] += len(data)
                if (
                    len(data) != size
                    or not data.startswith(b"\xff\xd8\xff")
                    or hashlib.sha1(data, usedforsecurity=False).hexdigest() != checksum
                ):
                    if approved is None:
                        raise BoxError("Incomplete, changed or invalid Box JPEG candidate.")
                    counts["rejectedCopies"] += 1
                    continue
                if approved is not None:
                    if hashlib.sha256(data).hexdigest() != approved[checksum]:
                        counts["rejectedCopies"] += 1
                        continue
                    verified.add(checksum)
                with (stage / name).open("xb") as output:
                    output.write(data)
                accepted.append(name)
            if destination.exists() or destination.is_symlink():
                raise BoxError("Destination appeared during Box import.")
            stage.rename(destination)
        if evidence is not None:
            evidence.update(counts)
        return sorted(accepted)
    except BoxError:
        raise
    except (
        OSError,
        ValueError,
        TypeError,
        AttributeError,
        KeyError,
        RecursionError,
        subprocess.SubprocessError,
        http.client.HTTPException,
    ):
        pass
    raise BoxError(
        "Box import failed. Check the Sprites 2 connector, scope and folder."
    )
