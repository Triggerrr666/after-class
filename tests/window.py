"""A flexible pickup is a human choice. Check both languages and a real export."""

from playwright.sync_api import sync_playwright
from icalendar import Calendar
from pathlib import Path
import os, sys

page = Path(sys.argv[1]).resolve().as_uri()
out = Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    mac = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    browser = pw.chromium.launch(
        executable_path=os.environ.get("AC_BROWSER") or (mac if Path(mac).exists() else None),
        headless=True,
        args=["--disable-background-networking", "--disable-sync", "--no-first-run"],
    )
    errors = []
    for width, height, lang, item, lo, hi, time in [
        (1440, 970, "en", "range", "16:40", "17:00", "16:47"),
        (390, 844, "zh", "window", "16:00", "16:30", "16:09"),
    ]:
        p = browser.new_page(
            viewport={"width": width, "height": height}, offline=True, accept_downloads=True
        )
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.set_default_timeout(5000)
        p.goto(page + "#" + lang + "/" + item)

        def loc(q):
            return p.locator(q)

        def capture(name):
            p.screenshot(path=out / (name + "-" + lang + ".png"), full_page=True)

        assert loc("#export").is_disabled()
        assert loc("#pickTime").input_value() == ""
        choices = loc("#pickTime option").evaluate_all("(rows)=>rows.map(x=>x.value)")
        assert choices[1] == lo and choices[-1] == hi
        assert all(lo <= v <= hi for v in choices[1:])
        assert loc("#questions li").count() == 7
        assert "7" in loc("#route").inner_text()
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        capture("window")
        loc("#pickTime").select_option(time)
        assert loc("#questions li").count() == 6
        assert loc("#export").is_disabled()
        loc("#confirm").click()
        assert loc("#export").is_enabled()
        with p.expect_download() as download:
            loc("#export").click()
        target = out / (item + ".ics")
        download.value.save_as(target)
        events = Calendar.from_ical(target.read_bytes()).walk("VEVENT")
        assert len(events) == 1
        assert events[0].decoded("DTSTART").strftime("%H:%M") == time
        loc("#pickTime").select_option(hi)
        assert loc("#export").is_disabled()
        loc("#pickTime").select_option("")
        assert loc("#questions li").count() == 7
        loc('.slot[data-select="move"]').click()
        assert loc("#pickTime").count() == 0
        assert loc("#adult").count() == 0
        assert ("Previous place" if lang == "en" else "原地点") in loc("#detail").inner_text()
        loc("#confirm").click()
        assert loc("#export").is_disabled()
        assert not errors, errors
        print("Read back", time, "for", lang, "and verified that a moved venue stays out.")
        p.close()
    browser.close()
