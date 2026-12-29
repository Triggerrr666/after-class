"""Exercise every public test case and the reply link on disconnected browsers.

Run python -B tests/scope_browser.py [chromium webkit] with Playwright.
The real calendar download and parse are tested separately in reply_browser.py.
"""

from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "docs" / "scope"
INDEX = (SCOPE / "index.html").as_uri()


def private_page():
    # Building in any other location must omit practice instructions, even if
    # the user happens to have a Theatre row with the same activity ID.
    with TemporaryDirectory() as folder:
        dest = Path(folder) / "review.html"
        subprocess.run(
            ["node", "build.mjs", "data/scope/demo", dest],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        html = dest.read_text(encoding="utf-8")
        assert 'id="studyLink"' not in html
        assert 'data-reply-sample="yes"' not in html


def exercise(page, language, width):
    errors = []
    page.set_default_timeout(6000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request", lambda r: errors.append(r.url) if r.url.startswith("http") else None
    )
    loc = page.locator

    def check():
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert loc("#ledger td").evaluate_all(
            "els=>els.every(e=>e.scrollWidth<=e.clientWidth+1 && e.getBoundingClientRect().height<=82)"
        )

    page.goto(INDEX + "#" + language)
    assert loc("#ledger tbody tr").count() == 2
    assert loc("#ledger tbody td").all_text_contents() == [
        "54/84",
        "6",
        "0",
        "24",
        "62/84",
        "0",
        "0",
        "22",
    ]
    assert loc("#filters span").all_text_contents() == ["84", "14", "6", "22"]
    assert loc("#pair .piece").count() == 2
    assert loc("#pair .tag.ask").count() == 1
    assert loc("#pairId").inner_text() == ("T09 A/B" if language == "zh" else "T10 A/B")
    assert loc("#pair mark").all_text_contents() == (
        ["排练", "家长会"] if language == "zh" else ["Practice", "parent meeting"]
    )
    assert all(text.endswith("off") for text in loc("#pair code").all_text_contents())
    check()
    loc("#weather").click()
    assert loc("#pairId").inner_text() == ("T11 A/B" if language == "zh" else "T12 A/B")
    assert loc("#pair mark").all_text_contents() == (
        ["已经敲定", "天气允许才会"]
        if language == "zh"
        else ["whatever the weather", "only in dry weather"]
    )
    assert (
        loc("#pair").inner_text().count("17:05" if language == "zh" else "17:35") >= 2
    )
    loc("#attendance").click()
    loc("#inspect").click()
    assert loc("#casePicker").input_value() == ("t09b" if language == "zh" else "t10b")
    assert loc("#record pre").count() == 2
    loc("#next").click()
    loc("#prev").click()
    assert loc("#record .tag").count() == 1
    check()
    loc("#setPicker").select_option("i")
    assert loc("#ledger tbody td").all_text_contents()[:8] == [
        "27/42",
        "5",
        "0",
        "10",
        "18/42",
        "1",
        "0",
        "23",
    ]
    loc('[data-filter="first"]').click()
    assert loc("#casePicker option").count() == 24
    check()
    loc("#setPicker").select_option("both")
    loc('[data-filter="worse"]').click()
    assert loc("#casePicker option").evaluate_all("els=>els.map(e=>e.value)") == [
        "m26",
        "m30",
        "m42",
        "n11",
        "n14",
        "n33",
    ]
    loc("#casePicker").select_option("m30")
    loc("#lang").click()
    assert loc("#casePicker").input_value() == "m30"
    assert loc('[data-filter="worse"]').get_attribute("aria-pressed") == "true"
    assert "lost property" in loc("#record .note").inner_text()
    page.wait_for_function("location.hash.endsWith('/m30/both')")
    check()
    page.reload()
    assert loc("#casePicker").input_value() == "m30"
    assert loc("#setPicker").input_value() == "both"
    loc("#setPicker").select_option("development")
    loc('[data-filter="missed"]').click()
    assert loc("#empty").is_visible()
    loc("#lang").click()
    assert "/null" not in page.url
    loc('[data-filter="all"]').click()
    check()
    if width == 1280:
        # Drive the actual DOM change handlers and compare every rendered row
        # to the data that tests/scope.py reproduced from the saved files.
        total = page.evaluate("""() => {
          const payload=JSON.parse(document.getElementById('studyData').textContent);
          const set=document.getElementById('setPicker');
          const row=document.getElementById('casePicker');
          function pick(el,value){el.value=value;el.dispatchEvent(new Event('change'));}
          const action=t=>({ask:'Ask the club',off:'No pickup'})[t] || t;
          let n=0;
          for(const s of payload) {
            pick(set,s.name);
            for(const r of s.rows) {
              pick(row,r.id);
              const raw=Array.from(document.querySelectorAll('#record pre'),el=>el.textContent);
              const slots=Array.from(document.querySelectorAll('#record dd'),el=>el.textContent);
              const note=document.querySelector('#record .note').textContent;
              if(row.value!==r.id||raw.length!==r.passes.length||
                 raw.some((v,i)=>v!==(i+1)+'  '+JSON.stringify(r.passes[i].raw))||
                 (r.source!==null&&note!==r.notes[r.source][1])||
                 slots[0]!==action(r.expected)||slots[1]!==action(r.old)||
                 slots.at(-1)!==action(r.current)||(slots.length===4&&slots[2]!==action(r.first)))
                 throw Error('Case '+r.id);
              n++;
            }
          }
          return n;
        }""")
        assert total == 588
    page.goto("about:blank")
    page.goto(INDEX + "#" + language)
    loc("#try").click()
    assert page.url.endswith("/stage/reply")
    assert loc("#reply").get_attribute("open") is not None
    assert "16:55" in loc(".inbox").inner_text()
    assert not loc("#replyAt").input_value() and not loc("#replyChecked").is_checked()
    assert loc("#recordReply").is_disabled()
    assert "parent meeting" in loc("#detail .note mark").first.text_content()
    loc("#replyAt").fill("16:55")
    loc("#replyChecked").check()
    loc("#recordReply").click()
    assert loc("#confirm").is_disabled()
    assert "15" in loc("#route .deficit").inner_text()
    assert loc("#reassign").evaluate(
        "el=>el.getBoundingClientRect().top>=0 && el.getBoundingClientRect().bottom<=innerHeight"
    )
    loc("#viewRoute").click()
    loc("#reassign").click()
    loc("#confirm").click()
    loc("#next").click()
    assert loc("#detailName").inner_text() == "Theatre"
    assert not loc("#confirm").is_disabled()
    loc("#confirm").click()
    assert loc(".slot.approved").count() == 2
    loc("#studyLink").click()
    assert page.url == INDEX + "#" + language
    check()


def main():
    private_page()
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    with sync_playwright() as pw:
        for engine in sys.argv[1:] or ["chromium", "webkit"]:
            options = {}
            if engine == "chromium":
                options["executable_path"] = os.environ.get("AC_BROWSER") or (
                    str(chrome) if chrome.exists() else None
                )
                options["args"] = ["--disable-background-networking", "--disable-sync"]
            browser = getattr(pw, engine).launch(**options)
            try:
                for width, lang in ((1280, "en"), (390, "zh"), (320, "en")):
                    page = browser.new_page(
                        viewport={
                            "width": width,
                            "height": 800 if width > 320 else 620,
                        },
                        offline=True,
                        is_mobile=width < 600,
                        has_touch=width < 600,
                        locale="en-US",
                    )
                    exercise(page, lang, width)
                    page.close()
                    print(
                        engine,
                        width,
                        lang,
                        "offline decisions and reply path passed",
                        flush=True,
                    )
            finally:
                browser.close()


if __name__ == "__main__":
    main()
