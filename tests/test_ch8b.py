"""CH8 section 2: the page side of saved chats (static/chat_save.js controller run in node with fakes, plus checks on chat.js, chat_net.js, index.html). Needs node.
Run: python tests/test_ch8b.py (ends N/N passed)"""
import os, sys, json, subprocess
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
rd = lambda *p: open(os.path.join(R, *p), encoding='utf-8').read()
H = r'''
const rows = []; const T = (n, ok) => rows.push([n, !!ok]);
const S = require(process.argv[1]), NET = require(process.argv[2]);
const tick = () => new Promise(r => setTimeout(r, 5));
function world(over) {
  const w = { calls: [], shown: [], busy: false, hist: [], resets: 0, store: [], ids: 0, hold: null };
  w.http = (method, path, body) => {
    w.calls.push([method, path, body]);
    const go = () => {
      if (method === 'POST') { let id = body.id || ('c' + (++w.ids)); w.store = w.store.filter(c => c.id !== id); w.store.unshift({ id, title: body.messages[0].content, messages: body.messages, upd: 1 }); return { ok: true, j: { id } }; }
      if (method === 'GET' && path === '/api/chat/saved') return { ok: true, j: { chats: w.store.map(c => ({ id: c.id, title: c.title, upd: c.upd, n: c.messages.length })) } };
      if (method === 'GET') { const c = w.store.find(c => path.endsWith('/' + c.id)); return c ? { ok: true, j: { id: c.id, messages: c.messages } } : { ok: false, j: {} }; }
      if (method === 'DELETE' && path === '/api/chat/saved') { const n = w.store.length; w.store = []; return { ok: true, j: { removed: n } }; }
      if (method === 'DELETE') { const n = w.store.length; w.store = w.store.filter(c => !path.endsWith('/' + c.id)); return { ok: true, j: { removed: n - w.store.length } }; }
    };
    if (w.hold && method === 'POST') return new Promise(res => { w.release = () => res(go()); });
    return Promise.resolve(go());
  };
  w.chat = { busy: () => w.busy, history: () => w.hist.slice(), reset: () => { w.resets++; w.shown = []; w.hist = []; }, add: (r, t) => w.shown.push([r, t]), setHist: m => { w.hist = m.slice(); } };
  w.c = S.make({ http: w.http, chat: w.chat });
  return w;
}
const Q = (u, a) => [{ role: 'user', content: u }, { role: 'assistant', content: a }];
(async () => {
  let w = world();
  w.c.saved(Q('one', 'a1')); await tick();
  T('the first finished answer creates a saved chat and remembers its id', w.calls[0][0] === 'POST' && w.calls[0][2].id === null && w.c.id() === 'c1');
  w.c.saved(Q('one', 'a1').concat(Q('two', 'a2'))); await tick();
  T('the next answer updates the SAME chat (the id goes with it)', w.calls[1][2].id === 'c1' && w.store.length === 1 && w.store[0].messages.length === 4);
  w.c.reset(); w.c.saved(Q('new topic', 'x')); await tick();
  T('after New chat the next answer makes a NEW saved chat', w.calls[2][2].id === null && w.store.length === 2);

  w = world(); w.hold = true;
  w.c.saved(Q('q1', 'a1')); w.c.saved(Q('q1', 'a1').concat(Q('q2', 'a2'))); w.c.saved(Q('q1', 'a1').concat(Q('q2', 'a2'), Q('q3', 'a3'))); await tick();
  T('only one save is in flight at a time', w.calls.filter(c => c[0] === 'POST').length === 1);
  w.release(); await tick(); w.release && w.release(); await tick();
  const posts = w.calls.filter(c => c[0] === 'POST');
  T('saves made while one is in flight are folded into the newest copy, sent with the id the first one got', posts.length === 2 && posts[1][2].messages.length === 6 && posts[1][2].id === 'c1');

  w = world(); w.hold = true; w.c.saved(Q('old', 'a')); w.c.reset(); w.release(); await tick();
  T('a slow save that finishes after New chat does not claim the new chat', w.c.id() === null);

  w = world(); w.store = [{ id: 'c9', title: 'Why no trade?', messages: Q('Why no trade?', 'News lock.'), upd: 1 }];
  let r = await w.c.restore();
  T('restore opens the newest saved chat: bubbles in order, memory set, id kept', r === true && JSON.stringify(w.shown) === JSON.stringify([['me', 'Why no trade?'], ['bot', 'News lock.']]) && w.hist.length === 2 && w.c.id() === 'c9');
  w = world(); w.store = [{ id: 'c9', title: 't', messages: Q('t', 'a'), upd: 1 }]; w.hist = Q('typed', 'now');
  r = await w.c.restore();
  T('restore leaves a chat the person already started alone', r === false && w.shown.length === 0 && w.calls.length === 0);
  w = world(); w.store = [{ id: 'c9', title: 't', messages: Q('t', 'a'), upd: 1 }]; const h0 = w.http; w.http = (m, pa, b) => { if (m === 'GET' && pa !== '/api/chat/saved') w.hist = Q('typed', 'meanwhile'); return h0(m, pa, b); }; w.c = S.make({ http: w.http, chat: w.chat });
  r = await w.c.restore();
  T('restore also backs off when the person starts typing while it is loading', r === false && w.shown.length === 0 && w.hist[0].content === 'typed');
  w = world(); r = await w.c.restore();
  T('with no saved chats restore does nothing', r === false && w.shown.length === 0);
  w = world(); w.store = [{ id: 'c9', title: 't', messages: Q('t', 'a'), upd: 1 }]; w.busy = true;
  r = await w.c.restore(); T('restore waits while an answer is streaming', r === false && w.calls.length === 0);

  w = world(); w.store = [{ id: 'a', title: 'A', messages: Q('A', '1'), upd: 1 }, { id: 'b', title: 'B', messages: Q('B', '2'), upd: 1 }];
  r = await w.c.open('b'); T('open shows that chat and keeps its id', r.ok && w.shown[0][1] === 'B' && w.c.id() === 'b');
  w.c.saved(Q('B', '2').concat(Q('more', '3'))); await tick();
  T('a new answer in an opened chat updates that same saved chat', w.calls[w.calls.length - 1][2].id === 'b' && w.store.length === 2);
  w.busy = true; r = await w.c.open('a'); T('open is refused while an answer is streaming', r.error && w.c.id() === 'b');
  w.busy = false; r = await w.c.open('zzz'); T('a chat that is not found says so in plain words and changes nothing', r.error && w.c.id() === 'b');

  r = await w.c.del('a'); T('deleting another chat keeps the current one on screen', r.ok && !r.current && w.store.length === 1 && w.shown.length > 0);
  r = await w.c.del('b'); T('deleting the chat on screen also clears the screen', r.ok && r.current && w.shown.length === 0 && w.c.id() === null);

  w = world(); w.store = [{ id: 'a', title: 'A', messages: Q('A', '1'), upd: 1 }, { id: 'b', title: 'B', messages: Q('B', '2'), upd: 1 }]; await w.c.open('a');
  r = await w.c.clear(); T('Clear all deletes everything on the server and empties the screen', r.ok && r.removed === 2 && w.store.length === 0 && w.shown.length === 0 && w.c.id() === null);
  w.busy = true; w.store = [{ id: 'a', title: 'A', messages: Q('A', '1'), upd: 1 }]; r = await w.c.clear();
  T('Clear is refused while an answer is streaming (it could bring the chat back)', r.error && w.store.length === 1);

  w = world(); w.hold = true; w.c.saved(Q('late', 'a')); const p = w.c.clear(); await tick();
  T('Clear waits for a save that is already on its way, then deletes', !w.calls.some(c => c[0] === 'DELETE'));
  w.release(); await p; await tick();
  T('so a late save can never bring a cleared chat back', w.store.length === 0 && w.calls[w.calls.length - 1][0] === 'DELETE');

  w = world(); w.http = () => Promise.reject(new Error('offline')); w.c = S.make({ http: w.http, chat: w.chat });
  w.c.saved(Q('x', 'y')); await tick(); r = await w.c.clear(); const r2 = await w.c.open('a');
  T('no connection: saving is silent, Clear and open say so and change nothing', r.error && r2.error && w.resets === 0);

  NET.reset(); NET.setHist([{ role: 'assistant', content: 'stray' }, { role: 'user', content: 'u' }, { role: 'assistant', content: 'a' }, { role: 'system', content: 'no' }, { role: 'user', content: 5 }]);
  T('chat_net.setHist keeps only text user and assistant messages', JSON.stringify(NET.full()) === JSON.stringify([{ role: 'assistant', content: 'stray' }, { role: 'user', content: 'u' }, { role: 'assistant', content: 'a' }]));
  const big = []; for (let i = 0; i < 60; i++) big.push({ role: i % 2 ? 'assistant' : 'user', content: 'm' + i }); NET.setHist(big);
  T('an opened chat keeps 40 messages, the model memory only the last 20', NET.full().length === 40 && NET.history().length === NET.MAXH && NET.full()[39].content === 'm59');
  NET.reset(); T('reset empties both', NET.full().length === 0 && NET.history().length === 0);
  console.log(JSON.stringify(rows));
})().catch(e => console.log(JSON.stringify([['node run crashed: ' + (e && e.stack || e), false]])));
'''
p = subprocess.run(['node', '-e', H, os.path.join(R, 'static', 'chat_save.js'), os.path.join(R, 'static', 'chat_net.js')], capture_output=True, text=True, timeout=60)
try: rows = json.loads(p.stdout.strip().splitlines()[-1])
except Exception: rows = [['node did not run: ' + (p.stderr or p.stdout)[:300], False]]
res = []
def T(n, ok): res.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for n, ok in rows: T(n, ok)

