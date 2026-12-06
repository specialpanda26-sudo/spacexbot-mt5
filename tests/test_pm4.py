"""PM4: the Admin panel card "WhatsApp groups" (static/wa_admin.js + its mount point in index.html), and that GET /api/admin/wa gives the card everything it shows. Needs node.
Run: python tests/test_pm4.py (ends N/N passed). WA_JS=path runs the card against another copy (to prove each rule's test goes red when the rule is removed)."""
import os, sys, time, glob, re, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_pm4_test.db')
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD', WA_BRIDGE_KEY='card-test-key-1234567')
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend.app import app
from backend import store as st, wa
JSF = os.environ.get('WA_JS') or os.path.join(ROOT, 'static', 'wa_admin.js')
c = app.test_client(); H = lambda e: {'Authorization': 'Bearer dev:' + e}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
c.get('/api/me', headers=H('boss@x.com')); NOW = int(time.time())

# ---- the server gives the card what it shows ----
G1, G2 = '120363000000000001@g.us', '120363000000000002@g.us'
wa.sync_groups([{'jid': G1, 'name': 'Gold traders', 'size': 120}, {'jid': G2, 'name': 'Forex', 'size': 0}], NOW); wa.command(G1, 'start', NOW); st.put('wa_on', '1'); st.put('wa_seen', NOW)
st.x('INSERT INTO wa_outbox(k,sid,jid,side,symbol,src,text,created,status,tries) VALUES(?,?,?,?,?,?,?,?,?,0)', ('sig1|' + G1, 1, G1, 'buy', 'XAUUSD', 'burst', 't', NOW, 'sent'))
j = c.get('/api/admin/wa', headers=H('boss@x.com')).get_json()
T('GET /api/admin/wa has every field the card reads', {'key_set', 'online', 'on', 'sources', 'groups', 'log', 'last_24h'} <= set(j) and set(j['groups'][0]) == {'jid', 'name', 'size', 'on'} and {'t', 'side', 'symbol', 'src', 'group', 'status', 'err'} <= set(j['log'][0]))
T('...with the right values', j['key_set'] and j['online'] and j['on'] and [g['on'] for g in j['groups']] == [True, False] and j['log'][0]['side'] == 'buy' and j['log'][0]['group'] == 'Gold traders' and j['last_24h'] == {'sent': 1})

