import sys, os
def sub(path, old, new):
    s = open(path, encoding='utf-8').read()
    if new in s: print('already done:', path, old[:40].strip()); return
    if old not in s: sys.exit('NOT FOUND in %s: %s' % (path, old[:70]))
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, 1)); print('patched', path)

# ---------- 1. new module: recount.py (safe cleanup of open trades that do not exist) ----------
if not os.path.exists('backend/recount.py'):
    open('backend/recount.py', 'w', encoding='utf-8').write('''"""WK1: recount the open trades. The Home number counts every signal recorded as 'open'. A record whose trade no longer exists (a lost close
message, an order that never reached the broker) keeps counting and also blocks new trades. This marks such records 'expired' (never deletes them):
 - waiting (pending / sent) for more than 5 minutes: it never opened.
 - open with NO broker ticket for more than 5 minutes: no broker holds it, so it cannot be a real trade.
 - MT5 records the EA no longer reports: risk.ghost_clean (only while the EA is online, as before).
Records WITH a broker ticket are never touched here: the Deriv round checks them against Deriv (the route starts one right after this).
Then the account snapshot's stale 'open' number is set to what is really recorded (only when the EA is not live; seen is not changed).\"\"\"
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
''')
    print('created backend/recount.py')
else: print('already done: backend/recount.py')

# ---------- 2. weekend switch: setting weekend_trade (1 = trade every market on weekends too) ----------
S = 'backend/store.py'
sub(S, "'auto_markets': '0',", "'weekend_trade': os.getenv('WEEKEND_TRADE', '0'), 'auto_markets': '0',")
R = 'backend/risk.py'
sub(R, "def weekend_skip(sym, now=None):",
'''def weekend_ok():
    """WK1: the owner's switch 'Trade on weekends' (setting weekend_trade = 1): the weekend / Friday-night pause is off for every market."""
    return st.get('weekend_trade') == '1'

def weekend_skip(sym, now=None):''')
sub(R, "    return weekend_shut(now) and not (st.get('crypto_weekend') != '0' and is_crypto(sym))",
        "    return weekend_shut(now) and not weekend_ok() and not (st.get('crypto_weekend') != '0' and is_crypto(sym))")
sub(R, "if weekend_shut(now) and not crypto_open(): return False, 'weekend/Friday-night risk'",
        "if weekend_shut(now) and not crypto_open() and not weekend_ok(): return False, 'weekend/Friday-night risk'")
sub('backend/market_alerts.py', "and risk.weekend_shut(now) and not risk.crypto_open():", "and risk.weekend_shut(now) and not risk.crypto_open() and not risk.weekend_ok():")
sub('backend/botstate.py', "open the Admin panel, find Markets, tick Bitcoin or Ethereum and press Save.", "open the Admin panel and turn on Trade on weekends, or find Markets, tick Bitcoin or Ethereum and press Save.")

# ---------- 3. routes ----------
A = 'backend/app.py'
sub(A, "from . import quickprofit          # QP1: take small profits", "from . import quickprofit          # QP1: take small profits\nfrom . import recount          # WK1: recount open trades")
sub(A, "@app.get('/api/limits')\n@need(verified=True)\ndef limits_get(u):",
'''@app.get('/api/admin/weekend')
@need(admin=True)
def admin_weekend_get(u): return jsonify(on=risk.weekend_ok(), weekend_now=risk.weekend_shut())

@app.post('/api/admin/weekend')
@need(admin=True)
def admin_weekend_set(u):
    """WK1: Trade on weekends. On = the weekend / Friday-night pause is off for every market. Every other safety rule stays."""
    j = _j()
    if not isinstance(j.get('on'), bool): return jsonify(error='on must be true or false'), 400
    st.put('weekend_trade', '1' if j['on'] else '0')
    return jsonify(on=risk.weekend_ok(), weekend_now=risk.weekend_shut())

@app.post('/api/trades/recount')
@need(verified=True)
def trades_recount(u):
    """WK1: count the open trades again. Records of trades that no longer exist are marked expired (never deleted); trades with a broker ticket are re-checked with Deriv."""
    try: r = recount.run(_mine(u), bool(u.get('admin')))
    except Exception as e: return jsonify(error='Could not recount: ' + str(e)[:80]), 500
    if r['with_ticket'] and u.get('uid'):
        try: deriv.kick(u['uid'], _scan, _paid)
        except Exception as e: print('recount: deriv check not started', str(e)[:80])
    return jsonify(r)

@app.get('/api/limits')
@need(verified=True)
def limits_get(u):''')

# ---------- 4. screens ----------
H = 'static/index.html'
sub(H, " '<div id=\"tlab\"></div>'+",
''' '<h3 style="margin:8px 0 0">Trade on weekends</h3><p class="note">Gold and forex shut on Saturday and Sunday, so the bot rests. Turn this on and the bot also looks for and takes trades on EVERY market on weekends and Friday night. A market that is really closed gives old prices, so try it on a demo account first. All other safety rules still apply.</p><label class="note" style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="wkOn"> Trade on weekends (all markets)</label><button class="btn primary" id="wkSave">Save</button><p class="note" id="wkMsg" role="status"></p>'+
 '<div id="tlab"></div>'+''')
sub(H, " /*B1-end*/\n", ''' /*B1-end*/
/*WK1-start*/
 function wkShow(s){$("#wkOn").checked=!!s.on;$("#wkMsg").textContent=(s.on?"Weekend trading is ON.":"Weekend trading is OFF.")+(s.weekend_now?" It is the weekend now.":"")}
 $("#wkSave").onclick=function(){var b=this;b.disabled=true;$("#wkMsg").textContent="Saving...";SXA.api("/api/admin/weekend",{method:"POST",body:{on:$("#wkOn").checked}}).then(function(r){wkShow(r);tst(r.on?"Weekend trading on":"Weekend trading off")}).catch(function(e){$("#wkMsg").textContent=e.message||"Not saved"}).then(function(){b.disabled=false})};
 SXA.api("/api/admin/weekend").then(wkShow).catch(function(){});
/*WK1-end*/
''')
sub(H, 'stat("Open trades", String(D.open || 0)) + "</div>";',
       'stat("Open trades", String(D.open || 0)) + "</div>";\n    h += \'<p class="note"><button class="btn" id="rcBtn" type="button">Recount open trades</button></p>\';')
sub(H, "  setInterval(function () {      /* every second: notice sign-in",
'''  H.addEventListener("click", function (e) {      /* WK1: recount the open trades */
    var b = e.target && e.target.closest ? e.target.closest("#rcBtn") : null; if (!b || b.disabled) return;
    function say(m) { var t = document.getElementById("toast"); if (t) { t.textContent = m; t.hidden = false; setTimeout(function () { t.hidden = true; }, 3500); } }
    b.disabled = true; b.textContent = "Counting...";
    SXA.api("/api/trades/recount", { method: "POST", body: {} }).then(function (r) {
      say(r.before === r.after ? "Counted again: " + r.after + " open" : "Open trades " + r.before + " to " + r.after); poll();
    }).catch(function (er) { say((er && er.message) || "Could not recount"); }).then(function () { b.disabled = false; b.textContent = "Recount open trades"; });
  });
  setInterval(function () {      /* every second: notice sign-in''')
print('WK1 done')
