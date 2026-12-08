"""CH11: spoken replies and hands-free (static/chat_speak.js, needs node) plus the hooks in chat.js and chat_voice.js.
Run: python tests/test_ch11.py (ends N/N passed). SPEAK_JS=path runs the logic against another copy of chat_speak.js (to prove a rule's test goes red when the rule is removed)."""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
JS = os.environ.get('SPEAK_JS') or os.path.join(ROOT, 'static', 'chat_speak.js')
rd = lambda *p: open(os.path.join(ROOT, *p), encoding='utf-8').read()
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)

H_ = r"""
const V = require(process.argv[1]); const res = []; const T = (n, ok) => res.push([n, !!ok]);
class U { constructor(t) { this.text = t; } }
function synth(voices) { const s = { spoken: [], cancels: 0, getVoices: () => voices || [], speak(u) { s.spoken.push(u); }, cancel() { s.cancels++; } }; return s; }
const texts = s => s.spoken.map(u => u.text);

/* ---- the words that are read ---- */
T('clean: markdown signs, code marks and links are not read out', (() => { const c = V.clean('**Daily loss** is `2%`. See https://x.com/a now.\n- one\n# Head'); return !/[*`#]|http/.test(c) && c.includes('Daily loss') && c.includes('2%'); })());
T('clean: a code block is left out entirely', !V.clean('Before ```python\nprint(1)\n``` after').includes('print'));
T('clean: nothing in, nothing out', V.clean('') === '' && V.clean(null) === '' && V.clean('***  ###') === '');
const ch = V.chunk(('word' + ' ').repeat(300).trim());
T('chunk: no piece is longer than the limit and no word is lost', ch.every(c => c.length <= V.MAXCHUNK) && ch.join(' ').split(' ').length === 300);
T('chunk: sentences stay whole and in order', JSON.stringify(V.chunk('One. Two! Three?')) === JSON.stringify(['One.', 'Two!', 'Three?']));
T('chunk: a long sentence is cut at commas or spaces, never in the middle of a word', (() => { const src = 'alpha, ' + 'beta '.repeat(60) + 'end.', c = V.chunk(src); return c.every(x => x.length <= V.MAXCHUNK) && JSON.stringify(c.join(' ').split(/\s+/)) === JSON.stringify(src.split(/\s+/)); })());
T('chunk: empty text gives no pieces', V.chunk('').length === 0 && V.chunk('   ').length === 0);
T('limit: a very long answer is cut at a space, not read for minutes', (() => { const l = V.limit('ab '.repeat(3000)); return l.length <= V.SPEAK_MAX && l.length > V.SPEAK_MAX - 5; })());
T('lang: Swahili words give sw, English gives en, a short text gives en', V.lang('Habari yako, nina pesa kidogo leo sana') === 'sw' && V.lang('How is my risk set today?') === 'en' && V.lang('ok') === 'en');
T('pickVoice: the language voice, a local one first, null when none', (() => { const a = { lang: 'en-US', localService: false }, b = { lang: 'en-GB', localService: true }, s = { lang: 'sw-KE', localService: false }; return V.pickVoice([a, b], 'en') === b && V.pickVoice([a, b, s], 'sw') === s && V.pickVoice([a, b], 'sw') === null && V.pickVoice([], 'en') === null; })());

/* ---- the player ---- */
{ const s = synth(), v = V.makeVoice(s, U), st = []; v.listen(x => st.push(x));
  const ok = v.speak('First sentence. Second sentence.');
  T('speak: it starts, says "talking" and reads ONE piece at a time', ok === true && v.state() === 'talking' && texts(s).length === 1 && texts(s)[0] === 'First sentence.');
  s.spoken[0].onend(); T('speak: the next piece starts only when the first one ended', texts(s).length === 2 && texts(s)[1] === 'Second sentence.' && v.state() === 'talking');
  s.spoken[1].onend(); T('speak: after the last piece it is idle again', v.state() === 'idle' && st.join() === 'talking,idle'); }
{ const s = synth(), v = V.makeVoice(s, U); v.speak('One. Two. Three.'); const old = s.spoken[0]; v.stop(); old.onend();
  T('stop: cancels at once, goes idle, and the old piece ending later starts nothing', v.state() === 'idle' && s.cancels >= 1 && texts(s).length === 1); }
{ const s = synth(), v = V.makeVoice(s, U); v.speak('Old one. Old two.'); const old = s.spoken[0]; v.speak('New one.'); old.onend();
  T('a new speak() cancels the old one first (no two voices over each other) and only the new text is read', s.cancels >= 1 && texts(s).join('|') === 'Old one.|New one.' && v.state() === 'talking'); }
{ const s = synth(), v = V.makeVoice(s, U), st = []; v.listen(x => st.push(x));
  T('speak: markup only or empty says nothing and changes nothing', v.speak('') === false && v.speak('```x```') === false && v.speak('***') === false && texts(s).length === 0 && st.length === 0); }
{ const s = synth(), v = V.makeVoice(s, U);
  T('answer(): with auto off nothing is read', v.auto === false && v.answer('Hello there.') === false && texts(s).length === 0);
  v.auto = true; T('answer(): with auto on it is read', v.answer('Hello there.') === true && texts(s)[0] === 'Hello there.'); }
{ const s = synth(), v = V.makeVoice(s, U); v.speak('One. Two.'); s.spoken[0].onerror();
  T('a voice error ends the reading cleanly (idle, nothing more is started)', v.state() === 'idle' && texts(s).length === 1); }
{ const sw = { lang: 'sw-KE', localService: true }, en = { lang: 'en-US', localService: true }, s = synth([en, sw]), v = V.makeVoice(s, U);
  v.speak('Habari yako, nina pesa kidogo leo sana.'); const a = s.spoken[0]; v.speak('How is my risk set today?'); const b = s.spoken[1];
  T('the voice follows the language of the answer', a.voice === sw && b.voice === en); }
{ const s = synth(), v = V.makeVoice(s, U); v.listen(() => { throw new Error('bad listener'); });
  T('a listener that throws does not break the player', v.speak('Fine.') === true && v.state() === 'talking'); }
{ const s = synth(), v = V.makeVoice(s, U); v.unlock();
  T('unlock: a silent piece is spoken so the phone allows speech later', s.spoken.length === 1 && s.spoken[0].volume === 0); }

/* ---- the cartoon follows the speech ---- */
{ let t = 1000; const s = synth(), v = V.makeVoice(s, U, () => t);
  T('level: 0 while nothing is read', v.level() === 0);
  v.speak('Hello there. More words.'); const l0 = v.level(); s.spoken[0].onboundary(); const beat = v.level(); t += 300; const later = v.level();
  T('level: between 0 and 1 while reading, a beat at each spoken word, then back to a gentle wave', l0 > 0 && l0 <= 1 && beat > 0.9 && beat <= 1 && later < beat && later > 0);
  v.stop(); T('level: 0 again when it stops', v.level() === 0); }
{ const calls = [], sx = { phase: () => 'thinking', onPhase: p => calls.push(p) }, s = synth(), v = V.makeVoice(s, U); V.bindCartoon(sx, v);
  T('cartoon: no talkLevel before anything is read (so the answer-writing bounce of CH10 is not frozen)', sx.talkLevel === undefined);
  v.speak('Hi there.'); T('cartoon: while it reads, talkLevel exists and the cartoon is "talking"', typeof sx.talkLevel === 'function' && calls[calls.length - 1] === 'talking');
  v.stop(); T('cartoon: when it stops, talkLevel is removed and the chat\'s own phase is restored', sx.talkLevel === undefined && calls[calls.length - 1] === 'thinking'); }

/* ---- hands-free ---- */
function hfEnv() {
  const e = { t: 0, tickers: [], timers: [], micState: 'idle', words: '', log: [], busy: false, supported: true, micStartErr: null, sendErr: null, speakRet: true, speakCalls: [], said: [], states: [], hf: null };
  e.env = {
    supported: () => e.supported, chat: { busy: () => e.busy },
    mic: { start() { e.log.push('mic.start'); if (e.micStartErr) return { error: e.micStartErr }; e.micState = 'listening'; return { ok: true }; },
           send() { e.log.push('mic.send'); e.micState = 'idle'; if (e.hf) e.hf.noteSend(); return e.sendErr ? { error: e.sendErr } : { ok: true }; },
           cancel() { e.log.push('mic.cancel'); e.micState = 'idle'; }, state: () => e.micState, words: () => e.words },
    speech: { speak(t) { e.speakCalls.push(t); return e.speakRet; }, stop() { e.log.push('speech.stop'); } },
    now: () => e.t, every(fn, ms) { const h = { fn, ms, next: e.t + ms, on: true }; e.tickers.push(h); return () => { h.on = false; }; },
    after(fn, ms) { const h = { fn, at: e.t + ms, on: true }; e.timers.push(h); return () => { h.on = false; }; },
    say: m => e.said.push(m), onState: s => e.states.push(s) };
  e.advance = ms => { const end = e.t + ms; while (e.t < end) { e.t += 50; e.tickers.forEach(h => { if (h.on && e.t >= h.next) { h.next += h.ms; h.fn(); } }); e.timers.forEach(h => { if (h.on && e.t >= h.at) { h.on = false; h.fn(); } }); } };
  e.count = k => e.log.filter(x => x === k).length;
  e.hf = V.makeHandsFree(e.env); return e;
}
{ const e = hfEnv(), r = e.hf.start();
  T('hands-free: start listens (the voice box opens) and answers ok', r.ok === true && e.hf.state() === 'listening' && e.count('mic.start') === 1 && e.hf.start().error === 'Already on.'); }
{ const a = hfEnv(); a.micStartErr = 'The microphone is blocked.'; const ra = a.hf.start();
  const b = hfEnv(); b.supported = false; const rb = b.hf.start();
  const c = hfEnv(); c.busy = true; const rc = c.hf.start();
  T('hands-free: a microphone error, no voice typing, or a busy chat means it does not start (and says why)', ra.error && a.hf.state() === 'off' && a.said[0] === 'The microphone is blocked.' && rb.error && b.hf.state() === 'off' && rc.error && c.hf.state() === 'off' && c.count('mic.start') === 0); }
{ const e = hfEnv(); e.hf.start(); e.words = 'show my trades'; e.advance(1900);
  const early = e.count('mic.send'); e.advance(800);
  T('hands-free: your words are sent only after about 2 seconds of silence', early === 0 && e.count('mic.send') === 1 && e.hf.state() === 'waiting' && e.hf.round() === 1); }
{ const e = hfEnv(); e.hf.start(); e.words = 'a'; e.advance(1500); e.words = 'a b'; e.advance(1500); const early = e.count('mic.send'); e.advance(1000);
  T('hands-free: more words restart the silence timer (you are not cut off in the middle)', early === 0 && e.count('mic.send') === 1); }
{ const e = hfEnv(); e.hf.start(); e.advance(V.IDLE_MS + 500);
  T('hands-free: nothing heard for 20 seconds stops it, lets go of the microphone and says so', e.hf.state() === 'off' && e.count('mic.cancel') === 1 && /did not hear/.test(e.said[0])); }
{ const e = hfEnv(); e.hf.start(); e.words = 'my risk'; e.advance(2600); e.hf.done(true, 'Your risk is 1 percent.');
  const noEcho = e.micState !== 'listening' && e.count('mic.start') === 1;
  e.hf.speechState('idle'); e.advance(300); const early = e.hf.state() === 'speaking' && e.count('mic.start') === 1; e.advance(400);
  T('hands-free: the answer is read first; the microphone stays CLOSED while it talks and opens again after it stopped', e.speakCalls[0] === 'Your risk is 1 percent.' && noEcho && early && e.hf.state() === 'listening' && e.count('mic.start') === 2); }
{ const e = hfEnv(); e.hf.start(); e.words = 'x y'; e.advance(2600); e.hf.done(false, ''); e.advance(3000);
  T('hands-free: a failed answer stops it (no endless retries)', e.hf.state() === 'off' && e.count('mic.start') === 1 && /did not arrive/.test(e.said[0])); }
{ const e = hfEnv(); e.hf.start(); let n = 0;
  for (let i = 1; i <= V.MAXROUNDS; i++) { e.words = 'go ' + i; e.advance(2600); e.hf.done(true, 'ok ' + i); if (e.hf.state() === 'off') break; e.hf.speechState('idle'); e.advance(700); n = i; }
  T('hands-free: it stops by itself after 12 turns', e.hf.state() === 'off' && e.count('mic.send') === V.MAXROUNDS && /12 turns/.test(e.said[e.said.length - 1])); }
{ const e = hfEnv(); e.hf.start(); e.micState = 'idle'; e.advance(400); const n = e.count('mic.start'); e.advance(3000);
  T('hands-free: Cancel in the voice box (or a microphone that stopped) ends it and nothing restarts', e.hf.state() === 'off' && e.count('mic.start') === n && e.said[0] === 'Hands-free stopped.'); }
{ const e = hfEnv(); e.hf.start(); e.hf.noteSend();
  T('hands-free: a message typed by the person ends it and lets go of the microphone', e.hf.state() === 'off' && e.count('mic.cancel') === 1); }
{ const e = hfEnv(); e.hf.start(); e.words = 'hello there'; e.advance(2600);
  T('hands-free: its own send (which the chat reports as a new message) does not end it', e.hf.state() === 'waiting' && e.count('mic.send') === 1); }
{ const e = hfEnv(); e.hf.start(); e.words = 'a b'; e.advance(2600); e.hf.done(true, 'Answer.'); e.hf.stop('Hands-free stopped.'); e.advance(3000);
  T('hands-free: stop() while it talks stops the voice, and nothing restarts afterwards', e.hf.state() === 'off' && e.count('speech.stop') >= 1 && e.count('mic.start') === 1); }
{ const e = hfEnv(); e.hf.start(); e.words = 'a b'; e.advance(2600); e.hf.done(true, 'Answer.'); e.hf.speechState('idle'); e.hf.stop(''); e.advance(3000);
  T('hands-free: stop() cancels a restart that was already waiting', e.hf.state() === 'off' && e.count('mic.start') === 1); }
{ const e = hfEnv(); e.hf.start(); e.words = 'a b'; e.advance(2600); e.speakRet = false; e.hf.done(true, ''); e.advance(700);
  T('hands-free: an answer with nothing to read goes straight back to listening', e.hf.state() === 'listening' && e.count('mic.start') === 2); }
{ const e = hfEnv(); e.hf.speechState('idle'); e.advance(2000);
  T('hands-free: voice events while it is off do nothing', e.hf.state() === 'off' && e.count('mic.start') === 0); }
{ const e = hfEnv(); e.hf.start(); e.words = 'a b'; e.sendErr = 'Wait for the answer to finish first.'; e.advance(2600);
  T('hands-free: a refused send stops it with the reason', e.hf.state() === 'off' && e.said[e.said.length - 1] === 'Wait for the answer to finish first.'); }
{ const e = hfEnv(); e.hf.start(); e.hf.done(true, 'Surprise answer.');
  T('hands-free: an answer that arrives when it was not waiting for one is ignored', e.hf.state() === 'listening' && e.speakCalls.length === 0); }

res.forEach(r => console.log((r[1] ? 'PASS ' : 'FAIL ') + r[0])); console.log(res.filter(r => r[1]).length + '/' + res.length + ' node');
"""
p = subprocess.run(['node', '-e', H_, JS], capture_output=True, text=True)
for l in p.stdout.splitlines():
    if l.startswith('PASS ') or l.startswith('FAIL '): T(l[5:], l.startswith('PASS '))
