"""PM3: WhatsApp group delivery, server side (backend/wa.py and the /api/wa/* and /api/admin/wa* routes). Run: python tests/test_pm3.py (ends N/N passed).
WA_PY=path runs the checks against another copy of wa.py (to prove each rule's test goes red when the rule is removed)."""
import os, sys, time, glob, re, json, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_pm3_test.db')
KEY = 'bridge-secret-123'
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD', WA_BRIDGE_KEY=KEY)
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend.app import app
from backend import store as st, assist
import backend.wa as wa
if os.environ.get('WA_PY'):
    sp = importlib.util.spec_from_file_location('backend.wa', os.environ['WA_PY']); m = importlib.util.module_from_spec(sp); m.__package__ = 'backend'; sp.loader.exec_module(m)
    wa = m; import backend.app as ba; ba.wa = m
c = app.test_client(); H = lambda e: {'Authorization': 'Bearer dev:' + e}; K = {'X-WA-Key': KEY}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for e in ('amy@x.com', 'boss@x.com'): c.get('/api/me', headers=H(e))
NOW = int(time.time())
G1, G2, G3 = '120363000000000001@g.us', '120363000000000002@g.us', '120363000000000003@g.us'
def post(p, body, hdr=K): return c.post(p, json=body, headers=hdr)
def groups(): return {g['jid']: g for g in wa.status()['groups']}

# ---- the bridge's key ----
bridge = [('POST', '/api/wa/groups', {'groups': []}), ('POST', '/api/wa/command', {}), ('GET', '/api/wa/outbox', None), ('POST', '/api/wa/ack', {})]
def call(m, p, b, hdr): return c.get(p, headers=hdr) if m == 'GET' else c.post(p, json=b, headers=hdr)
T('no key, a wrong key and a key from a normal login are all refused (401) on every bridge route', all(call(m, p, b, h).status_code == 401 for m, p, b in bridge for h in ({}, {'X-WA-Key': 'nope'}, H('boss@x.com'))))
T('the right key is accepted on every bridge route', all(call(m, p, b, K).status_code == 200 for m, p, b in bridge))
os.environ.pop('WA_BRIDGE_KEY')
T('with no key set on the server nobody gets in (503), not even an empty key', all(call(m, p, b, h).status_code == 503 for m, p, b in bridge for h in ({}, {'X-WA-Key': ''}, K)) and not wa.key_ok('') and not wa.key_set())
os.environ['WA_BRIDGE_KEY'] = 'a' * 15
T('a key shorter than 16 characters counts as no key (503 for everyone, even with the same text)', all(call(m, p, b, {'X-WA-Key': 'a' * 15}).status_code == 503 for m, p, b in bridge) and not wa.key_set() and not wa.key_ok('a' * 15) and wa.status()['key_short'] is True and wa.status()['key_set'] is False)
os.environ['WA_BRIDGE_KEY'] = 'a' * 16
T('a key of exactly 16 characters is accepted, and the card is told it is set', wa.key_set() and wa.key_ok('a' * 16) and not wa.key_ok('a' * 15) and call('GET', '/api/wa/outbox', None, {'X-WA-Key': 'a' * 16}).status_code == 200 and wa.status()['key_short'] is False)
os.environ['WA_BRIDGE_KEY'] = KEY
T('the key is compared in constant time', 'hmac.compare_digest' in open(wa.__file__ if not os.environ.get('WA_PY') else os.environ['WA_PY'], encoding='utf-8').read())

