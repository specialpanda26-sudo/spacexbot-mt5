"""CH12: Share screen inside the chat (static/chat_screen.js, plus the small tagged hooks in static/screen.js). Needs node.
Run: python tests/test_ch12.py (ends N/N passed). SCREEN_JS=path runs the logic against another copy of chat_screen.js (to prove each rule's test goes red when the rule is removed)."""
import os, re, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
JS = os.environ.get('SCREEN_JS') or os.path.join(ROOT, 'static', 'chat_screen.js')
rd = lambda *p: open(os.path.join(ROOT, *p), encoding='utf-8').read()
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)

H_ = r"""
const V = require(process.argv[1]); const res = []; const T = (n, ok) => res.push([n, !!ok]);
const SC = (why) => ({ calls: [], why: why || '', start() { this.calls.push('start'); return this.why; }, stop() { this.calls.push('stop'); }, now() { this.calls.push('now'); },
  pick(r) { const b = r.bot; return { head: b ? 'I see a possible trade.' : 'I read the chart', say: (b && b.text) || (r.read && r.read.note) || '' }; },
  lines(rd, b) { return rd && rd.symbol ? ['Market: ' + rd.symbol] : []; } });
function rig(opts) { opts = opts || {}; const posts = [], bars = [], sc = opts.sc || SC(), vis = { v: opts.visible !== false };
  const c = V.make({ chat: { add: (r, t) => posts.push([r, t]) }, sc, visible: () => vis.v, bar: { show: (v, n) => bars.push([v, !!n]), busy: b => bars.push(['busy', b]) } });
  return { c, posts, bars, sc, vis }; }
const shown = r => r.bars.filter(b => b[0] !== 'busy').pop()[0];
const rd = (sym, t) => ({ type: 'read', read: { readable: true, symbol: sym, note: t || '' }, bot: { code: 'agree', text: 'We agree on ' + sym }, used: 3, cap: 40 });

{ const r = rig(); const ok = r.c.start(); r.c.onEvent({ type: 'start' });
  T('start: the existing screen assistant is started, then the chat says sharing began', ok === true && r.sc.calls[0] === 'start' && r.c.sharing() && /Sharing started/.test(r.posts[0][1]) && r.posts[0][0] === 'bot');
  T('start: the bar is shown with Read now', r.bars[0][0] === true && r.bars[0][1] === false);
  T('start message says it is a read, not advice, and that nothing is traded', /not advice/.test(r.posts[0][1]) && /nothing is traded/.test(r.posts[0][1]));
  T('start message warns that the whole screen goes to the AI service', /goes to the AI service/.test(r.posts[0][1])); }
{ const r = rig({ sc: SC('Choose a plan to use Share screen.') }); const ok = r.c.start(); r.c.onEvent({ type: 'start' }); r.c.onEvent(rd('XAUUSD'));
  T('refused: the plain reason is shown, nothing starts, later events are ignored', ok === false && r.posts.length === 1 && r.posts[0][1] === 'Choose a plan to use Share screen.' && !r.c.sharing()); }
{ const r = rig(); r.c.onEvent({ type: 'start' }); r.c.onEvent(rd('XAUUSD'));
  T('a share started on the Bot tab is not shown in the chat', r.posts.length === 0 && !r.c.sharing() && r.bars.length === 0); }
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start', native: true });
  T('Android bubble: the chat says the bubble is on and hides Read now', /bubble is on/.test(r.posts[0][1]) && r.bars[0][1] === true); }
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start' }); r.posts.length = 0; r.c.onEvent(rd('XAUUSD'));
  T('read: ONE bot bubble with the headline, the sentence, the facts and the daily count', r.posts.length === 1 && /possible trade/.test(r.posts[0][1]) && /We agree on XAUUSD/.test(r.posts[0][1]) && /Market: XAUUSD/.test(r.posts[0][1]) && /3 of 40 reads used today/.test(r.posts[0][1]));
  r.c.onEvent(rd('XAUUSD')); T('read: the same read twice in a row is not repeated', r.posts.length === 1);
  r.c.onEvent(rd('EURUSD')); T('read: a different read is shown', r.posts.length === 2 && /EURUSD/.test(r.posts[1][1])); }
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start' }); r.posts.length = 0;
  r.c.onEvent({ type: 'err', status: 429, text: 'One moment.' }); r.c.onEvent({ type: 'err', status: 429, text: 'One moment.' });
  T('error: said once in plain words, not repeated', r.posts.length === 1 && r.posts[0][1] === 'One moment.'); }
{ const r = rig({ visible: false }); r.c.start(); r.c.onEvent({ type: 'start' }); r.posts.length = 0; r.c.onEvent(rd('XAUUSD'));
  T('another tab is open: no bubble is added (the chat does not jump), sharing goes on', r.posts.length === 0 && r.c.sharing());
  r.vis.v = true; r.c.onEvent(rd('XAUUSD')); T('back on the chat: the next read is shown', r.posts.length === 1); }
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start' }); r.posts.length = 0; r.c.onEvent({ type: 'fail', text: 'Sharing was cancelled. Nothing was sent.' });
  T('fail: the plain sentence is shown and sharing is over', r.posts.length === 1 && /cancelled/.test(r.posts[0][1]) && !r.c.sharing() && shown(r) === false); }
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start' }); r.posts.length = 0; r.c.onEvent({ type: 'stop' }); r.c.onEvent(rd('XAUUSD')); r.c.onEvent({ type: 'stop' });
  T('stop: said once, the bar leaves, a late read is ignored', r.posts.length === 1 && /stopped/.test(r.posts[0][1]) && !r.c.sharing() && shown(r) === false); }
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start' }); r.posts.length = 0; r.c.start();
  T('Share screen while sharing: it does not start a second share', r.sc.calls.filter(x => x === 'start').length === 1 && /already sharing/.test(r.posts[0][1])); }
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start' }); r.posts.length = 0; for (let i = 0; i < V.MAX_POSTS; i++) r.c.onEvent(rd('SYM' + i));
  T('limit: after MAX_POSTS bubbles the sharing stops by itself and says so', r.sc.calls.includes('stop') && /stopped sharing after/.test(r.posts[r.posts.length - 1][1]) && r.posts.length === V.MAX_POSTS + 1 && V.MAX_POSTS <= 40); }
{ const r = rig({ sc: null }); r.c.env; const c2 = V.make({ chat: { add: (a, t) => r.posts.push([a, t]) }, sc: null, bar: { show() {} } }); const ok = c2.start();
  T('no screen assistant on the page: a plain sentence, no crash', ok === false && /not available/.test(r.posts[0][1])); }
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start' }); r.posts.length = 0; r.c.onEvent(Object.assign(rd('XAUUSD'), { image: 'AAAA'.repeat(100), img: 'BBBB' }));
  T('a picture that comes along is never put in the chat', r.posts.every(p => !/AAAA|BBBB/.test(p[1]))); }
T('words(): empty when there is no screen assistant', V.words(null, {}) === '');
{ const r = rig(); r.c.start(); r.c.onEvent({ type: 'start' }); r.c.onEvent(rd('XAUUSD')); r.c.reset(); r.posts.length = 0; r.c.onEvent(rd('XAUUSD'));
  T('New chat: the same read may be shown again', r.posts.length === 1); }
{ const r = rig(); r.c.stop(); r.c.now(); T('Stop sharing and Read now go to the screen assistant', JSON.stringify(r.sc.calls) === '["stop","now"]'); }

/* ---- mount: a small fake page ---- */
function node(tag) { const n = { tag, className: '', children: [], listeners: {}, hidden: false, disabled: false, type: '', textContent: '', style: {},
  appendChild(c) { this.children.push(c); return c; }, insertBefore(c) { this.children.unshift(c); return c; }, setAttribute() {}, addEventListener(e, f) { (this.listeners[e] = this.listeners[e] || []).push(f); },
  click() { (this.listeners.click || []).forEach(f => f({})); } }; return n; }
{ const bar = node('div'), cxn = { querySelector: () => bar }, tools = node('div'), heads = [], wl = {};
  const doc = { createElement: node, getElementById: id => id === 'cx' ? cxn : id === 'cxTools' ? tools : null, head: { appendChild: e => heads.push(e) } };
  const sc = SC(); const prev = { n: 0 }; const sx = { add: () => {}, tools, onReset: () => prev.n++ };
  const w = { document: doc, sxChat: sx, SXSC: sc, location: { hash: '#chat' }, addEventListener: (e, f) => { wl[e] = f; } };
  const c = V.mount(w);
  T('mount: the chat gets shareScreen (the + menu item calls it)', typeof sx.shareScreen === 'function' && !!c);
  sx.shareScreen(); T('mount: shareScreen starts the existing screen assistant', sc.calls[0] === 'start');
  const strip = bar.children[0]; const btns = strip.children[1].children;
  T('mount: the bar sits inside the composer bar, hidden until sharing', !!strip && strip.hidden === true);
  wl.sxscreen({ detail: { type: 'start' } }); T('mount: the sxscreen event shows the bar', strip.hidden === false);
  btns[1].click(); T('mount: Stop sharing goes to the screen assistant', sc.calls.includes('stop'));
  btns[0].click(); T('mount: Read now goes to the screen assistant', sc.calls.includes('now'));
  wl.sxscreen({ detail: { type: 'stop' } }); T('mount: the bar leaves when sharing stops', strip.hidden === true && btns[0].hidden === false);
  sx.shareScreen(); wl.sxscreen({ detail: { type: 'start', native: true } });
  T('mount: Android bubble: the bar says so and Read now is hidden', strip.hidden === false && btns[0].hidden === true && /bubble is on/i.test(strip.children[0].textContent));
  sx.onReset(); T('mount: New chat still runs the earlier onReset', prev.n === 1);
  T('mount: style uses site variables only', heads.length === 1 && !/#[0-9a-fA-F]{6}\b/.test(heads[0].textContent)); }
console.log(JSON.stringify(res));
"""
p = subprocess.run(['node', '-e', H_, JS], capture_output=True, text=True, cwd=ROOT)
if p.returncode != 0: print(p.stdout, p.stderr); T('the logic ran in node', False)
else:
    import json
    for n, ok in json.loads(p.stdout.strip().splitlines()[-1]): T(n, ok)

