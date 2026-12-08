"""WK1: recount the open trades. The Home number counts every signal recorded as 'open'. A record whose trade no longer exists (a lost close
message, an order that never reached the broker) keeps counting and also blocks new trades. This marks such records 'expired' (never deletes them):
 - waiting (pending / sent) for more than 5 minutes: it never opened.
 - open with NO broker ticket for more than 5 minutes: no broker holds it, so it cannot be a real trade.
 - MT5 records the EA no longer reports: risk.ghost_clean (only while the EA is online, as before).
Records WITH a broker ticket are never touched here: the Deriv round checks them against Deriv (the route starts one right after this).
Then the account snapshot's stale 'open' number is set to what is really recorded (only when the EA is not live; seen is not changed)."""
import time, json
from . import store as st, risk

GRACE = 300

def _sc(uid, admin): return ('' if admin else (uid or ''), uid or '')

def _n_open(sc): return (st.q("SELECT COUNT(*) n FROM signals WHERE status='open' AND COALESCE(uid,'') IN (?,?)", sc, True) or {}).get('n') or 0

def _fix_snapshot(u, now):
    try:
        a = st.acct(u)
        if not a or risk._ea_open(a, now) is not None: return          # no snapshot, or a live MT5 EA reports its own number: leave it
        n = st.q("SELECT COUNT(*) n FROM signals WHERE status='open' AND COALESCE(uid,'')=?", (u,), True)['n']
        if str(a.get('open')) == str(n): return
        a = dict(a); a['open'] = n; s = json.dumps(a)
        if u:
            if not st.x('UPDATE links SET acct=? WHERE uid=?', (s, u), True): st.put('acct:' + u, s)
        else: st.put('acct', s)
    except Exception as e: print('recount snapshot not fixed', str(e)[:80])

def run(uid='', admin=False, now=None):
    now = int(now or time.time()); sc = _sc(uid, admin); old = now - GRACE; before = _n_open(sc)
    waiting = st.x("UPDATE signals SET status='expired',closed=?,note='recount: never opened' WHERE status IN('pending','sent') AND created<? AND COALESCE(uid,'') IN (?,?)", (now, old) + sc, True) or 0
    noticket = st.x("UPDATE signals SET status='expired',closed=?,note='recount: no broker ticket' WHERE status='open' AND (ticket IS NULL OR ticket='') AND created<? AND COALESCE(uid,'') IN (?,?)", (now, old) + sc, True) or 0
    ghost = 0
    for u in sorted(set(sc)):
        try: ghost += risk.ghost_clean(u, None, now) or 0
        except Exception as e: print('recount ghost clean failed', str(e)[:80])
    for u in sorted(set(sc)): _fix_snapshot(u, now)
    after = _n_open(sc)
    return {'ok': True, 'before': before, 'after': after, 'cleaned': int(waiting) + int(noticket) + int(ghost), 'never_opened': int(waiting), 'no_ticket': int(noticket), 'mt5_ghosts': int(ghost), 'with_ticket': after}
