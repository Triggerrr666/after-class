"""Capture the real local editor with the fictional five-club input.

Start a fresh local editor with the model available, then run this with a
new output directory. Playwright supplies the clicks and a pointer marker.
The event list on the last screen comes from an independent calendar parser.
"""

from html import escape
import json
import os
from pathlib import Path
import sys
from time import monotonic

from icalendar import Calendar
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:" + os.environ.get("AC_UI_PORT", "18295")
DEMO = ROOT / "data/scope/demo"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SIZE = {"width": 1120, "height": 840}
POINTER = """
addEventListener('DOMContentLoaded',()=>{
  const dot=document.createElement('div');
  Object.assign(dot.style,{position:'fixed',pointerEvents:'none',top:'-60px',left:'-60px',
    zIndex:2147483647,width:'19px',height:'19px',borderRadius:'50%',background:'#f4aa10cc',
    border:'2px solid white',boxShadow:'0 1px 4px #1b253f7f',transform:'translate(-50%,-50%)'});
  document.body.append(dot);
  addEventListener('pointermove',e=>{
    dot.style.left=e.clientX+'px'; dot.style.top=e.clientY+'px';
  });
  addEventListener('pointerdown',()=>dot.animate([
    {boxShadow:'0 0 0 0px #e67512c9'}, {boxShadow:'0 0 0 20px #e6751200'}
  ],{duration:460}));
});
"""


def calendar_page(source, out):
    raw = source.read_bytes()
    events = Calendar.from_ical(raw).walk("VEVENT")
    assert len(events) == 2
    rows = []
    for e in events:
        assert e["CLASS"] == "PRIVATE" and not e.get("ATTENDEE")
        when = e.decoded("DTSTART").isoformat(timespec="minutes")
        title = str(e["SUMMARY"])
        place = str(e["LOCATION"])
        entered = "Manually entered" in str(e.get("DESCRIPTION", ""))
        rows.append((when, title, place, entered))
    rows.sort()
    assert rows[0][0] == "2027-01-11T16:55" and rows[0][1].endswith("Theatre · Alex")
    assert rows[1][0] == "2027-01-11T17:05" and rows[1][1].endswith("Swim club · Jo")
    assert rows[0][2:] == ("North Gate", True) and rows[1][2:] == ("Pool", False)
    assert b"parent meeting" not in raw and b"nobody" not in raw
    cards = ""
    for stamp, title, place, manual in rows:
        cards += (
            "<article><b>"
            + stamp[11:]
            + "</b><section>"
            + escape(title)
            + "<small>"
            + escape(place)
            + "</small></section><em>"
            + ("Entered by hand" if manual else "Reviewed proposal")
            + "</em></article>"
        )
    target = out / "readback.html"
    target.write_text(
        """<!doctype html><html lang="en"><meta charset="utf-8">
    <title>After Class · Independent check</title><style>
    *{box-sizing:border-box}body{margin:0;background:#eef3fd;color:#192d49;
    font:22px/1.5 "Avenir Next",system-ui}main{max-width:948px;margin:96px auto}
    header{font-size:19px;color:#1549bb;font-weight:700;letter-spacing:.03em}
    h1{font-size:56px;line-height:1.08;letter-spacing:-2px;margin:18px 0}
    p{color:#465e80;margin:0 0 45px}article{border:1px solid #cdd9f1;background:white;
    display:grid;grid-template-columns:168px 1fr auto;align-items:center;margin:12px 0;
    padding:26px 32px;border-radius:18px}b{font-size:48px;letter-spacing:-2px;color:#1549bb}
    section{font-weight:650;font-size:24px}small{display:block;font-size:19px;color:#466183;font-weight:500}
    em{font-size:17px;font-style:normal;font-weight:650;padding:8px 14px;border-radius:10px;
    color:#096450;background:#dff5ed}footer{margin-top:40px;font-size:19px;color:#435e7f}
    </style><main><header>AFTER CLASS &nbsp; / &nbsp; INDEPENDENT CALENDAR CHECK</header>
    <h1>Two pickups made it into the file.</h1>
    <p>Monday, January 11, 2027 &nbsp; · &nbsp; Local time &nbsp; · &nbsp; Fictional week</p>"""
        + cards
        + """<footer>Read from the downloaded .ics using Python icalendar.<br>
    Both entries are private. No invitees or original messages.</footer></main></html>""",
        encoding="utf-8",
    )
    return target


