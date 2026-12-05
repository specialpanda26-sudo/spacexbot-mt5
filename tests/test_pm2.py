"""PM2: which signals phone mode gets (burst only / bot only / both): backend/assist.py, the admin setting, static/phone_admin.js. Needs node.
Run: python tests/test_pm2.py (ends N/N passed). ASSIST_PY / PHONE_JS = paths to other copies (to prove each rule's test goes red when the rule is removed)."""
import os, sys, time, glob, re, json, subprocess, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_pm2_test.db')
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD')
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend.app import app
from backend import store as st, push, burst
import backend.assist as assist
if os.environ.get('ASSIST_PY'):
    sp = importlib.util.spec_from_file_location('backend.assist', os.environ['ASSIST_PY']); m = importlib.util.module_from_spec(sp); m.__package__ = 'backend'; sp.loader.exec_module(m)
    assist = m; import backend.app as ba; ba.assist = m
JSF = os.environ.get('PHONE_JS') or os.path.join(ROOT, 'static', 'phone_admin.js')
c = app.test_client(); H = lambda e: {'Authorization': 'Bearer dev:' + e}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for e in ('amy@x.com', 'bob@x.com', 'boss@x.com'): c.get('/api/me', headers=H(e))
A, B = 'dev-amy@x.com', 'dev-bob@x.com'; NOW = int(time.time())
for u in (A, B): st.x('UPDATE users SET plan_until=? WHERE uid=?', (NOW + 86400 * 30, u))
assist.save(A, True, 1000, 1.0); assist.save(B, True, 1000, 1.0)
SQL = 'INSERT INTO signals(symbol,side,entry,sl,tp,risk_pct,strategy,score,status,created,uid,grp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)'
def group(kind, n=3, sym='XAUUSD', age=60):
    first = st.x(SQL, (sym, 'buy', 2000.0, 1990.0, 2020.0, 0.2, 'ma_bounce', 2, 'pending', NOW - age, None, None)); st.x('UPDATE signals SET grp=? WHERE id=?', (first, first))
    for _ in range(n - 1): st.x(SQL, (sym, 'buy', 2000.0, 1990.0, 2020.0, 0.2, 'ma_bounce', 2, 'pending', NOW - age, None, first))
    if kind: st.put('bg:%d' % first, json.dumps({'k': kind, 'n': n, 'each': 5, 'gb': 50, 't': NOW}))
    return first
def refused(fn, *a):
    try: fn(*a); return None
    except ValueError as e: return str(e)
def setsrc(v): st.put('phone_sources', v)

# ---- the setting ----
T('the default is Everything', st.get('phone_sources') == 'both' and assist.sources() == 'both')
setsrc('junk'); T('a bad stored value is read as Everything', assist.sources() == 'both'); setsrc('both')

# ---- recognising a burst ----
bq, bb, mu, pl = group('quick'), group('big'), group('multi'), group(None)
T('burst_set: quick and big groups are bursts; a normal multi-entry group (kind multi) and a plain signal are not', assist.burst_set([bq, bb, mu, pl]) == {bq, bb} and assist.burst_set([]) == set())
T('burst_set: a broken value in the store is ignored, not a crash', (st.put('bg:%d' % pl, 'not json') or assist.burst_set([pl]) == set()))
st.put('bg:%d' % pl, '')
fk = ''
try:
    real = burst.create('', 'EURUSD', {'side': 'sell', 'entry': 1.1, 'sl': 1.11, 'tp': 1.08, 'strategy': 'ma_bounce', 'score': 2}, {'kind': 'quick', 'n': 3, 'each': 5, 'giveback': 50, 'score': 2, 'stake': 0}, '')
    fk = real[0]
except Exception as e: print('real burst.create not usable here:', type(e).__name__, str(e)[:80])
T('a group written by the real burst.create is recognised as a burst', fk != '' and fk in assist.burst_set([fk]))

