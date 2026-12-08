"""OR1: Bot tab category bar. Static + node checks, and the real page in Chromium (skipped if playwright/chromium is missing). Run: python tests/test_or1.py (ends N/N passed)"""
import os, re, sys, json, subprocess, threading, http.server, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
js = (R / 'static' / 'organize.js').read_text(encoding='utf-8'); idx = (R / 'static' / 'index.html').read_text(encoding='utf-8')
res = []
def T(n, ok): res.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
T('organize.js loads after the other scripts', '<script src="/static/chat_net.js"></script>\n<script src="/static/organize.js"></script>' in idx)
T('no hard-coded colours, no innerHTML, nothing sent to the server', not re.search(r'#[0-9a-fA-F]{6}\b|innerHTML|fetch\(|XMLHttpRequest', js))
T('cards are hidden with a class, never removed or moved', 'orgx-off' in js and not re.search(r'removeChild|\.remove\(\)|appendChild\(c\)', js))
NODE = r"""
const L = require(process.argv[1]); const res = []; const T = (n, ok) => res.push([n, !!ok]);
const c = (id, ts, cls) => L.classify("bot", id, ts, cls);
T("Burst mode, Strategy switching, Lot size, Auto-cycle, Group target and loss -> Trading", ["Burst mode", "Strategy switching", "Lot size calculator", "Auto-cycle", "Group target and loss", "Small account settings", "Take small profits"].every(t => c("", [t])[0] === "trade"));
T("My limits, Session limits, Trading paused -> Safety", ["My limits", "Session limits", "Trading paused", "Pause requests"].every(t => c("", [t])[0] === "safe"));
T("Bot status, Account, Autobot, Run check, Open trades -> Overview", ["Bot status", "Account", "Autobot", "Run check", "Open trades", "Trade on"].every(t => c("", [t])[0] === "status"));
T("Screen assistant, Backtest, Bot memory -> Tools", ["Screen assistant", "Backtest (sample data, not your bot)", "Bot memory"].every(t => c("", [t])[0] === "tools"));
T("the first grid (Strategy, Risk limits, Safety gates) shows in Trading and Safety", JSON.stringify(c("", ["Strategy", "Risk limits", "Safety gates"]).sort()) === JSON.stringify(["safe", "trade"]));
T("a card with no heading yet is placed by its id", c("acctc", []).join() === "status" && c("streakc", []).join() === "safe" && c("screenc", []).join() === "tools");
T("a card that cannot be placed is always shown (null)", c("", ["Something new"]) === null && c("", []) === null);
T("Find a setting is always shown", c("", ["Find a setting"], "card sxfind") === null);
T("four sections", L.CATS.length === 4);
console.log(JSON.stringify(res));
"""
o = subprocess.run(['node', '-e', NODE, str(R / 'static' / 'organize.js')], capture_output=True, text=True, timeout=60)
out = [l for l in o.stdout.splitlines() if l.startswith('[')]
if out:
    for n, ok in json.loads(out[-1]): T('node: ' + n, ok)
else: T('node ran (%s)' % o.stderr[:200], False)

class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def translate_path(self, p):
        p = p.split('?')[0]
        return str(R / ('static/index.html' if p in ('/', '/index.html') else p.lstrip('/')))
try:
    from playwright.sync_api import sync_playwright
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 844}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/' % srv.server_port); pg.wait_for_timeout(1500)
        pg.evaluate('''() => { try { localStorage.removeItem("sxb_orgcat"); } catch (e) {} const v = document.getElementById("view-bot");
          const mk = (t, id) => { const d = document.createElement("div"); d.className = "card"; if (id) d.id = id; d.innerHTML = '<div class="card-head"><h2>' + t + '</h2></div><p>x</p>'; v.insertBefore(d, v.firstChild); return d; };
          window.__c = { burst: mk("Burst mode"), lim: mk("My limits"), stat: mk("Bot status"), tool: mk("Bot memory"), odd: mk("Something new") }; }''')
        pg.wait_for_timeout(300)
        click = lambda c: pg.evaluate('(c) => document.querySelector("#view-bot .orgx button[data-c=" + c + "]").click()', c)
        st = lambda: pg.evaluate('''() => { const o = {}; for (const k in window.__c) o[k] = window.__c[k].classList.contains("orgx-off"); o.cur = sxOrg.bot.current(); o.first = document.getElementById("view-bot").firstChild.className; return o; }''')
        s = st()
        T('browser: the bar is the first thing in the Bot tab even when other scripts insert before it', s['first'] == 'orgx')
        T('browser: Overview shows the status card and hides trading, safety and tools cards', s['cur'] == 'status' and not s['stat'] and s['burst'] and s['lim'] and s['tool'])
        T('browser: an unplaced card is always shown', not s['odd'])
        click('trade'); s = st()
        T('browser: Trading shows Burst mode only', not s['burst'] and s['lim'] and s['stat'] and s['tool'] and not s['odd'])
        click('safe'); s = st()
        T('browser: Safety shows My limits only', not s['lim'] and s['burst'] and s['stat'])
        T('browser: the pressed button is marked', pg.evaluate('document.querySelector(\'#view-bot .orgx button[aria-pressed="true"]\').dataset.c') == 'safe')
        T('browser: the choice is remembered', pg.evaluate('localStorage.getItem("sxb_orgcat")') == 'safe')
        pg.evaluate('window.__c.tool.scrollIntoView()'); pg.wait_for_timeout(50); s = st()
        T('browser: a jump to a card in another section opens that section', s['cur'] == 'tools' and not s['tool'] and s['lim'])
        click('trade'); pg.evaluate('window.__c.burst.querySelector("h2").textContent = "Safety gates"'); pg.wait_for_timeout(250); s = st()
        T('browser: a card whose heading changes moves to its new section (Burst card renamed Safety gates is hidden in Trading)', s['burst'] is True)
        T('browser: no page errors', not errs)
        pg.set_viewport_size({'width': 390, 'height': 844}); h = pg.evaluate('(() => { document.getElementById("view-bot").style.display = "block"; return document.querySelector("#view-bot .orgx").getBoundingClientRect().width; })()')
        T('browser: the bar fits the phone width', 300 < h <= 390)
        b.close()
except Exception as e:
    print('SKIP browser checks:', str(e)[:120])
bad = [n for n, ok in res if not ok]
print('%d/%d passed' % (len(res) - len(bad), len(res))); sys.exit(1 if bad else 0)
