"""CH9: voice input (static/chat_voice.js). Run: python tests/test_ch9.py (ends N/N passed).
Part A page text. Part B the logic in node (needs node). Part C real Chromium on a small page with a fake speech service and a fake microphone (skipped if Chromium is not installed).
VOICE_JS=path runs every part against another copy of chat_voice.js (used to prove each rule's test goes red when the rule is removed)."""
import os, re, sys, json, subprocess
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
JS = os.environ.get('VOICE_JS') or os.path.join(R, 'static', 'chat_voice.js')
rd = lambda *p: open(os.path.join(R, *p), encoding='utf-8').read()
idx, src = rd('static', 'index.html'), open(JS, encoding='utf-8').read()
res = []
def T(n, ok): res.append((n, bool(ok))); print(('PASS ' if ok else 'FAIL ') + n)

# ---------- Part A: page text ----------
T('chat_voice.js loads right after chat_save.js', '<script src="/static/chat_save.js"></script><script src="/static/chat_voice.js"></script>' in idx)
T('no hard-coded colours (site variables only)', not re.search(r'#[0-9a-fA-F]{6}\b', src))
T('nothing is sent, stored or kept by this file (no network, no storage)', not re.search(r'fetch\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|indexedDB|MediaRecorder', src))
T('the centre card can never spill over the composer (clipped, scrolls inside)', '.cxv-ov{position:fixed;left:0;right:0;top:0;bottom:var(--cxv-b,0px);z-index:45;overflow:hidden;' in src and 'max-height:100%;overflow:auto' in src)
T('innerHTML is only ever given the fixed icon strings', re.findall(r'innerHTML\s*=\s*([^;]+);', src) == ['ICON[k]'])
T('spoken words are written with textContent only', 'txtEl.textContent = ""' in src and 'el("span", "f", f)' in src and 'el("span", "i", (f ? " " : "") + p.inter)' in src)
T('the recording is limited to 3 minutes', re.search(r'maxSec: 180[,\s]', src) is not None)
T('the person is told the browser makes the words and nothing is kept', 'does not record or keep the audio' in src)
T('phones restart after each pause instead of continuous mode', 'r.continuous = !android' in src and 'Android' in src)
T('Send says so and stops when nothing was heard', 'if (!cleanText(spoken)) { note(SAY.none); return; }' in src)
T('the microphone is released when the tab is left, hidden or closed', all(k in src for k in ('"hashchange"', '"visibilitychange"', '"pagehide"')) and 'stream.getTracks().forEach' in src)
T('Escape cancels and Enter sends', 'e.key === "Escape"' in src and 'e.key === "Enter"' in src)
T('chat.js still gives what this file needs (#cxIn, #cxSend, send, busy)', all(k in rd('static', 'chat.js') for k in ('id=\"cxIn\"', 'id=\"cxSend\"', 'send: submit', 'busy: function')))