# ---- the card (node) ----
H_ = r"""
const V = require(process.argv[1]); const res = []; const T = (n, ok) => res.push([n, !!ok]);
const D0 = () => ({ key_set: true, online: true, seen: 1, on: false, sources: 'both', groups: [{ jid: 'a@g.us', name: 'Gold', size: 12, on: true }, { jid: 'b@g.us', name: 'Forex', size: 0, on: false }], log: [], last_24h: {} });
function rig(o) { o = o || {}; const calls = [], toasts = []; let changes = 0; const st = { d: o.data || D0() };
  const c = V.make({ get: () => { calls.push('get'); return o.failGet ? Promise.reject(new Error('down')) : Promise.resolve(JSON.parse(JSON.stringify(st.d))); },
    save: b => { calls.push('save:' + JSON.stringify(b)); if (o.failSave) return Promise.reject(new Error('Not allowed')); const d = JSON.parse(JSON.stringify(st.d)); if ('on' in b) d.on = b.on; if ('sources' in b) d.sources = b.sources; (d.groups || []).forEach(g => { if (b.groups && g.jid in b.groups) g.on = b.groups[g.jid]; }); st.d = d; return Promise.resolve(JSON.parse(JSON.stringify(d))); },
    test: j => { calls.push('test:' + j); return o.failTest ? Promise.reject(new Error('A test was just sent.')) : Promise.resolve({ message: 'Test queued.' }); }, toast: t => toasts.push(t), onChange: () => changes++ });
  return { c, calls, toasts, st, ch: () => changes }; }
(async () => {
  { const r = rig(); await r.c.load(); const s = r.c.state(); T('load: shows the server\'s state, nothing changed', s.loaded && !s.dirty && s.key_set && s.online && !s.on && s.sources === 'both' && s.groups.length === 2 && s.on_count === 1); }
  { const r = rig({ failGet: true }); await r.c.load(); const s = r.c.state(); T('load failure: says so, offers nothing to change', !s.loaded && /Could not load/.test(s.msg) && r.c.setMaster(true) === false && r.c.toggle('a@g.us', false) === false && r.c.setSource('bot') === false); }
  { const o = {}; const r = rig(o); await r.c.load(); o.failGet = true; await r.c.refresh(); const s = r.c.state(); T('a refresh that cannot reach the server keeps the last data and shows no error', s.loaded && s.groups.length === 2 && s.msg === ''); }
  { const r = rig(); await r.c.load(); r.c.setMaster(true); T('switching the master on marks it as changed, nothing is sent', r.c.state().on === true && r.c.state().dirty && r.calls.join() === 'get'); r.c.setMaster(false); T('putting it back to what the server has is not a change', !r.c.state().dirty); }
  { const r = rig(); await r.c.load(); T('an unknown source is ignored; a known one is a change', r.c.setSource('everything') === false && r.c.setSource(undefined) === false && !r.c.state().dirty && r.c.setSource('burst') && r.c.state().sources === 'burst' && r.c.state().dirty); r.c.setSource('both'); T('...and putting it back is not', !r.c.state().dirty); }
  { const r = rig(); await r.c.load(); T('a group that is not in the list cannot be switched', r.c.toggle('zzz@g.us', true) === false && !r.c.state().dirty); r.c.toggle('b@g.us', true); r.c.toggle('a@g.us', false); const s = r.c.state(); T('switching groups changes the counts and marks it changed', s.dirty && s.on_count === 1 && s.groups[0].on === false && s.groups[1].on === true); r.c.toggle('a@g.us', true); r.c.toggle('b@g.us', false); T('putting them back is not a change', !r.c.state().dirty); }
  { const r = rig(); await r.c.load(); const x = await r.c.save(); T('Save with no change sends nothing', x === false && r.calls.join() === 'get'); }
  { const r = rig(); await r.c.load(); r.c.setMaster(true); r.c.setSource('bot'); r.c.toggle('b@g.us', true); const x = await r.c.save(); const body = JSON.parse(r.calls[1].slice(5)); const s = r.c.state();
    T('Save sends ONLY what changed (on, sources, and only the changed groups)', x === true && JSON.stringify(Object.keys(body).sort()) === '["groups","on","sources"]' && JSON.stringify(body.groups) === '{"b@g.us":true}' && body.on === true && body.sources === 'bot');
    T('after Save the card shows the server\'s answer, nothing is pending, a toast says so', !s.dirty && s.on && s.sources === 'bot' && s.groups[1].on && !s.busy && r.toasts[0] === 'WhatsApp settings saved'); }
  { const r = rig(); await r.c.load(); r.c.setMaster(true); await r.c.save(); T('only the master changed = only on is sent (no groups, no sources)', r.calls[1] === 'save:{"on":true}'); }
  { const r = rig({ failSave: true }); await r.c.load(); r.c.toggle('b@g.us', true); const x = await r.c.save(); const s = r.c.state(); T('a refused save keeps the change, says why, and can be tried again', x === false && s.dirty && s.msg === 'Not allowed' && !s.busy && s.groups[1].on); }
  { const r = rig(); await r.c.load(); r.c.setMaster(true); const p1 = r.c.save(); const p2 = r.c.save(); const locked = r.c.setSource('burst'); const lockedM = r.c.setMaster(false); const lockedG = r.c.toggle('b@g.us', true); await p1; await p2; T('two quick taps send one request, and nothing (master, source, groups) changes while saving', r.calls.filter(x => x.startsWith('save')).length === 1 && locked === false && lockedM === false && lockedG === false); }
  { const r = rig(); await r.c.load(); r.c.toggle('b@g.us', true); r.st.d.online = false; r.st.d.log = [{ t: 5, side: 'buy', symbol: 'X', src: 'bot', group: 'Gold', status: 'sent', err: '' }]; r.st.d.groups[0].name = 'Gold renamed'; await r.c.refresh(); const s = r.c.state();
    T('a refresh updates online, the log and names but never the unsaved choices', !s.online && s.log.length === 1 && s.groups[0].name === 'Gold renamed' && s.groups[1].on === true && s.dirty); }
  { const r = rig(); await r.c.load(); r.c.toggle('b@g.us', true); r.st.d.groups[1].on = true; await r.c.refresh(); T('when the server already has the same value, the pending change disappears', !r.c.state().dirty); }
  { const r = rig(); await r.c.load(); r.c.toggle('b@g.us', true); r.st.d.groups = [r.st.d.groups[0]]; await r.c.refresh(); T('a group the bot left disappears together with the pending change for it', r.c.state().groups.length === 1 && !r.c.state().dirty); }
  { const r = rig(); await r.c.load(); r.c.setMaster(true); const p = r.c.save(); await r.c.refresh(); await p; T('a refresh does not start while a save is running', r.calls.filter(x => x === 'get').length === 1); }
  { const r = rig(); await r.c.load(); const x = await r.c.test('a@g.us'); T('Test sends the group id and shows the server\'s words', x === true && r.calls[1] === 'test:a@g.us' && r.toasts[0] === 'Test queued.'); }
  { const r = rig({ failTest: true }); await r.c.load(); const x = await r.c.test('a@g.us'); T('a refused test says why', x === false && r.c.state().msg === 'A test was just sent.'); }
  { const r = rig(); await r.c.load(); r.c.setMaster(true); const p = r.c.save(); const t = await r.c.test('a@g.us'); await p; T('no test while a save is running', t === false && !r.calls.some(x => x.startsWith('test'))); }

  /* html */
  const NOW = 1_800_000_000;
  const base = () => ({ loaded: true, msg: '', busy: false, dirty: false, key_set: true, online: true, on: true, sources: 'burst', groups: [{ jid: 'a@g.us', name: 'Gold', size: 12, on: true }], on_count: 1, log: [], last_24h: { pending: 2, sent: 7 } });
  { const h = V.html(base(), NOW); T('html: online, counts, master ticked, the chosen source checked, the group ticked, Save off', /Bridge online/.test(h) && /Waiting messages: 2\. Sent in the last 24 hours: 7/.test(h) && /data-master="1" checked/.test(h) && /data-src="burst" checked/.test(h) && !/data-src="both" checked/.test(h) && /data-g="a@g.us" checked/.test(h) && /data-save="1" disabled/.test(h) && /1 switched on/.test(h)); }
  { const s = base(); s.key_set = false; s.online = false; const h = V.html(s, NOW); T('html: no key says exactly where to add it', /Bridge offline/.test(h) && /WA_BRIDGE_KEY/.test(h) && /Render > Environment/.test(h) && /at least 16 characters/.test(h)); }
  { const s = base(); s.key_set = false; s.key_short = true; s.online = false; const h = V.html(s, NOW); T('html: a key that is too short says so and how long it must be', /too short/.test(h) && /at least 16 characters/.test(h) && !/has no <b>WA_BRIDGE_KEY/.test(h)); }
  { const s = base(); s.online = false; const h = V.html(s, NOW); T('html: key set but offline says the bridge is not running', /not running or cannot reach the server/.test(h) && !/WA_BRIDGE_KEY/.test(h)); }
  { const s = base(); s.groups = []; s.on_count = 0; const h = V.html(s, NOW); T('html: no groups says how they get here', /No groups yet/.test(h) && /\.start signals/.test(h) && !/data-t=/.test(h)); }
  { const s = base(); s.groups = [{ jid: 'x"y@g.us', name: '<img src=x onerror=1>', size: '<b>5</b>', on: false }]; s.msg = '<i>bad</i>'; s.log = [{ t: NOW, side: 'buy', symbol: '<s>', src: 'bot', group: '<u>g</u>', status: 'failed', err: '<b>e</b>' }]; const h = V.html(s, NOW);
    T('html: group names, ids, sizes, messages and log words are all escaped', !/<img|<i>|<s>|<u>|<b>e|<b>5/.test(h) && h.includes('&lt;img') && (h.match(/x&quot;y@g\.us/g) || []).length === 2 && !h.includes('x"y@g.us') && h.includes('&lt;i&gt;bad') && h.includes('&lt;u&gt;g') && h.includes('(&lt;b&gt;e')); }
  { const s = base(); s.log = [{ t: NOW, side: 'buy', symbol: 'XAUUSD', src: 'burst', group: 'Gold', status: 'sent', err: '' }, { t: NOW, side: 'sell', symbol: 'EURUSD', src: 'bot', group: 'Forex', status: 'pending', err: '' }, { t: NOW, side: '', symbol: '', src: 'test', group: 'Gold', status: 'expired', err: '' }, { t: NOW, side: 'buy', symbol: 'X', src: 'bot', group: 'G', status: 'dropped', err: '' }]; const h = V.html(s, NOW);
    T('html: the log shows BUY, SELL and TEST, burst or bot, the group and the status in words', /<b>BUY XAUUSD<\/b> · burst · Gold · sent/.test(h) && /<b>SELL EURUSD<\/b> · bot · Forex · waiting/.test(h) && /<b>TEST<\/b> · Gold · too late, not sent/.test(h) && /group switched off/.test(h)); }
  { const s = base(); s.log = Array.from({ length: 30 }, (_, i) => ({ t: NOW - i, side: 'buy', symbol: 'S' + i, src: 'bot', group: 'G', status: 'sent', err: '' })); T('html: at most 12 log rows', (V.html(s, NOW).match(/<b>BUY /g) || []).length === 12); }
  { const s = base(); s.log = [{ t: NOW, side: 'buy', symbol: 'X', src: 'bot', group: 'G', status: 'failed', err: 'not in group' }]; T('html: a failure shows its reason', /failed \(not in group\)/.test(V.html(s, NOW))); }
  { const s = base(); s.dirty = true; T('html: Save is on when something changed', !/data-save="1" disabled/.test(V.html(s, NOW))); s.busy = true; const h = V.html(s, NOW); T('html: everything is off while saving', /data-save="1" disabled/.test(h) && /data-master="1" checked disabled/.test(h) && /data-t="a@g.us" disabled/.test(h) && /data-g="a@g.us" checked disabled/.test(h)); }
  { const h = V.html({ loaded: false, msg: '<i>x</i>' }, NOW); T('html: before it loads it says Loading or the escaped error, no controls', !/<i>/.test(h) && /&lt;i&gt;/.test(h) && !/type="checkbox"/.test(h) && /Loading/.test(V.html({ loaded: false, msg: '' }, NOW))); }
  { const d = new Date(2026, 11, 5, 9, 5).getTime() / 1000, d2 = new Date(2026, 11, 4, 23, 7).getTime() / 1000, n = new Date(2026, 11, 5, 15, 0).getTime() / 1000; T('when(): today shows the time, another day shows date and time', V.when(d, n) === '09:05' && V.when(d2, n) === '04/12 23:07'); }

  /* mount */
  const els = {}; let obs = null, ticks = []; let cleared = 0; const api = [];
  const mkbox = () => ({ attrs: {}, listeners: {}, innerHTML: '', isConnected: true, getAttribute(k) { return this.attrs[k] === undefined ? null : this.attrs[k]; }, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener(e, f) { this.listeners[e] = f; } });
  const doc = { body: {}, hidden: false, getElementById: id => els[id] || null };
  const server = D0();
  const SXA = { api: (p, o) => { o = o || {}; api.push([p, o.method || 'GET', o.body === undefined ? '' : JSON.stringify(o.body)]); if (p === '/api/admin/wa/test') return Promise.resolve({ ok: true, message: 'Test queued. It arrives within a few seconds if the bridge is online.' }); if (o.method === 'POST') { if ('on' in o.body) server.on = o.body.on; return Promise.resolve(JSON.parse(JSON.stringify(server))); } return Promise.resolve(JSON.parse(JSON.stringify(server))); } };
  const w = { document: doc, SXA, MutationObserver: function (cb) { obs = cb; this.observe = () => {}; }, sxToast: t => api.push(['toast', t]), setInterval: f => { ticks.push(f); return ticks.length; }, clearInterval: () => { cleared++; } };
  V.mount(w); T('mount: nothing happens until the panel puts its empty box on the page', api.length === 0);
  els.aWa = mkbox(); obs(); await new Promise(r => setTimeout(r, 5));
  T('mount: the box is filled and the status is read with GET /api/admin/wa', els.aWa.attrs['data-wa'] === '1' && JSON.stringify(api[0]) === '["/api/admin/wa","GET",""]' && /Gold/.test(els.aWa.innerHTML));
  obs(); await new Promise(r => setTimeout(r, 5)); T('mount: the same box is not set up twice', api.length === 1 && ticks.length === 1);
  const click = (sel, extra) => els.aWa.listeners.click({ target: { closest: s => s === sel ? Object.assign({ getAttribute: k => (extra || {})[k] }, extra || {}) : null } });
  click('[data-master]', { checked: true }); T('mount: ticking the master switch re-draws it ticked', /data-master="1" checked/.test(els.aWa.innerHTML));
  click('[data-src]', { 'data-src': 'bot' }); click('[data-g]', { 'data-g': 'b@g.us', checked: true });
  click('[data-save]'); await new Promise(r => setTimeout(r, 5));
  T('mount: Save posts exactly what changed to POST /api/admin/wa', JSON.stringify(api[1]) === '["/api/admin/wa","POST","{\\"on\\":true,\\"sources\\":\\"bot\\",\\"groups\\":{\\"b@g.us\\":true}}"]' && api.some(x => x[0] === 'toast' && x[1] === 'WhatsApp settings saved'));
  click('[data-t]', { 'data-t': 'a@g.us' }); await new Promise(r => setTimeout(r, 5));
  T('mount: Test posts the group id to POST /api/admin/wa/test and shows the answer', JSON.stringify(api.find(x => x[0] === '/api/admin/wa/test')) === '["/api/admin/wa/test","POST","{\\"jid\\":\\"a@g.us\\"}"]' && api.some(x => x[0] === 'toast' && /^Test queued/.test(x[1])));
  const n0 = api.length; ticks[0](); await new Promise(r => setTimeout(r, 5)); T('mount: every 20 seconds the card refreshes itself (a GET)', api.length === n0 + 1 && api[n0][1] === 'GET');
  doc.hidden = true; const n1 = api.length; ticks[0](); await new Promise(r => setTimeout(r, 5)); T('mount: not while the page is hidden', api.length === n1); doc.hidden = false;
  els.aWa.isConnected = false; const n2 = api.length; ticks[0](); T('mount: when the panel is closed the timer stops and nothing more is asked', cleared === 1 && api.length === n2);
  els.aWa = mkbox(); obs(); await new Promise(r => setTimeout(r, 5)); T('mount: opening the panel again builds a fresh card', els.aWa.attrs['data-wa'] === '1' && ticks.length === 2 && /Gold/.test(els.aWa.innerHTML));
  console.log(JSON.stringify(res));
})();
"""
p = subprocess.run(['node', '-e', H_, JSF], capture_output=True, text=True, cwd=ROOT)
if p.returncode != 0: print(p.stdout, p.stderr); T('the card script ran in node', False)
else:
    for n, ok in json.loads(p.stdout.strip().splitlines()[-1]): T(n, ok)

