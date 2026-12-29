"""Offline editor → reviewer → downloaded calendar, using constructed readings.

Run python tests/handoff_browser.py [chromium] [webkit] with Node, Playwright
and icalendar installed. The intercepted /run response uses the real Python
reviewer and page builder. This test does not run a model, Harness or server.
"""

import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from icalendar import Calendar
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skill"))
from review import clocks, review

ORIGIN = "http://after-class.test"
FILES = {
    "/": ("web/live.html", "text/html"),
    "/live.js": ("web/live.js", "text/javascript"),
    "/inputs.mjs": ("inputs.mjs", "text/javascript"),
    "/live.css": ("web/live.css", "text/css"),
    "/example.json": ("examples/week.json", "application/json"),
}


def club(key, place=0, time="16:00", day=0, text=None):
    notice = text or f"Please collect at {time}."
    return dict(
        id=key,
        name="Club " + key,
        place=place,
        day=day,
        adult=0,
        usual=time,
        notes=[["club", notice]],
    )


def week(*activities):
    return dict(
        weekOf="2026-12-28",
        adults=["Alex", "Jo"],
        places=["Maple Hall", "East Gym", "Theatre"],
        minutes=[[5, 25, 25], [25, 5, 5], [25, 5, 5]],
        activities=activities,
    )


