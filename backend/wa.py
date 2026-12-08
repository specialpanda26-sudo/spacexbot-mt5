"""WhatsApp group delivery (PM3). The server never talks to WhatsApp itself. A small BRIDGE program (PM5) runs as the bot's own WhatsApp number (a linked device),
and talks to this file over HTTPS with a secret key (env WA_BRIDGE_KEY). The bridge does three things, nothing else:
  1. tells the server which groups the bot number is in      -> sync_groups()
  2. forwards ".start signals" / ".stop signals" typed in a group BY THE BOT NUMBER ITSELF -> command()
  3. fetches the messages waiting to be sent and says if each one was sent -> claim() / ack()
The owner picks the groups in the admin panel (set_groups) or types the commands in a group; both set the same flag (wa_groups.on_flag).
Rules:
- Signals go only to groups whose flag is ON, only when the master switch wa_on is 1, only for the kinds the owner chose (wa_sources: both / burst / bot, same words as phone mode).
- Same guards as phone mode: the first entry of a group only, never a rejected setup, never one that already ended, never one older than the window. A message that waited more than STALE seconds is not sent (a late signal is worse than none).
- Each (signal, group) is queued once (primary key), at most PER_GROUP_HOUR signals per group per hour. The queue is the LOG: side, market, burst or bot, group, status.
- A claimed message that is not confirmed within CLAIM_TTL seconds goes back to the queue (at most MAX_TRIES times).
- Nothing here places a trade, holds a WhatsApp password or session, or stores a message the bridge reads from a chat (only the command word and the group id).
Data: wa_groups, wa_outbox, and kv wa_on, wa_sources, wa_seen (last time the bridge asked for work)."""
import hmac, os, re, time, threading
from . import store as st, assist, strategy_info as si

KEY_ENV = 'WA_BRIDGE_KEY'
MIN_KEY = 16                 # a shorter key is treated as no key at all (a short secret can be guessed)
CLAIM_TTL = 60               # seconds before a claimed message is offered again
STALE = 10 * 60              # a queued signal older than this is dropped, never sent late
PER_GROUP_HOUR = 20
MAX_TRIES = 3
MAX_GROUPS = 200
ONLINE = 90                  # the bridge counts as online if it asked for work in the last 90 seconds
KEEP = 7 * 86400             # finished rows are kept 7 days (the log)
_JID = re.compile(r'^[0-9A-Za-z._-]{5,60}@g\.us$')
_CTRL = re.compile(r'[\x00-\x1f\x7f]')
CMDS = {'.start signals': 'start', '.stop signals': 'stop'}


def init():
    st.x('CREATE TABLE IF NOT EXISTS wa_groups(jid TEXT PRIMARY KEY,name TEXT,size BIGINT,on_flag INTEGER DEFAULT 0,seen BIGINT,by_cmd BIGINT)')
    st.x('CREATE TABLE IF NOT EXISTS wa_outbox(k TEXT PRIMARY KEY,sid BIGINT,jid TEXT,side TEXT,symbol TEXT,src TEXT,text TEXT,created BIGINT,claimed BIGINT,sent BIGINT,status TEXT,tries INTEGER DEFAULT 0,err TEXT)')


def _key(): return os.getenv(KEY_ENV, '').strip()


def key_set(): return len(_key()) >= MIN_KEY


def key_ok(given):
    """Constant-time check of the bridge's key. No key set on the server = nobody gets in."""
    want = _key()
    return len(want) >= MIN_KEY and bool(given) and hmac.compare_digest(str(given).strip().encode('utf-8'), want.encode('utf-8'))


def master_on(): return st.get('wa_on') == '1'


def sources():
    v = st.get('wa_sources'); return v if v in assist.SOURCES else 'both'


def _clean(s, n): return _CTRL.sub('', str(s or '')).strip()[:n]


def _num(v):
    try: return int(v) if not isinstance(v, bool) and int(v) >= 0 else 0
    except (TypeError, ValueError): return 0


def sync_groups(groups, now=None):
    """The bridge's list of groups the bot number is in. Names and sizes are refreshed, the ON flags are kept, groups the bot left are forgotten.
    An empty or broken list changes nothing (a glitch must not wipe the owner's choices). Returns the number of groups kept."""
    now = int(now or time.time())
    if not isinstance(groups, list) or not groups: return 0
    seen = {}
    for g in groups[:MAX_GROUPS]:
        if isinstance(g, dict) and isinstance(g.get('jid'), str) and _JID.match(g['jid']): seen[g['jid']] = (_clean(g.get('name'), 80), _num(g.get('size')))
    if not seen: return 0
    for jid, (name, size) in seen.items():
        st.x('INSERT INTO wa_groups(jid,name,size,on_flag,seen) VALUES(?,?,?,0,?) ON CONFLICT(jid) DO UPDATE SET name=excluded.name,size=excluded.size,seen=excluded.seen', (jid, name, size, now))
    keep = list(seen)
    st.x('DELETE FROM wa_groups WHERE jid NOT IN (%s)' % ','.join('?' * len(keep)), tuple(keep))
    return len(keep)


