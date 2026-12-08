"""CH9: voice input (static/chat_voice.js). Run: python tests/test_ch9.py (ends N/N passed). Needs node for part B.
Part A: the page text (what the file may and may not do). Part B: the controller make() in node with a fake speech service, fake microphone meter, fake clock.
VOICE_JS=path runs both parts against another copy of chat_voice.js (used to prove each rule's test goes red when the rule is removed)."""
import os, re, sys, subprocess
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
JS = os.environ.get('VOICE_JS') or os.path.join(R, 'static', 'chat_voice.js')
rd = lambda *p: open(os.path.join(R, *p), encoding='utf-8').read()
idx, src, chat = rd('static', 'index.html'), open(JS, encoding='utf-8').read(), rd('static', 'chat.js')
res = []
def T(n, ok): res.append((n, bool(ok))); print(('PASS ' if ok else 'FAIL ') + n)

# ---------- Part A: page text ----------
T('Android build declares the microphone permission (without it the app can only say "blocked")', all(x in open(os.path.join(R, 'android-wrapper', 'prepare.py'), encoding='utf-8').read() for x in ("'RECORD_AUDIO'", "'MODIFY_AUDIO_SETTINGS'")))
T('inside the Android app the blocked message points to phone Settings > Apps > spaceXBot', 'Settings > Apps > spaceXBot' in src and 'env.app' in src)
T('chat_voice.js is loaded ONCE, after chat_save.js and before chat_pet.js and chat_speak.js', idx.count('/static/chat_voice.js') == 1 and idx.index('chat_save.js') < idx.index('chat_voice.js') < idx.index('chat_pet.js') < idx.index('chat_speak.js'))
T('the file is the voice INPUT (it listens; it never speaks)', 'SpeechRecognition' in src and 'speechSynthesis' not in src and 'SpeechSynthesisUtterance' not in src)
T('no hard-coded colours (site variables only)', not re.search(r'#[0-9a-fA-F]{6}\b', src))
T('nothing is sent, stored or kept by this file (no network, no storage, no recording)', not re.search(r'fetch\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|indexedDB|MediaRecorder', src))
T('spoken words are written with textContent, never as HTML', 'innerHTML' not in src and 'wordsEl.textContent = s.words' in src)
T('the person is told the browser\'s speech service makes the words', "uses your browser's speech service" in src)
T('the microphone button sits next to Send and has a label', 'sendBtn.parentNode.insertBefore(mic, sendBtn)' in src and 'setAttribute("aria-label", "Voice typing")' in src)
T('Cancel, Send and Escape are wired', 'bCancel.addEventListener("click"' in src and 'bSend.addEventListener("click"' in src and 'e.key === "Escape"' in src)
T('the microphone is let go when the app is hidden, the tab is left or the page closes', all(k in src for k in ('"visibilitychange"', '"hashchange"', '"pagehide"')) and 'stream.getTracks().forEach' in src)
T('Android Chrome gets one session per phrase (it repeats words in continuous mode)', 'r.continuous = !env.android' in src and 'android: /Android/i.test(navigator.userAgent' in src)
T('the page tells CH10 about the voice (onVoice, voiceLevel, voiceState)', 'sx.onVoice(s.state)' in src and 'sx.voiceLevel = ctl.level' in src and 'sx.voiceState = ctl.state' in src)
T('hands-free (CH11) can drive this voice box (start, send, cancel, words, supported)', all(k in src for k in ('sx.voiceStart', 'sx.voiceSend', 'sx.voiceCancel', 'sx.voiceWords', 'sx.voiceSupported')))
T('chat.js still gives what this file needs (#cxIn, #cxSend, send, busy)', all(k in chat for k in ('id="cxIn"', 'id="cxSend"', 'send: submit', 'busy: function')))
T('the language CH14 chose for the microphone (sxChat.voiceLang) is used first', '(sx && sx.voiceLang) || document.documentElement.lang' in src)
T('reduced motion is respected (the bars stand still)', 'prefers-reduced-motion' in src)