js = rd('static', 'chat_save.js'); net = rd('static', 'chat_net.js'); chat = rd('static', 'chat.js'); idx = rd('static', 'index.html')
T('the page code never writes HTML (textContent only) and uses no browser storage', 'innerHTML' not in js and 'localStorage' not in js and 'sessionStorage' not in js and 'textContent' in js)
T('Clear all needs two taps', 'Tap again to delete all' in js and 'armed' in js)
T('the person is read from the sign-in and a different person gets an empty chat', 'SXA.user()' in js and 'sx.reset()' in js and 'who' in js)
T('the last chat is restored once per sign-in, only on the Chat tab', 'restored' in js and 'location.hash === \"#chat\"' in js)
T('chat_net.js saves after a finished answer and keeps no attachment in the saved copy', 'window.sxChat.saved(full.slice())' in net and 'full = full.concat([{ role: "user", content: user }' in net and 'extra' not in net.split('function remember')[1].split('function setHist')[0])
T('chat.js tells whether an answer is streaming', 'busy: function () { return BUSY; }' in chat)
T('index.html loads chat_save.js after chat_net.js and chat_act.js', idx.index('chat_net.js') < idx.index('chat_save.js') and idx.index('chat_act.js') < idx.index('chat_save.js'))
ok = sum(1 for _, k in res if k); print('%d/%d passed' % (ok, len(res))); sys.exit(0 if ok == len(res) else 1)
