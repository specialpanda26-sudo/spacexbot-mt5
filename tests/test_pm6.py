"""PM6: phone mode and WhatsApp groups TOGETHER (each has its own tests in test_pm1..test_pm5). One signal, two audiences with different choices.
Run: python tests/test_pm6.py (ends N/N passed)."""
import os, sys, time, glob, re, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_pm6_test.db')
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD', WA_BRIDGE_KEY='together-test-key-123456')
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend.app import app
from backend import store as st, assist, wa, push
c = app.test_client(); H = lambda e: {'Authorization': 'Bearer dev:' + e}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for e in ('amy@x.com', 'bob@x.com', 'boss@x.com'): c.get('/api/me', headers=H(e))
A, B = 'dev-amy@x.com', 'dev-bob@x.com'; NOW = int(time.time())
for u in (A, B): st.x('UPDATE users SET plan_until=? WHERE uid=?', (NOW + 86400, u))
assist.save(A, True, 1000, 1.0); assist.save(B, True, 1000, 1.0)
G1, G2 = '120363000000000001@g.us', '120363000000000002@g.us'
wa.sync_groups([{'jid': G1, 'name': 'Gold', 'size': 10}, {'jid': G2, 'name': 'Forex', 'size': 20}], NOW); wa.set_groups({G1: True})
SENT = []; push.configured = lambda: True; push.send = lambda uid, kind, body, title, key, img=None: (SENT.append(uid) or (True, None))
SQL = 'INSERT INTO signals(symbol,side,entry,sl,tp,risk_pct,strategy,score,status,created,uid,grp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)'
def sig(kind=None, n=3, side='buy'):
    first = st.x(SQL, ('XAUUSD', side, 2300.5, 2295.0, 2310.0, 0.2, 'ma_bounce', 2, 'pending', NOW - 10, None, None)); st.x('UPDATE signals SET grp=? WHERE id=?', (first, first))
    for _ in range(n - 1): st.x(SQL, ('XAUUSD', side, 2300.5, 2295.0, 2310.0, 0.2, 'ma_bounce', 2, 'pending', NOW - 10, None, first))
    if kind: st.put('bg:%d' % first, json.dumps({'k': kind, 'n': n, 't': NOW}))
    return first
def both(sid): SENT.clear(); w = wa.announce_now(sid, NOW); p = assist.announce_now(sid, NOW); return p, w
st.put('wa_on', '1')
st.put('phone_sources', 'both'); st.put('wa_sources', 'both'); sb, sn = sig('quick'), sig()
T('Everything for both: a burst and a normal signal reach the phone-mode people AND the ticked group', both(sb) == (2, 1) and both(sn) == (2, 1))
st.put('phone_sources', 'bot'); st.put('wa_sources', 'burst'); sb, sn = sig('big'), sig()
T('phone mode = Bot only, WhatsApp = Burst only: the burst goes to WhatsApp only, the normal one to phone mode only', both(sb) == (0, 1) and both(sn) == (2, 0))
st.put('phone_sources', 'burst'); st.put('wa_sources', 'bot'); sb, sn = sig('quick'), sig()
T('...and the other way round', both(sb) == (2, 0) and both(sn) == (0, 1))
st.put('phone_sources', 'both'); st.put('wa_sources', 'both'); s1 = sig(n=5)
p, w = both(s1)
T('a group of 5 entries is ONE push per person and ONE message per group', p == 2 and w == 1 and assist.announce_now(s1 + 2, NOW) == 0 and wa.announce_now(s1 + 2, NOW) == 0)
st.x("UPDATE signals SET status='closed', pnl=3 WHERE id=?", (s1,))
T('a signal that already ended is sent to nobody, in either place', assist.announce_now(s1, NOW) == 0 and wa.announce_now(s1, NOW) == 0 and [x['state'] for x in assist.feed(A, NOW) if x['id'] == s1] == ['ended'])
st.put('wa_on', '0'); s2 = sig()
T('the WhatsApp master switch only stops WhatsApp (phone mode keeps working)', both(s2) == (2, 0))
st.put('wa_on', '1'); wa.set_groups({G1: False}); s3 = sig()
T('with no group ticked WhatsApp sends nothing (phone mode keeps working)', both(s3) == (2, 0))
wa.set_groups({G1: True})
import backend.brokers as bk
bk.set_bot(A, 'Deriv', True); s4 = sig()
T('a phone-mode person who started a bot is left out of phone mode only; WhatsApp is unaffected', both(s4) == (1, 1) and A not in SENT)
bk.set_bot(A, 'Deriv', False)
r = c.post('/api/admin/settings', json={'phone_sources': 'burst'}, headers=H('boss@x.com')); r2 = c.post('/api/admin/wa', json={'sources': 'bot'}, headers=H('boss@x.com'))
T('the two admin cards change two different settings (neither touches the other)', r.status_code == 200 and r2.status_code == 200 and assist.sources() == 'burst' and wa.sources() == 'bot')
ap = open(os.path.join(ROOT, 'backend', 'app.py'), encoding='utf-8').read()
T('both announcers are called from both places a signal is created', ap.count('assist.announce(sid); wa.announce(sid)') == 1 and ap.count('assist.announce(ids[0]); wa.announce(ids[0])') == 1)
rd = lambda *p: open(os.path.join(ROOT, *p), encoding='utf-8').read()
T('the docs tell the owner how it fits, the key length, and what is not done', all(x in rd('docs', 'HANDOFF.md') for x in ('HOW PM1 TO PM5 FIT TOGETHER', 'at least 16 characters', 'KNOWN GAPS AND IDEAS FOR LATER', 'PM6 DONE')) and 'WhatsApp groups and phone mode (owner)' in rd('README.md'))
T('every PM test file exists and the README lists them', all(os.path.exists(os.path.join(HERE, 'test_pm%d.py' % i)) for i in range(1, 7)) and all(('test_pm%d.py' % i) in rd('README.md') for i in range(1, 7)))
for f in glob.glob(DB + '*'):
    try: os.remove(f)
    except OSError: pass
p_ = sum(1 for _, ok in R if ok); print('%d/%d passed' % (p_, len(R))); sys.exit(0 if p_ == len(R) else 1)
