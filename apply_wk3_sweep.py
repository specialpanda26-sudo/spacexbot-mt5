import sys
def sub(path, old, new):
    s = open(path, encoding='utf-8').read()
    if new in s: print('already done:', path, old[:40].strip()); return
    if old not in s: sys.exit('NOT FOUND in %s: %s' % (path, old[:70]))
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, 1)); print('patched', path)
D = 'backend/deriv.py'
sub(D, "def _track(sess, uid, acct):",
'''def _sweep(sess, uid):
    """WK3: clean trade records that do not exist, by itself, every round. Returns how many records it cleaned.
    1. 'open' with no broker ticket for more than 5 minutes: no broker holds it.
    2. 'open' Deriv trade older than 15 minutes that Deriv's own open-trades list (portfolio) does not contain. Only when Deriv answered with a real list.
    Records are marked 'expired', never deleted. Trades Deriv still holds are never touched."""
    now = int(time.time()); n = 0
    n += st.x("UPDATE signals SET status='expired',closed=?,note='no broker ticket (cleaned)' WHERE status='open' AND (ticket IS NULL OR ticket='') AND created<? AND COALESCE(uid,'') IN ('',?)", (now, now - 300, uid), True) or 0
    r = sess.ask({'portfolio': 1}); p = r.get('portfolio') if isinstance(r, dict) else None
    cs = p.get('contracts') if isinstance(p, dict) else None
    if isinstance(cs, list):
        held = {str(c.get('contract_id')) for c in cs if isinstance(c, dict)}
        for x in st.q("SELECT id,ticket FROM signals WHERE uid=? AND status='open' AND ticket IS NOT NULL AND ticket<>'' AND broker='Deriv' AND created<?", (uid, now - 900)):
            if str(x['ticket']) not in held and st.x("UPDATE signals SET status='expired',closed=?,note='not in Deriv portfolio (cleaned)' WHERE id=? AND status='open'", (now, x['id']), True): n += 1
    if n: print('[deriv] cleaned trade records that do not exist:', n, uid)
    return n

def _track(sess, uid, acct):''')
sub(D, "    try: from . import openlive; openlive.save(uid, live)",
'''    try:
        if _sweep(sess, uid): done = True          # WK3
    except ConnectionError: raise
    except Exception as e: print('[deriv] sweep failed', repr(e)[:80])
    try: from . import openlive; openlive.save(uid, live)''')