# ---- groups ----
r = post('/api/wa/groups', {'groups': [{'jid': G1, 'name': 'Gold traders\x00\x07', 'size': 120}, {'jid': G2, 'name': 'N' * 300, 'size': '45'}, {'jid': '254700000000@s.whatsapp.net', 'name': 'a person'}, {'jid': "1'; DROP TABLE x;--@g.us", 'name': 'x'}, {'jid': 5}, 'junk']})
g = groups()
T('sync: only real group ids are kept, names are cleaned and cut at 80, sizes are numbers', r.get_json() == {'ok': True, 'groups': 2} and set(g) == {G1, G2} and g[G1]['name'] == 'Gold traders' and len(g[G2]['name']) == 80 and g[G2]['size'] == 45 and not g[G1]['on'])
post('/api/wa/command', {'jid': G1, 'text': '.start signals', 'from_me': True}); post('/api/wa/groups', {'groups': [{'jid': G1, 'name': 'Gold traders (renamed)', 'size': 130}, {'jid': G3, 'name': 'New one'}]}); g = groups()
T('sync again: names refresh, the ON flag is kept, a group the bot left is forgotten, a new one appears switched off', set(g) == {G1, G3} and g[G1]['name'] == 'Gold traders (renamed)' and g[G1]['on'] and not g[G3]['on'])
before = groups(); post('/api/wa/groups', {'groups': []}); post('/api/wa/groups', {'groups': 'x'}); post('/api/wa/groups', {'groups': [{'jid': 'bad'}]}); post('/api/wa/groups', {})
T('an empty or broken list changes nothing', groups() == before)
many = [{'jid': '1203630000%08d@g.us' % i, 'name': 'g%d' % i} for i in range(300)]; post('/api/wa/groups', {'groups': many})
T('at most 200 groups are kept', len(groups()) == 200)
post('/api/wa/groups', {'groups': [{'jid': G1, 'name': 'Gold traders', 'size': 130}, {'jid': G2, 'name': 'Forex', 'size': 45}, {'jid': G3, 'name': 'New one'}]})
st.x('UPDATE wa_groups SET on_flag=0')

# ---- the commands ----
cm = lambda jid, text, me=True: post('/api/wa/command', {'jid': jid, 'text': text, 'from_me': me}).get_json()
r = cm(G1, '.start signals')
T('.start signals from the bot number switches the group ON and gives a reply to post', r['ok'] and groups()[G1]['on'] and 'Signals started' in r['reply'] and '.stop signals' in r['reply'])
T('the reply says so when the owner has signals switched off', 'switched off by the owner' in r['reply'])
r = cm(G1, '  .STOP Signals ')
T('.stop signals (any case, spaces around) switches it OFF', r['ok'] and not groups()[G1]['on'] and 'stopped' in r['reply'])
T('anything else is ignored: other words, near misses, a person who is not the bot number, a private chat', all(cm(G1, t)['ok'] is False for t in ('start signals', '.start', '.start signals now', 'hello', '.start signal', '')) and cm(G1, '.start signals', False)['ok'] is False and not groups()[G1]['on'] and cm('254700000000@s.whatsapp.net', '.start signals')['ok'] is False and post('/api/wa/command', {'jid': G1, 'text': '.start signals'}).get_json()['ok'] is False)
T('a group the bot was never synced for is added by the command', cm('120363999999999999@g.us', '.start signals')['ok'] and groups()['120363999999999999@g.us']['on'])
cm('120363999999999999@g.us', '.stop signals'); post('/api/wa/groups', {'groups': [{'jid': G1, 'name': 'Gold traders'}, {'jid': G2, 'name': 'Forex'}, {'jid': G3, 'name': 'New one'}]})

