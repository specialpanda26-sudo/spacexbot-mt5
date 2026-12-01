"""CH8 section 1: saved chats per person (backend/chatsave.py + the /api/chat/saved routes).
Run: python tests/test_ch8.py (ends N/N passed)"""
import os, sys, time, glob, json, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_ch8_test.db')
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD')
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend.app import app
from backend import store as st, chatsave as cs, accounts, alerts
try: alerts.stop()
except Exception: pass
c = app.test_client(); H = lambda e: {'Authorization': 'Bearer dev:' + e}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for e in ('amy@x.com', 'bob@x.com', 'boss@x.com'): c.get('/api/me', headers=H(e))
A, B, BOSS = 'dev-amy@x.com', 'dev-bob@x.com', 'dev-boss@x.com'
rd = lambda p: open(os.path.join(ROOT, *p), encoding='utf-8').read()
M = lambda *a: [{'role': r, 'content': t} for r, t in zip(['user', 'assistant'] * 50, a)]

# ---- save, list, get ----
code, out = cs.save(A, '', M('How is my risk set?', 'It is 1 percent per trade.'))
T('a chat is saved and gets an id and a title from the first question', code == 200 and out['id'] and out['title'] == 'How is my risk set?')
cid = out['id']
T('the list shows the title and the message count, no message text', cs.listing(A) == [{'id': cid, 'title': 'How is my risk set?', 'upd': cs.listing(A)[0]['upd'], 'n': 2}] and 'percent' not in json.dumps(cs.listing(A)))
T('get returns the messages as they were saved', cs.get(A, cid)['messages'] == M('How is my risk set?', 'It is 1 percent per trade.'))
code, out2 = cs.save(A, cid, M('How is my risk set?', 'It is 1 percent per trade.', 'And my daily limit?', 'It is 2.'))
T('saving again with the same id updates that chat (still one chat, four messages)', out2['id'] == cid and len(cs.listing(A)) == 1 and len(cs.get(A, cid)['messages']) == 4)

# ---- only my own ----
T('another person can not read my chat', cs.get(B, cid) is None and cs.listing(B) == [])
T('another person can not delete my chat', cs.delete(B, cid) == 0 and cs.get(A, cid) is not None)
code, ob = cs.save(B, cid, M('Hello from Bob'))
T('saving with somebody else\'s id makes a new chat for the sender and leaves mine alone', code == 200 and ob['id'] != cid and len(cs.get(A, cid)['messages']) == 4 and cs.get(B, ob['id'])['messages'][0]['content'] == 'Hello from Bob')

# ---- what is stored ----
code, oa = cs.save(A, '', [{'role': 'user', 'content': 'Look at this', 'images': [{'data': 'AAAA'}], 'docs': [{'text': 'SECRET DOC'}], 'pdfs': ['x']}, {'role': 'assistant', 'content': 'ok', 'system': 'SNAPSHOT'}])
raw = st.q('SELECT body FROM chat_saved WHERE uid=? AND cid=?', (A, oa['id']), True)['body']
T('only role and content are kept: no pictures, documents, PDFs or other fields', json.loads(raw) == [{'role': 'user', 'content': 'Look at this'}, {'role': 'assistant', 'content': 'ok'}] and 'SECRET' not in raw)
cs.delete(A, oa['id'])
bad = [None, [], 'x', [{'role': 'system', 'content': 'x'}], [{'role': 'user', 'content': 5}], [{'role': 'assistant', 'content': 'only the bot'}], [{'role': 'user', 'content': '   '}], ['x']]
T('empty, junk, wrong roles, non-text and chats with no question are refused', all(cs.save(A, '', b)[0] == 400 for b in bad))
code, ol = cs.save(A, '', [{'role': 'user', 'content': 'x' * 9000}]); T('one message is cut at the limit', len(cs.get(A, ol['id'])['messages'][0]['content']) == cs.MAX_CHARS)
cs.delete(A, ol['id'])
code, om = cs.save(A, '', [{'role': ('user' if i % 2 == 0 else 'assistant'), 'content': 'm%d' % i} for i in range(60)])
got = cs.get(A, om['id'])['messages']; T('only the newest messages are kept (40 of 60)', len(got) == cs.MAX_MSGS and got[-1]['content'] == 'm59' and got[0]['content'] == 'm20')
cs.delete(A, om['id'])
code, _ = cs.save(A, '', [{'role': 'user', 'content': 'y' * 4000}] * 16)
T('a chat above the total limit is refused, not cut silently', code == 400)
T('a long title is shortened', cs.title_of([{'role': 'user', 'content': 'word ' * 30}]).endswith('...') and len(cs.title_of([{'role': 'user', 'content': 'word ' * 30}])) <= cs.TITLE + 3)

# ---- the cap, the expiry, clear ----
base = int(time.time()) - 5000
for i in range(14):
    cs.save(BOSS, '', M('chat number %d' % i))
    st.x('UPDATE chat_saved SET upd=? WHERE uid=? AND title=?', (base + i, BOSS, 'chat number %d' % i))
