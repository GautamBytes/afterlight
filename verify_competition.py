"""Test the planner, judge package and deliberate failure cases on loopback only."""

import json
import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from afterlight import BASE, SAMPLE
from engine import inspect_pdf

URL = os.getenv("AFTERLIGHT_URL", "http://127.0.0.1:48637")


def test(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 860})
    q = page.locator
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def gate(route):
        if urlsplit(route.request.url).hostname != "127.0.0.1":
            errors.append("Non-local request")
            route.abort()
        else:
            route.continue_()

    page.route("**/*", gate)
    page.goto(URL + "/judge/")
    expect(q("#frames button")).to_have_count(3)
    page.screenshot(path=BASE / f"proof/judge-{width}.png", full_page=True)
    expect(q("#archive")).to_have_value("retry")
    q("#run").click()
    expect(q("#download")).to_be_visible()
    expect(q("#reason")).to_contain_text("vault")
    expect(q("#path strong")).to_have_text([
        "Checked the working album", "Rejected the drive copy",
        "Found the approved portrait", "Recorded proof verified"
    ])
    q("#steps").screenshot(path=BASE / f"proof/timeline-{width}.png",animations="disabled")
    expect(q("#trace")).to_contain_text("Searching the vault")
    for fault in ["missing", "swap", "tamper"]:
        q("#fault").select_option(fault)
        q("#archive").select_option("partial")
        q("#run").click()
        expect(q("#score")).to_contain_text("2/3")
        expect(q("#path strong").last).to_have_text("Delivery blocked")
        expect(q("#path")).not_to_contain_text("Recorded proof verified")
        expect(q("#download")).to_be_hidden()
        q("#archive").select_option("full")
        q("#run").click()
        expect(q("#download")).to_be_visible()
        with page.expect_download() as result:
            q("#download").click()
        assert (
            result.value.path().read_bytes()
            == (BASE / "proof/watch/session/album.pdf").read_bytes()
        )
    q("#archive").select_option("none")
    data = (SAMPLE / "1.jpg").read_bytes()
    for content, count in [(data[:-1] + bytes([data[-1] ^ 1]), 2), (data, 3)]:
        q("#files").set_input_files(
            dict(name="renamed.jpg", mimeType="image/jpeg", buffer=content)
        )
        q("#run").click()
        expect(q("#score")).to_contain_text(f"{count}/3")
        if count == 3:
            expect(q("#download")).to_be_visible()
        else:
            expect(q("#download")).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    if width > 700:
        assert page.locator("video").evaluate(
            "async v=>{v.muted=true;await v.play();v.pause();return v.duration>60}"
        )
    if width > 700:
        page.route(
            "**/media/album.pdf",
            lambda route: route.fulfill(body=b"broken", content_type="application/pdf"),
        )
        q("#reset").click()
        q("#run").click()
        expect(q("#pdfState")).to_contain_text("locked")
        expect(q("#path strong").last).to_have_text("Proof withheld")
        expect(q("#path")).not_to_contain_text("Recorded proof verified")
        expect(q("#download")).to_be_hidden()
        page.unroute("**/media/album.pdf")
    page.goto(URL + "/strategy.html")
    routes = []
    for choice in (
        ["dessert", "jewelry", "damaged", "missing"]
        if width > 700
        else ["damaged", "missing"]
    ):
        q("#" + choice).evaluate("(e)=>e.click()")
        with page.expect_response(URL + "/api/strategy", timeout=45000) as response:
            q("#run").click()
        r = response.value.json()
        print(
            width,
            choice,
            r.get("priority"),
            r.get("matched"),
            [t["source"] for t in r["trace"]],
            flush=True,
        )
        expect(q("#trace li")).to_have_count(len(r["trace"]))
        assert r["matched"] == (5 if choice == "missing" else 6)
        if choice == "missing":
            assert not r["pdf"]
            expect(q("#pdf")).to_be_hidden()
        else:
            expect(q("#pdf")).to_be_visible()
            assert all(
                inspect_pdf(
                    BASE / r["pdf"].lstrip("/"),
                    json.loads((SAMPLE / "approval.json").read_text()),
                )
            )
        if choice in ["dessert", "jewelry"]:
            routes.append(r["trace"][0]["source"])
        if choice == "damaged":
            assert r["trace"][0]["rejected"]
            page.screenshot(path=BASE / f"proof/planner-{width}.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    if routes:
        assert len(set(routes)) == 2
    assert not errors, errors
    page.close()
    print(width, "judge, file tampering, PDF and routing passed", flush=True)


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True)
    for w in (1360, 390):
        test(b, w)
    b.close()
