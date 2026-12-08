"""PM1: phone mode core logic (backend/assist.py + the small route and card changes). Run: python tests/test_pm1.py (ends N/N passed).
ASSIST_PY=path runs the checks against another copy of assist.py (to prove each rule's test goes red when the rule is removed)."""
import os, sys, time, glob, re, json, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_pm1_test.db')
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD')
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend.app import app
from backend import store as st, brokers as bk, push
import backend.assist as assist
if os.environ.get('ASSIST_PY'):
    sp = importlib.util.spec_from_file_location('backend.assist', os.environ['ASSIST_PY']); m = importlib.util.module_from_spec(sp); m.__package__ = 'backend'; sp.loader.exec_module(m)
    assist = m; import backend.app as ba; ba.assist = m
c = app.test_client(); H = lambda e: {'Authorization': 'Bearer dev:' + e}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for e in ('amy@x.com', 'bob@x.com', 'boss@x.com'): c.get('/api/me', headers=H(e))
A, B = 'dev-amy@x.com', 'dev-bob@x.com'; NOW = int(time.time())
for u in (A, B): st.x('UPDATE users SET plan_until=? WHERE uid=?', (NOW + 86400 * 30, u))
SQL = 'INSERT INTO signals(symbol,side,entry,sl,tp,risk_pct,strategy,score,status,created,uid,grp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)'
def sig(sym='XAUUSD', side='buy', status='pending', age=60, grp='self', n=1, pnl=None):
    first = st.x(SQL, (sym, side, 2000.0, 1990.0, 2020.0, 0.2, 'ma_bounce', 2, status, NOW - age, None, None if grp is None else None))
    if grp == 'self': st.x('UPDATE signals SET grp=? WHERE id=?', (first, first))
    ids = [first]
    for _ in range(n - 1): ids.append(st.x(SQL, (sym, side, 2000.0, 1990.0, 2020.0, 0.2, 'ma_bounce', 2, status, NOW - age, None, first)))
    if pnl is not None: st.x('UPDATE signals SET pnl=? WHERE id=?', (pnl, first))
    return ids
def refused(fn, *a, **k):
    try: fn(*a, **k); return None
    except ValueError as e: return str(e)
assist.save(A, True, 1000, 1.0); assist.save(B, True, 5000, 1.0)

# ---- a group is ONE setup ----
g = sig(n=5); single = sig(sym='EURUSD', side='sell')
f = assist.feed(A, NOW)
T('feed: a group of 5 entries is ONE card (the first entry) and a plain signal is one card', [x['id'] for x in f if x['id'] in g] == [g[0]] and any(x['id'] == single[0] for x in f))
big = sig(n=30); sig(sym='GBPUSD'); sig(sym='USDJPY', side='sell'); sig(sym='AUDUSD')
f = assist.feed(A, NOW)
T('feed: a burst of 30 entries does not push the other signals out of the list', len([x for x in f if x['id'] in big]) == 1 and len(f) == 6 and len(f) <= assist.FEED_MAX)
T('take: only the first entry of a group can be taken; the other entries are "Unknown signal"', refused(assist.take, A, g[1], NOW) == 'Unknown signal.' and refused(assist.take, A, g[4], NOW) == 'Unknown signal.' and assist.take(A, g[0], NOW)['ok'])
T('skip and result also refuse a group\'s other entries', refused(assist.skip, A, g[2]) == 'Unknown signal.' and refused(assist.result, A, g[2], 'win') == 'Unknown signal.')
T('the person who took the group sees ONE taken card, not five', [x['state'] for x in assist.feed(A, NOW) if x['id'] in g] == ['taken'])

