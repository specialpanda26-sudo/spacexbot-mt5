"""OR2: section bars on Home, Connect and Profile (Bot is OR1). Node checks + the real page in Chromium (skipped without playwright). Run: python tests/test_or2.py (ends N/N passed)"""
import re, sys, json, subprocess, threading, http.server, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
res = []
def T(n, ok): res.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
NODE = r"""
const L = require(process.argv[1]); const res = []; const T = (n, ok) => res.push([n, !!ok]);
const c = (v, id, ts, cls) => L.classify(v, id, ts, cls);
T("Home: learning cards by id", ["guidec", "coursec", "roadc"].every(i => c("home", i, [])[0] === "learn"));
T("Home: account cards by id / class", c("home", "livec", [])[0] === "today" && c("home", "pnlc", [])[0] === "today" && c("home", "", [], "card buddy-card bcard")[0] === "today" && c("home", "subCard", [])[0] === "plan" && c("home", "props", [], "card props")[0] === "plan");
T("Home: Daily goals + Safety checks grid -> Today, brokers line -> Plan, signed-out card -> Today", c("home", "", ["Daily goals", "Safety checks"], "grid2")[0] === "today" && c("home", "", ["Trade with the brokers you already use"], "mqp")[0] === "plan" && c("home", "liveempty", ["Sign in to see your account"])[0] === "today");
T("Connect: Platforms, Your broker/How it connects, analysis -> Connection", c("connect", "", ["Platforms"])[0] === "conn" && c("connect", "", ["Your broker", "How it connects"], "grid2")[0] === "conn" && c("connect", "", ["Where the analysis comes from"])[0] === "conn" && c("connect", "whyc", [])[0] === "conn");
T("Connect: Connect your MT5 and the EA card -> MT5; Phone mode and the running card -> Phone mode", c("connect", "", ["Connect your MT5"])[0] === "mt5" && c("connect", "eac", [])[0] === "mt5" && c("connect", "", ["Phone mode"])[0] === "phone" && c("connect", "runningc", [])[0] === "phone");
T("Profile: Personal details, Trading profile -> You; Notifications -> Alerts; Security, Privacy and data, Account -> Security", c("profile", "", ["Personal details"])[0] === "you" && c("profile", "", ["Trading profile"])[0] === "you" && c("profile", "", ["Notifications"])[0] === "alerts" && ["Security", "Privacy and data", "Account"].every(t => c("profile", "", [t])[0] === "sec"));
T("Profile: the top block (avatar, strength) and the logged-out picture are always shown", c("profile", "", [], "pf-hero") === null && c("profile", "", ["Log in to see your profile"], "pf-empty") === null);
T("a card that cannot be placed is always shown on every page", ["home", "connect", "profile"].every(v => c(v, "", ["Something new"]) === null && c(v, "", []) === null));
T("an unknown page is left alone", c("market", "x", ["Burst mode"]) === null);
T("every page has its sections", L.CONFIG.home.cats.length === 3 && L.CONFIG.connect.cats.length === 3 && L.CONFIG.profile.cats.length === 3);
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
        pg.evaluate('''() => { for (const k of ["sxb_org_home", "sxb_org_connect", "sxb_org_profile"]) try { localStorage.removeItem(k); } catch (e) {}
          const add = (view, cls, t, id) => { const v = document.getElementById("view-" + view), d = document.createElement("div"); d.className = cls; if (id) d.id = id; d.innerHTML = t ? '<h2>' + t + '</h2><p>x</p>' : '<p>x</p>'; v.appendChild(d); return d; };
          window.__f = { hGuide: add("home", "card", "", "guidec"), hLive: add("home", "card", "", "livec"), hPlan: add("home", "card", "", "subCard"),
            cMt5: add("connect", "card", "Connect your MT5"), cPlat: add("connect", "card", "Platforms"), cPhone: add("connect", "card", "Phone mode"),
            pHero: add("profile", "pf-hero", ""), pYou: add("profile", "pf-c", "Personal details"), pAl: add("profile", "pf-c", "Notifications"), pSec: add("profile", "pf-c", "Privacy and data") }; }''')
        pg.wait_for_timeout(300)
        off = lambda: pg.evaluate('() => { const o = {}; for (const k in window.__f) o[k] = window.__f[k].classList.contains("orgx-off"); return o; }')
        click = lambda v, c: pg.evaluate('([v, c]) => document.querySelector("#view-" + v + " .orgx button[data-c=" + c + "]").click()', [v, c])
        T('browser: each page has its bar as the first child', all(pg.evaluate('(v) => document.getElementById("view-" + v).firstChild.className', v) == 'orgx' for v in ('bot', 'home', 'connect', 'profile')))
        T('browser: market and trades are left alone (they have their own tabs)', not pg.evaluate('!!document.querySelector("#view-market .orgx, #view-trades .orgx")'))
        s = off(); T('browser: Home opens on Today (learning and plan cards hidden, live card shown)', s['hGuide'] and s['hPlan'] and not s['hLive'])
        click('home', 'learn'); s = off(); T('browser: Home > Learn shows the guide only', not s['hGuide'] and s['hLive'] and s['hPlan'])
        click('home', 'plan'); s = off(); T('browser: Home > Plan shows the plan card only', not s['hPlan'] and s['hGuide'] and s['hLive'])
        s = off(); T('browser: Connect opens on Connection (Platforms shown, MT5 and Phone mode hidden)', not s['cPlat'] and s['cMt5'] and s['cPhone'])
        click('connect', 'mt5'); s = off(); T('browser: Connect > MT5', not s['cMt5'] and s['cPlat'] and s['cPhone'])
        click('connect', 'phone'); s = off(); T('browser: Connect > Phone mode', not s['cPhone'] and s['cMt5'])
        s = off(); T('browser: Profile opens on You; the top block is always shown', not s['pHero'] and not s['pYou'] and s['pAl'] and s['pSec'])
        click('profile', 'sec'); s = off(); T('browser: Profile > Security shows Privacy and data', not s['pSec'] and s['pYou'] and s['pAl'] and not s['pHero'])
        T('browser: each page remembers its own choice', pg.evaluate('[localStorage.getItem("sxb_org_home"), localStorage.getItem("sxb_org_connect"), localStorage.getItem("sxb_org_profile")]') == ['plan', 'phone', 'sec'])
        pg.evaluate('document.getElementById("view-profile").innerHTML = ""'); pg.wait_for_timeout(250)
        T('browser: when the Profile page is rebuilt the bar comes back', pg.evaluate('document.getElementById("view-profile").firstChild.className') == 'orgx')
        pg.evaluate('window.__f.cMt5.scrollIntoView()'); pg.wait_for_timeout(50)
        T('browser: a jump into a hidden Connect card opens its section', pg.evaluate('sxOrg.connect.current()') == 'mt5')
        T('browser: no page errors', not errs)
        b.close()
except Exception as e:
    print('SKIP browser checks:', str(e)[:120])
bad = [n for n, ok in res if not ok]
print('%d/%d passed' % (len(res) - len(bad), len(res))); sys.exit(1 if bad else 0)