# ---------- Part B: the controller in node ----------
H = r"""
const V = require(process.argv[1]); const rows = []; const T = (n, ok) => rows.push([n, !!ok]);
const wait = () => new Promise(r => setTimeout(r, 0));
function mk(o) {
  o = o || {}; const e = { t: 1000, ticks: [], recs: [], input: o.input || '', sent: 0, evs: [], busy: !!o.busy, meterStops: 0 };
  class Rec { constructor() { e.recs.push(this); this.started = false; this.aborted = false; } start() { this.started = true; } abort() { this.aborted = true; } }
  const meter = o.meter ? { start: () => Promise.resolve(true), stop: () => { e.meterStops++; }, level: () => 0.5 } : null;
  const env = { Rec: o.noRec ? null : Rec, android: !!o.android, meter, now: () => e.t, every: (fn) => { const h = { fn, on: true }; e.ticks.push(h); return () => { h.on = false; }; }, lang: () => 'en-US', maxSec: o.maxSec,
    chat: { busy: () => e.busy, getInput: () => e.input, setInput: t => { e.input = t; }, send: () => { e.sent++; e.sentText = e.input; e.input = ''; } } };
  e.ctl = V.make(env); e.ctl.on(s => e.evs.push(s));
  e.tick = ms => { e.t += ms; e.ticks.forEach(h => h.on && h.fn()); };
  e.rec = () => e.recs[e.recs.length - 1];
  e.say = (arr) => { const r = arr.map(a => { const x = [{ transcript: a[0] }]; x.isFinal = a[1]; return x; }); e.rec().onresult({ results: r }); };
  return e;
}
(async () => {
  { const e = mk({ noRec: true }), r = e.ctl.start();
    T('no speech service here: it says so and does nothing', e.ctl.supported() === false && /not available/.test(r.error) && e.ctl.state() === 'idle'); }
  { const e = mk({ busy: true }), r = e.ctl.start();
    T('it does not start while an answer is being written', /Wait for the answer/.test(r.error) && e.ctl.state() === 'idle' && e.recs.length === 0); }
  { const e = mk(), r = e.ctl.start(); await wait(); const rec = e.rec();
    T('start: listening, the speech service gets the phone language, interim words on, a second start is refused', r.ok === true && e.ctl.state() === 'listening' && rec.started && rec.lang === 'en-US' && rec.interimResults === true && rec.continuous === true && e.ctl.start().error === 'Already listening.'); }
  { const e = mk(); e.ctl.start(); await wait();
    e.say([['hello', true], ['wor', false]]); const a = e.ctl.words(); e.say([['hello', true], ['wor', false]]); const b = e.ctl.words(); e.say([['hello', true], ['world', true]]);
    T('words are rebuilt from ALL results each time, never added up (the same report twice gives the same words)', a === 'hello wor' && b === 'hello wor' && e.ctl.words() === 'hello world'); }
  { const e = mk(); e.ctl.start(); await wait(); e.say([['hello', true], ['hello world', true]]);
    T('a final that the next final repeats and extends is dropped (no "hello hello world")', e.ctl.words() === 'hello world'); }
  { const e = mk(); e.ctl.start(); await wait(); e.say([['hello', true]]); e.rec().onend(); await wait(); const second = e.rec(); e.say([['world', true]]);
    T('when the browser ends a session by itself, a new one starts and the words are kept', e.recs.length === 2 && second.started && e.ctl.words() === 'hello world' && e.ctl.state() === 'listening'); }
  { const e = mk({ input: 'Please explain', meter: true }); e.ctl.start(); await wait(); e.say([['burst mode', true]]); const r = e.ctl.send();
    T('Send: typed words + spoken words go as one message, the microphone and the service are released', r.ok && e.sent === 1 && e.sentText === 'Please explain burst mode' && e.ctl.state() === 'idle' && e.recs[0].aborted && e.meterStops >= 1); }
  { const e = mk(); e.ctl.start(); await wait(); const r = e.ctl.send();
    T('Send with nothing heard says so, sends nothing and lets go of the microphone', /did not hear/.test(r.error) && e.sent === 0 && e.ctl.state() === 'idle' && e.recs[0].aborted); }
  { const e = mk({ input: 'typed' }); e.ctl.start(); await wait(); e.say([['spoken', true]]); e.ctl.cancel();
    T('Cancel: nothing is sent, the typed words stay as they were, everything is released', e.sent === 0 && e.input === 'typed' && e.ctl.state() === 'idle' && e.recs[0].aborted); }
  { const e = mk({ input: 'a' }); e.ctl.start(); await wait(); e.say([['spoken', true]]); e.busy = true; const r = e.ctl.send();
    T('Send while an answer is being written: the words go into the box, nothing is sent', /Wait for the answer/.test(r.error) && e.sent === 0 && e.input === 'a spoken'); }
  { const e = mk(); e.ctl.start(); await wait(); e.say([['kept words', true]]); e.rec().onerror({ error: 'not-allowed' });
    T('a blocked microphone: plain message, the words already heard are kept in the box', e.ctl.state() === 'idle' && e.input === 'kept words' && /blocked/.test(JSON.stringify(e.evs.slice(-1)))); }
  { const e = mk(); e.ctl.start(); await wait(); e.rec().onerror({ error: 'network' });
    T('no internet: it says voice typing needs a connection', e.ctl.state() === 'idle' && /internet/.test(JSON.stringify(e.evs.slice(-1)))); }
  { const e = mk(); e.ctl.start(); await wait(); e.rec().onerror({ error: 'no-speech' }); e.rec().onerror({ error: 'aborted' });
    T('"no-speech" and "aborted" are not errors (it keeps listening)', e.ctl.state() === 'listening'); }
  { const e = mk({ meter: true }); e.ctl.start(); await wait(); e.rec().onerror({ error: 'audio-capture' }); await wait();
    const goes = e.ctl.state() === 'listening' && e.recs.length === 2 && e.meterStops >= 1; e.rec().onerror({ error: 'audio-capture' });
    T('the picture meter and the speech service fight over the microphone: it retries once without the meter, then says "no microphone"', goes && e.ctl.state() === 'idle' && /No microphone/.test(JSON.stringify(e.evs.slice(-1)))); }
  { const e = mk({ maxSec: 3 }); e.ctl.start(); await wait(); e.say([['long talk', true]]); e.tick(4000);
    T('the time limit puts the words in the box and says so', e.ctl.state() === 'idle' && e.input === 'long talk' && /Time limit/.test(JSON.stringify(e.evs.slice(-1)))); }
  { const e = mk({ maxSec: 3 }); e.ctl.start(); await wait(); e.tick(4000);
    T('the time limit with nothing heard says "did not hear"', e.ctl.state() === 'idle' && e.input === '' && /did not hear/.test(JSON.stringify(e.evs.slice(-1)))); }
  { const e = mk(); e.ctl.start(); await wait(); e.say([['x', true]]); for (let i = 0; i < 40 && e.ctl.state() === 'listening'; i++) { e.rec().onend(); await wait(); }
    T('a browser that keeps ending sessions cannot loop forever (stops after 30, words kept)', e.ctl.state() === 'idle' && e.recs.length <= 32 && e.input === 'x'); }
  { const e = mk({ android: true }); e.ctl.start(); await wait(); const first = e.rec();
    T('Android: one phrase per session (not continuous)', first.continuous === false); }
  { const e = mk({ android: true }); e.ctl.start(); await wait(); let n = 0; for (let i = 0; i < 60; i++) { e.say([['w' + i, true]]); e.rec().onend(); await wait(); n++; }
    T('Android: 60 phrases in a row are all kept and it is still listening', e.ctl.state() === 'listening' && e.ctl.words().split(' ').length === 60); }
  { const e = mk(); e.ctl.start(); await wait(); const old = e.rec(), h = old.onresult; e.ctl.cancel(); h && h({ results: [Object.assign([{ transcript: 'late' }], { isFinal: true })] });
    T('words that arrive after Cancel are ignored', e.ctl.words() === '' && e.ctl.state() === 'idle' && old.onresult === null); }
  { const e = mk(); e.ctl.start(); await wait(); const old = e.rec(), h = old.onerror, n = e.evs.length; e.ctl.cancel(); const after = e.evs.length; h && h({ error: 'network' });
    T('an error that arrives after Cancel is ignored (no message, nothing changes)', e.evs.length === after && after === n + 1 && e.ctl.state() === 'idle'); }
  { const e = mk({ meter: true }); const z = e.ctl.level(); e.ctl.start(); await wait();
    T('level: 0 when not listening; the real microphone level while listening', z === 0 && e.ctl.level() === 0.5); }
  { const e = mk(); e.ctl.start(); await wait(); const quiet = e.ctl.level(); e.rec().onspeechstart(); const loud = e.ctl.level(); e.t += 800; const later = e.ctl.level();
    T('level without a meter: the bars follow when speech is heard, then settle low', quiet === 0.05 && loud > 0.5 && later === 0.05); }
  { const e = mk(); e.ctl.start(); await wait(); e.say([['hi', true]]); e.tick(2000);
    T('the clock and words are reported while listening (the voice box shows them)', e.evs.length > 0 && e.evs[e.evs.length - 1].secs === 2 && e.evs[e.evs.length - 1].words === 'hi'); }
  { T('join: one space between typed and spoken words, empty parts add nothing', V.join('a', 'b') === 'a b' && V.join('', 'b') === 'b' && V.join('  a  ', 'b') === 'a b'); }
  rows.forEach(r => console.log((r[1] ? 'PASS ' : 'FAIL ') + r[0])); console.log(rows.filter(r => r[1]).length + '/' + rows.length + ' node');
})();
"""
p = subprocess.run(['node', '-e', H, JS], capture_output=True, text=True, timeout=120)
for l in p.stdout.splitlines():
    if l.startswith('PASS ') or l.startswith('FAIL '): T('B: ' + l[5:], l.startswith('PASS '))
if p.returncode != 0: print(p.stderr[:800])
T('B: node ran the controller tests to the end', p.returncode == 0 and p.stdout.strip().splitlines()[-1].endswith(' node'))

ok = sum(1 for _, k in res if k); print('%d/%d passed' % (ok, len(res)))
sys.exit(0 if ok == len(res) else 1)
