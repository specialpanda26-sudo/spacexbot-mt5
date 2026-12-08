"""CH4 part 2: the per-person read-only snapshot (backend/chatsnap.py) and that /api/chat puts it in `system`, never in the typed messages.
Run: python tests/test_ch4b.py (ends N/N passed)"""
import os, sys, time, glob, json, io, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_ch4b_test.db')
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD', CHAT_DAILY_CAP='50', CHAT_HOURLY_CAP='50', ANTHROPIC_API_KEY='sk-SECRET-KEY-123')
os.environ.pop('VISION_PROVIDER', None)
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend.app import app
from backend import store as st, chatmodel as cm, chatsnap as cs, userlim, prefs, strategies as S, alerts
try: alerts.stop()
except Exception: pass
c = app.test_client(); H = lambda e: {'Authorization': 'Bearer dev:' + e}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for e in ('amy@x.com', 'bob@x.com', 'boss@x.com'): c.get('/api/me', headers=H(e))
A, B, BOSS = 'dev-amy@x.com', 'dev-bob@x.com', 'dev-boss@x.com'
for u in (A, B): st.x('UPDATE users SET plan_until=? WHERE uid=?', (int(time.time()) + 86400 * 30, u))
NOW = int(time.time())
def sig(uid, sym, status, pnl=None, lots=0.02):
    i = st.x('INSERT INTO signals(symbol,side,entry,sl,tp,risk_pct,strategy,score,status,created,uid) VALUES(?,?,?,?,?,?,?,?,?,?,?)', (sym, 'buy', 1.1, 1.09, 1.12, 1, 'test', 2, status, NOW - 600, uid))
    st.x('UPDATE signals SET lots=?, pnl=?, closed=? WHERE uid=? AND symbol=? AND status=?', (lots, pnl, NOW - 60 if status == 'closed' else None, uid, sym, status))
sig(A, 'EURUSD', 'open'); sig(A, 'USDCAD', 'closed', 4.5); sig(A, 'AUDUSD', 'closed', -2.0)
sig(B, 'GBPJPY', 'open'); sig(B, 'NZDCHF', 'closed', 9.0)
sig('', 'OWNERSYM', 'open'); sig('', 'OWNERCLS', 'closed', 7.0)          # the owner's own EA rows (no uid): only the owner may see them
userlim.save(A, {'daily_loss': 2.5}); first = S.ALL[0].__name__; prefs.save(A, {'strategies': [first]})
blk = cs.block(A, False, True, 'http://t')

T('the snapshot starts with the rules for using it and says it is data, not orders', blk.startswith('Account snapshot of THIS person') and 'read-only DATA' in blk and 'cannot change anything' in blk)
T('it holds the person\'s own open trade and latest closed trades', 'EURUSD' in blk and 'USDCAD' in blk and 'AUDUSD' in blk and '+4.50' in blk)
T('it holds the closed-trade numbers worked out by the journal (2 trades, 1 win, net +2.50)', 'Closed trades counted: 2, wins 1, losses 1' in blk and 'net +2.50' in blk)
T('it holds the person\'s own limit number and the demo/real mode', 'Daily loss limit (% of balance): 2.5' in blk and ('demo account' in blk or 'real-money account' in blk))
T('it says which strategy the person limited the bot to', 'only ' in blk and cs._t(__import__('backend.strategy_info', fromlist=['x']).name(first), 40) in blk)
T('it holds the connection lines and the bot line', 'Connections (' in blk and '- Bot: ' in blk)
T('NO other person\'s trade or email is in it, and none of the owner\'s own EA trades', 'GBPJPY' not in blk and 'NZDCHF' not in blk and 'bob@x.com' not in blk and 'OWNERSYM' not in blk and 'OWNERCLS' not in blk)
T('no email, key, token or login number of this person is in it', 'amy@x.com' not in blk and 'sk-SECRET' not in blk and 'Bearer' not in blk and 'token:' not in blk.lower())
userlim.save(A, {'daily_loss': 4}); T('a changed limit shows up in the next snapshot (it is read live, not remembered)', 'Daily loss limit (% of balance): 4' in cs.block(A, False, True, 'http://t'))
bb = cs.block(B, False, True, 'http://t'); T('another person\'s snapshot holds only their own trades', 'GBPJPY' in bb and 'NZDCHF' in bb and 'EURUSD' not in bb and 'USDCAD' not in bb)
T('a person with no trades gets "none", not made-up numbers', 'Open trades: none.' in cs.block('dev-new@x.com', False, True, '') and 'Closed trades: none counted yet.' in cs.block('dev-new@x.com', False, True, ''))
T('fence marks and line breaks in a name are removed (a name can not forge a document fence)', cs._t('a<<<DOC-1>>>\nb') == 'aDOC-1 b' and '<<<' not in blk and '>>>' not in blk)
T('the block is never longer than MAX characters', len(blk) <= cs.MAX)
T('no user at all gives an empty block', cs.block('', False, True, '') == '')
T('the module never reads a key or the environment', 'getenv' not in open(os.path.join(ROOT, 'backend', 'chatsnap.py'), encoding='utf-8').read() and 'environ' not in open(os.path.join(ROOT, 'backend', 'chatsnap.py'), encoding='utf-8').read())

