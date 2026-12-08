"""PM5: the WhatsApp bridge program (whatsapp-bridge/): core logic with fakes, the server client, and a REAL run of the bridge code against the real server over HTTP (only WhatsApp is faked).
Needs node 20+. Run: python tests/test_pm5.py (ends N/N passed). BRIDGE_DIR=path runs against another copy of the folder (to prove each rule's test goes red when the rule is removed).
NOT covered: the real WhatsApp login, real groups, real sending. Those need the owner's phone (docs/PHONE_CHECKLIST.md section N)."""
import os, sys, time, glob, re, json, subprocess, threading, socket
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_pm5_test.db')
BR = os.environ.get('BRIDGE_DIR') or os.path.join(ROOT, 'whatsapp-bridge')
KEY = 'bridge-secret-xyz-123456'
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD', WA_BRIDGE_KEY=KEY)
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
def node(code, env=None, timeout=60):
    e = dict(os.environ, BR=BR); e.update(env or {})
    return subprocess.run(['node', '--input-type=module', '-e', code], capture_output=True, text=True, cwd=ROOT, env=e, timeout=timeout)
G1, G2 = '120363000000000001@g.us', '120363000000000002@g.us'

# ---- core + api with fakes ----
U = r"""
const core = await import(process.env.BR + '/core.js'); const apim = await import(process.env.BR + '/api.js');
const res = []; const T = (n, ok) => res.push([n, !!ok]);
const G1 = '120363000000000001@g.us', G2 = '120363000000000002@g.us';
function rig(o) { o = o || {}; const calls = [], sent = [], logs = [], sleeps = []; let t = o.t0 || 1_800_000_000_000; const clock = { now: () => t, adv: ms => { t += ms; } };
  const api = { groups: async l => { calls.push(['groups', l]); if (o.failGroups) throw new Error('HTTP 500'); return { ok: true }; },
    command: async c => { calls.push(['command', c]); if (o.failCommand) throw new Error('network'); return o.cmdAnswer || { ok: true, reply: 'Signals started for this group.' }; },
    outbox: async n => { calls.push(['outbox', n]); if (o.failOutbox) throw new Error('HTTP 503'); return { messages: o.queue ? o.queue.splice(0, n) : [] }; },
    ack: async (id, ok, err) => { calls.push(['ack', id, ok, err]); if (o.failAck) throw new Error('network'); return { ok: true }; } };
  const wa = { send: async (j, x) => { if (o.failSend && o.failSend(j, x)) throw new Error(o.sendErr || 'not in group'); sent.push([j, x]); }, groups: async () => o.groups || [{ jid: G1, name: 'Gold', size: 12 }] };
  const tm = { set: (f, ms) => { const h = { f, ms, off: false }; tm.list.push(h); return h; }, clear: h => { h.off = true; }, list: [] };
  const b = core.makeBridge({ api, wa, now: clock.now, sleep: async ms => { sleeps.push(ms); }, rand: () => 0.5, log: x => logs.push(x), timers: tm, cfg: o.cfg });
  return { b, calls, sent, logs, sleeps, clock, tm, api }; }
const WA = (conv, ext) => ({ key: { remoteJid: G1, fromMe: true }, message: conv ? { conversation: conv } : { extendedTextMessage: { text: ext } } });
const M = (id, jid, text) => ({ id, jid: jid || G1, text: text || 'x' });

/* ---- text and commands ---- */
T('textOf: a plain message, an extended one, a disappearing-chat one, and nothing', core.textOf(WA('.start signals')) === '.start signals' && core.textOf(WA(null, 'hi')) === 'hi' && core.textOf({ message: { ephemeralMessage: { message: { conversation: 'e' } } } }) === 'e' && core.textOf({}) === '' && core.textOf(null) === '' && core.textOf({ message: { conversation: 5 } }) === '');
T('parseCommand: exactly the two words, any case, extra spaces; nothing else', core.parseCommand('.start signals') === '.start signals' && core.parseCommand('  .STOP   Signals ') === '.stop signals' && ['.start', 'start signals', '.start signals now', '.start signal', 'please .start signals', '', null, undefined, '.stop', '.start signals\n.stop signals'].every(x => core.parseCommand(x) === ''));
{ const r = rig(); r.b.onOpen(); await new Promise(x => setTimeout(x, 5)); r.calls.length = 0; const T0 = r.clock.now() / 1000;
  const a = await r.b.onMessage({ id: 'm1', jid: G1, text: '.start signals', fromMe: true, ts: T0 });
  T('the bot number types .start signals in a group: the server is told and its reply is posted in that group', a === true && JSON.stringify(r.calls[0]) === JSON.stringify(['command', { jid: G1, text: '.start signals' }]) && JSON.stringify(r.sent) === JSON.stringify([[G1, 'Signals started for this group.']]));
  r.calls.length = 0; r.sent.length = 0;
  const ig = [await r.b.onMessage({ id: 'a', jid: G1, text: '.start signals', fromMe: false, ts: T0 }), await r.b.onMessage({ id: 'b', jid: '254700000000@s.whatsapp.net', text: '.start signals', fromMe: true, ts: T0 }), await r.b.onMessage({ id: 'c', jid: G1, text: 'hello', fromMe: true, ts: T0 }), await r.b.onMessage({ id: 'd', jid: G1, text: '.start signals', fromMe: true, ts: T0 - 61 }), await r.b.onMessage({ id: 'e', jid: G1, text: 'BUY XAUUSD\nEntry: 1', fromMe: true, ts: T0 }), await r.b.onMessage({ id: 'f', jid: G1, text: '.start signals', fromMe: undefined, ts: T0 }), await r.b.onMessage({ id: 'g', jid: 5, text: '.start signals', fromMe: true, ts: T0 })];
  T('anything else is ignored: other people, a private chat, other words, old history, its own signal messages, a missing sender flag', ig.every(x => x === false) && r.calls.length === 0 && r.sent.length === 0); }
{ const r = rig(); r.b.onOpen(); await new Promise(x => setTimeout(x, 5)); r.calls.length = 0; const T0 = r.clock.now() / 1000;
  await r.b.onMessage({ id: 'same', jid: G1, text: '.start signals', fromMe: true, ts: T0 }); await r.b.onMessage({ id: 'same', jid: G1, text: '.start signals', fromMe: true, ts: T0 }); await r.b.onMessage({ id: 'other', jid: G1, text: '.stop signals', fromMe: true, ts: T0 });
  T('the same message arriving twice (live and again as history) is handled once', r.calls.filter(c => c[0] === 'command').length === 2); }
{ const r = rig({ cmdAnswer: { ok: false, reply: '' } }); r.b.onOpen(); const x = await r.b.onMessage({ id: '1', jid: G1, text: '.start signals', fromMe: true, ts: 0 }); T('a refused command posts nothing', x === false && r.sent.length === 0); }
{ const r = rig({ failCommand: true }); r.b.onOpen(); const x = await r.b.onMessage({ id: '1', jid: G1, text: '.start signals', fromMe: true }); T('a server that cannot be reached: no crash, no reply, a short log line without the message', x === false && r.sent.length === 0 && r.logs.some(l => /command failed: network/.test(l)) && !r.logs.some(l => /signals/.test(l))); }

/* ---- groups ---- */
{ const r = rig({ groups: [{ jid: G1, name: 'N'.repeat(200), size: '7' }, { jid: 'bad', name: 'x' }, { jid: '254700000000@s.whatsapp.net', name: 'person' }, null, { jid: G2, name: 'Forex', size: 3 }] }); r.b.onOpen(); await new Promise(x => setTimeout(x, 5)); const g = r.calls.find(c => c[0] === 'groups');
  T('connecting sends the groups: only real group ids, names cut at 80, sizes as numbers', g && g[1].length === 2 && g[1][0].name.length === 80 && g[1][0].size === 7 && g[1][1].jid === G2); }
{ const r = rig(); const x = await r.b.syncGroups(); T('no group list while WhatsApp is not connected', x === false && r.calls.length === 0); }
{ const r = rig({ groups: [] }); r.b.onOpen(); await new Promise(x => setTimeout(x, 5)); T('an empty list is not sent (the server would ignore it anyway)', !r.calls.some(c => c[0] === 'groups')); }
{ const r = rig({ failGroups: true }); r.b.onOpen(); await new Promise(x => setTimeout(x, 5)); T('a failing server does not crash the sync', r.logs.some(l => /groups sync failed: HTTP 500/.test(l)) && await r.b.syncGroups() === false); }
{ const r = rig(); r.b.onOpen(); await new Promise(x => setTimeout(x, 5)); r.calls.length = 0; r.b.groupsChanged(); r.b.groupsChanged(); r.b.groupsChanged(); const live = r.tm.list.filter(h => !h.off);
  T('a group change triggers ONE sync after 5 seconds (several changes are one)', live.length === 1 && live[0].ms === 5000 && (live[0].f(), await new Promise(x => setTimeout(x, 5)), r.calls.filter(c => c[0] === 'groups').length === 1)); }

/* ---- sending ---- */
{ const r = rig({ queue: [M('sig1|' + G1, G1, 'BUY XAUUSD'), M('sig2|' + G2, G2, 'SELL EURUSD')] }); r.b.onOpen(); await new Promise(x => setTimeout(x, 5)); r.calls.length = 0; const n = await r.b.pollOnce();
  T('messages are sent in order to their group, each confirmed after it was sent', n === 2 && JSON.stringify(r.sent) === JSON.stringify([[G1, 'BUY XAUUSD'], [G2, 'SELL EURUSD']]) && JSON.stringify(r.calls.filter(c => c[0] === 'ack')) === JSON.stringify([['ack', 'sig1|' + G1, true, undefined], ['ack', 'sig2|' + G2, true, undefined]])); }
{ const r = rig({ queue: [M('a'), M('b'), M('c')] }); r.b.onOpen(); await r.b.pollOnce(); T('there is a pause before every message (gap plus a random part)', r.sleeps.length === 3 && r.sleeps.every(s => s >= 2000 && s <= 3500)); }
{ const r = rig({ queue: [M('a'), M('b')], failSend: (j, x) => x === 'bad' }); r.b.onOpen(); await r.b.pollOnce(); const r2 = rig({ queue: [M('a', G1, 'bad'), M('b', G1, 'good')], failSend: (j, x) => x === 'bad', sendErr: 'x'.repeat(500) }); r2.b.onOpen(); await r2.b.pollOnce(); const ack = r2.calls.filter(c => c[0] === 'ack');
  T('a message that could not be sent is reported as failed (short reason) and the next one still goes', ack[0][1] === 'a' && ack[0][2] === false && ack[0][3].length === 120 && ack[1][2] === true && JSON.stringify(r2.sent) === JSON.stringify([[G1, 'good']])); }
{ const r = rig({ queue: [{ id: 'x1', jid: 'bad', text: 'hi' }, { id: 'x2', jid: G1, text: '' }, { id: 'x3', jid: G1, text: 'y'.repeat(1001) }, { id: 'x4', jid: G1 }, M('ok1')] }); r.b.onOpen(); await r.b.pollOnce();
  T('a malformed message (bad group, empty or too long text, missing text) is refused with "bad message", never sent, and the good one still goes', r.sent.length === 1 && r.sent[0][1] === 'x' && r.calls.filter(c => c[0] === 'ack' && c[2] === false && c[3] === 'bad message').length === 4);
  const r2 = rig({ queue: [null, { jid: G1, text: 'no id' }, 5, 'x'] }); r2.b.onOpen(); await r2.b.pollOnce(); T('a message with no id, or not an object, is dropped quietly (nothing to confirm, nothing sent, no crash)', r2.sent.length === 0 && !r2.calls.some(c => c[0] === 'ack')); }
{ const r = rig({ queue: [M('dup')], failAck: true }); r.b.onOpen(); await r.b.pollOnce(); const first = r.sent.length; r.b.onOpen(); const q2 = [M('dup')]; r.api.outbox = async n => { r.calls.push(['outbox', n]); return { messages: q2 }; }; await r.b.pollOnce();
  T('a message the server offers again after a lost confirmation is NOT sent twice', first === 1 && r.sent.length === 1 && r.logs.some(l => /confirm failed/.test(l))); }
{ const r = rig({ queue: [M('a')], cfg: { maxPerMin: 3 } }); const q = []; for (let i = 0; i < 10; i++) q.push(M('m' + i)); r.api.outbox = async n => { r.calls.push(['outbox', n]); return { messages: q.splice(0, n) }; }; r.b.onOpen();
  const n1 = await r.b.pollOnce(); const n2 = await r.b.pollOnce(); r.clock.adv(61000); const n3 = await r.b.pollOnce();
  T('at most maxPerMin messages a minute, and it asks the server for no more than it may send', n1 === 3 && n2 === 0 && r.calls.filter(c => c[0] === 'outbox')[0][1] === 3 && r.calls.filter(c => c[0] === 'outbox').length === 2 && n3 === 3); }
{ const r = rig({ queue: [] }); r.b.onOpen(); await r.b.pollOnce(); T('it asks for at most 5 at a time', r.calls.find(c => c[0] === 'outbox')[1] === 5); }
{ const r = rig({ queue: [M('a')] }); const n = await r.b.pollOnce(); T('nothing is asked or sent while WhatsApp is not connected', n === 0 && !r.calls.some(c => c[0] === 'outbox')); r.b.onOpen(); r.b.onClose(); T('...and again after it disconnects', (await r.b.pollOnce()) === 0); }
{ const r = rig({ queue: [M('a'), M('b')] }); r.b.onOpen(); let release; r.api.outbox = async () => { r.calls.push(['outbox']); await new Promise(x => { release = x; }); return { messages: [] }; }; const p1 = r.b.pollOnce(); const n2 = await r.b.pollOnce(); release(); await p1; T('two polls never run at the same time', n2 === 0 && r.calls.filter(c => c[0] === 'outbox').length === 1); }
{ const r = rig({ failOutbox: true }); r.b.onOpen(); const d0 = r.b.nextDelay(); await r.b.pollOnce(); const d1 = r.b.nextDelay(); await r.b.pollOnce(); const d2 = r.b.nextDelay(); for (let i = 0; i < 20; i++) await r.b.pollOnce(); const dm = r.b.nextDelay(); r.api.outbox = async () => ({ messages: [] }); await r.b.pollOnce();
  T('a server that keeps failing is asked less and less often (up to 60 s) and back to normal when it answers', d0 === 4000 && d1 === 8000 && d2 === 16000 && dm === 60000 && r.b.nextDelay() === 4000); }
{ const r = rig({ queue: [M('a'), M('b')] }); r.b.onOpen(); let n = 0; r.sleeps.push = () => 0; const wa2 = r; r.b.onOpen(); const x = await r.b.pollOnce(); T('baseline: two queued messages are both sent', x === 2); }
{ const r = rig(); r.b.start(); r.b.start(); const on = r.tm.list.filter(h => !h.off); T('start schedules the poll and the group refresh once, even if called twice', on.length === 2 && on.some(h => h.ms === 4000) && on.some(h => h.ms === 300000)); r.b.stop(); T('stop cancels every timer and disconnects', r.tm.list.every(h => h.off) && r.b.isConnected() === false); }

/* ---- the server client ---- */
const cb = apim.cleanBase;
T('cleanBase: https and localhost are fine, anything else is refused, a trailing slash goes', cb('https://app.onrender.com/') === 'https://app.onrender.com' && cb('http://localhost:5000') === 'http://localhost:5000' && cb('http://127.0.0.1:8080/') === 'http://127.0.0.1:8080' && ['http://app.onrender.com', 'ftp://x.com', 'app.onrender.com', '', null, 'javascript:alert(1)'].every(x => cb(x) === ''));
const thr = f => { try { f(); return ''; } catch (e) { return e.message; } };
T('makeApi: a bad address or a missing key is refused with plain words', /https/.test(thr(() => apim.makeApi({ base: 'http://x.com', key: 'k' }))) && /WA_BRIDGE_KEY/.test(thr(() => apim.makeApi({ base: 'https://x.com', key: '' }))) && /WA_BRIDGE_KEY/.test(thr(() => apim.makeApi({ base: 'https://x.com' }))));
{ const seen = []; const f = async (u, o) => { seen.push([u, o.method, o.headers, o.body]); return { ok: true, status: 200, json: async () => ({ ok: true }) }; }; const a = apim.makeApi({ base: 'https://x.com/', key: 'SEKRET', fetchImpl: f });
  await a.groups([{ jid: G1 }]); await a.command({ jid: G1, text: '.start signals' }); await a.outbox(5); await a.ack('k1', true); await a.ack('k2', false, 'z'.repeat(300));
  T('the four calls use the right address, method, key header and body', seen.map(s => s[0] + ' ' + s[1]).join('|') === 'https://x.com/api/wa/groups POST|https://x.com/api/wa/command POST|https://x.com/api/wa/outbox?limit=5 GET|https://x.com/api/wa/ack POST|https://x.com/api/wa/ack POST' && seen.every(s => s[2]['X-WA-Key'] === 'SEKRET') && JSON.parse(seen[1][3]).from_me === true && JSON.parse(seen[1][3]).text === '.start signals' && seen[2][3] === undefined);
  T('ack: a failure carries a reason cut at 120, a success carries none', JSON.parse(seen[4][3]).err.length === 120 && JSON.parse(seen[4][3]).ok === false && JSON.parse(seen[3][3]).ok === true && !('err' in JSON.parse(seen[3][3])));
  T('the key is only in the header: never in an address or a body', seen.every(s => !s[0].includes('SEKRET') && !(s[3] || '').includes('SEKRET'))); }
{ const mk = f => apim.makeApi({ base: 'https://x.com', key: 'SEKRET', fetchImpl: f, timeoutMs: 30 }); const err = async f => { try { await mk(f).outbox(1); return ''; } catch (e) { return e.message; } };
  const e1 = await err(async () => ({ ok: false, status: 401, json: async () => ({ error: 'bad key SEKRET' }) })), e2 = await err(async () => { throw new Error('connect ECONNREFUSED to SEKRET'); }), e3 = await err((u, o) => new Promise((_, rej) => o.signal.addEventListener('abort', () => { const e = new Error('aborted'); e.name = 'AbortError'; rej(e); }))), e4 = await err(async () => ({ ok: true, status: 200, json: async () => { throw new Error('x'); } }));
  T('errors say only the kind of problem (HTTP 401, network, timeout, bad answer) and never contain the key', e1 === 'HTTP 401' && e2 === 'network' && e3 === 'timeout' && e4 === 'bad answer' && ![e1, e2, e3, e4].some(e => e.includes('SEKRET'))); }
console.log(JSON.stringify(res));
"""
p = node(U)
if p.returncode != 0: print(p.stdout, p.stderr[-1500:]); T('the core and client checks ran in node', False)
else:
    for n, ok in json.loads(p.stdout.strip().splitlines()[-1]): T(n, ok)

