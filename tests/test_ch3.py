"""CH3: /api/chat streaming, paid only, daily cap, chat model client, page streaming (needs node). Run: python tests/test_ch3.py (ends N/N passed)"""
import os, sys, time, glob, json, subprocess, io, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, '_ch3_test.db')
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, BASE_URL='http://t', SYMBOLS='XAUUSD', CHAT_DAILY_CAP='3', ANTHROPIC_API_KEY='sk-SECRET-KEY-123')
os.environ.pop('VISION_PROVIDER', None)
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend.app import app
from backend import store as st, chatmodel as cm, visionmodel as vm, alerts
try: alerts.stop()
except Exception: pass
c = app.test_client(); H = lambda e: {'Authorization': 'Bearer dev:' + e}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
for e in ('amy@x.com', 'bob@x.com', 'cat@x.com', 'boss@x.com'): c.get('/api/me', headers=H(e))
A, B, CAT, BOSS = 'dev-amy@x.com', 'dev-bob@x.com', 'dev-cat@x.com', 'dev-boss@x.com'
for u in (A, B): st.x('UPDATE users SET plan_until=? WHERE uid=?', (int(time.time()) + 86400 * 30, u))
seen = []
def fake(pieces):
    def f(msgs, which=None, system=None): seen.append(msgs); return iter(pieces)
    return f
cm.call_stream = fake(['Hello ', 'there.'])
def post(e, msgs, **k):
    r = c.post('/api/chat', json={'messages': msgs}, headers=H(e), **k); r.get_data(); return r          # read the whole stream so the request closes cleanly
def free(u): st.x('UPDATE chat_uses SET ts=ts-100 WHERE uid=?', (u,))          # skip the short gap between two messages
U = lambda t: [{'role': 'user', 'content': t}]
def events(r): return [json.loads(l[5:]) for l in r.get_data(as_text=True).split('\n') if l.startswith('data:')]

r = c.post('/api/chat', json={'messages': U('hi')}); T('signed out is refused (401)', r.status_code == 401)
st.put('chat_on', '1'); r = post('cat@x.com', U('hi')); T('a person without a plan is allowed (chat is for everyone) and the message is counted', r.status_code == 200 and cm.used(CAT) == 1)
st.put('chat_on', '0'); r = post('amy@x.com', U('hi')); T('switched off: 503 in plain words, nothing counted', r.status_code == 503 and 'off' in r.get_json()['error'] and cm.used(A) == 0)
st.put('chat_on', '1')
key = os.environ.pop('ANTHROPIC_API_KEY'); r = post('amy@x.com', U('hi'))
T('no key on the server: 503, nothing counted, no key text', r.status_code == 503 and cm.used(A) == 0 and 'sk-' not in r.get_data(as_text=True)); os.environ['ANTHROPIC_API_KEY'] = key

r = post('amy@x.com', U('What is risk?'))
ev = events(r)
T('a paid person gets a stream: event-stream type, pieces, then done', r.status_code == 200 and r.mimetype == 'text/event-stream' and ''.join(e.get('t', '') for e in ev) == 'Hello there.' and ev[-1] == {'done': True})
T('the stream is not cached or buffered by a proxy', 'no-cache' in r.headers.get('Cache-Control', '') and r.headers.get('X-Accel-Buffering') == 'no')
T('the model got only the typed conversation (no system text in it)', seen[-1] == [{'role': 'user', 'content': 'What is risk?'}])
T('the message was counted once', cm.used(A) == 1)
r = post('amy@x.com', U('again')); T('two messages inside the gap: the second is 429 and not counted', r.status_code == 429 and 'moment' in r.get_json()['error'] and cm.used(A) == 1)
free(A); r = post('amy@x.com', [{'role': 'user', 'content': 'a'}, {'role': 'assistant', 'content': 'b'}, {'role': 'user', 'content': 'c'}]); T('after the gap it goes through, history is passed on in order', r.status_code == 200 and [m['content'] for m in seen[-1]] == ['a', 'b', 'c'])
free(A); post('amy@x.com', U('3rd')); free(A); r = post('amy@x.com', U('4th'))
T('the daily cap (3) stops the 4th message with the number in the words', r.status_code == 429 and '3' in r.get_json()['error'] and cm.used(A) == 3)
free(B); r = post('bob@x.com', U('hi')); T('the cap is per person: another person is not affected', r.status_code == 200)
r = post('boss@x.com', U('hi')); T('the owner needs no plan', r.status_code == 200)
r = c.get('/api/chat/status', headers=H('amy@x.com')); j = r.get_json()
T('status shows on, allowed, used, cap and never a key', j['on'] is True and j['allowed'] is True and j['used'] == 3 and j['cap'] == 3 and 'sk-' not in json.dumps(j))
T('status for an unpaid person says allowed true', c.get('/api/chat/status', headers=H('cat@x.com')).get_json()['allowed'] is True)

