"""Check the offline report and its exported evidence in Chromium."""

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def check(source):
    data = json.loads(source.with_name("results.json").read_text(encoding="utf8"))
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROME_BIN"), args=["--disable-gpu"]
        )
        page = browser.new_page(viewport={"width": 1360, "height": 1150}, offline=True)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(6500)
        page.goto(source.resolve().as_uri())
        page.wait_for_selector("tbody button")
        assert page.locator("tbody button").count() == len(data["cases"])
        page.click("#guide")
        assert "paired" in page.inner_text("#body").lower()
        page.click("#close")
        page.select_option("#sort", "low")
        page.select_option("#filter", "weak")
        n = sum("after" in c for c in data["cases"].values())
        assert page.locator("tbody button").count() == n
        if n:
            page.locator("tbody button").first.click()
            assert page.locator(".phase").count() == 2
            page.locator(".phase").last.locator(".pairs button").last.click()
            assert (
                "the command failed"
                in page.locator(".phase").last.locator("pre").inner_text()
            )
            page.keyboard.press("Escape")
        page.select_option("#filter", "")
        page.select_option("#sort", "case")
        with page.expect_download() as dl:
            page.click("#download")
        assert json.loads(dl.value.path().read_text("utf8")) == data
        page.mouse.move(0, 0)
        if os.getenv("FIXSCORE_SCREENSHOT"):
            page.screenshot(path=os.environ["FIXSCORE_SCREENSHOT"], full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.body.scrollWidth") <= 390
        page.locator("tbody button").first.click()
        page.locator(".pairs button").first.click()
        assert page.evaluate(
            "document.querySelector('dialog').scrollWidth <= document.querySelector('dialog').clientWidth"
        )
        assert not errors, errors
        browser.close()
        print("Offline report passed desktop and mobile checks")


if __name__ == "__main__":
    check(Path(sys.argv[1] if len(sys.argv) > 1 else "examples/report.html"))
