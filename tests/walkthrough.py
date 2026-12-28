"""Record the local UI against a running editor with its real loopback model.
Run from the repository root. Only the two bundled fictional examples are used.
Playwright's screencast and the subtitle track are separate. Durations are unscaled.
"""
from playwright.sync_api import sync_playwright
from icalendar import Calendar
from pathlib import Path
from time import monotonic, sleep
from html import escape
import os, sys, json, subprocess

out=Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True,parents=True)
base='http://127.0.0.1:'+os.environ.get('AC_UI_PORT','18295')
mac='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
width,height=1440,980
cues=[]
def cue(line):
    start=monotonic()-t0
    cues.append((start,line))
    print(f'{start:.2f}',line,flush=True)
def render_time(sec):
    ms=round(sec*1000)
    return f'00:{ms//60000:02d}:{ms//1000%60:02d}.{ms%1000:03d}'
def snap(name):
    p.screenshot(path=out/(name+'.png'),animations='disabled',full_page=True)
def see(sel):
    loc=p.locator(sel)
    loc.wait_for()
    loc.hover()
    return loc
def tap(sel,d=.55):
    control=see(sel)
    sleep(d)
    control.click()
    p.mouse.move(15,120)
def analyse(calls):
    tap('#run')
    p.locator('#open').wait_for(timeout=90000)
    assert p.locator('.numbers b').first.inner_text()==str(calls),p.locator('#out').inner_text()
    assert 'checks passed' in p.locator('#out').inner_text()