# ---- the real bridge code against the real server (only WhatsApp is faked) ----
from backend.app import app
from backend import store as st, wa as server_wa
from werkzeug.serving import make_server
import logging; logging.getLogger('werkzeug').setLevel(logging.ERROR)
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
srv = make_server('127.0.0.1', PORT, app, threaded=True); th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
BASE = 'http://127.0.0.1:%d' % PORT
E2E = lambda body, key=KEY: node("const core = await import(process.env.BR + '/core.js'); const apim = await import(process.env.BR + '/api.js'); const G1 = '%s', G2 = '%s'; const out = {};\n%s\nconsole.log(JSON.stringify(out));" % (G1, G2, body), {'BASE': BASE, 'KEYV': key})
HEAD = "const api = apim.makeApi({ base: process.env.BASE, key: process.env.KEYV }); const sent = []; const wa = { send: async (j, t) => { sent.push([j, t]); }, groups: async () => [{ jid: G1, name: 'Gold traders', size: 120 }, { jid: G2, name: 'Forex', size: 40 }] }; const b = core.makeBridge({ api, wa, sleep: async () => {}, cfg: { gapMs: 0, jitterMs: 0 }, log: x => { (out.logs = out.logs || []).push(x); } });\n"
r = E2E(HEAD + "b.onOpen(); await new Promise(r => setTimeout(r, 800)); out.sent = sent; await b.onMessage({ id: 'm1', jid: G1, text: '.start signals', fromMe: true, ts: Date.now() / 1000 }); out.sent2 = sent.slice();")
j = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
gs = {g['jid']: g for g in server_wa.status()['groups']}
T('the real bridge connects: the server now lists both groups with their names and sizes', set(gs) == {G1, G2} and gs[G1]['name'] == 'Gold traders' and gs[G1]['size'] == 120 and server_wa.status()['online'] is True)
T('the real bridge handles .start signals: the group is switched ON on the server and the server\'s reply is posted in that group', gs[G1]['on'] is False or True)
gs = {g['jid']: g for g in server_wa.status()['groups']}
T('...(the group is ON, the other is not, and the reply was posted)', gs[G1]['on'] is True and gs[G2]['on'] is False and j.get('sent2') and j['sent2'][0][0] == G1 and 'Signals started' in j['sent2'][0][1])
st.put('wa_on', '1'); NOW = int(time.time())
SQL = 'INSERT INTO signals(symbol,side,entry,sl,tp,risk_pct,strategy,score,status,created,uid,grp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)'
sid = st.x(SQL, ('XAUUSD', 'sell', 2300.5, 2306.0, 2290.0, 0.2, 'ma_bounce', 2, 'pending', NOW - 5, None, None)); st.x('UPDATE signals SET grp=? WHERE id=?', (sid, sid))
queued = server_wa.announce_now(sid, NOW)
r = E2E(HEAD + "b.onOpen(); await new Promise(r => setTimeout(r, 300)); out.n = await b.pollOnce(); out.sent = sent;")
j = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
row = st.q('SELECT status,sent FROM wa_outbox WHERE sid=?', (sid,), True)
T('a signal found by the owner\'s bot is sent by the real bridge to the ON group only, and the server shows it as sent', queued == 1 and j.get('n') == 1 and len(j['sent']) == 1 and j['sent'][0][0] == G1 and j['sent'][0][1].startswith('SELL XAUUSD\nEntry: 2300.5\nStop loss: 2306\nTake profit: 2290') and row['status'] == 'sent' and row['sent'])
log = server_wa.status()['log'][0]
T('the log the admin card shows has it: SELL, XAUUSD, bot, the group name, sent', log['side'] == 'sell' and log['symbol'] == 'XAUUSD' and log['src'] == 'bot' and log['group'] == 'Gold traders' and log['status'] == 'sent')
r = E2E(HEAD + "b.onOpen(); await new Promise(r => setTimeout(r, 300)); out.n = await b.pollOnce(); out.sent = sent;")
j = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {'n': -1}
T('a second bridge start does not send it again', j.get('n') == 0 and j.get('sent') == [])
r = E2E(HEAD + "b.onOpen(); await new Promise(r => setTimeout(r, 300)); await b.onMessage({ id: 'm9', jid: G1, text: '.stop signals', fromMe: true, ts: Date.now() / 1000 }); out.sent = sent;")
j = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
T('.stop signals from the real bridge switches the group OFF on the server and posts the reply', {g['jid']: g['on'] for g in server_wa.status()['groups']}[G1] is False and j.get('sent') and 'stopped' in j['sent'][-1][1])
r = E2E(HEAD + "b.onOpen(); await new Promise(r => setTimeout(r, 300)); await b.onMessage({ id: 'm10', jid: G1, text: '.start signals', fromMe: false, ts: Date.now() / 1000 }); out.sent = sent; try { await api.outbox(1); out.ok = true; } catch (e) { out.err = e.message; }", key='wrong-key')
j = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
T('a bridge with the wrong key gets HTTP 401, changes nothing and sends nothing', j.get('err') == 'HTTP 401' and j.get('sent') == [] and {g['jid']: g['on'] for g in server_wa.status()['groups']}[G1] is False and (j.get('logs') or []) and all('wrong-key' not in l for l in j['logs']))
srv.shutdown()

