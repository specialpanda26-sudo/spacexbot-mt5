"""Desktop web window (desktop/webwin.py) with a fake web window. Run: python tests/test_webwin.py"""
import os, sys, tempfile, types, threading
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, ROOT)
HOME = tempfile.mkdtemp(prefix='sxbweb_'); os.environ['SXB_HOME'] = HOME
from desktop import config, webwin
from desktop.webwin import Runner, Api, Headless, window_url, DEFAULT_URL

R = []
def T(name):
    def deco(f):
        try: f(); R.append((name, True, ''))
        except Exception as e: R.append((name, False, repr(e)[:200]))
        return f
    return deco

class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t

class FakeEngine:
    def __init__(self, cfg, log, runs): self.cfg, self.log, self.runs = cfg, log, runs
    def run(self, stop, on_status):
        self.runs.append(self.cfg['key']); self.log('12:00:00  engine hello')
        on_status({'state': 'ok', 'msg': 'Running', 'bot': True, 'open': 0, 'balance': 1000, 'equity': 1000, 'demo': True})
        stop.wait(5)

def fresh(**cfg):
    p = os.path.join(tempfile.mkdtemp(dir=HOME), 'config.json'); config.save(dict(server_url='https://x.onrender.com', key='sxb_abc', **cfg), p)
    runs = []; ck = Clock(); r = Runner(p, engine_factory=lambda c, log: FakeEngine(c, log, runs), clock=ck); return r, runs, ck, p

def settle(r, n=40):
    for _ in range(n):
        r.tick(); threading.Event().wait(0.02)

@T('no key saved: nothing starts, the page is told to make a key')
def _():
    p = os.path.join(tempfile.mkdtemp(dir=HOME), 'config.json'); runs = []; ck = Clock()
    r = Runner(p, engine_factory=lambda c, log: FakeEngine(c, log, runs), clock=ck); ck.t += 10; r.tick()
    assert runs == [] and not r.p.running and 'key' in r.status()['line'].lower() and 'Connect' in r.status()['advice']

@T('key saved: the engine starts by itself, no button needed')
def _():
    r, runs, ck, p = fresh(); ck.t += 10; settle(r)
    assert runs == ['sxb_abc'] and r.status()['running'] and r.status()['line'].startswith('Running'); r.stop(); settle(r)

@T('a key saved later is picked up within the retry time')
def _():
    p = os.path.join(tempfile.mkdtemp(dir=HOME), 'config.json'); runs = []; ck = Clock()
    r = Runner(p, engine_factory=lambda c, log: FakeEngine(c, log, runs), clock=ck); ck.t += 10; r.tick(); assert not runs
    config.save(dict(server_url='https://x.onrender.com', key='sxb_new'), p); ck.t += 6; settle(r)
    assert runs == ['sxb_new']; r.stop(); settle(r)

@T('Stop from the page keeps it stopped; Start brings it back')
def _():
    r, runs, ck, p = fresh(); ck.t += 10; settle(r); assert r.status()['running']
    Api(r).stop(); settle(r); assert not r.status()['running'] and r.status()['stopped_by_you']
    ck.t += 100; settle(r); assert len(runs) == 1
    Api(r).start(); settle(r); assert len(runs) == 2 and r.status()['running']; r.stop(); settle(r)

@T('real-money accounts stay blocked: the hidden window can never say yes to the warning')
def _():
    assert Headless().confirm('really?') is False
    r, runs, ck, p = fresh(allow_live=True); ck.t += 10; settle(r)
    assert not r.status()['running'] and not runs

@T('engine that ends by itself is not restarted every 5 seconds')
def _():
    p = os.path.join(tempfile.mkdtemp(dir=HOME), 'config.json'); config.save(dict(server_url='https://x.onrender.com', key='sxb_abc'), p); runs = []; ck = Clock()
    class Quick(FakeEngine):
        def run(self, stop, on_status): self.runs.append(1)
    r = Runner(p, engine_factory=lambda c, log: Quick(c, log, runs), clock=ck); ck.t += 10; settle(r, 10); assert len(runs) == 1
    ck.t += 10; settle(r, 5); assert len(runs) == 1
    ck.t += 70; settle(r, 10); assert len(runs) == 2

@T('the key never appears in what the page can read')
def _():
    r, runs, ck, p = fresh(); ck.t += 10; settle(r); assert 'sxb_abc' not in str(r.status()); r.stop(); settle(r)

@T('the page can only call status, start, stop, save_key and clear_key (the runner is hidden)')
def _():
    pub = [n for n in dir(Api(Runner(os.path.join(HOME, 'c.json')))) if not n.startswith('_')]
    assert sorted(pub) == ['clear_key', 'save_key', 'start', 'status', 'stop'], pub

@T('window address: your own server when it is https, else the app address')
def _():
    assert window_url(config.clean({'server_url': 'https://mine.onrender.com/'})) == 'https://mine.onrender.com'
    assert window_url(config.clean({'server_url': 'http://evil'})) == DEFAULT_URL and window_url(config.clean({})) == DEFAULT_URL

class FakeWebview:
    def __init__(self, boom=False): self.created, self.boom = [], boom
    def create_window(self, title, url, **kw):
        if self.boom: raise RuntimeError('no WebView2')
        class Ev:
            def __init__(s): s.fn = []
            def __iadd__(s, f): s.fn.append(f); return s
        w = types.SimpleNamespace(events=types.SimpleNamespace(closed=Ev())); self.created.append((title, url, kw, w)); return w
    def start(self, func=None):
        w = self.created[-1][3]; t = threading.Thread(target=func, daemon=True); t.start(); threading.Event().wait(0.5)
        for f in w.events.closed.fn: f()
        t.join(3)

@T('the window opens the app address, phone-app size, dark background, and closes cleanly')
def _():
    r, runs, ck, p = fresh(); wv = FakeWebview(); ck.t += 10
    rc = webwin.main(webview=wv, runner=r)
    t, url, kw, w = wv.created[0]
    assert rc == 0 and t == 'spaceXBot' and url.startswith('https://') and kw['width'] < kw['height'] and kw['background_color'] == '#10151E'
    assert runs and r.p.thread is not None and not r.p.thread.is_alive()

@T('web window cannot open: falls back to the plain window')
def _():
    called = []; real = webwin._fallback; webwin._fallback = lambda: called.append(1) or 0
    try:
        r, runs, ck, p = fresh(); rc = webwin.main(webview=FakeWebview(boom=True), runner=r)
    finally: webwin._fallback = real
    assert rc == 0 and called == [1]

@T('pywebview not installed: falls back to the plain window')
def _():
    called = []; real = webwin._fallback; webwin._fallback = lambda: called.append(1) or 0
    saved = sys.modules.pop('webview', None); sys.modules['webview'] = None
    try: rc = webwin.main(runner=fresh()[0])
    finally:
        webwin._fallback = real; sys.modules.pop('webview', None)
        if saved: sys.modules['webview'] = saved
    assert rc == 0 and called == [1]

@T('the launcher (desktop_app.py) starts the web window and self-tests it')
def _():
    src = open(os.path.join(ROOT, 'desktop_app.py'), encoding='utf-8').read()
    assert 'from desktop.webwin import main as window' in src and "'desktop.webwin'" in src

w = max(len(n) for n, _, _ in R)
for n, ok, err in R: print(('PASS ' if ok else 'FAIL ') + n.ljust(w), '' if ok else ' <- ' + err)
bad = [n for n, ok, _ in R if not ok]; print(f'\n{len(R) - len(bad)}/{len(R)} passed'); sys.exit(1 if bad else 0)