def command(jid, cmd, now=None):
    """".start signals" / ".stop signals" typed in a group by the bot number. -> (ok, reply text for the bridge to post). Only group ids are accepted."""
    now = int(now or time.time())
    if not isinstance(jid, str) or not _JID.match(jid) or cmd not in ('start', 'stop'): return False, ''
    st.x('INSERT INTO wa_groups(jid,name,size,on_flag,seen) VALUES(?,?,?,0,?) ON CONFLICT(jid) DO NOTHING', (jid, '', 0, now))
    st.x('UPDATE wa_groups SET on_flag=?, by_cmd=? WHERE jid=?', (1 if cmd == 'start' else 0, now, jid))
    off = '' if master_on() else ' (Signals are switched off by the owner for now, so nothing will arrive until they are switched on.)'
    return True, ('Signals started for this group. Send .stop signals to stop.' if cmd == 'start' else 'Signals stopped for this group. Send .start signals to start again.') + (off if cmd == 'start' else '')


def set_groups(choice):
    """The owner's picks from the admin panel: {jid: True/False}. Unknown groups are ignored. -> how many were changed."""
    n = 0
    if not isinstance(choice, dict): return 0
    for jid, v in choice.items():
        if isinstance(jid, str) and _JID.match(jid) and isinstance(v, bool):
            n += st.x('UPDATE wa_groups SET on_flag=? WHERE jid=? AND on_flag<>?', (1 if v else 0, jid, 1 if v else 0), True)
    return n


def _p(v):
    s = ('%.5f' % float(v)).rstrip('0').rstrip('.'); return s or '0'


def format_signal(sg, is_burst):
    """The message for a group: plain, no lot size (every reader has a different account), no promise."""
    side = 'BUY' if sg['side'] == 'buy' else 'SELL'
    return '\n'.join(['%s %s' % (side, sg['symbol']), 'Entry: %s' % _p(sg['entry']), 'Stop loss: %s' % _p(sg['sl']), 'Take profit: %s' % _p(sg['tp']),
                      'Setup: %s%s' % (si.label(sg['strategy']), ' (burst)' if is_burst else ''), 'Trade at your own risk. Use your own lot size.'])[:700]


def _queue(k, sid, jid, side, symbol, src, text, now):
    return st.x('INSERT INTO wa_outbox(k,sid,jid,side,symbol,src,text,created,status,tries) VALUES(?,?,?,?,?,?,?,?,?,0) ON CONFLICT(k) DO NOTHING', (k, sid, jid, side, symbol, src, text, now, 'pending'), True)


def announce_now(sid, now=None):
    """Queue this signal for every group that is switched on. Returns how many messages were queued."""
    now = int(now or time.time())
    if not master_on(): return 0
    sg = st.q("SELECT id,symbol,side,entry,sl,tp,strategy,status,pnl,created FROM signals WHERE id=? AND COALESCE(uid,'')='' AND status<>'rejected' AND " + assist.LEADER, (sid,), True)
    if not sg or assist.ended(sg) or now > sg['created'] + assist.WINDOW: return 0
    isb = sg['id'] in assist.burst_set([sg['id']])
    if not assist.wanted(isb, sources()): return 0
    text = format_signal(sg, isb); n = 0
    for g in st.q('SELECT jid FROM wa_groups WHERE on_flag=1 ORDER BY jid'):
        recent = st.q("SELECT COUNT(*) c FROM wa_outbox WHERE jid=? AND sid IS NOT NULL AND sid>0 AND created>=?", (g['jid'], now - 3600), True)['c']
        if recent >= PER_GROUP_HOUR: continue
        n += _queue('sig%d|%s' % (sg['id'], g['jid']), sg['id'], g['jid'], sg['side'], sg['symbol'], 'burst' if isb else 'bot', text, now)
    return n


def announce(sid):
    """Background version for the scan: a slow queue write must never delay the EA's sync."""
    def run():
        try: announce_now(sid)
        except Exception as e: print('whatsapp announce failed', type(e).__name__)
    threading.Thread(target=run, daemon=True).start()