# checks on the conversation itself
def bad(m): return cm.clean(m)[0] is None
T('not a list / empty / unknown role / non-text content are refused', bad(None) and bad([]) and bad([{'role': 'system', 'content': 'x'}]) and bad([{'role': 'user', 'content': 5}]) and bad(['x']))
T('the last message must be the person\'s', bad([{'role': 'user', 'content': 'a'}, {'role': 'assistant', 'content': 'b'}]))
T('a conversation starting with the assistant drops that first turn', cm.clean([{'role': 'assistant', 'content': 'x'}, {'role': 'user', 'content': 'q'}])[0] == [{'role': 'user', 'content': 'q'}])
T('two user messages in a row are joined so the roles alternate', cm.clean([{'role': 'user', 'content': 'a'}, {'role': 'user', 'content': 'b'}])[0] == [{'role': 'user', 'content': 'a\nb'}])
T('one long message is cut at MAX_CHARS', len(cm.clean(U('x' * (cm.MAX_CHARS + 500)))[0][0]['content']) == cm.MAX_CHARS)
many = [{'role': 'user' if i % 2 == 0 else 'assistant', 'content': 'm%d' % i} for i in range(61)]
T('only the newest MAX_TURNS messages are kept', len(cm.clean(many)[0]) <= cm.MAX_TURNS and cm.clean(many)[0][-1]['content'] == 'm60')
big = [{'role': 'user' if i % 2 == 0 else 'assistant', 'content': 'y' * cm.MAX_CHARS} for i in range(19)]
T('a chat over MAX_TOTAL characters asks for a New chat', cm.clean(big)[0] is None and 'New chat' in cm.clean(big)[1])
free(B); r = c.post('/api/chat', json={'messages': U('z' * 200_000)}, headers=H('bob@x.com')); T('an oversized request body is refused (413) before anything else', r.status_code == 413)
r = c.post('/api/chat', data='not json', headers=H('bob@x.com'), content_type='application/json'); T('a body that is not JSON is a plain 400, not a crash', r.status_code == 400)

# errors in the stream and what is kept
MARK = 'MARKER-HELLO-42'; free(B)
def boom(msgs, which=None, system=None):
    yield 'partial '
    raise vm.ModelError('The chat rejected its key (401). The owner must check the key on the server.')
cm.call_stream = boom; r = post('bob@x.com', U(MARK)); ev = events(r)
T('an error after some words: the words, then an error event, then done', ev[0] == {'t': 'partial '} and 'error' in ev[1] and ev[-1] == {'done': True})
def boom2(msgs, which=None, system=None): raise RuntimeError('trouble with ' + msgs[-1]['content'] + ' sk-SECRET-KEY-123')
cm.call_stream = boom2; free(B); buf = io.StringIO()
with contextlib.redirect_stdout(buf): r = post('bob@x.com', U(MARK))
body = r.get_data(as_text=True)
T('an unexpected error shows plain words only: no key, no typed text, in the reply or the log', 'problem' in body and 'sk-SECRET' not in body and MARK not in body and MARK not in buf.getvalue() and 'sk-SECRET' not in buf.getvalue())
cols = [x[1] for x in __import__('sqlite3').connect(DB).execute('PRAGMA table_info(chat_uses)').fetchall()]
raw = b''.join(open(f, 'rb').read() for f in glob.glob(DB + '*'))
T('only (uid, ts) is stored: the typed words are in no table', cols == ['uid', 'ts'] and MARK.encode() not in raw)

