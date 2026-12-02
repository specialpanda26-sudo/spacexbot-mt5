"""The spaceXBot desktop window that looks exactly like the phone app: it opens the SAME pages (your Render site) inside a Windows window,
and the trading engine runs quietly behind it. Run:  python -m desktop.webwin     (the .exe starts here too).
If the web window cannot open on this PC (pywebview or Microsoft Edge WebView2 missing) it falls back to the plain window in gui.py."""
import os, re, sys, time
from . import config
from .presenter import Presenter

DEFAULT_URL = 'https://spacexbot-gn73.onrender.com'      # same address the Android app opens (android-wrapper/capacitor.config.json)
BG = '#10151E'
RETRY_SECONDS = 5          # how often it looks again for a usable key
BACKOFF_SECONDS = 60       # wait this long before restarting an engine that ended by itself
KEY_RE = re.compile(r'^sxb_[A-Za-z0-9_-]{16,76}$')      # what the server's key looks like: sxb_ + letters, digits, - and _

class Headless:
    """The 'ui' the Presenter talks to, with no screen: it only remembers the latest text so the page can ask for it."""
    def __init__(self, cfg_path=None):
        self.cfg_path = cfg_path; self.line, self.colour, self.advice = 'Starting...', 'idle', ''; self.logs = []; self.button = ('Start', True)
    def get_form(self):
        c = config.load(self.cfg_path); return {k: c[k] for k in ('server_url', 'key', 'suffix', 'allow_live')}
    def set_form(self, d): pass
    def set_status(self, text, colour): self.line, self.colour = text, colour
    def set_advice(self, text): self.advice = text
    def set_button(self, text, enabled): self.button = (text, enabled)
    def set_fields_enabled(self, on): pass
    def confirm(self, text): return False          # no pop-up here, so real-money accounts stay blocked unless allow_live was already saved as true
    def append_log(self, line): self.logs = (self.logs + [line])[-200:]

class Runner:
    """Starts the engine by itself as soon as a usable server address + key are saved; never opens a screen."""
    def __init__(self, cfg_path=None, engine_factory=None, clock=time.time):
        self.cfg_path, self.clock = cfg_path, clock; self.ui = Headless(cfg_path)
        self.p = Presenter(self.ui, cfg_path, **({'engine_factory': engine_factory} if engine_factory else {}))
        self.off = False; self.last_try = 0; self.was_running = False; self.restart = False
        self.allowed = None; self.where = None          # set by open_window: the one server address this window may save a key for, and a way to read the page it is showing now

    def ready(self): return not config.problems(config.load(self.cfg_path))

    def tick(self):
        """Called a few times a second from one background thread."""
        self.p.pump()
        if self.was_running and not self.p.running: self.last_try = self.clock() + BACKOFF_SECONDS - RETRY_SECONDS      # ended by itself: wait before trying again
        if self.restart and not self.p.running: self.restart = False; self.off = False; self.last_try = 0          # a new key was saved: start now, no waiting
        self.was_running = self.p.running
        if self.p.running or self.off or self.clock() - self.last_try < RETRY_SECONDS: return
        self.last_try = self.clock()
        if self.ready(): self.p.start(); self.was_running = self.p.running
        else: self.ui.set_status('Waiting for your key', 'idle'); self.ui.set_advice('Open the Connect tab in the app and make your key.')

    def status(self):
        return {'line': self.ui.line, 'colour': self.ui.colour, 'advice': self.ui.advice, 'running': self.p.running, 'stopped_by_you': self.off, 'log': list(self.ui.logs[-30:])}
    def start(self): self.off = False; self.last_try = 0; return True
    def stop(self): self.off = True; self.p.stop(); return True
    def close(self): self.p.close()

    def _page_ok(self, url):
        """Only the spaceXBot server's own page may hand over a key (any page shown in this window could call the Api otherwise)."""
        if self.allowed is not None and url != self.allowed: return False
        if self.where is None: return True
        try: cur = str(self.where() or '')
        except Exception: return False
        return cur == url or cur[:len(url) + 1] in (url + '/', url + '?', url + '#')

    def save_key(self, url, key):
        """The page made a personal key (Connect tab > Make my key): keep it with the server address, and (re)start the engine with it."""
        url = str(url or '').strip().rstrip('/'); key = str(key or '').strip()
        if not (url.startswith('https://') or url.startswith('http://127.0.0.1') or url.startswith('http://localhost')): return {'ok': False, 'error': 'The desktop app needs the https address of your server.'}
        if not KEY_RE.match(key): return {'ok': False, 'error': 'That does not look like a spaceXBot key.'}
        if not self._page_ok(url): return {'ok': False, 'error': 'A key can only be saved from your own spaceXBot page.'}
        c = config.load(self.cfg_path); c.update(server_url=url, key=key)
        try: config.save(c, self.cfg_path)
        except OSError: return {'ok': False, 'error': 'Could not save the key on this PC.'}
        self.restart = True; self.off = False
        if self.p.running: self.p.stop()          # the old key stops now; tick() starts the engine with the new one
        else: self.last_try = 0
        return {'ok': True}

    def clear_key(self):
        """The page removed the link: forget the key on this PC and stop trading."""
        if not self._page_ok(self.allowed or ''): return {'ok': False, 'error': 'Not allowed from this page.'}
        c = config.load(self.cfg_path); c['key'] = ''
        try: config.save(c, self.cfg_path)
        except OSError: return {'ok': False, 'error': 'Could not update the settings on this PC.'}
        self.restart = False; self.p.stop(); return {'ok': True}