def claim(limit=10, now=None):
    """The bridge asks for work. Stale messages are dropped, lost claims are offered again, then up to `limit` messages are handed out. -> [{id, jid, text}]"""
    now = int(now or time.time()); limit = max(1, min(int(limit or 10), 25))
    st.x('UPDATE wa_outbox SET status=? WHERE status IN (?,?) AND created<?', ('expired', 'pending', 'claimed', now - STALE))
    st.x('UPDATE wa_outbox SET status=?, err=? WHERE status=? AND claimed<? AND tries>=?', ('failed', 'not confirmed', 'claimed', now - CLAIM_TTL, MAX_TRIES))
    st.x('UPDATE wa_outbox SET status=? WHERE status=? AND claimed<?', ('pending', 'claimed', now - CLAIM_TTL))
    st.put('wa_seen', now); out = []
    for r in st.q('SELECT k,jid,text,sid FROM wa_outbox WHERE status=? ORDER BY created, k LIMIT ?', ('pending', limit * 3)):
        if len(out) >= limit: break
        if (r['sid'] or 0) > 0 and not st.q('SELECT 1 x FROM wa_groups WHERE jid=? AND on_flag=1', (r['jid'],), True):          # the group was switched off while it waited
            st.x('UPDATE wa_outbox SET status=?, err=? WHERE k=? AND status=?', ('dropped', 'group switched off', r['k'], 'pending')); continue
        if st.x('UPDATE wa_outbox SET status=?, claimed=?, tries=tries+1 WHERE k=? AND status=?', ('claimed', now, r['k'], 'pending'), True): out.append({'id': r['k'], 'jid': r['jid'], 'text': r['text']})
    st.x('DELETE FROM wa_outbox WHERE status NOT IN (?,?) AND created<?', ('pending', 'claimed', now - KEEP))
    return out


def ack(k, ok, err='', now=None):
    """The bridge says a message was sent (or why not). Only a claimed message can be confirmed. -> True if it changed something."""
    now = int(now or time.time())
    if not isinstance(k, str) or not k: return False
    if ok is True: return bool(st.x('UPDATE wa_outbox SET status=?, sent=?, err=NULL WHERE k=? AND status=?', ('sent', now, k, 'claimed'), True))
    return bool(st.x('UPDATE wa_outbox SET status=?, err=? WHERE k=? AND status=?', ('failed', _clean(err, 120) or 'not sent', k, 'claimed'), True))


def test(jid, now=None):
    """A test message to one group (the owner pressed Test). At most one every 20 seconds per group. -> (ok, plain words)"""
    now = int(now or time.time())
    if not isinstance(jid, str) or not st.q('SELECT 1 x FROM wa_groups WHERE jid=?', (jid,), True): return False, 'Unknown group.'
    if st.q("SELECT 1 x FROM wa_outbox WHERE jid=? AND sid=0 AND created>=?", (jid, now - 20), True): return False, 'A test was just sent. Wait a few seconds.'
    _queue('test%d|%s' % (now, jid), 0, jid, '', '', 'test', 'Test message from your signal bot. If you can read this, group delivery works.', now)
    return True, 'Test queued. It arrives within a few seconds if the bridge is online.'


def status(now=None, log=30):
    """Everything the admin card shows."""
    now = int(now or time.time())
    try: seen = int(float(st.get('wa_seen') or 0))
    except (TypeError, ValueError): seen = 0
    groups = [{'jid': g['jid'], 'name': g['name'] or g['jid'].split('@')[0], 'size': g['size'] or 0, 'on': bool(g['on_flag'])} for g in st.q('SELECT jid,name,size,on_flag FROM wa_groups ORDER BY on_flag DESC, name, jid')]
    names = {g['jid']: g['name'] for g in groups}
    rows = [{'t': r['created'], 'side': r['side'], 'symbol': r['symbol'], 'src': r['src'], 'group': names.get(r['jid']) or r['jid'].split('@')[0], 'status': r['status'], 'err': r['err'] or ''}
            for r in st.q('SELECT created,side,symbol,src,jid,status,err FROM wa_outbox ORDER BY created DESC, k DESC LIMIT ?', (max(1, min(int(log), 100)),))]
    cnt = {r['status']: r['c'] for r in st.q('SELECT status, COUNT(*) c FROM wa_outbox WHERE created>=? GROUP BY status', (now - 86400,))}
    return {'key_set': key_set(), 'key_short': bool(_key()) and not key_set(), 'online': bool(seen) and now - seen <= ONLINE, 'seen': seen, 'on': master_on(), 'sources': sources(), 'groups': groups, 'log': rows, 'last_24h': cnt}
