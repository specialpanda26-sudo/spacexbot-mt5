"""MK3: every signed-in person picks the markets their MT5 bot trades (tick Bitcoin / Ethereum, leave gold unticked = no gold orders).
Run from the repo root: python apply_mk3_user_markets.py   (safe to run twice; stops with a clear message if an anchor is missing)"""
import io
def rd(p): return io.open(p, encoding='utf-8').read()
def wr(p, s): io.open(p, 'w', encoding='utf-8', newline='\n').write(s)
def swap(p, pairs, mark='MK3'):
    s = rd(p)
    if mark in s: print(p, 'already patched, skipping'); return
    for old, new in pairs:
        assert s.count(old) == 1, '%s: anchor found %d times: %s' % (p, s.count(old), old[:60])
        s = s.replace(old, new)
    wr(p, s); print(p, 'patched')

swap('backend/mt5_markets.py', [("def view(uid=''): return check(uid)\n", '''def view(uid=''):
    """MK3: the check plus the market list the page ticks from."""
    from . import markets, risk
    r = check(uid); r['catalog'] = [{'sym': s, 'name': n, 'kind': k} for s, n, k in markets.CATALOG]; r['weekend_now'] = risk.weekend_shut()
    return r


def set_list(uid, syms):
    """MK3: the person ticks the markets the MT5 bot may trade; the list is REPLACED. Gold left unticked = no gold orders. Raises ValueError in plain words."""
    if not isinstance(syms, list): raise ValueError('Send the markets as a list')
    out = []
    for x in syms:
        x = str(x or '').strip().upper()
        if not x: continue
        if not OK.match(x): raise ValueError('"%s" is not a market name' % x[:20])
        if x not in out: out.append(x)
    if not out: raise ValueError('Pick at least one market, or choose "every market"')
    if len(out) > MAX: raise ValueError('At most %d markets' % MAX)
    rep = _reported(uid); plan = _plan_lot(uid)
    for sym in out:
        if rep and sym not in rep: raise ValueError("The EA is not sending %s, so the bot would trade nothing there. Add it to the EA's Symbols input first." % sym)
        if plan and sym in rep and plan + 1e-9 < rep[sym]['vol_min']:
            raise ValueError('Broker minimum lot for %s is %g, above your plan lot %g, so every trade there would be refused.' % (sym, rep[sym]['vol_min'], plan))
    return _put(uid, out)
''')])

swap('backend/risk.py', [
 ("def crypto_open():\n", '''def _picked(uid, sym=None):
    """MK3: the markets this person ticked for the MT5 bot (empty = no choice made)."""
    try:
        from . import mt5_markets
        return [x for x in mt5_markets.get(uid) if sym is None or x == str(sym).strip().upper()]
    except Exception: return []

def crypto_open(uid=None):
'''),
 ("    return st.get('crypto_weekend') != '0' and any(is_crypto(x) for x in (st.get('symbols') or '').split(','))\n",
  "    if st.get('crypto_weekend') == '0': return False\n    if any(is_crypto(x) for x in (st.get('symbols') or '').split(',')): return True\n    return uid is not None and any(is_crypto(x) for x in _picked(uid))          # MK3: a coin the person ticked keeps the bot looking at weekends\n"),
 ("def weekday_skip(sym, now=None):\n", "def weekday_skip(sym, now=None, uid=None):\n"),
 ("and st.get('btc_mode') == 'weekend' and not weekend_shut(now)\n", "and st.get('btc_mode') == 'weekend' and not weekend_shut(now) and not (uid is not None and _picked(uid, sym))          # MK3: a coin the person ticked trades on weekdays too\n"),
 ("and not crypto_open() and not weekend_ok(): return False, 'weekend/Friday-night risk'", "and not crypto_open(uid) and not weekend_ok(): return False, 'weekend/Friday-night risk'"),
])

