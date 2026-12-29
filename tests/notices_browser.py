"""Exercise the comparison and exported snapshot on a disconnected browser."""
from pathlib import Path
import os
import sys

from icalendar import Calendar
from playwright.sync_api import sync_playwright

folder = Path(__file__).resolve().parents[1] / "docs/notices"
output = Path(sys.argv[1]).resolve()
output.mkdir(parents=True, exist_ok=True)
mac = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
chrome = os.environ.get("AC_BROWSER") or (str(mac) if mac.exists() else None)


def exercise(browser, width, lang, engine):
    errors, requests = [], []
    p = browser.new_page(viewport={"width": width, "height": 910}, offline=True, accept_downloads=True)
    p.on("pageerror", lambda error: errors.append(str(error)))
    p.on("request", lambda req: requests.append(req.url) if req.url.startswith("http") else None)
    p.set_default_timeout(5000)
    loc = p.locator
    url = (folder / "index.html").as_uri()
    label = f"{engine}-{width}-{lang}"

    def check():
        assert not errors, errors
        assert not requests, requests
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), label

    p.goto(url + "#" + lang)
    check()
    assert "R07A" in loc("article").first.inner_text()
    assert loc("article").last.locator("dd").all_text_contents()[1:] == ["17:31", "17:31"]
    p.screenshot(path=output / (label + ".png"), full_page=True)
    loc("#skip").click()
    assert "17:20" in loc(".hint").first.inner_text()
    loc("#run").select_option("1")
    assert "F08B" in loc("article").last.inner_text()
    for i, n in enumerate((36, 32, 24)):
        loc("#run").select_option(str(i))
        assert loc("#dots button").count() == n // 2
        for j in range(n // 2):
            loc("#dots button").nth(j).press("Enter")
            assert loc("article").count() == 2
            assert loc("#index").text_content() == f"{j+1} / {n//2}"
            check()
    loc("#lang").click()
    loc("#lang").click()
    loc("#run").select_option("0")
    loc("article").first.locator("a").click()
    assert p.url.endswith("#" + lang + "/r07a")
    assert loc("#export").is_disabled()
    assert loc("#adult").count() == 0
    q = loc("#draft").input_value()
    assert "Session" not in q and "shuttle" not in q.lower()
    assert ("家长" if lang == "zh" else "parent") in q
    loc("#selectDraft").click()
    assert loc("#draft").evaluate("el=>el.selectionStart===0 && el.selectionEnd===el.value.length")
    loc("#confirm").click()
    assert loc("#export").is_disabled()
    loc('.slot[data-select="r07b"]').click()
    assert ("接送车" if lang == "zh" else "ride") in loc(".reason").inner_text()
    loc("#confirm").click()
    assert loc("#export").is_enabled()
    check()
    with p.expect_download() as download:
        loc("#export").click()
    dest = output / (label + ".ics")
    download.value.save_as(dest)
    events = Calendar.from_ical(dest.read_bytes()).walk("VEVENT")
    assert len(events) == 1
    assert events[0].decoded("DTSTART").strftime("%F %H:%M") == "2027-01-20 17:31"
    assert "Session 14" in events[0]["SUMMARY"]
    loc("#hold").click()
    assert loc("#export").is_disabled()
    for ident in ("r01b", "r02b", "r15a"):
        loc('.slot[data-select="' + ident + '"]').click()
        assert loc("#adult").count() == 0
        assert loc("#draft").input_value() != q
        loc("#confirm").click()
        assert loc("#export").is_disabled()
        check()
    print(label, "all 46 pairs, local questions, one event at 17:31 and revocation passed", flush=True)
    p.close()


with sync_playwright() as pw:
    for engine in sys.argv[2:] or ["chromium"]:
        browser = (pw.chromium.launch(executable_path=chrome, headless=True,
                    args=["--disable-background-networking", "--disable-sync", "--no-first-run"])
                   if engine == "chromium" else pw.webkit.launch(headless=True))
        for width, lang in [(1440, "en"), (390, "zh"), (320, "en")]:
            exercise(browser, width, lang, engine)
        browser.close()
