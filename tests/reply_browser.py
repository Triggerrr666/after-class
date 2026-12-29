"""Exercise the saved club-reply workflow without a server or model.

Run python -B tests/reply_browser.py chromium webkit with Playwright and icalendar.
The test opens the shipped review, including its original evidence, offline.
"""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from icalendar import Calendar
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "docs" / "scope" / "week.html").as_uri()


def exercise(page, language, mobile, folder):
    loc = page.locator
    errors = []
    page.set_default_timeout(5000)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "request",
        lambda req: errors.append(req.url) if req.url.startswith("http") else None,
    )
    page.goto(f"{PAGE}#{language}/stage")
    original = loc("#payload").text_content()
    manual = "手动录入" if language == "zh" else "your entry"

    def press(selector):
        target = loc(selector)
        if mobile:
            target.tap()
        else:
            target.click()

    def select(key):
        press(f'.slot[data-select="{key}"]')

    def layout():
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        controls = loc("#detail input, #detail select, #detail button, #detail .attest")
        assert controls.evaluate_all("""els => els.every(el => {
            const box = el.getBoundingClientRect();
            return !box.width || (box.left >= -1 && box.right <= innerWidth + 1);
        })""")

    def evidence():
        press("#trace")
        text = loc("#traceData").text_content()
        press("#close")
        return text

    def calendar(*expected):
        if not expected:
            assert loc("#export").is_disabled()
            assert not loc("#printout tbody tr").count()
            return
        with page.expect_download() as download:
            press("#export")
        assert not loc("#changes li").count()
        path = folder / "checked.ics"
        download.value.save_as(path)
        raw = path.read_bytes()
        assert max(map(len, raw.split(b"\r\n"))) <= 75
        events = Calendar.from_ical(raw).walk("VEVENT")
        assert len(events) == loc("#printout tbody tr").count() == len(expected)
        assert len({str(v["UID"]) for v in events}) == len(expected)
        for i, (event, item) in enumerate(zip(events, expected)):
            name, start, place, adult, entered = item
            assert event.decoded("DTSTART").isoformat(timespec="minutes") == start
            assert str(event["LOCATION"]) == place
            assert str(event["SUMMARY"]).endswith(f"{name} · {adult}")
            assert str(event["CLASS"]) == "PRIVATE"
            assert not event.get("ATTENDEE")
            description = str(event.get("DESCRIPTION", ""))
            if entered:
                assert (
                    "手动录入" if language == "zh" else "Manually entered"
                ) in description
            else:
                assert not description
            row = loc("#printout tbody tr").nth(i)
            cells = row.locator("td").all_text_contents()
            assert cells[1:3] == [name, place] and cells[4] == adult
            assert cells[3].startswith(start[-5:]) and (manual in cells[3]) == entered
        assert b"parent meeting" not in raw and b"Does that mean" not in raw

    def record(time=None):
        press("#reply summary")
        assert not loc("#replyChecked").is_checked()
        assert loc("#recordReply").is_disabled()
        if time is None:
            loc("#replyKind").select_option("off")
            assert loc("#clockEntry").is_hidden()
        else:
            loc("#replyAt").fill(time)
        press("#replyChecked")
        layout()
        press("#recordReply")
        if time == "16:55" and loc("#reassign").count():
            for selector in ("#route .deficit", "#reassign"):
                assert loc(selector).evaluate(
                    "el => el.getBoundingClientRect().top>=0 && el.getBoundingClientRect().bottom<=innerHeight"
                ), selector
        assert loc("#removeReply").is_visible()
        assert not loc(".slot.approved[aria-pressed=true]").count()
        assert not loc("#draft").count()
        assert manual in loc("#detail .times").inner_text().lower()
        badge = loc(".slot[aria-pressed=true] .old")
        assert badge.is_visible() and manual in badge.inner_text().lower()
        layout()
        # Inspect the original reading before any follow-up action. On short screens,
        # auto-scrolling to a different button may leave it under the same fingertip.
        assert "SparkACEHarness" in evidence()

    stage = ("Theatre", "2027-01-11T16:55", "North Gate", "Alex", True)
    swim = ("Swim club", "2027-01-11T17:05", "Pool", "Jo", False)
    choir = ("Choir", "2027-01-13T16:20", "North Gate", "Jo", True)
    drawing = ("Art studio", "2027-01-14T16:20", "North Gate", "Jo", True)

    # A reviewed deferral must not carry its approval into the new entry.
    assert loc("#questions li").count() == 3
    assert "Theatre" not in loc("#draft").input_value()
    before = evidence()
    press("#confirm")
    calendar()
    select("swim")
    press("#confirm")
    calendar(("Swim club", "2027-01-11T17:05", "Pool", "Alex", False))
    select("choir")
    record("16:20")
    calendar(("Swim club", "2027-01-11T17:05", "Pool", "Alex", False))
    press("#confirm")
    select("stage")
    record("16:55")
    assert evidence() == before and "16:55" not in before
    assert "15" in loc("#route .deficit").inner_text()
    assert loc("#questions li").count() == 1 and loc("#confirm").is_disabled()
    calendar(choir)
    press("#reassign")
    assert loc("#adult").input_value() == "1"
    calendar(choir)
    press("#confirm")
    press("#next")
    assert loc("#detailName").inner_text() == "Theatre"
    press("#confirm")
    calendar(stage, swim, choir)
    page.emulate_media(media="print")
    assert loc("#printout").is_visible() and loc("#detail").is_hidden()
    assert "parent meeting" not in loc("#printout").inner_text()
    page.emulate_media(media="screen")
    press("#removeReply")
    assert loc("#draft").is_visible() and loc("#questions li").count() == 2
    gone = loc('#changes li[data-change="removed"]')
    assert gone.count() == 1
    assert "16:55 · Alex" in gone.inner_text()
    assert "Theatre" in gone.inner_text() and "North Gate" in gone.inner_text()
    assert "parent meeting" not in loc("#changes").inner_text()
    layout()
    assert evidence() == before
    calendar(swim, choir)

    # Hold a timed proposal and resolve it as no pickup. Discard restores the hold.
    select("swim")
    press("#hold")
    record()
    assert not loc("#adult").count()
    calendar(choir)
    press("#confirm")
    section = "已确认无需接送" if language == "zh" else "No pickup needed"
    printed = loc("#printout p").filter(has_text=section).text_content()
    assert "Swim club" in printed and manual in printed
    calendar(choir)
    press("#removeReply")
    assert loc("#confirm").is_hidden() and loc("#draft").is_visible()
    press("#hold")
    assert "17:05" in loc("#detail .times").inner_text()
    calendar(choir)

    # A held cancellation may become a timed entry, with the original proof intact.
    select("drawing")
    old = evidence()
    press("#hold")
    record("16:20")
    assert evidence() == old
    calendar(choir)
    press("#confirm")
    assert "Art studio" in loc('#changes li[data-change="added"]').inner_text()
    calendar(choir, drawing)
    press("#removeReply")
    press("#hold")
    assert not loc("#adult").count()
    calendar(choir)
    select("code")
    assert loc("#pickTime").count() == 1 and not loc("#reply").count()
    assert loc("#payload").text_content() == original
    layout()
    page.reload()
    assert loc("#questions li").count() == 3 and not loc(".slot.approved").count()
    assert not loc("#changes li").count()
    select("choir")
    assert loc("#draft").count() and not loc("#removeReply").count()
    calendar()

    # Invalid clocks, changing a checked time and changing the answer all fail closed.
    select("stage")
    press("#reply summary")
    field = loc("#replyAt")
    for invalid in ("9:05", "24:00", "17:60", "17:05 PM", "17:050"):
        field.fill(invalid)
        press("#replyChecked")
        assert loc("#recordReply").is_disabled(), invalid
    field.fill("16:30")
    press("#replyChecked")
    assert loc("#recordReply").is_enabled()
    field.fill("16:35")
    assert not loc("#replyChecked").is_checked() and loc("#recordReply").is_disabled()
    press("#replyChecked")
    loc("#replyKind").select_option("off")
    assert not loc("#replyChecked").is_checked() and loc("#recordReply").is_disabled()
    loc("#replyKind").select_option("time")
    assert field.input_value() == ""
    field.fill("16:35")
    press("#replyChecked")
    layout()

    # A single held Enter key produces a repeated keydown before the keyup.
    loc("#recordReply").focus()
    page.keyboard.down("Enter")
    page.keyboard.down("Enter")
    page.keyboard.up("Enter")
    assert loc("#removeReply").count() == 1
    assert not loc(".slot.approved").count(), (
        "Key repeat approved a newly recorded reply"
    )
    calendar()

    if mobile and page.viewport_size["width"] == 390:
        # Align Save with the button that will replace it after the form collapses.
        # Both native touch events must be sent to exactly the same screen position.
        for selector in ("#confirm", "#removeReply"):
            target = loc(selector).bounding_box()
            x = round(target["x"] + target["width"] / 2)
            y = round(target["y"] + target["height"] / 2)
            loc("#removeReply").press("Enter")
            press("#reply summary")
            loc("#replyAt").fill("16:35")
            press("#replyChecked")
            loc("#recordReply").evaluate(
                """(el, y) => {
                const box = el.getBoundingClientRect();
                window.scrollBy(0, box.y + box.height / 2 - y);
            }""",
                y,
            )
            page.touchscreen.tap(x, y)
            page.touchscreen.tap(x, y)
            assert loc("#removeReply").count() == 1, (
                "Second tap discarded a fresh reply"
            )
            assert not loc(".slot.approved").count(), (
                "Second tap approved a fresh reply"
            )
            assert (
                page.evaluate(
                    "([x,y]) => document.elementFromPoint(x,y)?.closest('button')?.id",
                    [x, y],
                )
                == selector[1:]
            ), "The second tap must exercise the replacement button"
            calendar()

    press("#confirm")
    calendar(("Theatre", "2027-01-11T16:35", "North Gate", "Alex", True))
    page.once("dialog", lambda dialog: dialog.accept())
    press("#reset")
    calendar()
    assert not loc("#changes li").count()
    assert loc("#draft").count() and not loc("#removeReply").count()
    assert loc("#payload").text_content() == original
    layout()