swap('backend/app.py', [
 ("if ok and risk.crypto_open() and risk.weekend_skip(sym): ok, why", "if ok and risk.crypto_open(uid) and risk.weekend_skip(sym): ok, why"),
 ("if ok and risk.weekday_skip(sym): return", "if ok and risk.weekday_skip(sym, uid=uid): return"),
 ("if not ok or (risk.crypto_open() and risk.weekend_skip(sym)): return\n    if risk.weekday_skip(sym): return", "if not ok or (risk.crypto_open(uid) and risk.weekend_skip(sym)): return\n    if risk.weekday_skip(sym, uid=uid): return"),
 ("bz = {s: v for s, v in list(bz.items())[:12] if s in ok}", "ok |= set(mt5_markets.get(who)); bz = {s: v for s, v in list(bz.items())[:12] if s in ok or s.upper() in ok}          # MK3: a market the person ticked is accepted too"),
 ("    try: mt5_markets.switch(sc, j.get('to', ''), j.get('mode', 'only'))\n", "    try:\n        if isinstance(j.get('markets'), list): mt5_markets.set_list(sc, j['markets'])          # MK3: the ticked list\n        else: mt5_markets.switch(sc, j.get('to', ''), j.get('mode', 'only'))\n"),
])

swap('static/index.html', [('<script src="/static/prefs_ui.js"></script>', '<script src="/static/prefs_ui.js"></script><script src="/static/markets_ui.js"></script>')], 'markets_ui.js')

# the older wiring tests count exact source text; they now look for the uid versions
swap('tests/test_btc1.py', [("APP.count('if ok and risk.weekday_skip(sym): return')", "APP.count('if ok and risk.weekday_skip(sym, uid=uid): return')"),
                            ("APP.count('    if risk.weekday_skip(sym): return')", "APP.count('    if risk.weekday_skip(sym, uid=uid): return')")], 'weekday_skip(sym, uid=uid)')
swap('tests/test_wknd9.py', [("APP.count(\"if ok and risk.crypto_open() and risk.weekend_skip(sym): ok, why", "APP.count(\"if ok and risk.crypto_open(uid) and risk.weekend_skip(sym): ok, why"),
                             ("APP.count('if not ok or (risk.crypto_open() and risk.weekend_skip(sym)): return')", "APP.count('if not ok or (risk.crypto_open(uid) and risk.weekend_skip(sym)): return')")], 'crypto_open(uid) and risk.weekend_skip')

