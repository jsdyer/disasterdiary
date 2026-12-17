"""Exercise the built site at its Pages subpath, without live API requests."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import tempfile
import threading
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def test(browser, base, screenshots):
    page = browser.new_page(viewport={"width": 1280, "height": 1050})
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/assets/tool-metrics.js", lambda route: route.fulfill(body="", content_type="text/javascript"))
    page.goto(base)
    find = page.locator
    expect(find("#name")).to_contain_text("Fiona")
    expect(find("#count")).to_have_text("1,048 records")
    assert "eventId=1587&eventTypes=%27HU%27" in find("#reference").get_attribute("href")
    expect(find("#bars button")).to_have_count(13)
    expect(find("#related a").nth(1)).to_have_attribute("href", "https://coolcode.ca/stormtracks/#storm=2022257N16312&gauge=2022-09-24T08%3A00%3A00Z")
    expect(find("#related a").last).to_have_attribute("href", "https://coolcode.ca/weatherarchive/?a=8202251&from=2022-09-23&through=2022-09-25&metric=MEAN_TEMPERATURE")
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.screenshot(path=str(screenshots / "desktop.png"))
    find("#type").select_option("FL")
    expect(find("#count")).to_have_text("344 records")
    find("#region").select_option("MB")
    find("#bars button").nth(9).click()
    find("#query").fill("Red River")
    expect(find("#name")).to_have_text("Red River flood")
    find("#matches button").first.click()
    assert page.url.endswith("#event=266")
    with page.expect_download() as download:
        find("#download").click()
    assert "266,\"1997-04-22\"" in download.value.path().read_text(encoding="utf-8-sig")
    find("#query").fill("<img src=x>")
    expect(find("#empty")).to_be_visible()
    expect(find("#workspace")).to_be_hidden()
    assert find("img").count() == 0
    find("#reset").click()
    find("#next").click()
    expect(find("#page")).to_contain_text("9–16")
    find("#sort").select_option("asc")
    expect(find("#stamp")).to_contain_text("1900")
    page.goto(base+"#event=1384")
    expect(find("#story")).to_contain_text("1914")
    page.goto(base+"#event=123456")
    expect(find("#notice")).to_be_visible()
    page.set_viewport_size({"width": 375, "height": 844})
    page.goto(base)
    page.reload()
    expect(find("#name")).to_contain_text("Fiona")
    assert find("#query").bounding_box()["y"] < 500
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.screenshot(path=str(screenshots / "mobile.png"))
    find("#query").fill("Fort McMurray")
    find("#type").select_option("WF")
    find("#matches button[data-id='1135']").click()
    expect(find("#figures")).to_contain_text("90,000")
    assert page.url.endswith("#event=1135")
    page.reload()
    expect(find("#name")).to_have_text("Fort McMurray wildfire")
    page.screenshot(path=str(screenshots / "mobile-event.png"))
    for size in (320, 390, 681, 820, 1024):
        page.set_viewport_size({"width": size, "height": 860})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), size
    page.route("**/data/events.json", lambda route: route.fulfill(body="[]", content_type="application/json"))
    page.reload()
    expect(find("#loading")).to_contain_text("could not open")
    expect(find("#archive")).to_be_hidden()
    assert not errors, errors


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / "dist", Path(temporary) / "disasterdiary")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=temporary))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get("CHROME_BIN"))
                test(browser, f"http://127.0.0.1:{server.server_port}/disasterdiary/", screenshots)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