# ---- the owner's choices ----
r = c.post('/api/admin/wa', json={'on': True, 'sources': 'both', 'groups': {G1: True, G2: False, '999@g.us': True, 'x': True}}, headers=H('boss@x.com')); j = r.get_json()
T('the owner switches signals on and picks a group; unknown groups are ignored', r.status_code == 200 and j['on'] is True and j['sources'] == 'both' and groups()[G1]['on'] and not groups()[G2]['on'] and len(j['groups']) == 3)
st.x('UPDATE wa_groups SET on_flag=0 WHERE jid=?', (G3,))
T('set_groups: only real true/false values count, and it says how many changed', wa.set_groups({G3: 'yes'}) == 0 and wa.set_groups({G3: 1}) == 0 and wa.set_groups(None) == 0 and not groups()[G3]['on'] and wa.set_groups({G3: True}) == 1 and wa.set_groups({G3: True}) == 0 and wa.set_groups({G3: False}) == 1)
T('the status says what the card needs (key set, online, groups, log, counts)', {'key_set', 'online', 'seen', 'on', 'sources', 'groups', 'log', 'last_24h'} <= set(j) and j['key_set'] is True)
bad = [{'on': 'yes'}, {'sources': 'everything'}, {'groups': {G2: 'true'}}, {'groups': [G2]}, {'on': False, 'sources': 'junk'}, {'on': False, 'groups': {G1: False, G2: 1}}]
T('every wrong value is refused (400) and NOTHING in the request is saved', all(c.post('/api/admin/wa', json=b, headers=H('boss@x.com')).status_code == 400 for b in bad) and wa.master_on() and groups()[G1]['on'] and wa.sources() == 'both')
T('a normal person cannot read or change any of it', c.get('/api/admin/wa', headers=H('amy@x.com')).status_code == 403 and c.post('/api/admin/wa', json={'on': False}, headers=H('amy@x.com')).status_code == 403 and c.post('/api/admin/wa/test', json={'jid': G1}, headers=H('amy@x.com')).status_code == 403 and c.get('/api/admin/wa').status_code == 401)
T('only the owner can read it', c.get('/api/admin/wa', headers=H('boss@x.com')).status_code == 200)

# ---- signals into the queue ----
SQL = 'INSERT INTO signals(symbol,side,entry,sl,tp,risk_pct,strategy,score,status,created,uid,grp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)'
def sig(sym='XAUUSD', side='buy', status='pending', age=30, n=1, kind=None, entry=2300.5, sl=2295.0, tp=2310.0):
    first = st.x(SQL, (sym, side, entry, sl, tp, 0.2, 'ma_bounce', 2, status, NOW - age, None, None)); st.x('UPDATE signals SET grp=? WHERE id=?', (first, first))
    for _ in range(n - 1): st.x(SQL, (sym, side, entry, sl, tp, 0.2, 'ma_bounce', 2, status, NOW - age, None, first))
    if kind: st.put('bg:%d' % first, json.dumps({'k': kind, 'n': n, 't': NOW}))
    return first
