"""CH10: the talking cartoon (static/chat_pet.js controller run in node with fakes, plus checks on the page code, chat.js, chat_voice.js, index.html). Needs node.
Run: python tests/test_ch10.py (ends N/N passed)"""
import os, sys, json, subprocess
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
rd = lambda *p: open(os.path.join(R, *p), encoding='utf-8').read()
H = r'''
const rows = []; const T = (n, ok) => rows.push([n, !!ok]);
const P = require(process.argv[1]);
function world(o) {
  o = o || {};
  const w = { vl: 0, tl: null, hasTalk: !!o.talk, frames: [], cancelled: 0, painted: [], nextId: 1 };
  w.target = { set: (s, l) => w.painted.push([s, l]) };
  w.c = P.make({ voiceLevel: () => w.vl, hasTalk: () => w.hasTalk, talkLevel: () => w.tl, targets: () => [w.target], raf: f => { const id = w.nextId++; w.frames.push([id, f]); return id; }, caf: id => { w.cancelled++; w.frames = w.frames.filter(x => x[0] !== id); } });
  w.step = () => { const f = w.frames.shift(); if (f) f[1](); };
  w.last = () => w.painted[w.painted.length - 1];
  return w;
}
let w = world();
T('starts idle', w.c.state() === 'idle');
const table = [['idle', 'idle', 'idle'], ['thinking', 'idle', 'thinking'], ['talking', 'idle', 'talking'], ['idle', 'listening', 'listening'], ['thinking', 'listening', 'listening'], ['talking', 'listening', 'listening']];
T('the state table: listening beats talking and thinking; talking beats thinking; otherwise idle', table.every(([p, v, e]) => { const x = world(); x.c.setPhase(p); x.c.setVoice(v); return x.c.state() === e; }));
w.c.setPhase('dancing'); T('an unknown phase counts as idle', w.c.state() === 'idle');

w = world(); w.vl = 0.8; w.c.setVoice('listening');
T('listening: the cartoon follows the voice level and a frame loop runs', w.c.state() === 'listening' && w.frames.length === 1);
w.step(); T('the level reaches the cartoon (0 to 1)', w.last()[0] === 'listening' && Math.abs(w.last()[1] - 0.8) < 1e-9);
w.vl = 0; w.step(); T('the cartoon rises at once but falls softly', w.last()[1] > 0.6 && w.last()[1] < 0.8);
w.vl = 5; w.step(); T('a level above 1 is held at 1', w.last()[1] === 1);
w.c.setVoice('idle'); T('listening ends: the frame loop is cancelled and the cartoon goes back to idle', w.c.state() === 'idle' && w.frames.length === 0 && w.cancelled >= 1 && w.last()[0] === 'idle' && w.last()[1] === null);

w = world(); w.c.setPhase('thinking');
T('thinking: no frame loop, no level (the sway is plain CSS)', w.c.state() === 'thinking' && w.frames.length === 0 && w.last()[0] === 'thinking' && w.last()[1] === null);
w.c.setPhase('talking'); T('talking without a speech level: the fixed CSS bounce, no loop', w.c.state() === 'talking' && w.frames.length === 0 && w.last()[1] === null);
w.c.setPhase('idle'); T('the answer is done: idle again', w.c.state() === 'idle' && w.last()[0] === 'idle');

w = world({ talk: true }); w.c.setPhase('talking'); w.tl = 0.5; w.step();
T('talking with a speech level (CH11): the cartoon follows it', w.last()[0] === 'talking' && Math.abs(w.last()[1] - 0.5) < 1e-9 && w.frames.length === 1);
w.tl = null; w.step(); T('a missing speech level does not freeze it', w.last()[1] !== undefined);
w.c.setPhase('idle'); T('talking ends: the loop stops', w.frames.length === 0);

w = world(); w.c.setPhase('talking'); w.c.setVoice('listening'); w.c.setVoice('idle');
T('after listening ends during an answer, the cartoon goes back to talking', w.c.state() === 'talking' && w.last()[0] === 'talking');
w = world(); w.vl = 1; w.c.setVoice('listening'); w.step(); w.c.setVoice('idle'); w.c.setVoice('listening'); w.vl = 0; w.step();
T('a new listening starts from zero, not from the old level', w.last()[0] === 'listening' && w.last()[1] === 0);
T('clamp keeps numbers between 0 and 1', P.clamp(-3) === 0 && P.clamp(0.4) === 0.4 && P.clamp(9) === 1 && P.clamp('x') === 0 && P.clamp(null) === 0);
console.log(JSON.stringify(rows));
'''
p = subprocess.run(['node', '-e', H, os.path.join(R, 'static', 'chat_pet.js')], capture_output=True, text=True, timeout=60)
try: rows = json.loads(p.stdout.strip().splitlines()[-1])
except Exception: rows = [['node did not run: ' + (p.stderr or p.stdout)[:300], False]]
res = []
def T(n, ok): res.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for n, ok in rows: T(n, ok)

js = rd('static', 'chat_pet.js'); chat = rd('static', 'chat.js'); vo = rd('static', 'chat_voice.js'); idx = rd('static', 'index.html')
T('nothing new is drawn: the cartoon is only the existing #mk symbol, by reference', 'href", "#mk"' in js and all(x not in js for x in ('"path"', '"circle"', '"rect"', '"polygon"', '"ellipse"', '"line"', 'createElementNS(NS, "g")')))
T('the page code never writes HTML and uses no browser storage and no server call', 'innerHTML' not in js and 'insertAdjacentHTML' not in js and 'localStorage' not in js and 'fetch(' not in js)
T('all four states have a look in CSS: idle (the existing float), listening (level), thinking, talking', 'data-st=thinking' in js and 'data-st=talking' in js and 'data-st=listening' in js and 'var(--lv' in js and 'cxfloat' in chat)
T('reduced motion: no movement at all', 'prefers-reduced-motion:reduce' in js and 'animation:none!important' in js and 'transform:none!important' in js)
T('only the avatar of the answer being written moves (the others are cleared)', 'clear(avs[i])' in js and 'paint(last, s, l)' in js)
a = chat.index('var wait = thinking(), live = null; phase("thinking")'); b = chat.index('live = add("bot", ""); phase("talking")'); c = chat.index('phase("idle")')
T('chat.js: thinking is set after the waiting bubble exists, talking when the first words arrive, idle when the answer is finished (even after an error)', a < b < c and 'window.sxChat.onPhase(p)' in chat)
T('chat.js tells the current phase (data-phase on the chat)', 'phase: function ()' in chat and 'data-phase' in chat)
T('chat_voice.js tells the cartoon when listening starts and stops', 'sx.onVoice(s.state)' in vo)
T('chat_pet.js loads after chat_voice.js and chat_net.js', idx.index('chat_voice.js') < idx.index('chat_pet.js') and idx.index('chat_net.js') < idx.index('chat_pet.js'))
T('a speech level from CH11 is looked up each time, so a later script can add it', 'hasTalk: function () { return typeof sx.talkLevel === "function"; }' in js)
ok = sum(1 for _, k in res if k); print('%d/%d passed' % (ok, len(res))); sys.exit(0 if ok == len(res) else 1)
