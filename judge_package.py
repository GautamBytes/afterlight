"""Build and exercise the self-contained browser demo without external connections."""

import base64
import hashlib
import tempfile
import zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parent
source = root / "judge"
out = root / "Afterlight-judge.zip"
pdf = (source / "media/album.pdf").read_bytes()
assert pdf == (root / "proof/watch/edition8/album.pdf").read_bytes()
(source / "offline-proof.js").write_text(
    "window.recordedProof='" + base64.b64encode(pdf).decode() + "';"
)
assets = [
    "index.html",
    "darkroom.css",
    "real.css",
    "real.js",
    "trial.js",
    "lab.js",
    "album.js",
    "offline-proof.js",
    "CREDITS.md",
    "media/vows.woff2",
    "media/display.woff2",
    "media/italic.woff2",
    "media/body.woff2",
    "media/note.wav",
    "media/story.mp4",
    "media/story.vtt",
    "media/uncut.webm",
    "media/receipt.json",
    "media/album.pdf",
]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name in assets:
        path = source / name
        assert path.is_file() and not path.is_symlink()
        z.write(path, name)
with (
    zipfile.ZipFile(out) as z,
    tempfile.TemporaryDirectory() as tmp,
    sync_playwright() as pw,
):
    assert not z.testzip()
    z.extractall(tmp)
    b = pw.chromium.launch(channel="chrome", headless=True)
    page = b.new_page(viewport={"width": 390, "height": 844})
    page.context.set_offline(True)
    issues = []
    page.on("pageerror", lambda e: issues.append(str(e)))
    page.on(
        "request",
        lambda req: issues.append(req.url) if req.url.startswith("http") else None,
    )
    page.goto((Path(tmp) / "index.html").as_uri())
    q = page.locator
    q("#archive").select_option("retry")
    q("#run").click()
    expect(q("#download")).to_be_visible()
    with page.expect_download() as saved:
        q("#download").click()
    assert saved.value.path().read_bytes() == pdf
    q("#archive").select_option("partial")
    q("#run").click()
    expect(q("#score")).to_contain_text("2/3")
    expect(q("#download")).to_be_hidden()
    assert page.locator("video").evaluate(
        "async v=>{v.muted=true;await v.play();v.pause();return v.duration>60}"
    )
    assert not issues, issues
    b.close()
    print(
        "Unzipped offline. Verified full PDF download, fallback, refusal and film playback with zero HTTP requests."
    )