def keyboard_recheck(page):
    """A shorter button is replaced with the (longer) club-reply form."""
    loc = page.locator
    for width, height, language in ((1280, 720, "zh"), (1366, 820, "en")):
        page.goto("about:blank")
        page.set_viewport_size({"width": width, "height": height})
        page.goto(f"{PAGE}#{language}/stage/reply")
        loc("#replyAt").fill("16:55")
        loc("#replyChecked").check()
        for action in ("recordReply", "reassign", "confirm", "next", "confirm"):
            loc("#" + action).press("Enter")
        assert loc("#detailName").inner_text() == "Theatre"
        assert loc("#printout tbody tr").count() == 2
        assert not loc("#changes li").count()
        with page.expect_download() as original:
            loc("#export").click()
        original_bytes = original.value.path().read_bytes()
        loc("#removeReply").focus()
        page.keyboard.press("Enter")
        assert loc("#printout tbody tr").count() == 1
        summary = loc("#reply summary")
        assert summary.evaluate("el => el === document.activeElement")
        area = summary.bounding_box()
        assert 0 <= area["y"] <= height - area["height"], (language, area, height)
        page.keyboard.press("Enter")
        assert loc("#reply").evaluate("el => el.open")
        assert loc("#replyAt").input_value() == ""
        assert not loc("#replyChecked").is_checked()
        # A revised trip is initially absent, then replaces the old selection.
        assert "16:55" in loc('#changes li[data-change="removed"]').inner_text()
        loc("#replyAt").fill("16:35")
        loc("#replyChecked").check()
        loc("#recordReply").press("Enter")
        loc("#adult").select_option("1")
        assert loc('#changes li[data-change="removed"]').count() == 1
        loc("#confirm").press("Enter")
        diff = loc('#changes li[data-change="changed"]')
        for _ in range(2):
            assert (
                "16:55 · Alex" in diff.inner_text()
                and "16:35 · Jo" in diff.inner_text()
            )
            assert loc("#changes li").count() == 1
            loc("#lang").click()
        page.emulate_media(media="print")
        assert loc("#changes").is_hidden()
        assert "16:55" not in loc("#printout").inner_text()
        page.emulate_media(media="screen")
        with page.expect_download() as revised:
            loc("#export").click()
        assert not loc("#changes li").count()
        assert original.value.path().read_bytes() == original_bytes
        for raw, clock, adult in [
            (original_bytes, "16:55", "Alex"),
            (revised.value.path().read_bytes(), "16:35", "Jo"),
        ]:
            events = Calendar.from_ical(raw).walk("VEVENT")
            assert len(events) == 2
            assert str(events[0]["SUMMARY"]).endswith("Theatre · " + adult)
            assert events[0].decoded("DTSTART").strftime("%H:%M") == clock
            assert "parent meeting" not in raw.decode()