# ---- page text checks ----
js = open(JS, encoding='utf-8').read(); sc = rd('static', 'screen.js'); idx = rd('static', 'index.html'); att = rd('static', 'chat_attach.js')
T('index.html loads chat_screen.js once, right after chat_speak.js', idx.count('chat_screen.js') == 1 and '<script src="/static/chat_speak.js"></script><script src="/static/chat_screen.js"></script>' in idx)
T('nothing is sent, stored or logged from chat_screen.js', not re.search(r'fetch\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|indexedDB|console\.|MediaRecorder|getDisplayMedia', js))
T('no hard-coded colours and no innerHTML in chat_screen.js', not re.search(r'#[0-9a-fA-F]{6}\b', js) and 'innerHTML' not in js)
T('the chat cannot place anything: no trade, Real mode or bot calls in chat_screen.js', not re.search(r'/api/|startBot|real_mode|setRisk|order_send|placeOrder|broker', re.sub(r'/\*.*?\*/', '', js, flags=re.S), re.I))
T('chat_attach.js still calls sxChat.shareScreen from the + menu', 'api.shareScreen' in att and '"Share screen"' in att)
T('screen.js: a read is announced with words and the bot read only (no picture in any tell call)', 'tell("read", { read: j.read, bot: j.bot, used: j.used, cap: j.cap })' in sc and not re.search(r'tell\([^)]*\b(img|image|b64)\b', sc))
T('screen.js: every state change is announced (start, scan, read, err, fail, stop)', all(('tell("%s"' % k) in sc for k in ('start', 'scan', 'read', 'err', 'fail', 'stop')))
T('screen.js: the chat button uses the SAME gate as the Bot tab button (sign-in, switch, plan)', 'window.SXSC.why = function' in sc and 'D.on' in sc.split('window.SXSC.why')[1][:600] and 'D.trade.allowed' in sc.split('window.SXSC.why')[1][:600])
T('screen.js: start() through the chat does not start twice', 'if (WATCH) return "You are already sharing your screen."' in sc)
T('screen.js: still no storage and the picture is still dropped after a read', 'img = null; BUSY = false; R = { kind: "read"' in sc and not re.search(r'localStorage|sessionStorage', sc))
T('screen.js: the new lines are tagged CH12', sc.count('CH12') >= 10)
T('the section is listed in HANDOFF_CHAT.md as DONE', re.search(r'CH12 DONE', rd('docs', 'HANDOFF_CHAT.md')) is not None)
T('the phone checklist has a section for it', 'Share screen in chat (CH12)' in rd('docs', 'PHONE_CHECKLIST.md'))

p_ = sum(1 for _, ok in R if ok); print('%d/%d passed' % (p_, len(R))); sys.exit(0 if p_ == len(R) else 1)