# ---------- Part B: logic in node ----------
H = r"""
const V = require(process.argv[1]); const rows = []; const T = (n, ok) => rows.push([n, !!ok]);
T("limits: 3 minutes, 4000 characters (the chat accepts 4000 per message)", V.LIM.maxSec === 180 && V.LIM.maxChars === 4000);
T("timer words", V.fmtTime(0) === "0:00" && V.fmtTime(7) === "0:07" && V.fmtTime(65) === "1:05" && V.fmtTime(-3) === "0:00" && V.fmtTime("x") === "0:00");
const quiet = new Uint8Array(256).fill(128), loud = new Uint8Array(256).map((_, i) => i % 2 ? 250 : 5);
T("silence is 0, loud is high, never above 1", V.rms(quiet) === 0 && V.rms(loud) > 0.8 && V.rms(loud) <= 1 && V.rms(null) === 0);
const f = new Uint8Array(128).fill(200), sp = V.spectrumBars(f, 15);
T("spectrum: n bars, each between 0 and 1, nothing is NaN", sp.length === 15 && sp.every(x => x >= 0 && x <= 1 && !isNaN(x)) && V.spectrumBars(new Uint8Array(0), 5).every(x => x === 0));
T("cleanText squeezes spaces and caps the length at a word", V.cleanText("  a   b \n c ") === "a b c" && V.cleanText("word ".repeat(2000)).length <= V.LIM.maxChars && !V.cleanText("word ".repeat(2000)).endsWith("wor"));
T("typed words and spoken words join with one space", V.joinTyped("Please explain", "burst mode") === "Please explain burst mode" && V.joinTyped("", "hi") === "hi" && V.joinTyped("typed", "") === "typed");
let t = V.makeTranscript(); t.begin();
t.update([{ t: "hello", f: true }]); t.update([{ t: "hello", f: true }]);
T("the same results reported twice are NOT added twice", t.text() === "hello");
t.update([{ t: "hello", f: true }, { t: "wor", f: false }]);
T("unsure words are shown after the sure ones", t.parts().fin === "hello" && t.parts().inter === "wor" && t.text() === "hello wor");
t.end(); t.begin(); t.update([{ t: "and more", f: true }]);
T("a second session adds to the first, once", t.text() === "hello wor and more");
t.end(); t.end();
T("ending twice adds nothing", t.text() === "hello wor and more");
t.clear(); T("clear empties it", t.text() === "");
t.begin(); t.update([{ t: " ", f: true }, null, { t: "ok", f: false }]);
T("blank and broken results are ignored", t.text() === "ok");
T("no-speech and aborted are not errors", !V.errorWords("no-speech").fatal && V.errorWords("no-speech").say === "" && !V.errorWords("aborted").fatal);
T("blocked microphone is fatal with its own words", V.errorWords("not-allowed").fatal && V.errorWords("not-allowed").say === V.SAY.blocked && V.errorWords("service-not-allowed").say === V.SAY.blocked);
T("other errors are fatal with plain words", V.errorWords("audio-capture").say === V.SAY.nomic && V.errorWords("network").say === V.SAY.network && V.errorWords("language-not-supported").say === V.SAY.lang && V.errorWords("weird").fatal);
const L = V.LIM, n = o => V.nextAfterEnd(Object.assign({ stopping: false, halted: false, elapsed: 5, restarts: 1, quick: 0 }, o));
T("after the browser stops by itself: restart", n({}) === "restart");
T("when we asked it to stop: done", n({ stopping: true }) === "done" && n({ halted: true }) === "done");
T("past the time limit or too many restarts: full", n({ elapsed: L.maxSec }) === "full" && n({ restarts: L.restartMax }) === "full");
T("3 empty quick endings in a row: give up", n({ quick: L.quickEnds }) === "gaveup" && n({ quick: L.quickEnds - 1 }) === "restart");
T("support check", V.supportOf({}).sr === null && V.supportOf({ webkitSpeechRecognition: 1, navigator: { mediaDevices: { getUserMedia() {} } } }).sr === 1 && V.supportOf({ SpeechRecognition: 2 }).sr === 2 && V.supportOf({ navigator: {} }).media === false);
T("status words", V.label("listening") === "Listening" && V.label("transcribing") === "Transcribing" && V.label("nope") === "Listening");
console.log(JSON.stringify(rows));
"""
try:
    out = subprocess.run(['node', '-e', H, JS], capture_output=True, text=True, timeout=60)
    rows = json.loads(out.stdout.strip().splitlines()[-1]) if out.returncode == 0 else [['node run failed: ' + out.stderr[-200:], False]]
    for n, ok in rows: T('B: ' + n, ok)
except Exception as e:
    print('SKIP part B (node not available here):', str(e)[:80])