# ---- an ended signal cannot be taken ----
e1 = sig(status='closed', age=300, pnl=-5.0); e2 = sig(sym='EURUSD', status='closing', age=200); e3 = sig(sym='GBPUSD', status='open', age=200, pnl=3.0)
st_ = {x['id']: x['state'] for x in assist.feed(B, NOW)}
T('feed: a signal the owner already closed (or is closing, or has a result) shows as ended, not open', st_[e1[0]] == 'ended' and st_[e2[0]] == 'ended' and st_[e3[0]] == 'ended')
T('take: an ended signal is refused in plain words', all('already ended' in (refused(assist.take, B, x[0], NOW) or '') for x in (e1, e2, e3)))
T('skip still works on an ended signal (to clear it)', assist.skip(B, e1[0], NOW)['ok'] and [x['state'] for x in assist.feed(B, NOW) if x['id'] == e1[0]] == ['skipped'])
live = sig(sym='XAUUSD', status='open', age=100)
T('an OPEN owner trade inside the 15 minutes can still be taken', assist.take(B, live[0], NOW)['ok'])
st.x("UPDATE signals SET status='closed', pnl=4 WHERE id=?", (live[0],))
T('a person who already took it keeps their taken card and can still log how it ended', [x['state'] for x in assist.feed(B, NOW) if x['id'] == live[0]] == ['taken'] and assist.result(B, live[0], 'win', 4)['ok'])
old = sig(age=assist.WINDOW + 60)
T('a signal older than the window is "late" and refused (unchanged rule)', [x['state'] for x in assist.feed(A, NOW) if x['id'] == old[0]] == ['late'] and 'Too late' in (refused(assist.take, A, old[0], NOW) or ''))
rj = sig(status='rejected')
T('a rejected setup is never in the feed', all(x['id'] != rj[0] for x in assist.feed(A, NOW)))

# ---- never beside another bot ----
C = 'dev-cy@x.com'; c.get('/api/me', headers=H('cy@x.com')); st.x('UPDATE users SET plan_until=? WHERE uid=?', (NOW + 86400, C)); assist.save(C, None, 800, 1.0)
T('other_bots: none to start with', assist.other_bots(C) == [])
bk.set_bot(C, 'Deriv', True); r1 = refused(assist.save, C, True)
T('phone mode cannot be switched on while the Deriv bot is on (and says which)', 'Deriv bot' in (r1 or '') and not assist.is_on(C))
bk.set_bot(C, 'Deriv', False); bk.set_bot(C, 'Binance', True); r2 = refused(assist.save, C, True)
T('...or the Binance bot', 'Binance bot' in (r2 or '') and not assist.is_on(C))
bk.set_bot(C, 'Binance', False); st.x('INSERT INTO links(uid,key_hash,mode,bot,risk,created) VALUES(?,?,?,?,?,?)', (C, 'h_cy', 'demo', 1, 1.0, NOW)); r3 = refused(assist.save, C, True)
T('...or the MT5 bot (message unchanged)', r3 == 'Stop your MT5 bot first, so the same signal is not traded twice.')
st.x('UPDATE links SET bot=0 WHERE uid=?', (C,)); assist.save(C, True)
T('with every bot off it switches on', assist.is_on(C) and C in [p['uid'] for p in assist.audience(NOW)])
bk.set_bot(C, 'Deriv', True)
T('a person whose Deriv bot was started after phone mode is no longer told about signals', C not in [p['uid'] for p in assist.audience(NOW)])
j = c.get('/api/assist', headers=H('cy@x.com')).get_json()
T('the Phone mode card says why, naming the bot', 'Deriv bot is on' in j['why'])
bk.set_bot(C, 'Deriv', False)
T('stopping the other bot clears the reason', c.get('/api/assist', headers=H('cy@x.com')).get_json()['why'] == '')

