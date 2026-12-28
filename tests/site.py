"""Check the shipped static files, nine trace views and demo playback locally."""
from pathlib import Path
import sys, os, threading, http.server, functools, time, re
from playwright.sync_api import sync_playwright

folder=Path(__file__).resolve().parents[1]/'docs'
out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path!='/demo/after-class.mp4':
            return super().do_GET()
        file=folder/'demo'/'after-class.mp4'
        size=file.stat().st_size
        request=re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range',''))
        start,end=(int(request[1]),int(request[2] or size-1)) if request else (0,size-1)
        self.send_response(206 if request else 200)
        if request:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.send_header('Content-Length',str(end-start+1))
        self.send_header('Content-Type','video/mp4')
        self.send_header('Accept-Ranges','bytes')
        self.end_headers()
        try:
            with file.open('rb') as f:
                f.seek(start)
                self.wfile.write(f.read(end-start+1))
        except (ConnectionResetError,BrokenPipeError):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(folder)))
threading.Thread(target=server.serve_forever,daemon=True).start()
origin='http://127.0.0.1:'+str(server.server_port)
errors=[]
with sync_playwright() as pw:
    mac='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    b=pw.chromium.launch(executable_path=os.environ.get('AC_BROWSER') or (mac if Path(mac).exists() else None),headless=True,args=['--disable-background-networking','--disable-sync','--no-first-run'])
    for width,height in [(1400,1030),(390,850),(320,720)]:
        p=b.new_page(viewport={'width':width,'height':height},locale='en-US')
        p.set_default_timeout(8500)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('response',lambda r:errors.append((r.status,r.url)) if r.status>=400 and not r.url.endswith('favicon.ico') else None)
        p.on('request',lambda r:errors.append('Remote request') if r.url.startswith(('https:','http:')) and not r.url.startswith(origin+'/') else None)
        def until(test):
            limit=time.monotonic()+10
            while not p.evaluate(test):
                if time.monotonic()>limit:
                    print(p.evaluate('''() => {const v=document.querySelector('video');return v&&[v.readyState,v.currentTime,v.duration,v.paused,v.error?.message,v.seekable.length,v.networkState]}'''))
                    raise AssertionError(test)
                time.sleep(.12)
        def noOverflow():
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"),width
        def snap(name):
            if width>320:p.screenshot(path=out/(name+'-'+str(width)+'.png'),full_page=True)
        def loc(q):return p.locator(q)
        p.goto(origin+'/traces/')
        assert '16:40' in loc('#peek').inner_text()
        assert '15 minutes short' in loc('#explanation').inner_text()
        snap('traces')
        noOverflow()
        if width==1400:
            for turn in range(3):
                loc('[data-turn="'+str(turn)+'"]').click()
                for k in range(3):
                    loc('[data-mode="'+str(k)+'"]').click()
                    if k==0 and turn==1:assert 'Hit · 16:00' in loc('#peek').inner_text()
                    assert loc('.call.model').count()==[[2,2,2],[0,2,1],[0,2,0]][turn][k]
                    loc('.call').last.click()
                    assert 'review_pickups' in loc('#peek').inner_text()
                    noOverflow()
            for k in range(7):
                loc('[data-pic="'+str(k)+'"]').click()
                until('document.getElementById("shot").complete && document.getElementById("shot").naturalWidth>1000')
        p.goto(origin+'/demo/')
        until("document.querySelector('video').readyState>=1")
        assert 131<p.evaluate("document.querySelector('video').duration")<135
        noOverflow()
        snap('movie')
        if width==1400:
            loc('button[data-start="14"]').click()
            until("document.querySelector('video').currentTime>15.2")
            assert p.evaluate("document.querySelector('video').textTracks[0].cues.length")>=22
            snap('playing')
            loc('button[data-start="119"]').click()
            until("document.querySelector('video').currentTime>119.2")
        p.goto(origin+'/')
        assert loc('#confirm').is_disabled()
        loc('#reassign').click()
        loc('#confirm').click()
        assert loc('#export').is_enabled()
        noOverflow()
        print(width,'PASS',flush=True)
        p.close()
    b.close()
server.shutdown()
assert not errors,errors