L = cs.listing(BOSS)
T('a person keeps at most 10 chats and the newest ones stay', len(L) == cs.MAX_CHATS == 10 and L[0]['title'] == 'chat number 13' and all(int(x['title'].split()[-1]) >= 4 for x in L))
for i in range(12): st.x('UPDATE chat_saved SET upd=? WHERE uid=?  AND title=?', (int(time.time()), BOSS, 'chat number %d' % (13 - i % 10)))
code, nw = cs.save(BOSS, '', M('brand new one'))
T('a chat saved in the same second as ten others is never the one pushed out', code == 200 and cs.get(BOSS, nw['id']) is not None and len(cs.listing(BOSS)) == 10)
st.x('UPDATE chat_saved SET upd=? WHERE uid=? AND cid=?', (int(time.time()) - 31 * 86400, A, cid))
T('a chat not touched for 30 days is gone', cs.get(A, cid) is None and all(x['id'] != cid for x in cs.listing(A)))
cs.save(A, '', M('one')); cs.save(A, '', M('two')); cs.save(B, '', M('bob keeps this'))
n = cs.clear(A)
T('Clear removes every chat of that person and nobody else\'s', n >= 2 and cs.listing(A) == [] and len(cs.listing(B)) >= 1)

# ---- the routes ----
T('the routes need a signed-in person', c.get('/api/chat/saved').status_code == 401 and c.post('/api/chat/saved', json={'messages': M('x')}).status_code == 401 and c.delete('/api/chat/saved').status_code == 401)
r = c.post('/api/chat/saved', headers=H('amy@x.com'), json={'messages': M('Why no trade today?', 'Because of the news lock.')}); j = r.get_json()
T('POST saves and returns the id', r.status_code == 200 and j['id'] and j['title'] == 'Why no trade today?')
r = c.get('/api/chat/saved', headers=H('amy@x.com')); T('GET lists my chats', r.status_code == 200 and [x['id'] for x in r.get_json()['chats']] == [j['id']])
r = c.get('/api/chat/saved/' + j['id'], headers=H('amy@x.com')); T('GET one returns its messages', r.status_code == 200 and r.get_json()['messages'][1]['content'] == 'Because of the news lock.')
r = c.get('/api/chat/saved/' + j['id'], headers=H('bob@x.com')); T('another person gets a plain not found', r.status_code == 404)
r = c.get('/api/chat/saved/' + j['id'], headers=H('boss@x.com')); T('even the owner can not read it through this route', r.status_code == 404)
r = c.post('/api/chat/saved', headers=H('amy@x.com'), json={'messages': 'x'}); T('a bad body is a 400 with plain words', r.status_code == 400 and r.get_json()['error'])
r = c.get('/api/chat/saved/..%2F..%2Fetc', headers=H('amy@x.com')); T('a strange id is just not found', r.status_code in (404,))
r = c.delete('/api/chat/saved/' + j['id'], headers=H('bob@x.com')); T('Bob can not delete it', r.get_json()['removed'] == 0 and cs.get(A, j['id']) is not None)
r = c.delete('/api/chat/saved/' + j['id'], headers=H('amy@x.com')); T('Amy can delete one chat', r.get_json()['removed'] == 1 and cs.get(A, j['id']) is None)
c.post('/api/chat/saved', headers=H('amy@x.com'), json={'messages': M('a')}); c.post('/api/chat/saved', headers=H('amy@x.com'), json={'messages': M('b')})
st.put('chat_on', '0'); r = c.delete('/api/chat/saved', headers=H('amy@x.com'))
T('the Clear route works even when the chat is switched off, and removes only hers', r.status_code == 200 and r.get_json()['removed'] == 2 and cs.listing(A) == [] and len(cs.listing(B)) >= 1)
r = c.post('/api/chat/saved', headers=H('amy@x.com'), data='{"messages":"' + 'x' * 400000 + '"}', content_type='application/json'); T('a huge body is refused', r.status_code == 413)

# ---- other places ----
cs.save(B, '', M('erase me'))
accounts.erase(B)
T('deleting the account deletes the saved chats', cs.listing(B) == [])
src = rd(('backend', 'chatsave.py')); app_src = rd(('backend', 'app.py'))
T('chatsave prints nothing', 'print(' not in src)
T('every saved-chat route reads the person from the sign-in (u[\'uid\']), never from the request', len(re.findall(r"chatsave\.\w+\(u\['uid'\]", app_src)) == 5 and "chatsave.save(u['uid']" in app_src)
st.x('DELETE FROM chat_saved')
from backend import chatmodel as cm
os.environ['ANTHROPIC_API_KEY'] = 'sk-x'; st.put('chat_on', '1')
cm.prepare(A, True, {'messages': [{'role': 'user', 'content': 'typed words that must not be saved by /api/chat'}]})
T('the /api/chat route itself still saves no words (only the new routes do)', st.q('SELECT COUNT(*) n FROM chat_saved', (), True)['n'] == 0)

for f in glob.glob(DB + '*'): os.remove(f)
p = sum(1 for _, ok in R if ok); print('%d/%d passed' % (p, len(R))); sys.exit(0 if p == len(R) else 1)