def timestamp(t):
    ms = round(t * 1000)
    return f"00:{ms // 60000:02}:{ms // 1000 % 60:02}.{ms % 1000:03}"


def capture(p, out):
    errors, captions = [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on(
        "request",
        lambda r: (
            errors.append(r.url)
            if r.url.startswith("http") and not r.url.startswith(BASE + "/")
            else None
        ),
    )
    p.set_default_timeout(7000)
    p.add_init_script(script=POINTER)
    wait = p.wait_for_timeout
    loc = p.locator
    start = monotonic()

    def say(en, zh, chapter=""):
        at = monotonic() - start if captions else 0.0
        captions.append((at, en, zh, chapter))
        print(f"{at:.2f}", en, flush=True)

    def snap(name):
        p.screenshot(path=out / (name + ".png"))

    def tap(selector):
        loc(selector).hover()
        wait(450)
        loc(selector).click()
        wait(350)

    p.goto(BASE + "/")
    loc("#note0").wait_for()
    loc("#file").set_input_files(str(DEMO / "input.json"))
    p.wait_for_function(
        "document.getElementById('note0').value.includes('parent meeting')"
    )
    say(
        "The parent meeting is cancelled. The children still have practice.",
        "家长会取消了。孩子仍然要参加排练。",
        "notice",
    )
    snap("01-notice")
    wait(3650)
    say(
        "Five fictional club notices go to Spark on this Mac.",
        "这台 Mac 上的 Spark 开始读取五项虚构活动的通知。",
        "local",
    )
    tap("#run")
    loc("#open").wait_for(timeout=90000)
    assert loc(".numbers b").first.inner_text() == "8"
    assert "checks passed" in loc("#out").inner_text()
    wait(800)
    say(
        "Eight local calls. The Harness runs the review and checks the files.",
        "本地模型调用了八次。Harness 执行复核并核对交付文件。",
    )
    snap("02-result")
    wait(3100)
    tap("#open")
    loc("#detailName").wait_for()
    assert loc("#detailName").inner_text() == "Theatre"
    payload = json.loads(loc("#payload").text_content())
    assert payload["proof"]["mode"] == "local" and not payload["proof"]["reused"]
    assert payload["plan"] == json.loads((DEMO / "week.json").read_text())
    assert "16:55" not in json.dumps(payload["plan"])
    say(
        "Theatre needs a reply. Look at the two readings.",
        "戏剧社的接送安排还要确认。先看看模型两次读到了什么。",
        "readings",
    )
    wait(1800)
    tap("#trace")
    assert loc("#traceData tbody code").all_text_contents() == ["ask", "off"]
    snap("03-evidence")
    say(
        "Spark goes from ask to off. Only the meeting was cancelled.",
        "模型先说待核实，第二次说不用接。通知取消的只是家长会。",
    )
    wait(4650)
    tap("#close")
    loc("#detail").evaluate("e=>e.scrollIntoView({block:'start',behavior:'smooth'})")
    wait(900)
    say(
        "The planner keeps the question open. Nothing is sent.",
        "接送表保留了待确认的问题，没有发出任何消息。",
    )
    snap("04-question")
    wait(3300)
    tap("#reply summary")
    loc("#reply").evaluate("e=>e.scrollIntoView({block:'center',behavior:'smooth'})")
    wait(850)
    say(
        "Imagine a direct reply. Monday at North Gate, 16:55.",
        "假设社团直接回复了，周一 16:55 在北门接。",
        "reply",
    )
    tap("#replyAt")
    loc("#replyAt").press_sequentially("16:55", delay=255)
    assert loc("#recordReply").is_disabled()
    wait(850)
    say(
        "Check the reply. Saving it still leaves the pickup unconfirmed.",
        "先核实这条回复。保存之后还要单独确认接送。",
    )
    tap("#replyChecked")
    snap("05-entry")
    wait(1200)
    tap("#recordReply")
    assert "15" in loc("#route .deficit").inner_text() and loc("#confirm").is_disabled()
    p.mouse.move(36, 94)
    say(
        "Swim is at 17:05. Alex has ten minutes for a 25-minute trip.",
        "游泳社 17:05 接人。Alex 只有 10 分钟，实际需要 25 分钟。",
        "conflict",
    )
    snap("06-conflict")
    wait(4500)
    say(
        "Move Swim to Jo. Check that Jo can actually go.",
        "把游泳社交给 Jo。实际使用时还要本人确认有空。",
    )
    tap("#reassign")
    assert loc("#adult").input_value() == "1"
    assert loc("#detailName").inner_text() == "Swim club"
    wait(1800)
    say(
        "Confirm Swim and Theatre separately.",
        "分开确认游泳社和戏剧社的接送安排。",
        "review",
    )
    tap("#confirm")
    wait(700)
    tap("#next")
    assert loc("#detailName").inner_text() == "Theatre"
    wait(880)
    tap("#confirm")
    assert loc(".slot.approved").count() == 2
    assert json.loads(loc("#payload").text_content()) == payload
    wait(500)
    loc("#handoff").evaluate("e=>e.scrollIntoView({block:'center',behavior:'smooth'})")
    wait(900)
    say(
        "Export the two checked pickups. Leave the other three out.",
        "导出两个核实过的接送安排，另外三项不进日历。",
        "calendar",
    )
    snap("07-export")
    wait(1300)
    with p.expect_download() as download:
        tap("#export")
    path = out / "week.ics"
    download.value.save_as(path)
    readback = calendar_page(path, out)
    wait(900)
    p.goto(readback.as_uri())
    say(
        "A separate calendar reader finds both trips. Only Theatre was entered by hand.",
        "独立日历解析器读回两项，只有戏剧社标明是手动录入。",
    )
    snap("08-calendar")
    wait(5650)
    assert not errors, errors
    return captions, monotonic() - start


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True)
    with sync_playwright() as pw:
        binary = os.getenv("AC_BROWSER") or (CHROME if Path(CHROME).is_file() else None)
        browser = pw.chromium.launch(
            headless=True,
            executable_path=binary,
            args=[
                "--disable-background-networking",
                "--disable-sync",
                "--no-first-run",
            ],
        )
        ctx = browser.new_context(
            viewport=SIZE,
            record_video_dir=out,
            record_video_size=SIZE,
            locale="en-US",
            accept_downloads=True,
        )
        page = ctx.new_page()
        try:
            cues, end = capture(page, out)
        except Exception:
            page.screenshot(path=out / "last.png")
            raise
        finally:
            movie = page.video
            ctx.close()
            movie.save_as(out / "capture.webm")
            browser.close()
    (out / "cues.json").write_text(
        json.dumps(cues, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for j, name in enumerate(("en", "zh"), 1):
        track = "WEBVTT\n\n"
        for i, cue in enumerate(cues):
            stop = cues[i + 1][0] if i + 1 < len(cues) else end
            track += (
                timestamp(cue[0])
                + " --> "
                + timestamp(stop - 0.01)
                + "\n"
                + cue[j]
                + "\n\n"
            )
        (out / (name + ".vtt")).write_text(track, encoding="utf-8")
    print("Finished", end, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit(
            "Use the default Python interpreter settings for recording checks."
        )
    main()
