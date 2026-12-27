import json
import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from afterlight import BASE, SAMPLE
from engine import inspect_pdf

URL = os.getenv("AFTERLIGHT_URL", "http://127.0.0.1:48637")
record = json.loads((SAMPLE / "approval.json").read_text())


def verify(browser, width, height):
    page = browser.new_page(viewport=dict(width=width, height=height))
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL + "/")
    q = page.locator
    expect(q("#strip button")).to_have_count(6)
    page.wait_for_function("Array.from(document.images).every(i=>i.complete)")
    page.screenshot(path=BASE / f"proof/studio-{width}.png", full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    q("#run").click()
    expect(q("#outcome")).to_have_text("Album restored", timeout=20000)
    link = q("#download").get_attribute("href")
    assert all(inspect_pdf(BASE / urlsplit(link).path.lstrip("/"), record))
    assert page.request.get(link).body().startswith(b"%PDF-")
    page.screenshot(path=BASE / f"proof/restored-{width}.png", full_page=True)
    q("#compareMode").click()
    q("#reveal").press("End")
    assert q("#reveal").input_value() == "100"
    q("#retry").click()
    q("#strip button").nth(3).click()
    q("#faults label").filter(has_text="All copies lost").click()
    q("#run").click()
    expect(q("#outcome")).to_have_text("Delivery blocked", timeout=20000)
    assert not q("#download").get_attribute("href")
    with page.expect_download() as checklist:
        q("#rescue").click()
    assert "The Vows" in checklist.value.path().read_text()
    path = q("#report").get_attribute("href")
    assert page.request.get(path.replace("report.json", "after.pdf")).status == 404
    assert page.request.get(path).json()["pages"][3]["verified"] == False
    page.reload()
    expect(q("#strip button")).to_have_count(6)
    q("#history").click()
    q(".record").last.click()
    expect(q("#outcome")).to_have_text("Album restored")
    q("#again").click()
    expect(q("#faultStory span")).to_have_count(3, timeout=20000)
    page.get_by_role("link", name="Fly proof").click()
    expect(q("#downloaded")).to_have_text("1 of 6")
    expect(q("#verified")).to_have_text("6/6")
    q("#details").click()
    expect(q("#count")).to_have_text("6 checked. 1 downloaded.")
    expect(q("#roll div")).to_have_count(6)
    page.screenshot(path=BASE / f"proof/cloud-{width}.png", full_page=True)
    expect(q("#verdict")).to_contain_text("The Couple")
    q("#tabs button").nth(1).click()
    expect(q("#verdict")).to_contain_text("The Rings")
    for file, expected in [
        ("before.pdf", "Damaged PDF"),
        ("after.pdf", "Verified recovered PDF"),
    ]:
        q("#candidate").set_input_files(BASE / "proof/selected" / file)
        expect(q("#check")).to_contain_text(expected)
    q("#candidate").set_input_files(
        dict(name="altered.pdf", mimeType="application/pdf", buffer=b"changed")
    )
    expect(q("#check")).to_contain_text("Unknown file")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.goto(URL + "/watch.html")
    expect(q("video")).to_have_count(2)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert page.request.get(URL + "/proof/watch/session/saved.json").json()["receipt"][
        "verified"
    ]
    page.goto(URL + "/personal.html")
    q("#photos").set_input_files([SAMPLE / "1.jpg", SAMPLE / "2.jpg"])
    with page.expect_download() as ref:
        q("#approve").click()
        q("#reference a").click()
    refpath = ref.value.path()
    rows = json.loads(refpath.read_text())
    page.reload()
    q("#manifest").set_input_files(
        dict(
            name="record.json", mimeType="application/json", buffer=refpath.read_bytes()
        )
    )
    expect(q("#message")).to_have_text("Reference loaded.")
    q("#client").fill("Maybe after the weekend?")
    q("#recover").click()
    expect(q("#reviewPanel")).to_be_visible()
    expect(q("#why")).to_contain_text("timing condition")
    q("#reviewed").check()
    q("#client").fill("")
    assert not q("#reviewed").is_checked()
    q("#working").set_input_files(SAMPLE / "2.jpg")
    q("#recover").click()
    expect(q("#message")).to_have_text("Delivery blocked")
    assert q("#links a").count() == 2
    expect(q("#links")).to_contain_text("Missing originals")
    q("#archive").set_input_files(SAMPLE / "1.jpg")
    q("#hold").check()
    q("#recover").click()
    expect(q("#summary")).to_contain_text("Client hold")
    assert q("#links a").count() == 1
    q("#hold").uncheck()
    with page.expect_download() as proof:
        q("#recover").click()
        page.get_by_text("Recovered album", exact=False).click()
    assert all(inspect_pdf(proof.value.path(), rows))
    with page.expect_request("**/api/personal") as req:
        q("#blackout").click()
    assert req.value.post_data_json["working"] == []
    expect(q("#message")).to_have_text("Delivery blocked")
    expect(q(".failedFrame")).to_have_count(1)
    expect(q("#risk")).to_contain_text("1 of 2")
    q("#extra").set_input_files(SAMPLE / "3.jpg")
    expect(q("#filterResult")).to_contain_text("No exact original")
    with page.expect_request("**/api/personal") as rerun:
        q("#extra").set_input_files(
            [SAMPLE / "4.jpg", SAMPLE / "2.jpg", SAMPLE / "5.jpg"]
        )
    again = rerun.value.post_data_json
    assert again["working"] == [] and len(again["archive"]) == 2
    assert again["archive"][1]["name"] == rows[1]["sha256"] + ".jpg"
    expect(q("#message")).to_have_text("Review the verified album")
    expect(q(".safeFrame")).to_have_count(2)
    page.screenshot(path=BASE / f"proof/personal-{width}.png", full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors, errors
    page.close()
    print(
        width,
        "PASS studio, PDF, refusal, history, evidence, custom reference, hold, verified recovery backup-only drill, selective rescan and recorded connector",
    )


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True)
    for w, h in [(1360, 850), (390, 844)]:
        verify(b, w, h)
    b.close()