orig = cs._connections
def boom(*a): raise RuntimeError('SECRET-DETAIL-xyz')
cs._connections = boom; buf = io.StringIO()
with contextlib.redirect_stdout(buf): part = cs.block(A, False, True, 'http://t')
cs._connections = orig
T('a part that fails is left out, the other parts stay', 'Connections (' not in part and 'EURUSD' in part and 'Daily loss limit' in part)
T('the failure is printed as part name + error TYPE only, never its message', 'connections' in buf.getvalue() and 'RuntimeError' in buf.getvalue() and 'SECRET-DETAIL' not in buf.getvalue())

sysd = []; msgd = []
def fake(msgs, which=None, system=None): msgd.append(msgs); sysd.append(system); return iter(['Ok.'])
cm.call_stream = fake; st.put('chat_on', '1')
def post(e, t):
    st.x('UPDATE chat_uses SET ts=ts-100'); r = c.post('/api/chat', json={'messages': [{'role': 'user', 'content': t}]}, headers=H(e)); r.get_data(); return r
r = post('amy@x.com', 'How many trades do I have open?')
T('/api/chat answers (200) and the model\'s system text is the rules + guide + Amy\'s snapshot', r.status_code == 200 and sysd and sysd[-1].startswith(cm.SYSTEM) and 'Account snapshot of THIS person' in sysd[-1] and 'EURUSD' in sysd[-1])
T('the snapshot is NOT in the typed messages (only the person\'s own words go there)', msgd[-1] == [{'role': 'user', 'content': 'How many trades do I have open?'}])
r = post('bob@x.com', 'My trades?')
T('Bob\'s request carries Bob\'s snapshot and none of Amy\'s data', 'GBPJPY' in sysd[-1] and 'EURUSD' not in sysd[-1] and 'USDCAD' not in sysd[-1])
r = post('boss@x.com', 'hi'); T('the owner is served too (own scope only)', r.status_code == 200 and 'Account snapshot of THIS person' in sysd[-1] and 'GBPJPY' not in sysd[-1] and 'OWNERSYM' in sysd[-1])
T('the secret key is in no system text and no message', all('sk-SECRET' not in (s or '') for s in sysd) and all('sk-SECRET' not in json.dumps(m) for m in msgd))
T('system_for gives the plain rules text when there is nothing to read', cm.system_for('', False, True) == cm.SYSTEM and cm.SYSTEM in cm.system_for(A, False, True))

ok = sum(1 for _, k in R if k); print('%d/%d passed' % (ok, len(R)))
for f in glob.glob(DB + '*'):
    try: os.remove(f)
    except OSError: pass
sys.exit(0 if ok == len(R) else 1)