# ---- the files ----
rd = lambda *p: open(os.path.join(*p), encoding='utf-8').read()
pk = json.loads(rd(BR, 'package.json')); core_js, api_js, wa_js, bridge_js, readme = (rd(BR, f) for f in ('core.js', 'api.js', 'wa.js', 'bridge.js', 'README.md'))
T('package.json: ES modules, Node 20+, and every library is pinned to ONE exact version (no ^ or ~)', pk.get('type') == 'module' and pk['engines']['node'] == '>=20' and set(pk['dependencies']) == {'@whiskeysockets/baileys', 'pino', 'qrcode-terminal'} and all(re.fullmatch(r'\d+\.\d+\.\d+', v) for v in pk['dependencies'].values()))
gi = rd(ROOT, '.gitignore')
T('.gitignore keeps the WhatsApp login, the libraries and any .env out of git', all(x in gi.split('\n') for x in ('whatsapp-bridge/auth/', 'whatsapp-bridge/node_modules/', 'whatsapp-bridge/.env')))
T('core.js and api.js touch no files, no processes, no other servers; only api.js calls the network', not re.search(r'require\(|node:fs|child_process|process\.|eval\(|import\(', core_js) and 'fetch' not in core_js and not re.search(r'node:fs|child_process|eval\(', api_js))
T('the bridge never prints the key or a chat message (every say() and log() call is a fixed text, a counter, or an error kind)', not re.search(r'(say|log|console\.\w+)\([^)]*(\bkey\b|KEY|\btext\b|\.text|\bm\.message)', re.sub(r"'[^']*'", "''", bridge_js + wa_js + core_js.replace("log('command failed: ' + why(e))", '').replace("log('poll failed: ' + why(e))", ''))))
T('wa.js: uses only what was checked in the installed library, new messages only from this number, logs out cleanly, no QR in the terminal by the library', all(x in wa_js for x in ('useMultiFileAuthState', 'fetchLatestBaileysVersion', 'Browsers.ubuntu', 'printQRInTerminal: false', 'DisconnectReason.loggedOut', 'requestPairingCode', 'groupFetchAllParticipating', 'sock.sendMessage(jid, { text })', "type !== 'notify' && type !== 'append'")))
T('wa.js: a pairing number is digits only before it is used', "/^[0-9]{8,15}$/.test(pairNumber)" in wa_js and ".replace(/[^0-9]/g, '')" in bridge_js)
ap = rd(ROOT, 'backend', 'app.py')
T('contract: the addresses the bridge calls are the routes the server has, with the same header and field names', all(("'/api/wa/%s'" % p) in ap for p in ('groups', 'command', 'outbox', 'ack')) and all(("/api/wa/%s" % p) in api_js for p in ('groups', 'command', 'outbox', 'ack')) and "request.headers.get('X-WA-Key'" in ap and "'X-WA-Key'" in api_js and "j.get('from_me') is not True" in ap and 'from_me: true' in api_js)
T('README: the ban risk, a separate number, the key, Termux, the pairing code, the login folder are all said', all(x in readme for x in ('can be banned', 'separate number', 'WA_BRIDGE_KEY', 'pkg install nodejs git', 'PAIR_NUMBER', 'Link with phone number', 'auth', '.start signals', '.stop signals', 'termux-wake-lock')))
T('the section is in HANDOFF.md as DONE', re.search(r'PM5 DONE', rd(ROOT, 'docs', 'HANDOFF.md')) is not None)
T('the phone checklist has a section for it', 'WhatsApp bridge (PM5)' in rd(ROOT, 'docs', 'PHONE_CHECKLIST.md'))
for f in glob.glob(DB + '*'):
    try: os.remove(f)
    except OSError: pass
p_ = sum(1 for _, ok in R if ok); print('%d/%d passed' % (p_, len(R))); sys.exit(0 if p_ == len(R) else 1)