def snapshot(folder, data, abstain):
    # Every synthetic activity has one or more club notes and no group chat.
    folder.mkdir()
    votes = []
    for a in data["activities"]:
        choice = "ask" if abstain else a["usual"]
        reading = dict(
            choice=choice, raw=choice, fixture=True, promptTokens=0, completionTokens=0
        )
        mentions = clocks(a["notes"][-1][1])
        votes.append(
            dict(
                id=a["id"],
                source=len(a["notes"]) - 1,
                choices=list(dict.fromkeys([*mentions, a["usual"], "ask", "off"])),
                passes=[reading] * (2 if abstain else 1),
            )
        )
    plan = review(data, votes, folder / "review.csv")

    def save(name, obj):
        (folder / name).write_text(
            json.dumps(obj, ensure_ascii=False), encoding="utf-8"
        )

    def entry(name):
        return dict(
            name=name, sha256=hashlib.sha256((folder / name).read_bytes()).hexdigest()
        )

    save("input.json", data)
    save("votes.json", votes)
    save("week.json", plan)
    proof = dict(
        mode="TEST ONLY — no inference",
        model="fixture",
        harness="not run",
        gateway="fixture",
        skill="review.py",
        checks={},
        elapsedMs=0,
        inputs=[entry("input.json"), entry("votes.json")],
        outputs=[entry("week.json"), entry("review.csv")],
    )
    save("proof.json", proof)
    subprocess.run(
        ["node", str(ROOT / "build.mjs"), str(folder)],
        env={**os.environ, "AC_TEST": "1"},
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return dict(
        kind="done", url="/review/" + folder.name, plan=plan, proof=proof, votes=votes
    )


def exercise(page, tmp):
    errors, pages = [], {}
    abstain = False
    loc = page.locator
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def intercept(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.url.startswith(ORIGIN + "/"):
            if path in FILES:
                name, mime = FILES[path]
                return route.fulfill(
                    path=str(ROOT / name), content_type=mime + "; charset=utf-8"
                )
            if path == "/run" and req.method == "POST":
                folder = tmp / str(len(pages))
                response = snapshot(folder, req.post_data_json["week"], abstain)
                pages[response["url"]] = folder
                return route.fulfill(
                    content_type="application/x-ndjson",
                    body=json.dumps(response) + "\n",
                )
            if path in pages:
                return route.fulfill(
                    path=str(pages[path] / "index.html"), content_type="text/html"
                )
        errors.append("Unexpected request " + req.url)
        route.abort()

    page.route("**/*", intercept)
    page.set_default_timeout(5000)

    def load(data):
        if page.url != ORIGIN + "/":
            page.goto(ORIGIN + "/")
            loc("#run:enabled").wait_for()
        loc("#file").set_input_files(
            dict(
                name="week.json",
                mimeType="application/json",
                buffer=json.dumps(data).encode(),
            )
        )
        page.wait_for_function("document.querySelector('#file').value === ''")

    def run(data, ask=False):
        nonlocal abstain
        abstain = ask
        load(data)
        loc("#run").click()
        loc("#open").wait_for()
        assert not errors, errors

    def open_review():
        loc("#open").click()
        loc("#route").wait_for()

    def select(key):
        loc(f'.slot[data-select="{key}"]').click()

    def approve(key):
        select(key)
        loc("#confirm").click()

    def download(button, name):
        with page.expect_download() as download:
            loc(button).click()
        dest = tmp / name
        download.value.save_as(dest)
        return dest.read_bytes()

    def events():
        return Calendar.from_ical(download("#export", "pickups.ics")).walk("VEVENT")

    # A failed import keeps the old input without publishing a stale result.
    good = week(club("a"))
    run(good)
    for bad in (
        {**good, "adults": ["Alex", "Alex "]},
        {**good, "adults": ["René", "Rene\u0301"]},
        {**good, "places": ["East Gym", "East  Gym", "Theatre"]},
        week({**club("b"), "adult": 2}),
        week({**club("b"), "adult": "1"}),
    ):
        load(bad)
        assert "not loaded" in loc("#out").inner_text()
        assert loc("#cards h3").first.inner_text() == "Club a"
        assert not loc("#open").count()

    # Exercise native maxlength behaviour, including edits to an already full notice.
    field = loc("#note0")
    full = "Please collect at 16:00. " + "a" * 475
    assert len(full) == 500
    field.fill(full)
    loc("#run").click()
    loc("#open").wait_for()
    field.focus()
    field.evaluate("e => e.setSelectionRange(e.value.length, e.value.length)")
    correction = " Correction. Pickup at 17:20 instead of 16:00."
    page.keyboard.insert_text(correction)
    assert field.input_value() == full + correction
    assert not loc("#open").count() and "500" in loc("#invalid").inner_text()
    assert loc("#save").is_disabled() and loc("#run").is_disabled()
    field.fill("")
    page.keyboard.insert_text(full + correction)
    assert field.input_value() == full + correction
    assert loc("#run").is_disabled() and loc("#save").is_disabled()
    field.fill("Please collect at 17:20.")
    saved = json.loads(download("#save", "input.json"))
    assert saved["activities"][0]["notes"][-1] == ["club", "Please collect at 17:20."]

    # Both the editor and the review must show unresolved pickups.
    run(week(club("pending", text="Could we move pickup to 16:00?")), ask=True)
    finding = loc("#out .finding.warn").inner_text()
    assert "Route check incomplete" in finding and "1 to check" in finding
    open_review()
    assert loc("#draft").count() and not loc("#adult").count()
    loc("#confirm").click()
    assert loc("#export").is_disabled()

    # Cross-year, cross-midnight travel, reassignment and revocation.
    run(week(club("late", 0, "23:55", 3), club("early", 1, "00:05", 4)))
    assert "15 min short" in loc("#out").inner_text()
    open_review()
    assert all(year in loc("#range").inner_text() for year in ("2026", "2027"))
    for key in ("late", "early"):
        select(key)
        assert loc("#confirm").is_disabled()
    loc("#adult").select_option("1")
    approve("late")
    approve("early")
    picked = events()
    assert [v.decoded("DTSTART").isoformat() for v in picked] == [
        "2026-12-31T23:55:00",
        "2027-01-01T00:05:00",
    ]
    assert str(picked[1]["SUMMARY"]).endswith("Jo")
    loc("#adult").select_option("0")
    assert loc("#export").is_disabled() and not loc("#printout tbody tr").count()

    # Reversing tied inputs must not change which third stop is blocked.
    z, a, c = club("z"), club("a", 1), club("c", 2, "16:10")
    for data in (week(z, a, c), week(a, z, c)):
        run(data)
        folder = pages[loc("#open").get_attribute("href")]
        with (folder / "review.csv").open(encoding="utf-8", newline="") as ledger:
            assert all(r["Pair conflict"] == "yes" for r in csv.DictReader(ledger))
        open_review()
        assert "2 travel conflicts" in loc("#route").inner_text()
        select("c")
        assert loc("#confirm").is_disabled()

    # The complete route works, but the approved subset needs a longer direct trip.
    data = week(club("a"), club("b", 1, "16:10"), club("c", 2, "16:20"))
    data["minutes"] = [[5, 5, 30], [5, 5, 5], [30, 5, 5]]
    run(data)
    open_review()
    approve("a")
    approve("c")
    assert loc("#export").is_disabled()
    for node in ("#route", "#handoff", "#printout"):
        assert "10 min short" in loc(node).text_content()
    approve("b")
    assert len(events()) == loc("#printout tbody tr").count() == 3

    # The marker must end by the same adult's next approved pickup.
    data = week(club("a"), club("b", 1, "16:02"))
    data["minutes"][0][1] = 2
    run(data)
    open_review()
    approve("a")
    approve("b")
    assert [v.decoded("DURATION").total_seconds() for v in events()] == [120, 300]

    # A model abstention may lead to a picker only for an unambiguous 24-hour window.
    run(
        week(
            club("en", text="Please collect between 4:00 and 4:30 PM."),
            club("zh", text="请家长下午4:00到4:30来接。"),
            club("words", text="Please collect between 4:00 and 4:30 this afternoon."),
            club("spaced", text="Please collect between 4:00 and 4:30 p. m."),
            club(
                "staff",
                text="Staff arrive at 15:00. Parents please collect between 16:00 and 16:30.",
            ),
            club("helpers", day=1, text="志愿者15:00到场。请家长16:00到16:30来接。"),
        ),
        ask=True,
    )
    open_review()
    for key in ("en", "zh", "words", "spaced"):
        select(key)
        assert not loc("#pickTime").count(), key
        loc("#confirm").click()
        assert loc("#export").is_disabled()
        loc("#lang").click()
    for key in ("staff", "helpers"):
        select(key)
        values = loc("#pickTime option").evaluate_all(
            "options => options.map(o => o.value)"
        )
        assert values == [""] + [f"16:{i:02}" for i in range(31)], (key, values)
        # The original note and the checked sentence must both be visible in evidence.
        loc("#trace").click()
        proof = loc("#traceData").inner_text()
        kept = (
            "Parents please collect between 16:00 and 16:30."
            if key == "staff"
            else "请家长16:00到16:30来接。"
        )
        assert "15:00" in proof and proof.count(kept) == 2
        loc("#close").click()
        loc("#pickTime").select_option("16:15")
        loc("#confirm").click()
        assert [e.decoded("DTSTART").strftime("%H:%M") for e in events()] == ["16:15"]
        loc("#pickTime").select_option("16:16")
        assert loc("#export").is_disabled()
        loc("#lang").click()
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as pw:
        for engine in sys.argv[1:] or ["chromium"]:
            options = {}
            if engine == "chromium":
                chrome = Path(
                    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
                )
                default = str(chrome) if chrome.exists() else None
                options["executable_path"] = os.getenv("AC_BROWSER") or default
                options["args"] = [
                    "--disable-background-networking",
                    "--disable-sync",
                    "--no-first-run",
                ]
            browser = getattr(pw, engine).launch(headless=True, **options)
            try:
                with TemporaryDirectory() as tmp:
                    page = browser.new_page(
                        offline=True, locale="en-US", accept_downloads=True
                    )
                    exercise(page, Path(tmp))
                    print(
                        engine,
                        "offline handoff passed with constructed readings",
                        flush=True,
                    )
            finally:
                browser.close()