def rows(sid): return st.q('SELECT * FROM wa_outbox WHERE sid=? ORDER BY jid', (sid,))
def clear(): st.x('DELETE FROM wa_outbox')
st.put('wa_on', '0'); s0 = sig()
T('master switch off: nothing is queued', wa.announce_now(s0, NOW) == 0 and not rows(s0))
st.put('wa_on', '1'); st.x('UPDATE wa_groups SET on_flag=0'); st.x('UPDATE wa_groups SET on_flag=1 WHERE jid=?', (G1,))
n = wa.announce_now(s0, NOW); q = rows(s0)
T('a signal is queued for the groups that are ON, and only those', n == 1 and [r['jid'] for r in q] == [G1] and q[0]['status'] == 'pending' and q[0]['side'] == 'buy' and q[0]['src'] == 'bot')
T('the message: side, market, entry, stop, target, setup, no lot size, no promise', q[0]['text'].split('\n')[:4] == ['BUY XAUUSD', 'Entry: 2300.5', 'Stop loss: 2295', 'Take profit: 2310'] and 'Setup: ' in q[0]['text'] and 'own risk' in q[0]['text'] and not re.search(r'lot size:|lots:|guarantee|sure win|profit is', q[0]['text'], re.I))
T('the same signal is never queued twice for a group', wa.announce_now(s0, NOW) == 0 and len(rows(s0)) == 1)
sib = sig(n=4); T('a group of entries is queued ONCE (the first entry), siblings send nothing', wa.announce_now(sib, NOW) == 1 and wa.announce_now(sib + 1, NOW) == 0 and wa.announce_now(sib + 3, NOW) == 0)
T('a rejected, an ended, a closing and an old signal are never queued', all(wa.announce_now(sig(status=s, age=a), NOW) == 0 for s, a in (('rejected', 30), ('closed', 30), ('closing', 30), ('pending', assist.WINDOW + 60))))
T('numbers keep what matters and lose the trailing zeros', wa.format_signal({'side': 'sell', 'symbol': 'EURUSD', 'entry': 1.08345, 'sl': 1.0900, 'tp': 1.07, 'strategy': 'ma_bounce'}, True).split('\n')[:4] == ['SELL EURUSD', 'Entry: 1.08345', 'Stop loss: 1.09', 'Take profit: 1.07'] and '(burst)' in wa.format_signal({'side': 'buy', 'symbol': 'X', 'entry': 1, 'sl': 1, 'tp': 1, 'strategy': 'ma_bounce'}, True) and wa.format_signal({'side': 'buy', 'symbol': 'X', 'entry': 2300.0, 'sl': 1, 'tp': 1, 'strategy': 'ma_bounce'}, False).split('\n')[1] == 'Entry: 2300')
clear(); sb, sn = sig(kind='quick'), sig()
wa.announce_now(sb, NOW); wa.announce_now(sn, NOW)
T('Everything: a burst and a normal signal both go, the burst says so', rows(sb)[0]['src'] == 'burst' and '(burst)' in rows(sb)[0]['text'] and rows(sn)[0]['src'] == 'bot' and '(burst)' not in rows(sn)[0]['text'])
clear(); st.put('wa_sources', 'burst'); sb, sn = sig(kind='big'), sig(kind='multi')
T('Burst only: a burst goes, a normal one (even a multi-entry one) does not', wa.announce_now(sb, NOW) == 1 and wa.announce_now(sn, NOW) == 0)
clear(); st.put('wa_sources', 'bot'); sb, sn = sig(kind='quick'), sig()
T('Bot signals only: the opposite', wa.announce_now(sb, NOW) == 0 and wa.announce_now(sn, NOW) == 1)
T('the WhatsApp choice is its own setting: phone mode keeps its own', assist.sources() == 'both' and wa.sources() == 'bot')
st.put('wa_sources', 'both'); clear()
for i in range(wa.PER_GROUP_HOUR + 3): wa.announce_now(sig(), NOW)
T('at most 20 signals an hour per group', st.q('SELECT COUNT(*) c FROM wa_outbox WHERE jid=?', (G1,), True)['c'] == wa.PER_GROUP_HOUR)
st.x('UPDATE wa_groups SET on_flag=1 WHERE jid=?', (G2,)); s2 = sig(); wa.announce_now(s2, NOW)
T('another group is not held back by a full one', [r['jid'] for r in rows(s2)] == [G2])