# the model client: fake network
class Resp:
    def __init__(self, code, lines): self.status_code = code; self._l = lines; self.closed = False; self.encoding = None
    def iter_lines(self, decode_unicode=False): return iter(self._l)
    def close(self): self.closed = True
calls = []
def netfake(code, lines):
    def post_(url, json=None, headers=None, timeout=None, stream=None): calls.append((url, json, headers, stream)); return Resp(code, lines)
    return post_
real_post = cm.requests.post
ANT = ['event: message_start', 'data: {"type":"message_start"}', '', 'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Hi"}}',
       'data: {"type":"content_block_delta","delta":{"type":"input_json_delta","partial_json":"x"}}', 'data: garbage', 'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":" you"}}', 'data: {"type":"message_stop"}']
cm.requests.post = netfake(200, ANT); out = list(cm.stream([{'role': 'user', 'content': 'q'}], 'anthropic')); u, b, h, s = calls[-1]
T('anthropic: text pieces only, other events and garbage skipped', out == ['Hi', ' you'])
T('anthropic: streaming on, system text sent, key in the header, fixed address', s is True and b['stream'] is True and b['system'] == cm.SYSTEM and h['x-api-key'] == 'sk-SECRET-KEY-123' and u == vm.PROVIDERS['anthropic']['url'] and b['messages'] == [{'role': 'user', 'content': 'q'}] and b['max_tokens'] == cm.MAX_TOKENS)
os.environ['XAI_API_KEY'] = 'xai-KEY'
OAI = ['data: {"choices":[{"delta":{"role":"assistant"}}]}', 'data: {"choices":[{"delta":{"content":"Ha"}}]}', 'data: {"choices":[{"delta":{"content":"llo"}}]}', 'data: [DONE]', 'data: {"choices":[{"delta":{"content":"NEVER"}}]}']
cm.requests.post = netfake(200, OAI); out = list(cm.stream([{'role': 'user', 'content': 'q'}], 'grok')); u, b, h, s = calls[-1]
T('openai style: pieces until [DONE], nothing after it', out == ['Ha', 'llo'])
T('openai style: system text is the first message, bearer key, /chat/completions', b['messages'][0] == {'role': 'system', 'content': cm.SYSTEM} and h['Authorization'] == 'Bearer xai-KEY' and u.endswith('/chat/completions'))
for code in (401, 403, 429, 500):
    cm.requests.post = netfake(code, []); 
    try: list(cm.stream(U('q'), 'anthropic')); msg = ''
    except vm.ModelError as e: msg = str(e)
    T('HTTP %d becomes plain words with no key in them' % code, msg and 'sk-SECRET' not in msg)
def netdown(*a, **k): raise cm.requests.RequestException('down sk-SECRET-KEY-123')
cm.requests.post = netdown
try: list(cm.stream(U('q'), 'anthropic')); msg = ''
except vm.ModelError as e: msg = str(e)
T('a network failure is plain words, never the library text', msg and 'sk-SECRET' not in msg and 'down' not in msg)
os.environ['OPENAI_API_KEY'] = 'k'; os.environ['OPENAI_BASE_URL'] = 'http://insecure.example'; cm.requests.post = netfake(200, OAI)
try: list(cm.stream(U('q'), 'custom')); msg = ''
except vm.ModelError as e: msg = str(e)
T('a custom service must be https', 'https' in msg)
cm.requests.post = real_post