if p.returncode != 0: print(p.stderr[:800])
T('node ran the speech code to the end', p.returncode == 0 and p.stdout.strip().splitlines()[-1].endswith(' node'))

js = open(JS, encoding='utf-8').read(); chat = rd('static', 'chat.js'); cv = rd('static', 'chat_voice.js'); idx = rd('static', 'index.html')
T('the voice is OFF unless the person turned it on (saved "1" on this device only)', 'getItem(KEY) === "1"' in js and 'voice.auto = false; }' in js and 'sx_chat_speak' in js)
T('the switch saves the choice and prepares the voice with the tap that turns it on', 'setItem(KEY' in js and 'voice.unlock()' in js)
T('nothing is sent anywhere: no network call, no key, no HTML building', not any(w in js for w in ('fetch(', 'XMLHttpRequest', 'innerHTML', 'Authorization', 'api/')))
T('hands-free can never confirm an action card (no call to /api/chat/act, no card code, no programmatic click)', '/api/chat/act' not in js and 'sx.card' not in js and 'sxChat.card' not in js and '.click()' not in js and 'dispatchEvent(new MouseEvent' not in js)
T('hands-free is only offered where CH9 voice typing exists', 'typeof sx.voiceStart === "function" && sx.voiceSupported && sx.voiceSupported()' in js)
T('the numbers: 2.2 s of silence, 20 s idle, 12 turns', 'SILENCE = 2200' in js and 'IDLE_MS = 20000' in js and 'MAXROUNDS = 12' in js)
T('everything stops on a new message, New chat, leaving the tab and hiding the page', 'sx.onSend = function () { if (hf) hf.noteSend(); voice.stop(); }' in js and 'hf.stop("")' in js and 'hashchange' in js and 'pagehide' in js and 'visibilitychange' in js)
T('a failed reply is never read aloud (chat.js reports ok = !bad && live)', '!bad && !!live' in chat and 'bad = true; var msg' in chat and 'onDone' in chat and 'if (ok) addListen(msg, text)' in js)
T('chat.js tells the voice when a message is sent and when an answer is finished', 'window.sxChat.onSend()' in chat and 'window.sxChat.onDone(' in chat and 'var bad = false;' in chat)
T('the answer is reported AFTER the cartoon goes idle, so reading it can make the cartoon talk again', chat.index('phase("idle"); if (window.sxChat && window.sxChat.onDone') > 0)
T('every answer gets a Listen button that reads it, and Stop while it talks', '"Listen"' in js and '"Stop"' in js and 'cx-listen' in js)
T('the page does nothing when the phone has no speech voice', 'window.speechSynthesis || !window.SpeechSynthesisUtterance) return;' in js)
T('chat_voice.js gives hands-free what it needs (start, send, cancel, words, supported)', all(k in cv for k in ('sx.voiceStart', 'sx.voiceSend', 'sx.voiceCancel', 'sx.voiceWords', 'sx.voiceSupported')))
T('index.html loads chat_speak.js after chat_voice.js and chat_pet.js', idx.index('chat_voice.js') < idx.index('chat_pet.js') < idx.index('chat_speak.js'))
T('the plug-in point exists (window.sxVoice and the "sxvoice" event)', 'window.sxVoice = {' in js and 'CustomEvent("sxvoice"' in js)

ok = sum(1 for _, k in R if k); print('%d/%d passed' % (ok, len(R)))
sys.exit(0 if ok == len(R) else 1)