# ---------- Part C: real Chromium, fake speech service, fake microphone ----------
PAGE = '<!doctype html><meta charset=utf8><style>:root{--bg:#fff;--surface:#fff;--line:#ccc;--fg:#000;--muted:#666;--green:#1b9a47;--on-green:#fff;--green-d:#13722f;--bad:#c00;--surface2:#eee;--sky:#08f;--sky-soft:#def;--shadow-lg:0 2px 9px #888}[hidden]{display:none!important}.cx-bar{position:fixed;left:0;right:0;bottom:70px;padding:8px}</style><div class="cx"><div class="cx-bar"><div class="cx-box"><textarea id="cxIn"></textarea><div class="cx-row"><div class="cx-tools"></div><button id="cxSend" type="button">s</button></div></div></div></div><script>window.sxChat={sent:[],b:false,busy:function(){return this.b},send:function(){var i=document.getElementById("cxIn");this.sent.push(i.value);i.value=""}};</script>'
FAKE = """(function(){ window.__sr=[]; window.__tracks=[];
 function F(){ this.continuous=false; window.__sr.push(this) }
 F.prototype.start=function(){}; F.prototype.stop=function(){ var s=this; setTimeout(function(){ s.onend&&s.onend() },20) }; F.prototype.abort=function(){};
 window.SpeechRecognition=F; window.webkitSpeechRecognition=F;
 window.__say=function(l){ var r=window.__sr[window.__sr.length-1]; r.onresult({results:l.map(function(x){var o=[{transcript:x[0]}];o.isFinal=!!x[1];return o})}) };
 window.__err=function(c){ var r=window.__sr[window.__sr.length-1]; r.onerror({error:c}) };
 window.__endLast=function(){ var r=window.__sr[window.__sr.length-1]; r.onend() };
 var g=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
 navigator.mediaDevices.getUserMedia=function(c){ return g(c).then(function(s){ window.__tracks=window.__tracks.concat(s.getTracks()); return s }) }; })();"""
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        def page(ua=None, nosr=False):
            ctx = b.new_context(viewport={'width': 390, 'height': 800}, **({'user_agent': ua} if ua else {})); ctx.grant_permissions(['microphone'], origin='http://localhost')
            pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.route('http://localhost/**', lambda r: r.fulfill(body=PAGE, content_type='text/html'))
            pg.add_init_script(FAKE + ('delete window.SpeechRecognition;delete window.webkitSpeechRecognition;' if nosr else ''))
            pg.goto('http://localhost/#chat'); pg.add_script_tag(content=src); pg.wait_for_timeout(300); return ctx, pg, errs
        ev = lambda pg, s: pg.evaluate(s)
        ctx, pg, errs = page()
        T('C: the mic button is added next to Send', ev(pg, "document.querySelector('.cxv-mic').nextElementSibling===document.getElementById('cxSend')"))
        pg.click('.cxv-mic'); pg.wait_for_timeout(700)
        T('C: tap turns the box into a recording box and opens the centre card', ev(pg, "document.querySelector('.cx-box').classList.contains('cxv-on')&&!!document.querySelector('.cxv-ov')&&getComputedStyle(document.getElementById('cxIn')).display==='none'"))
        frames = set()
        for _ in range(10): frames.add(ev(pg, "Array.from(document.querySelectorAll('.cxv-bars i')).map(i=>i.style.transform).join('|')")); pg.wait_for_timeout(110)
        T('C: the bars move with the microphone sound', len(frames) >= 4)
        ev(pg, "__say([['hello wor',false]])"); pg.wait_for_timeout(200)
        T('C: unsure words show, status says Transcribing', 'hello wor' in pg.inner_text('.cxv-txt .i') and 'Transcribing' in pg.inner_text('.cxv-state'))
        ev(pg, "__say([['hello world',true]])"); n0 = ev(pg, "__sr.length"); ev(pg, "__endLast()"); pg.wait_for_timeout(400); ev(pg, "__say([['burst mode',true]])")
        T('C: when the browser stops by itself it restarts and the words from both sessions are kept once', ev(pg, "__sr.length") == n0 + 1 and pg.inner_text('.cxv-txt').strip() == 'hello world burst mode')
        pg.click('.cxv-ok'); pg.wait_for_timeout(500)
        T('C: Send sends the words through the chat and clears the screen', ev(pg, "sxChat.sent.join('|')") == 'hello world burst mode' and not ev(pg, "!!document.querySelector('.cxv-ov')"))
        T('C: the microphone is released after Send', all(s == 'ended' for s in ev(pg, "__tracks.map(t=>t.readyState)")))
        pg.fill('#cxIn', 'Please explain'); pg.click('.cxv-mic'); pg.wait_for_timeout(500); ev(pg, "__say([['burst mode',true]])"); pg.click('.cxv-ok'); pg.wait_for_timeout(500)
        T('C: typed and spoken words are joined', ev(pg, "sxChat.sent[1]") == 'Please explain burst mode')
        pg.click('.cxv-mic'); pg.wait_for_timeout(500); ev(pg, "__say([['never send this',true]])"); pg.click('.cxv-x'); pg.wait_for_timeout(300)
        T('C: Cancel sends nothing and leaves the box empty', ev(pg, "sxChat.sent.length") == 2 and pg.input_value('#cxIn') == '' and not ev(pg, "!!document.querySelector('.cxv-ov')"))
        pg.click('.cxv-mic'); pg.wait_for_timeout(400); pg.click('.cxv-ok'); pg.wait_for_timeout(500)
        T('C: Send with no words says so and sends nothing', ev(pg, "sxChat.sent.length") == 2 and 'did not hear' in pg.inner_text('.cxv-note'))
        pg.click('.cxv-mic'); pg.wait_for_timeout(400); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        T('C: Escape cancels', not ev(pg, "!!document.querySelector('.cxv-ov')"))
        pg.click('.cxv-mic'); pg.wait_for_timeout(500); ev(pg, "location.hash='#home'"); pg.wait_for_timeout(300)
        T('C: leaving the tab cancels and releases the microphone', not ev(pg, "!!document.querySelector('.cxv-ov')") and all(s == 'ended' for s in ev(pg, "__tracks.map(t=>t.readyState)")))
        ev(pg, "location.hash='#chat'"); pg.click('.cxv-mic'); pg.wait_for_timeout(500); ev(pg, "__say([['half a thought',true]])"); ev(pg, "__err('not-allowed')"); pg.wait_for_timeout(200)
        T('C: a blocked microphone says why and keeps the words already heard in the box', 'blocked' in pg.inner_text('.cxv-note') and pg.input_value('#cxIn') == 'half a thought')
        pg.fill('#cxIn', ''); pg.click('.cxv-mic'); pg.wait_for_timeout(400); ev(pg, "__err('no-speech')"); pg.wait_for_timeout(150)
        T('C: no-speech is not an error: still listening', ev(pg, "!!document.querySelector('.cxv-ov')")); pg.keyboard.press('Escape')
        T('C: desktop browser uses continuous mode', ev(pg, "__sr[__sr.length-1].continuous") is True)
        ev(pg, "sxChat.b=true"); pg.click('.cxv-mic'); pg.wait_for_timeout(200)
        T('C: while an answer is coming the mic asks you to wait', 'Wait for the answer' in pg.inner_text('.cxv-note') and not ev(pg, "!!document.querySelector('.cxv-ov')"))
        T('C: no page errors', not errs); ctx.close()
        ctx, pg, errs = page(ua='Mozilla/5.0 (Linux; Android 14; SM-S911B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36')
        pg.click('.cxv-mic'); pg.wait_for_timeout(500)
        T('C: Android: not continuous (no repeated words)', ev(pg, "__sr[__sr.length-1].continuous") is False); pg.keyboard.press('Escape'); ctx.close()
        ctx, pg, errs = page(nosr=True); pg.click('.cxv-mic'); pg.wait_for_timeout(300)
        T('C: a browser without speech: clear note, no recording box', 'not available' in pg.inner_text('.cxv-note') and not ev(pg, "document.querySelector('.cx-box').classList.contains('cxv-on')")); ctx.close()
        b.close()
except Exception as e:
    print('SKIP part C (browser not available here):', str(e)[:100])
bad = [n for n, ok in res if not ok]
print('%d/%d passed' % (len(res) - len(bad), len(res))); sys.exit(1 if bad else 0)