# the switch and the files
r = c.post('/api/admin/settings', json={'chat_on': '2'}, headers=H('boss@x.com')); T('chat_on accepts only 0 or 1', r.status_code == 400)
r = c.post('/api/admin/settings', json={'chat_on': '0'}, headers=H('boss@x.com')); T('the owner can switch it off', r.status_code == 200 and not cm.on())
T('the chat is off by default', st.DEFAULTS['chat_on'] == '0')
src = open(os.path.join(ROOT, 'backend', 'chatmodel.py'), encoding='utf-8').read()
vsrc = open(os.path.join(ROOT, 'backend', 'visionmodel.py'), encoding='utf-8').read()
T('visionmodel.py is untouched by the chat (no chat code, ask() still image only)', 'chatmodel' not in vsrc and 'stream' not in vsrc and 'def ask(jpeg_b64, prompt, which=None)' in vsrc)
T('the chat module reads keys only through visionmodel and never prints them', 'getenv(vm.PROVIDERS' in src and all('type(e).__name__' in l for l in src.split(chr(10)) if 'print(' in l))          # CH5: every print shows an error TYPE only
js = open(os.path.join(ROOT, 'static', 'chat_net.js'), encoding='utf-8').read(); chat = open(os.path.join(ROOT, 'static', 'chat.js'), encoding='utf-8').read(); idx = open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read()
T('chat_net.js loads after chat_attach.js', '<script src="/static/chat_attach.js"></script><script src="/static/chat_net.js"></script>' in idx)
T('chat_net.js never uses innerHTML or browser storage and keeps no token', not any(w in js for w in ('innerHTML', 'localStorage', 'sessionStorage', 'document.write')))
T('chat.js grows one bubble with textContent and the tab is open to everyone', 'live.querySelector(".cx-t").textContent += piece' in chat and 'var OPEN = true;' in chat)
T('New chat clears the conversation kept by chat_net.js', 'window.sxChat.onReset()' in chat and 'sxChat.onReset = function' in js)