# ---- the bridge takes the messages ----
clear(); st.x('UPDATE wa_groups SET on_flag=0'); st.x('UPDATE wa_groups SET on_flag=1 WHERE jid IN (?,?)', (G1, G2)); a, b2 = sig(), sig(sym='EURUSD', side='sell', entry=1.1, sl=1.11, tp=1.08)
wa.announce_now(a, NOW); wa.announce_now(b2, NOW)
r = c.get('/api/wa/outbox?limit=3', headers=K).get_json()['messages']
T('the bridge gets the oldest messages first, each with an id, a group and the text', len(r) == 3 and all(set(m) == {'id', 'jid', 'text'} for m in r) and r[0]['id'].startswith('sig%d|' % a))
T('what was handed out is not handed out again, the rest still is', c.get('/api/wa/outbox', headers=K).get_json()['messages'] and len(c.get('/api/wa/outbox', headers=K).get_json()['messages']) == 0)
st.put('wa_seen', '0'); T('the bridge is offline until it asks', wa.status()['online'] is False); c.get('/api/wa/outbox', headers=K)
T('asking for work marks the bridge as seen', wa.status()['online'] is True)
mid = r[0]['id']
T('a message is confirmed once (a second confirmation changes nothing)', c.post('/api/wa/ack', json={'id': mid, 'ok': True}, headers=K).get_json()['ok'] is True and c.post('/api/wa/ack', json={'id': mid, 'ok': True}, headers=K).get_json()['ok'] is False and st.q('SELECT status,sent FROM wa_outbox WHERE k=?', (mid,), True)['status'] == 'sent')
T('a failure is kept with a short plain reason', c.post('/api/wa/ack', json={'id': r[1]['id'], 'ok': False, 'err': 'not in group\x00' + 'x' * 500}, headers=K).get_json()['ok'] and len(st.q('SELECT err FROM wa_outbox WHERE k=?', (r[1]['id'],), True)['err']) <= 120)
T('nothing unknown, unclaimed or malformed can be confirmed', c.post('/api/wa/ack', json={'id': 'nope', 'ok': True}, headers=K).get_json()['ok'] is False and c.post('/api/wa/ack', json={'ok': True}, headers=K).get_json()['ok'] is False and c.post('/api/wa/ack', json={'id': 5, 'ok': True}, headers=K).get_json()['ok'] is False)
T('limit is capped at 25 and a bad limit falls back to the default', c.get('/api/wa/outbox?limit=100000', headers=K).status_code == 200 and c.get('/api/wa/outbox?limit=abc', headers=K).status_code == 200 and len(wa.claim(1000, NOW + 5)) <= 25)
clear(); st.x('UPDATE wa_groups SET on_flag=1 WHERE jid IN (?,?)', (G1, G2))
for i in range(wa.PER_GROUP_HOUR): wa.announce_now(sig(), NOW)
T('at most 25 messages are handed out at once, however many are asked for', len(wa.claim(1000, NOW + 1)) == 25 and len(wa.claim(1, NOW + 2)) == 1)
# lost confirmation
clear(); st.x('UPDATE wa_groups SET on_flag=0'); st.x('UPDATE wa_groups SET on_flag=1 WHERE jid=?', (G1,)); sx = sig(); wa.announce_now(sx, NOW)
t1 = wa.claim(10, NOW); t2 = wa.claim(10, NOW + 30); t3 = wa.claim(10, NOW + wa.CLAIM_TTL + 5)
T('a message that was handed out but not confirmed is offered again after a minute', len(t1) == 1 and not t2 and len(t3) == 1 and t3[0]['id'] == t1[0]['id'])
wa.claim(10, NOW + 2 * wa.CLAIM_TTL + 10); wa.claim(10, NOW + 3 * wa.CLAIM_TTL + 15); last = wa.claim(10, NOW + 4 * wa.CLAIM_TTL + 20)
T('...at most 3 times, then it is marked failed (not confirmed)', not last and st.q('SELECT status,err,tries FROM wa_outbox WHERE sid=?', (sx,), True)['status'] == 'failed')
clear(); sy = sig(); wa.announce_now(sy, NOW)
T('a message that waited more than 10 minutes is dropped, not sent late', wa.claim(10, NOW + wa.STALE + 5) == [] and st.q('SELECT status FROM wa_outbox WHERE sid=?', (sy,), True)['status'] == 'expired')
clear(); sz = sig(); wa.announce_now(sz, NOW); wa.command(G1, 'stop', NOW)
T('a group switched off while the message waited gets nothing', wa.claim(10, NOW) == [] and st.q('SELECT status FROM wa_outbox WHERE sid=?', (sz,), True)['status'] == 'dropped')
st.x('UPDATE wa_groups SET on_flag=1 WHERE jid=?', (G1,))