def main():
    with sync_playwright() as pw:
        for engine in sys.argv[1:] or ["chromium"]:
            options = {}
            if engine == "chromium":
                mac = Path(
                    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
                )
                default = str(mac) if mac.exists() else None
                options["executable_path"] = os.getenv("AC_BROWSER") or default
                options["args"] = [
                    "--disable-background-networking",
                    "--disable-sync",
                    "--no-first-run",
                ]
            browser = getattr(pw, engine).launch(headless=True, **options)
            try:
                for width, height, lang in [
                    (1440, 900, "en"),
                    (390, 844, "zh"),
                    (320, 568, "en"),
                ]:
                    mobile = width <= 500
                    page = browser.new_page(
                        viewport={"width": width, "height": height},
                        offline=True,
                        locale="zh-CN" if lang == "zh" else "en-US",
                        accept_downloads=True,
                        is_mobile=mobile,
                        has_touch=mobile,
                    )
                    try:
                        with TemporaryDirectory() as folder:
                            exercise(page, lang, mobile, Path(folder))
                            if not mobile:
                                keyboard_recheck(page)
                            print(
                                engine, width, lang, "reply handoff passed", flush=True
                            )
                    finally:
                        page.close()
            finally:
                browser.close()


if __name__ == "__main__":
    main()
