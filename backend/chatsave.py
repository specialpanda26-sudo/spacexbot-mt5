"""CH8 (section 1, server): saved chats per person.
A person's chats are kept so they can come back to them, and they can delete them. Rules:
- Only the person's OWN chats, found by uid. Nobody else (not even the owner) can read or change another person's chat through these routes.
- Only the typed words and the answers: never an attachment, never a document, never a picture, never the account snapshot, never a key.
- At most MAX_CHATS chats per person (a new one pushes the oldest out), MAX_MSGS messages in one chat, MAX_CHARS per message, MAX_TOTAL in one chat.
- A chat not touched for KEEP_DAYS days is deleted. Clear deletes every chat of that person at once. Deleting the account deletes them too (accounts.erase).
- The text is saved only by this module (the /api/chat route still stores nothing but a count). Nothing here prints a person's words: only the error TYPE.
Page side (static/chat_save.js) comes in section 2."""
import json, re, time, secrets
from . import store as st

MAX_CHATS = 10
MAX_MSGS = 40
MAX_CHARS = 4000
MAX_TOTAL = 60000
KEEP_DAYS = 30
TITLE = 40
_ID = re.compile(r'^[A-Za-z0-9_-]{6,24}$')


def init():
    st.x('CREATE TABLE IF NOT EXISTS chat_saved(uid TEXT,cid TEXT,title TEXT,body TEXT,upd BIGINT,PRIMARY KEY(uid,cid))')


def clean(msgs):
    """The page's messages -> (list of {role, content}, '') or (None, plain words). Roles are user or assistant, text only, cut to the limits."""
    if not isinstance(msgs, list) or not msgs: return None, 'There is nothing to save.'
    out = []
    for m in msgs[-MAX_MSGS:]:
        if not isinstance(m, dict) or m.get('role') not in ('user', 'assistant') or not isinstance(m.get('content'), str): return None, 'That chat was not understood.'
        t = m['content'].strip()[:MAX_CHARS]
        if t: out.append({'role': m['role'], 'content': t})
    if not any(m['role'] == 'user' for m in out): return None, 'There is nothing to save.'
    if sum(len(m['content']) for m in out) > MAX_TOTAL: return None, 'This chat is too long to save.'
    return out, ''


def title_of(msgs):
    t = next((m['content'] for m in msgs if m['role'] == 'user'), '')
    t = re.sub(r'\s+', ' ', t).strip()
    return (t[:TITLE].rstrip() + '...') if len(t) > TITLE else (t or 'Chat')


def _purge(uid):
    st.x('DELETE FROM chat_saved WHERE uid=? AND upd<?', (uid, int(time.time()) - KEEP_DAYS * 86400))


def save(uid, cid, msgs):
    """Save (or update) one chat of this person -> (200, {'id', 'title'}) or (400, {'error'}). cid empty or not theirs = a new chat. The oldest chats beyond MAX_CHATS are removed."""
    out, why = clean(msgs)
    if why: return 400, {'error': why}
    cid = str(cid or '')
    mine = bool(_ID.match(cid)) and st.q('SELECT 1 x FROM chat_saved WHERE uid=? AND cid=?', (uid, cid), True)
    if not mine: cid = secrets.token_urlsafe(9)
    title = title_of(out); now = int(time.time())
    st.x('INSERT INTO chat_saved(uid,cid,title,body,upd) VALUES(?,?,?,?,?) ON CONFLICT(uid,cid) DO UPDATE SET title=excluded.title, body=excluded.body, upd=excluded.upd',
         (uid, cid, title, json.dumps(out), now))
    _purge(uid)
    rows = st.q('SELECT cid FROM chat_saved WHERE uid=? ORDER BY upd DESC, cid', (uid,))
    for r in [r for r in rows if r['cid'] != cid][MAX_CHATS - 1:]: st.x('DELETE FROM chat_saved WHERE uid=? AND cid=?', (uid, r['cid']))          # the chat just saved is never the one pushed out
    return 200, {'id': cid, 'title': title}


def listing(uid):
    """This person's chats, newest first: [{id, title, upd, n}]. No message text here, only the title."""
    _purge(uid)
    out = []
    for r in st.q('SELECT cid,title,body,upd FROM chat_saved WHERE uid=? ORDER BY upd DESC, cid LIMIT ?', (uid, MAX_CHATS)):
        try: n = len(json.loads(r['body']))
        except ValueError: n = 0
        out.append({'id': r['cid'], 'title': r['title'], 'upd': int(r['upd']), 'n': n})
    return out


def get(uid, cid):
    """One chat of this person -> {'id', 'title', 'messages'} or None (not found, not theirs, or too old)."""
    cid = str(cid or '')
    if not _ID.match(cid): return None
    _purge(uid)
    r = st.q('SELECT cid,title,body FROM chat_saved WHERE uid=? AND cid=?', (uid, cid), True)
    if not r: return None
    try: msgs = json.loads(r['body'])
    except ValueError: return None
    return {'id': r['cid'], 'title': r['title'], 'messages': msgs}


def delete(uid, cid):
    cid = str(cid or '')
    if not _ID.match(cid): return 0
    return st.x('DELETE FROM chat_saved WHERE uid=? AND cid=?', (uid, cid), True) or 0


def clear(uid):
    """Delete every saved chat of this person -> how many were removed."""
    return st.x('DELETE FROM chat_saved WHERE uid=?', (uid,), True) or 0