class Api:
    """What the page may call (window.pywebview.api.status() ...). Names with an underscore are hidden from the page."""
    def __init__(self, runner): self._r = runner
    def status(self): return self._r.status()
    def start(self): return self._r.start()
    def stop(self): return self._r.stop()
    def save_key(self, url, key): return self._r.save_key(url, key)
    def clear_key(self): return self._r.clear_key()

def window_url(cfg):
    u = cfg['server_url']; return u if u.startswith('https://') else DEFAULT_URL

def open_window(runner, url, webview, seen=None):
    """Shows the page and keeps the engine ticking until the window is closed. Returns when the window is closed."""
    done = {'closed': False}
    w = webview.create_window('spaceXBot', url, js_api=Api(runner), width=460, height=860, min_size=(380, 600), background_color=BG)
    try: w.events.closed += lambda *a: done.update(closed=True)
    except Exception: pass
    runner.allowed = url; runner.where = getattr(w, 'get_current_url', lambda: None)          # a pywebview without get_current_url can never save a key
    def loop():
        if seen is not None: seen['opened'] = True
        while not done['closed']:
            try: runner.tick()
            except Exception as e:
                from .gui import crash_log; crash_log('webwin tick: %s: %s' % (e.__class__.__name__, e))
            time.sleep(0.3)
    try: webview.start(loop, private_mode=False, storage_path=os.path.join(config.home(), 'webview'))          # private_mode off: the sign-in survives closing the app
    except TypeError: webview.start(loop)          # an older pywebview without these options
    done['closed'] = True

def _fallback():
    from .gui import main as plain; return plain()

def main(argv=None, webview=None, runner=None):
    try:
        if webview is None: import webview
    except ImportError: return _fallback()
    runner = runner or Runner(); seen = {'opened': False}
    try: open_window(runner, window_url(config.load()), webview, seen)
    except Exception as e:
        from .gui import crash_log; crash_log('webwin: %s: %s' % (e.__class__.__name__, e))
        try: runner.close()
        except Exception: pass
        return 1 if seen['opened'] else _fallback()          # the web window never appeared: use the plain window instead
    try: runner.close()
    except Exception: pass
    return 0

if __name__ == '__main__': sys.exit(main())