JS = r'''/* MK3: "Markets I trade" card (Bot tab). Anyone signed in ticks the markets their MT5 bot trades. Uses GET/POST /api/markets. */
(function () {
  "use strict";
  if (!window.SXA) return;
  var vb = document.getElementById("view-bot"); if (!vb) return;
  function me() { try { return SXA.user(); } catch (e) { return null; } }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  var C = document.createElement("div"); C.className = "card"; C.id = "mktc"; C.hidden = true;
  var after = document.getElementById("botstatec"); vb.insertBefore(C, after ? after.nextSibling : vb.firstChild);
  var S = null, PICK = {}, ALL = true, DIRTY = false, BUSY = false, MSG = "", SIG = "", LH = "";
  var COIN = /^(BTC|ETH|LTC|XRP|SOL|BNB|DOGE|ADA|BCH)USD/;
  function take(j) { S = j; ALL = !!j.all; PICK = {}; (j.chosen || []).forEach(function (x) { PICK[x] = 1; }); DIRTY = false; }
  function rows() {
    var seen = {}, out = [], sent = {}; (S.markets || []).forEach(function (m) { sent[m.sym] = m; });
    (S.catalog || []).forEach(function (c) { seen[c.sym] = 1; out.push({ sym: c.sym, name: c.name }); });
    Object.keys(sent).concat(Object.keys(PICK)).forEach(function (s) { if (!seen[s]) { seen[s] = 1; out.push({ sym: s, name: "" }); } });
    return out.map(function (r) { r.m = sent[r.sym]; return r; });
  }
  function html() {
    var h = '<div class="card-head"><h2>Markets I trade</h2>' + (S ? '<span class="chip info">' + (ALL ? "All" : Object.keys(PICK).length + " picked") + "</span>" : "") + "</div>";
    if (!S) return h + '<p class="note">' + esc(MSG || "Loading...") + "</p>";
    h += '<p class="note">Tick the markets your bot may trade. A market you leave unticked (gold, for example) gets no new orders. Trades already open are never touched. The same names must be in the Symbols input of your EA.</p>';
    h += '<label class="note" style="display:flex;gap:8px;align-items:center;font-weight:800"><input type="checkbox" data-all="1"' + (ALL ? " checked" : "") + '> Every market my EA sends</label>';
    if (!ALL) {
      h += '<div style="display:flex;flex-direction:column;gap:6px;margin:8px 0">' + rows().map(function (r) {
        var bad = S.ea_known && r.m && !r.m.sent_by_ea || (S.ea_known && !r.m);
        return '<label class="note" style="display:flex;gap:8px;align-items:center"><input type="checkbox" data-m="' + esc(r.sym) + '"' + (PICK[r.sym] ? " checked" : "") + "> <b>" + esc(r.sym) + "</b> " + esc(r.name) + (bad ? ' <span class="chip watch">EA not sending</span>' : "") + "</label>";
      }).join("") + "</div>";
      var keys = Object.keys(PICK);
      if (S.weekend_now && keys.length && !keys.some(function (k) { return COIN.test(k); })) h += '<p class="note">It is the weekend: gold and forex rest. Tick Bitcoin or Ethereum to trade now.</p>';
    }
    if (MSG) h += '<p class="note" style="color:var(--bad)">' + esc(MSG) + "</p>";
    return h + '<div class="jrow"><button type="button" class="btn primary" data-save="1"' + (BUSY || !DIRTY ? " disabled" : "") + ">Save my markets</button></div>";
  }
  function paint() {
    var u = me(), on = !!(u && u.verified); C.hidden = !on; C.style.display = on ? "" : "none";
    if (!on) { if (LH) { C.innerHTML = ""; LH = ""; } return; }
    var h = html(); if (h !== LH) C.innerHTML = LH = h;
  }
  function load() {
    var u = me(); if (!u || !u.verified || BUSY || DIRTY) return; BUSY = true;
    SXA.api("/api/markets").then(function (j) { take(j); MSG = ""; }, function () { if (!S) MSG = "Cannot reach the server."; }).then(function () { BUSY = false; paint(); });
  }
  C.addEventListener("click", function (e) {
    var t = e.target; if (!S || BUSY || !t || !t.closest) return;
    var a = t.closest("[data-all]"), m = t.closest("[data-m]"), sv = t.closest("[data-save]");
    if (a) { ALL = !!a.checked; DIRTY = true; MSG = ""; paint(); }
    else if (m) { var k = m.getAttribute("data-m"); if (m.checked) PICK[k] = 1; else delete PICK[k]; DIRTY = true; MSG = ""; paint(); }
    else if (sv && DIRTY) {
      BUSY = true; MSG = ""; paint();
      SXA.api("/api/markets", { method: "POST", body: ALL ? { mode: "all" } : { markets: Object.keys(PICK) } }).then(function (j) { take(j); BUSY = false; if (window.sxToast) window.sxToast("Markets saved"); paint(); },
        function (x) { MSG = (x && x.message) || "Not saved."; BUSY = false; paint(); });
    }
  });
  setInterval(function () {
    var u = me(), sg = u ? [u.uid, !!u.verified].join("|") : "";
    if (sg !== SIG) { SIG = sg; S = null; DIRTY = false; MSG = ""; paint(); if (u) load(); return; }
    if (u && u.verified && vb.classList.contains("on") && !document.hidden) load();
  }, 15000);
  new MutationObserver(function () { if (vb.classList.contains("on")) load(); }).observe(vb, { attributes: true, attributeFilter: ["class"] });
  paint();
})();
'''
wr('static/markets_ui.js', JS); print('static/markets_ui.js written')
