"""static/desktop_bridge.js (the page hands the new key to the Windows app) in real node with a fake page. Run: python tests/test_deskbridge.py"""
import os, sys, subprocess, shutil, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
JS = os.path.join(ROOT, 'static', 'desktop_bridge.js'); R = []
def T(name):
    def deco(f):
        try: f(); R.append((name, True, ''))
        except Exception as e: R.append((name, False, repr(e)[:300]))
        return f
    return deco
NODE = shutil.which('node')
HARNESS = r'''
const fs = require("fs"), src = fs.readFileSync(process.argv[2], "utf8"), mode = process.argv[3];
const calls = [], toasts = [], styles = [];
const origin = "https://x.onrender.com";
const respond = (ok, body) => Promise.resolve({ ok, clone() { return this; }, json() { return Promise.resolve(body); } });
let fetchLog = [];
const win = { location: { origin }, addEventListener(n, f) { win["on_" + n] = f; }, sxToast: t => toasts.push(t),
  fetch: (u, o) => { fetchLog.push([u, (o && o.method) || "GET"]); if (String(u).indexOf("/api/link/key") >= 0) return respond(mode !== "fail", { key: "sxb_KEYKEYKEYKEYKEYKEYKEY12" }); return respond(true, {}); } };
if (mode !== "browser") win.pywebview = { api: { save_key: (u, k) => { calls.push(["save", u, k]); return Promise.resolve({ ok: true }); }, clear_key: () => { calls.push(["clear"]); return Promise.resolve({ ok: true }); } } };
const doc = { head: { appendChild(s) { styles.push(s.textContent); } }, createElement() { return { textContent: "" }; } };
const origFetch = win.fetch;
new Function("window", "document", "location", src)(win, doc, win.location);
(async () => {
  if (mode === "late") { delete win.pywebview; }
  await win.fetch("/api/link/key", { method: "POST", body: "{}" });
  await win.fetch("/api/link", { method: "DELETE" });
  await win.fetch("/api/me");
  await new Promise(r => setTimeout(r, 20));
  console.log(JSON.stringify({ calls, toasts, styles, wrapped: win.fetch !== origFetch, fetchLog: fetchLog.length }));
})();
'''
def run(mode):
    h = os.path.join(tempfile.mkdtemp(), 'h.js'); open(h, 'w').write(HARNESS)
    o = subprocess.run([NODE, h, JS, mode], capture_output=True, text=True, timeout=30); assert o.returncode == 0, o.stderr[:300]
    import json; return json.loads(o.stdout.strip().splitlines()[-1])

@T('node is available')
def _(): assert NODE

@T('making a key in the app hands address + key to the Windows app, once')
def _():
    j = run('app'); assert j['calls'][0] == ['save', 'https://x.onrender.com', 'sxb_KEYKEYKEYKEYKEYKEYKEY12'] and sum(1 for c in j['calls'] if c[0] == 'save') == 1, j

@T('removing the link tells the Windows app to forget the key')
def _():
    assert ['clear'] in run('app')['calls']

@T('other requests pass through untouched and the page still gets its answers')
def _():
    j = run('app'); assert j['fetchLog'] == 3

@T('a failed key request hands nothing over')
def _():
    j = run('fail'); assert not [c for c in j['calls'] if c[0] == 'save'], j

@T('the page tells the person it worked, and hides the Download-for-Windows card')
def _():
    j = run('app'); assert any('desktop app' in t.lower() for t in j['toasts']) and any('#winapp' in s and 'none' in s for s in j['styles']), j

@T('in a normal browser nothing is wrapped and nothing is handed over')
def _():
    j = run('browser'); assert j['wrapped'] is False and j['calls'] == [] and j['styles'] == [], j

@T('the page loads the script, and the file never mentions the key in logs')
def _():
    h = open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read(); assert h.count('/static/desktop_bridge.js') == 1
    assert 'console.' not in open(JS, encoding='utf-8').read()

w = max(len(n) for n, _, _ in R)
for n, ok, err in R: print(('PASS ' if ok else 'FAIL ') + n.ljust(w), '' if ok else ' <- ' + err)
bad = [n for n, ok, _ in R if not ok]; print(f'\n{len(R) - len(bad)}/{len(R)} passed'); sys.exit(1 if bad else 0)