# ---- the feed ----
def ids(uid): return {x['id']: x for x in assist.feed(uid, NOW)}
setsrc('both'); f = ids(A)
T('Everything: burst, big burst, multi-entry and plain are all there, once each', all(i in f for i in (bq, bb, mu, pl)))
T('every card says where it came from (burst or bot)', f[bq]['source'] == 'burst' and f[bb]['source'] == 'burst' and f[mu]['source'] == 'bot' and f[pl]['source'] == 'bot')
setsrc('burst'); f = ids(A)
T('Burst only: only the burst groups', bq in f and bb in f and mu not in f and pl not in f)
setsrc('bot'); f = ids(A)
T('Bot signals only: the normal ones (including a multi-entry group), no burst', mu in f and pl in f and bq not in f and bb not in f)
setsrc('bot'); assist.take(A, mu, NOW); setsrc('burst')
f = ids(A)
T('a signal the person already took stays in their list after the owner changes the choice', f[mu]['state'] == 'taken' and mu in f)
T('...and they can still log how it ended', assist.result(A, mu, 'win', 7)['ok'] and ids(A)[mu]['state'] == 'done')
setsrc('burst'); assist.skip(A, pl); f = ids(A)
T('a signal the person skipped also stays', pl in f and f[pl]['state'] == 'skipped')
# many burst leaders must not hide the bot signals
setsrc('bot'); extra = [group('quick', n=2, age=30) for _ in range(25)]; f = ids(B)
T('25 newer burst groups do not push the bot signals out of the list', mu in f and pl in f and not any(i in f for i in extra))
setsrc('both'); T('the list is never longer than the limit', len(assist.feed(B, NOW)) == assist.FEED_MAX)

# ---- taking ----
setsrc('bot'); r1 = refused(assist.take, B, bq, NOW)
T('Bot only: a burst signal cannot be taken (plain words)', r1 == 'The owner is not sending this kind of signal to phone mode right now.')
setsrc('burst'); r2 = refused(assist.take, B, pl, NOW)
T('Burst only: a normal signal cannot be taken', r2 == 'The owner is not sending this kind of signal to phone mode right now.')
T('the allowed kind can be taken', assist.take(B, bb, NOW)['ok'] and refused(assist.take, B, bb, NOW) is None)
setsrc('bot'); T('a person who already took it can still tap Take again (repeat) and skip other things', assist.take(B, bb, NOW).get('repeat') is True and assist.skip(B, group('quick'))['ok'])

# ---- who is told ----
SENT = []; push.configured = lambda: True; push.send = lambda uid, kind, body, title, key, img=None: (SENT.append((uid, key)) or (True, None))
nb, nbot = group('quick', age=20), group(None, age=20)
setsrc('both'); SENT.clear(); T('Everything: both kinds are announced', assist.announce_now(nb, NOW) == 2 and assist.announce_now(nbot, NOW) == 2)
setsrc('burst'); SENT.clear(); T('Burst only: a normal signal sends no push, a burst does', assist.announce_now(nbot, NOW) == 0 and assist.announce_now(nb, NOW) == 2)
setsrc('bot'); SENT.clear(); T('Bot only: a burst sends no push, a normal signal does', assist.announce_now(nb, NOW) == 0 and assist.announce_now(nbot, NOW) == 2)

# ---- the admin route and the card text ----
r = c.post('/api/admin/settings', json={'phone_sources': 'burst'}, headers=H('boss@x.com'))
T('the owner can set it and gets the settings back', r.status_code == 200 and r.get_json()['phone_sources'] == 'burst' and assist.sources() == 'burst')
r = c.post('/api/admin/settings', json={'phone_sources': 'everything'}, headers=H('boss@x.com'))
T('a wrong value is refused and nothing changes', r.status_code == 400 and 'phone_sources' in r.get_json()['error'] and assist.sources() == 'burst')
r = c.post('/api/admin/settings', json={'phone_sources': 'bot', 'risk_pct': 'x'}, headers=H('boss@x.com'))
T('a bad value in the same request means nothing is saved', r.status_code == 400 and assist.sources() == 'burst')
T('a normal person cannot change it', c.post('/api/admin/settings', json={'phone_sources': 'bot'}, headers=H('amy@x.com')).status_code == 403 and assist.sources() == 'burst')
T('the settings answer to {} includes the choice (how the card reads it)', c.post('/api/admin/settings', json={}, headers=H('boss@x.com')).get_json()['phone_sources'] == 'burst')
j = c.get('/api/assist', headers=H('amy@x.com')).get_json()
T('a phone-mode person is told what the owner sends', j['sources'] == 'burst' and all(x['source'] == 'burst' for x in j['feed']))
setsrc('both')
ix = open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read()
T('index.html: the admin card mount point and the script appear once, the Phone mode card says what is sent', ix.count('<div id="aPhone"></div>') == 1 and ix.count('/static/phone_admin.js') == 1 and 'Right now the owner sends burst signals only.' in ix and 'D.sources === "bot"' in ix)
src = open(os.environ.get('ASSIST_PY') or os.path.join(ROOT, 'backend', 'assist.py'), encoding='utf-8').read()
T('assist.py: still no trade, no key, and the setting is read-only here (no write of phone_sources)', not re.search(r'order_send|place_order|api_key|secret|requests\.', src) and "st.put('phone_sources'" not in src)