# ---- test message ----
r = c.post('/api/admin/wa/test', json={'jid': G1}, headers=H('boss@x.com'))
T('the owner can send a test message to a group', r.status_code == 200 and r.get_json()['ok'] and any(m['text'].startswith('Test message') for m in wa.claim(10, int(time.time()))))
T('a second test within 20 seconds is refused; an unknown group is refused', c.post('/api/admin/wa/test', json={'jid': G1}, headers=H('boss@x.com')).status_code == 400 and c.post('/api/admin/wa/test', json={'jid': '1@g.us'}, headers=H('boss@x.com')).status_code == 400 and c.post('/api/admin/wa/test', json={}, headers=H('boss@x.com')).status_code == 400)
cm(G1, '.stop signals'); wa.test(G2, NOW + 1000)
T('a test goes even to a group that is switched off (it is the owner testing)', any(m['jid'] == G2 for m in wa.claim(10, NOW + 1001)))

# ---- status and log ----
clear(); st.x('UPDATE wa_groups SET on_flag=0'); st.x('UPDATE wa_groups SET on_flag=1 WHERE jid=?', (G1,)); st.put('wa_seen', NOW)
sa, sb2 = sig(side='buy'), sig(sym='EURUSD', side='sell'); wa.announce_now(sa, NOW); wa.announce_now(sb2, NOW + 1)
s = wa.status(NOW + 5)
T('status: online while the bridge asked in the last 90 seconds, offline after', s['online'] is True and wa.status(NOW + 200)['online'] is False and wa.status(NOW + 5)['seen'] == NOW)
T('the log has BUY and SELL, the market, burst or bot, the group name and the status, newest first', [x['side'] for x in s['log']] == ['sell', 'buy'] and s['log'][0]['symbol'] == 'EURUSD' and s['log'][0]['src'] == 'bot' and s['log'][0]['group'] == 'Gold traders' and s['log'][0]['status'] == 'pending' and s['last_24h'].get('pending') == 2)
T('groups that are ON come first', wa.status()['groups'][0]['on'] is True)
old = st.x('INSERT INTO wa_outbox(k,sid,jid,side,symbol,src,text,created,status,tries) VALUES(?,?,?,?,?,?,?,?,?,0)', ('sig999|' + G1, 999, G1, 'buy', 'X', 'bot', 't', NOW - 8 * 86400, 'sent'))
wa.claim(10, NOW)
T('finished rows older than 7 days are cleared', not st.q("SELECT 1 x FROM wa_outbox WHERE k=?", ('sig999|' + G1,), True))

# ---- the code ----
src = open(os.environ.get('WA_PY') or os.path.join(ROOT, 'backend', 'wa.py'), encoding='utf-8').read(); code = re.sub(r'""".*?"""', '', src, flags=re.S)
ap = open(os.path.join(ROOT, 'backend', 'app.py'), encoding='utf-8').read()
T('wa.py: no network, no files, no code from outside, no trade, no WhatsApp password or session', not re.search(r'requests|urlopen|socket|subprocess|\beval\(|\bexec\(|\bopen\(|order_send|place_order|password|session', code))
T('wa.py: the command words are exactly the two the owner asked for', wa.CMDS == {'.start signals': 'start', '.stop signals': 'stop'})
T('wa.py: it never keeps what people write in a chat (only group id, name, size and the two flags)', 'text' not in [m for m in re.findall(r'wa_groups\((.*?)\)', code)][0])
T('app.py: both places that announce a signal also announce it to WhatsApp, and the table is created at start', ap.count('wa.announce(sid)') == 1 and ap.count('wa.announce(ids[0])') == 1 and 'wa.init()' in ap)
T('app.py: the bridge routes check the key before they do anything', all(re.search(r"def %s\(.*?\n(?:    \"\"\".*?\"\"\"\n)?    bad = _wa_auth\(\)\n    if bad: return bad" % f, ap, re.S) for f in ('wa_groups', 'wa_command', 'wa_outbox', 'wa_ack')))
for f in glob.glob(DB + '*'):
    try: os.remove(f)
    except OSError: pass
p_ = sum(1 for _, ok in R if ok); print('%d/%d passed' % (p_, len(R))); sys.exit(0 if p_ == len(R) else 1)