# ---- who is told ----
SENT = []; push.configured = lambda: True; push.send = lambda uid, kind, body, title, key, img=None: (SENT.append((uid, kind, body, title, key)) or (True, None))
fresh = sig(age=30, n=3)
n = assist.announce_now(fresh[0], NOW)
T('announce: a fresh setup is sent once per phone-mode person, with their own lot size in the words', n == 3 and {s[0] for s in SENT} == {A, B, C} and all(s[1] == 7 for s in SENT))
SENT.clear()
T('announce: a group\'s other entries, a rejected setup, an ended one and an old one send nothing', assist.announce_now(fresh[1], NOW) == 0 and assist.announce_now(rj[0], NOW) == 0 and assist.announce_now(e1[0], NOW) == 0 and assist.announce_now(old[0], NOW) == 0 and not SENT)
st.x('UPDATE assist SET balance=NULL WHERE uid=?', (B,)); SENT.clear()
T('announce: a person with no balance still gets the push (no crash, no size)', assist.announce_now(sig(age=10)[0], NOW) >= 1 and B in {s[0] for s in SENT})
st.x('UPDATE assist SET balance=5000 WHERE uid=?', (B,))
T('announce: the owner is never in the audience', all(p['uid'] != 'dev-boss@x.com' for p in assist.audience(NOW)))

# ---- the lot sizes (unchanged) ----
z = assist.size('XAUUSD', 2000, 1990, 2020, 1000, 1.0); z2 = assist.size('XAUUSD', 2000, 1990, 2020, 10000, 1.0)
T('size: gold 1000 at 1 percent with a 10 dollar stop = 0.01 lot; 10000 = 0.1 lot, risk 100, win 200', z['lots'] == 0.01 and z['risk_usd'] == 10.0 and z2['lots'] == 0.1 and z2['risk_usd'] == 100.0 and z2['win_usd'] == 200.0)
T('size: EURUSD, USDJPY, an unknown pair, a too-small account, bad input', assist.size('EURUSD', 1.1, 1.09, 1.12, 1000, 1.0)['lots'] == 0.01 and assist.size('EURUSD', 1.1, 1.09, 1.12, 10000, 1.0)['lots'] == 0.1 and assist.size('USDJPY', 150, 149, 152, 1000, 1.0)['lots'] is not None and assist.size('EURGBP', 1, 0.99, 1.02, 1000, 1)['lots'] is None and 'Too small' in assist.size('XAUUSD', 2000, 1900, 2100, 100, 1)['why'] and assist.size('XAUUSD', 'x', 1, 1, 1, 1)['lots'] is None)
T('size: lots are always rounded DOWN (0.296 becomes 0.29, never 0.30) and a float-error 0.29 stays 0.29', assist.size('XAUUSD', 2000, 1990, 2020, 29600, 1.0)['lots'] == 0.29 and assist.size('XAUUSD', 2000, 1990, 2020, 29000, 1.0)['lots'] == 0.29 and assist.size('XAUUSD', 2000, 1990, 2020, 29600, 1.0)['risk_usd'] <= 296)
T('flow: take, then log a win, then the stats count it', assist.take(A, fresh[0], NOW)['ok'] and assist.result(A, fresh[0], 'win', 12.5)['ok'] and assist.stats(A)['won'] >= 1)
adm = c.get('/api/assist', headers=H('boss@x.com')).get_json()
T('the owner still gets the admin answer from /api/assist, and cannot take', adm == {'admin': True} and c.post('/api/assist/take', json={'id': fresh[0]}, headers=H('boss@x.com')).status_code == 400)

# ---- the page ----
ix = open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read()
T('the card shows an Ended chip and only a Skip button for an ended signal', "ended: '<span class=\"chip\">Ended</span>'" in ix and 's.state === "late" || s.state === "ended"' in ix)
src = open(os.environ.get('ASSIST_PY') or os.path.join(ROOT, 'backend', 'assist.py'), encoding='utf-8').read()
T('assist.py still never places a trade or touches keys', not re.search(r'order_send|place_order|api_key|secret|requests\.|urlopen', src))
for f in glob.glob(DB + '*'):
    try: os.remove(f)
    except OSError: pass
p_ = sum(1 for _, ok in R if ok); print('%d/%d passed' % (p_, len(R))); sys.exit(0 if p_ == len(R) else 1)