# ---- the card script (node) ----
H_ = r"""
const V = require(process.argv[1]); const res = []; const T = (n, ok) => res.push([n, !!ok]);
function rig(o) { o = o || {}; const calls = [], toasts = []; let changes = 0;
  const c = V.make({ get: () => { calls.push('get'); return o.failGet ? Promise.reject(new Error('down')) : Promise.resolve({ phone_sources: o.cur === undefined ? 'both' : o.cur }); },
    set: v => { calls.push('set:' + v); return o.failSet ? Promise.reject(new Error('Not allowed')) : Promise.resolve({ phone_sources: o.echo || v }); }, toast: t => toasts.push(t), onChange: () => changes++ });
  return { c, calls, toasts, ch: () => changes }; }
(async () => {
  { const r = rig({ cur: 'burst' }); await r.c.load(); const s = r.c.state(); T('load: shows what the server has', s.loaded && s.cur === 'burst' && s.pick === 'burst' && !s.dirty); }
  { const r = rig({ cur: 'junk' }); await r.c.load(); T('load: a strange value is shown as Everything', r.c.state().cur === 'both'); }
  { const r = rig({ failGet: true }); await r.c.load(); const s = r.c.state(); T('load: a failure says so and offers no choices', !s.loaded && /Could not load/.test(s.msg) && r.c.choose('bot') === false); }
  { const r = rig(); await r.c.load(); r.c.choose('bot'); const a = r.c.state(); T('choosing marks it as changed, nothing is sent yet', a.pick === 'bot' && a.dirty && r.calls.join() === 'get'); r.c.choose('both'); T('choosing the saved value again is not a change', !r.c.state().dirty); }
  { const r = rig(); await r.c.load(); T('an unknown value is ignored', r.c.choose('everything') === false && r.c.state().pick === 'both' && r.c.choose(undefined) === false); }
  { const r = rig(); await r.c.load(); const x = await r.c.save(); T('Save with no change sends nothing', x === false && r.calls.join() === 'get'); }
  { const r = rig(); await r.c.load(); r.c.choose('burst'); const x = await r.c.save(); const s = r.c.state(); T('Save sends only phone_sources and shows the result with a toast', x === true && r.calls.join() === 'get,set:burst' && s.cur === 'burst' && !s.dirty && !s.busy && r.toasts[0] === 'Phone mode signals: Burst only'); }
  { const r = rig({ echo: 'bot' }); await r.c.load(); r.c.choose('burst'); await r.c.save(); T('what the server answers wins over what was asked', r.c.state().cur === 'bot'); }
  { const r = rig({ failSet: true }); await r.c.load(); r.c.choose('bot'); const x = await r.c.save(); const s = r.c.state(); T('a refused save keeps the old value, says why, and can be tried again', x === false && s.cur === 'both' && s.pick === 'bot' && s.msg === 'Not allowed' && !s.busy && s.dirty); }
  { const r = rig(); await r.c.load(); r.c.choose('bot'); const p1 = r.c.save(); const p2 = r.c.save(); await p1; await p2; T('two quick taps on Save send one request', r.calls.filter(x => x.startsWith('set')).length === 1); }
  { const r = rig(); await r.c.load(); r.c.choose('bot'); const p = r.c.save(); const ok = r.c.choose('burst'); await p; T('the choice cannot change while a save is running', ok === false && r.c.state().cur === 'bot'); }
  { const h = V.html({ loaded: true, pick: 'bot', cur: 'both', busy: false, msg: '<b>x</b>', dirty: true });
    T('html: three choices, the picked one checked, the message escaped, Save on', (h.match(/type="radio"/g) || []).length === 3 && /data-v="bot" checked/.test(h) && !/data-v="both" checked/.test(h) && h.includes('&lt;b&gt;x&lt;/b&gt;') && !/data-save="1" disabled/.test(h)); }
  { const h = V.html({ loaded: true, pick: 'both', cur: 'both', busy: false, msg: '', dirty: false }); T('html: Save is off when nothing changed', /data-save="1" disabled/.test(h)); }
  { const h = V.html({ loaded: true, pick: 'both', cur: 'both', busy: true, msg: '', dirty: true }); T('html: choices and Save are off while saving', (h.match(/disabled/g) || []).length === 4); }
  { const h = V.html({ loaded: false, msg: '<i>x</i>' }); T('html: a load error is escaped too', h.includes('&lt;i&gt;x&lt;/i&gt;') && !h.includes('<i>')); }
  { const h = V.html({ loaded: false, msg: '' }); T('html: before it loads it says Loading and shows no choices', /Loading/.test(h) && !/radio/.test(h)); }
  /* mount on a fake page */
  const els = {}; let obs = null; const mkbox = () => { const b = { attrs: {}, listeners: {}, innerHTML: '', isConnected: true, getAttribute(k) { return this.attrs[k] === undefined ? null : this.attrs[k]; }, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener(e, f) { this.listeners[e] = f; } }; return b; };
  const doc = { body: {}, getElementById: id => els[id] || null };
  const api = []; const SXA = { api: (p, o) => { api.push([p, o.method, JSON.stringify(o.body)]); return Promise.resolve({ phone_sources: (o.body && o.body.phone_sources) || 'both' }); } };
  const w = { document: doc, SXA, MutationObserver: function (cb) { obs = cb; this.observe = () => {}; }, sxToast: t => api.push(['toast', t]) };
  const m = V.mount(w); T('mount: nothing happens until the admin panel puts its empty box on the page', api.length === 0 && typeof obs === 'function');
  els.aPhone = mkbox(); obs(); await new Promise(r => setTimeout(r, 5));
  T('mount: the box appears, the card is drawn and the setting is read with POST /api/admin/settings {}', els.aPhone.attrs['data-ph'] === '1' && /radio/.test(els.aPhone.innerHTML) && JSON.stringify(api[0]) === JSON.stringify(['/api/admin/settings', 'POST', '{}']));
  obs(); await new Promise(r => setTimeout(r, 5)); T('mount: the same box is not set up twice', api.length === 1);
  const click = sel => els.aPhone.listeners.click({ target: { closest: s => s === sel.k ? { getAttribute: () => sel.v } : null } });
  click({ k: '[data-v]', v: 'burst' }); T('mount: tapping a choice re-draws with it checked', /data-v="burst" checked/.test(els.aPhone.innerHTML));
  click({ k: '[data-save]', v: '1' }); await new Promise(r => setTimeout(r, 5));
  T('mount: Save posts exactly {phone_sources: burst} and shows a toast', JSON.stringify(api[1]) === JSON.stringify(['/api/admin/settings', 'POST', '{"phone_sources":"burst"}']) && api.some(x => x[0] === 'toast' && x[1] === 'Phone mode signals: Burst only'));
  els.aPhone = mkbox(); obs(); await new Promise(r => setTimeout(r, 5)); T('mount: opening the panel again builds a fresh card', els.aPhone.attrs['data-ph'] === '1' && /radio/.test(els.aPhone.innerHTML));
  console.log(JSON.stringify(res));
})();
"""
p = subprocess.run(['node', '-e', H_, JSF], capture_output=True, text=True, cwd=ROOT)
if p.returncode != 0: print(p.stdout, p.stderr); T('the card script ran in node', False)
else:
    for n, ok in json.loads(p.stdout.strip().splitlines()[-1]): T(n, ok)
js = open(JSF, encoding='utf-8').read()
T('phone_admin.js: no storage, no other server calls, nothing unsafe', not re.search(r'localStorage|sessionStorage|fetch\(|XMLHttpRequest|sendBeacon|eval\(|document\.write', js) and re.sub(r'/\*.*?\*/', '', js, flags=re.S).count('/api/admin/settings') == 2 and 'phone_sources' in js)
T('phone_admin.js: every value that is not a constant goes through esc()', 'esc(s.msg' in js and 'esc(o.t)' in js)
for f in glob.glob(DB + '*'):
    try: os.remove(f)
    except OSError: pass
p_ = sum(1 for _, ok in R if ok); print('%d/%d passed' % (p_, len(R))); sys.exit(0 if p_ == len(R) else 1)