H_ = r"""
const A = require(process.argv[1]); const res = []; const T = (n, ok) => res.push([n, !!ok]);
const p = A.parseSSE('data: {"t":"a"}\n\ndata: {"t":"b"}\n\ndata: {"t":"par');
T("two whole events are read, the half one waits", p.events.length === 2 && p.events[0].t === "a" && p.rest === 'data: {"t":"par');
T("garbage and non-objects are skipped", A.parseSSE('data: nope\n\ndata: [1]\n\ndata: 5\n\n').events.length === 0);
const enc = new TextEncoder();
function mkRes(chunks, ok, status, json) {
  let i = 0; return { ok: ok !== false, status: status || 200, json: () => Promise.resolve(json || {}), text: () => Promise.resolve(chunks.join("")),
    body: { getReader: () => ({ read: () => Promise.resolve(i < chunks.length ? { done: false, value: enc.encode(chunks[i++]) } : { done: true }) }) } };
}
const calls = []; let next;
global.window = { SXA: { token: () => Promise.resolve("TOK") } };
global.fetch = (u, o) => { calls.push([u, o]); return Promise.resolve(next); };
const ev = o => "data: " + JSON.stringify(o) + "\n\n";
(async () => {
  A.reset(); next = mkRes([ev({ t: "Hel" }).slice(0, 9), ev({ t: "Hel" }).slice(9) + ev({ t: "lo" }), ev({ done: true })]);
  const got = []; const ans = await A.reply("  hi  ", [], x => got.push(x));
  T("pieces split across network chunks are rebuilt and streamed in order", got.join("|") === "Hel|lo" && ans === "Hello");
  const [u, o] = calls[0]; const sent = JSON.parse(o.body);
  T("it posts to /api/chat with the token and only the typed messages", u === "/api/chat" && o.method === "POST" && o.headers.Authorization === "Bearer TOK" && sent.messages.length === 1 && sent.messages[0].content === "hi" && Object.keys(sent).join() === "messages");
  T("the finished answer joins the conversation", JSON.stringify(A.history()) === JSON.stringify([{ role: "user", content: "hi" }, { role: "assistant", content: "Hello" }]));
  next = mkRes([ev({ t: "ok" }) + ev({ done: true })]); await A.reply("second", [], null);
  T("the second message carries the first turn with it", JSON.parse(calls[1][1].body).messages.length === 3);
  next = mkRes([], false, 402, { error: "The chat is for paid plans." }); let msg = ""; const n = A.history().length;
  try { await A.reply("x", [], null); } catch (e) { msg = e.message; }
  T("a refusal throws the server's plain words and the conversation is unchanged", msg === "The chat is for paid plans." && A.history().length === n);
  next = mkRes([], false, 401, null); msg = ""; try { await A.reply("x"); } catch (e) { msg = e.message; }
  T("a 401 without words still says something useful", /Sign in/.test(msg));
  next = mkRes([ev({ error: "The chat did not answer (500). Try again in a moment." }) + ev({ done: true })]); msg = "";
  try { await A.reply("x"); } catch (e) { msg = e.message; }
  T("an error with no words throws that error", /did not answer/.test(msg));
  next = mkRes([ev({ t: "half" }) + ev({ error: "The chat stopped." }) + ev({ done: true })]); const g2 = []; const n2 = A.history().length;
  const a2 = await A.reply("y", [], x => g2.push(x));
  T("an error after some words keeps the words and appends the error", a2 === "half" && g2.join("") === "half\n\nThe chat stopped." && A.history().length === n2 + 2);
  const nb = mkRes([ev({ t: "no" }) + ev({ t: "reader" }) + ev({ done: true })]); nb.body = null; next = nb; const g3 = [];
  T("no streaming reader: the whole text still works", (await A.reply("z", [], x => g3.push(x))) === "noreader" && g3.join("") === "noreader");
  const c0 = calls.length; next = mkRes([ev({ t: "seen" }) + ev({ done: true })]); const em = await A.reply("   ", [{ kind: "text", name: "a.txt", text: "hello" }], null);
  T("only an attachment: CH6 sends it as a question (this was a plain note in CH3)", calls.length === c0 + 1 && em === "seen");
  next = mkRes([]); const em2 = await A.reply("   ", [], null);
  T("nothing typed and nothing attached: no request, a plain note", calls.length === c0 + 1 && /Type your question/.test(em2));
  next = mkRes([ev({ done: true })]); msg = ""; try { await A.reply("q"); } catch (e) { msg = e.message; }
  T("an empty stream throws a plain line", /no answer/.test(msg));
  A.reset(); for (let i = 0; i < 15; i++) { next = mkRes([ev({ t: "a" + i }) + ev({ done: true })]); await A.reply("q" + i); }
  T("the conversation kept in the page never grows past 20 messages", A.history().length === A.MAXH && A.history()[A.history().length - 1].content === "a14");
  A.reset(); T("reset empties it", A.history().length === 0);
  res.forEach(r => console.log((r[1] ? "PASS " : "FAIL ") + r[0])); console.log(res.filter(r => r[1]).length + "/" + res.length + " node");
  process.exit(res.every(r => r[1]) ? 0 : 1);
})();
"""
p = subprocess.run(['node', '-e', H_, os.path.join(ROOT, 'static', 'chat_net.js')], capture_output=True, text=True)
print(p.stdout.strip()); 
if p.stderr.strip(): print(p.stderr.strip()[-600:])
for l in p.stdout.splitlines():
    if l.startswith('PASS ') or l.startswith('FAIL '): R.append((l[5:], l.startswith('PASS ')))
T('node ran the page code to the end', p.returncode == 0 and '/' in p.stdout.splitlines()[-1] if p.stdout.strip() else False)
for f in glob.glob(DB + '*'): os.remove(f)
bad = [n for n, ok in R if not ok]
print('%d/%d passed' % (len(R) - len(bad), len(R))); sys.exit(1 if bad else 0)