def show_import(results):
    body=''.join('<tr><td>'+d+'</td><td>'+t+'</td><td>'+escape(club)+'</td><td>'+escape(who)+'</td><td>'+escape(location)+'</td></tr>' for d,t,club,who,location in results)
    report=out/'calendar-readback.html'
    report.write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><title>Calendar readback</title>
    <style>body{background:#f2f5fa;font:21px/1.4 "Avenir Next",system-ui;color:#1d3047;margin:7vh auto;width:min(90%,1140px)}h1{font-size:48px;margin:6px 0 2px;letter-spacing:-1.5px;color:#1d3047}b{color:#164bc2}p{margin-top:2px;color:#52647c}table{width:100%;border-spacing:0;background:white;text-align:left;border:1px solid #d4dfec;border-radius:16px;overflow:hidden;margin:35px 0}th{background:#e5edff;color:#164bc2}td,th{padding:15px 20px;border-bottom:1px solid #dce5f0}h3{color:#127567}small{color:#52647c}td:nth-child(2){font-weight:700;color:#164bc2}</style>
    <b>After Class &nbsp; / &nbsp; Independent calendar check</b><h1>Seven confirmed pickups</h1><p>Events read back from the downloaded calendar with Python icalendar.</p>
    <table><thead><tr><th>Local date</th><th>Pickup</th><th>Club</th><th>Caregiver</th><th>Place</th></tr></thead><tbody>'''+body+'''</tbody></table><h3>✓ All seven matched the reviewed plan</h3><small>Two cancellations and three unanswered questions stayed out. No original messages were included.</small></html>''')
    p.goto(report.as_uri())

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ.get('AC_BROWSER') or (mac if Path(mac).exists() else None),headless=True,args=['--disable-background-networking','--disable-sync','--no-first-run'])
    size={'width':width,'height':height}
    ctx=b.new_context(viewport=size,record_video_dir=out,record_video_size=size,locale='en-US',accept_downloads=True)
    errors=[]
    t0=monotonic()
    p=ctx.new_page()
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.on('request',lambda r:errors.append('Unexpected network request') if r.url.startswith(('http:','https:')) and not r.url.startswith(base+'/') else None)
    p.set_default_timeout(9000)
    p.goto(base)
    p.locator('#note0').wait_for()
    cue('Monday. Alex has two pickups, a 25-minute trip apart.')
    sleep(4)
    cue('Spark reads the latest club notices locally. The times are proposals.')
    analyse(2)
    assert '50 minutes' in p.locator('#out').inner_text()
    snap('01-monday')
    sleep(4)
    cue('The club corrects the time. Both 16:40 and the old 16:00 appear in the note.')
    tap('#correct')
    sleep(4)
    cue('One new model call. The swim notice is unchanged.')
    analyse(1)
    assert '15 min short' in p.locator('#out').inner_text()
    snap('02-change')
    sleep(4)
    cue('Ten minutes between stops. Alex needs 25. The route is short by 15 minutes.')
    sleep(5)
    cue('Jo can take swim club. Only the caregiver changes.')
    see('#adult1').select_option('1')
    sleep(3.3)
    analyse(0)
    assert 'Jo' in p.locator('#out').inner_text()
    assert p.locator('.numbers b').nth(1).inner_text()=='2'
    snap('03-handoff')
    cue('The scheduler checks the new route with two cached reads and zero new tokens.')
    sleep(5)
    cue('Now start fresh with twelve fictional activities in English and Chinese.')
    tap('#full')
    sleep(3.2)
    cue('A local Spark model proposes times. The Harness runs the review skill and checks the files.')
    analyse(14)
    assert '15 min short' in p.locator('#out').inner_text()
    snap('04-week')
    cue('Open the generated review. Each proposed time links back to its source.')
    sleep(3)
    tap('#open')
    p.locator('#trace').wait_for()
    assert p.locator('#export').is_disabled()
    snap('05-review')
    cue('The two yellow markers flag Monday. The export starts empty.')
    sleep(4)
    cue('The evidence view shows the raw Spark output and the Harness revision.')
    tap('#trace')
    assert 'StructuredSkillExecutor' in p.locator('#proof').inner_text()
    snap('06-evidence')
    sleep(5)
    tap('#close')
    cue('Check the two locations and assign the second pickup to Jo.')
    sleep(2.3)
    tap('#reassign')
    assert p.locator('#adult').input_value()=='1'
    sleep(2.8)
    cue('Confirm each pickup separately. The app never contacts a caregiver.')
    tap('#confirm')
    tap('.slot[data-select="jazz"]')
    tap('#confirm')
    sleep(1.7)
    tap('.slot[data-select="ceramics"]')
    tap('#detail details summary')
    cue('A group message questions the ceramics time. The club notice takes priority.')
    snap('07-source')
    sleep(4.5)
    tap('#confirm')
    cue('A cancelled rehearsal stays out of the calendar.')
    tap('.slot[data-select="stage"]')
    sleep(2.7)
    tap('#confirm')
    cue('A tentative pickup needs a reply. Keep it on the follow-up list.')
    tap('.slot[data-select="drums"]')
    sleep(2.5)
    tap('#confirm')
    cue('Review the remaining proposals against their notices.')
    for idx,name in enumerate(['tennis','art','soccer','choir','chess','dance','hike']):
        tap('.slot[data-select="'+name+'"]',.44)
        sleep(.75)
        tap('#confirm',.46)
        if idx==3:cue('A reviewed item may still need follow-up. Only confirmed times are exported.')
    assert p.locator('#next').is_disabled()
    assert p.locator('#questions li').count()==3
    tap('#questions summary')
    p.locator('#questions li').last.scroll_into_view_if_needed()
    cue('Three questions remain for the organizers. All three stay out of the file.')
    sleep(3.6)
    snap('08-follow-up')
    cue('Download the approved calendar and read the actual file back.')
    with p.expect_download() as download:
        tap('#export')
    path=out/'checked.ics'
    download.value.save_as(path)
    calendar=Calendar.from_ical(path.read_bytes())
    items=calendar.walk('VEVENT')
    assert len(items)==7
    rows=[]
    truth=json.loads(Path('tests/answers.json').read_text())['week']
    family=json.loads(Path('examples/week.json').read_text())
    found=set()
    for event in items:
        name=str(event['UID']).split('-')[0]
        a=next(a for a in family['activities'] if a['id']==name)
        date,time=event.decoded('DTSTART').isoformat(timespec='minutes').split('T')
        assert date=='2027-01-'+str(4+a['day']).zfill(2)
        assert time==truth[name]
        _,club,adult=str(event['SUMMARY']).split(' · ')
        assert club==a['name']
        assert adult==family['adults'][1 if name=='swim' else a['adult']]
        place=str(event['LOCATION'])
        assert place==family['places'][a['place']]
        assert not event.get('DESCRIPTION')
        rows.append((date,time,club,adult,place))
        found.add(name)
    assert found=={k for k,t in truth.items() if ':' in t}
    sleep(2)
    show_import(sorted(rows))
    snap('09-calendar')
    cue('Seven events match the checked plan, including Jo at East Gym at 16:50.')
    sleep(6)
    assert not errors,errors
    end=monotonic()-t0
    movie=p.video
    ctx.close()
    movie.save_as(out/'capture.webm')
    b.close()

track='WEBVTT\n\n'
for i,(start,line) in enumerate(cues):
    finish=cues[i+1][0] if i+1<len(cues) else end
    track+=render_time(start)+' --> '+render_time(finish-.01)+'\n'+line+'\n\n'
(out/'captions.vtt').write_text(track)
print('Finished',end,flush=True)