# ---- the page ----
js = open(JSF, encoding='utf-8').read(); code = re.sub(r'/\*.*?\*/', '', js, flags=re.S); ix = open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read()
T('index.html: the mount point comes right after the Phone mode card, once, and the script loads once after phone_admin.js', ix.count('<div id="aWa"></div>') == 1 and '<div id="aPhone"></div><div id="aWa"></div>' in ix and ix.count('/static/wa_admin.js') == 1 and '<script src="/static/phone_admin.js"></script><script src="/static/wa_admin.js"></script>' in ix)
T('wa_admin.js: no storage, no other server calls, nothing unsafe', not re.search(r'localStorage|sessionStorage|fetch\(|XMLHttpRequest|sendBeacon|eval\(|document\.write|innerHTML\s*=\s*[^b]', code.replace('box.innerHTML = html', '')) and sorted(set(re.findall(r'/api/[a-z/]+', code))) == ['/api/admin/wa', '/api/admin/wa/test'])
T('wa_admin.js: it never asks for or shows the bridge key', 'WA_BRIDGE_KEY' in js and not re.search(r'X-WA-Key|key_ok|bridge-secret', js) and 'key_set' in js)
T('the section is in HANDOFF.md as DONE', re.search(r'PM4 DONE', open(os.path.join(ROOT, 'docs', 'HANDOFF.md'), encoding='utf-8').read()) is not None)
T('the phone checklist has a section for it', 'WhatsApp groups (PM4)' in open(os.path.join(ROOT, 'docs', 'PHONE_CHECKLIST.md'), encoding='utf-8').read())
for f in glob.glob(DB + '*'):
    try: os.remove(f)
    except OSError: pass
p_ = sum(1 for _, ok in R if ok); print('%d/%d passed' % (p_, len(R))); sys.exit(0 if p_ == len(R) else 1)
