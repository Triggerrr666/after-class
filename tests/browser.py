import sys, json, os, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from icalendar import Calendar
folder=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
out.mkdir(exist_ok=True,parents=True)
if (folder/'example').exists():folder=folder/'example'
plan=json.loads((folder/'week.json').read_text())
mode=json.loads((folder/'proof.json').read_text())['mode']
if mode!='local' and os.environ.get('AC_TEST')!='1':
    raise SystemExit('Test fixture cannot be used for release')
def snap(p,name):
    p.screenshot(path=str(out/(name+'.png')),animations='disabled',full_page=True)
def clean(p):
    bad=p.evaluate('''() => [...document.querySelectorAll('body *')].filter(x=>x.offsetWidth && x.scrollWidth > x.clientWidth+2 && getComputedStyle(x).display!=='inline' && x.className!=='sr').map(x=>[x.outerHTML.slice(0,80),x.clientWidth,x.scrollWidth])''')
    assert not bad,bad[:4]
with sync_playwright() as pw:
    exe=os.environ.get('AC_BROWSER')
    mac='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    if not exe and Path(mac).exists():exe=mac
    browser=pw.chromium.launch(executable_path=exe or None,headless=True,args=['--disable-background-networking','--disable-sync','--no-first-run'])
    errors=[]
    for width,height in [(1440,970),(1280,860),(1024,860),(820,920),(393,844),(320,700)]:
        ctx=browser.new_context(viewport={'width':width,'height':height},accept_downloads=True,offline=True,locale='en-US')
        p=ctx.new_page()
        p.set_default_timeout(5000)
        p.on('pageerror',lambda err:errors.append(str(err)))
        p.on('request',lambda req:errors.append('Unexpected request') if req.url.startswith(('http:', 'https:')) else None)
        p.goto((folder/'index.html').as_uri()+'#en')
        assert not errors,errors
        def loc(s):return p.locator(s)
        assert loc('.slot').count()==len(plan['rows'])
        assert loc('#export').is_disabled()
        assert '15 min short' in loc('#route').inner_text()
        assert loc('#confirm').is_disabled()
        if width in [1440,393]:snap(p,'week-'+str(width))
        clean(p)
        loc('#lang').click()
        clean(p)
        if width==1440:snap(p,'week-zh')
        loc('#lang').click()
        loc('#trace').click()
        assert 'StructuredSkillExecutor' in loc('#proof').inner_text()
        if width==1440:snap(p,'evidence')
        loc('#close').click()
        loc('#questions summary').click()
        assert loc('#questions li').count()==3
        clean(p)
        loc('#hold').click()
        assert loc('#questions li').count()==4 and loc('#export').is_disabled()
        assert loc('#reassign').count()==0
        assert "Jazz band" in loc('#questions').text_content()
        loc('.slot[data-select="swim"]').click()
        loc('#confirm').click()
        assert not loc('#export').is_disabled()
        loc('.slot[data-select="jazz"]').click()
        loc('#hold').click()
        assert loc('#questions li').count()==3 and loc('#export').is_disabled()
        assert '15 min short' in loc('#route').inner_text()
        loc('.slot[data-select="stage"]').click()
        loc('#hold').click()
        assert loc('#questions li').count()==4
        loc('#hold').click()
        assert loc('#questions li').count()==3
        loc('#reassign').click()
        assert loc('#adult').input_value()=='1'
        loc('#confirm').click()
        assert loc('#export').is_enabled()
        loc('#adult').select_option('0')
        assert loc('#export').is_disabled()
        loc('#reassign').click()
        for item in plan['rows']:
            loc('.slot[data-select="'+item['id']+'"]').click()
            loc('#confirm').click()
        assert loc('#next').is_disabled()
        if width==1440:
            loc('.slot[data-select="ceramics"]').click()
            loc('#detail details').first.evaluate('(e)=>e.open=true')
            snap(p,'resolved')
            p.emulate_media(media='print')
            snap(p,'paper')
            assert all(e in loc('#printout').inner_text() for e in ['Nature club','Football','Drum line','Chess','Stage crew'])
            p.emulate_media(media='screen')
        with p.expect_download() as d:
            loc('#export').click()
        d.value.save_as(out/'checked.ics')
        raw=(out/'checked.ics').read_bytes()
        assert max(map(len,raw.split(b'\r\n')))<=75
        cal=Calendar.from_ical(raw)
        events=cal.walk('VEVENT')
        expected=[r for r in plan['rows'] if r['time']]
        assert len(events)==len(expected)
        assert len(set(str(e['UID']) for e in events))==len(events)
        for r in expected:
            matching=[e for e in events if str(e['UID']).startswith(r['id']+'-')]
            assert len(matching)==1
            e=matching[0]
            assert e.decoded('DTSTART').isoformat(timespec='minutes')==r['date']+'T'+r['time']
            assert str(e['LOCATION'])==plan['places'][r['place']]
            assert e.decoded('DURATION').total_seconds()==300
            expected_adult=plan['adults'][1 if r['id']=='swim' else r['adult']]
            assert str(e['SUMMARY']).endswith(expected_adult)
            assert not e.get('DESCRIPTION') and not e.get('ATTENDEE')
        p.on('dialog',lambda d:d.accept())
        loc('#reset').click()
        assert loc('#export').is_disabled()
        assert '15 min short' in loc('#route').inner_text()
        assert not errors,errors
        print(width, 'passed',len(events),'checked events')
        ctx.close()
    browser.close()
print('External requests: 0. JS errors: 0.')
