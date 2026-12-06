import os, re, time, json, hmac, threading, functools
from flask import Flask, request, jsonify, send_from_directory, Response, redirect, stream_with_context
from . import automode
from . import store as st, botstate, notifart, bars, brain, risk, sbauth, news, stats, accounts, push, links, assist, learn, payments as pay, adminpass as ap, strategy_info as si, reason as rsn, regime as rgm, feed, alerts, brokers as bk, deriv, livestats, limits, journal, bridge, pnlcard, tradeview, pnlreset, connwhy, activity

app = Flask(__name__, static_folder='../static', static_url_path='/static'); app.json.compact = True
from . import screenread
from . import chatmodel          # CH3: the chat brain
from . import chatsave          # CH8: saved chats per person
from . import stratlab          # CH13: Strategy Lab (saved strategies per person)
from . import chatextra          # CH14: explain a trade, daily summary, risk coach, Teach me, Swahili / English
from . import wa          # PM3: WhatsApp group delivery (the bridge program talks to /api/wa/*)
st.init(); st.nolimits_once(); assist.init(); screenread.init(); chatmodel.init(); chatsave.init(); stratlab.init(); wa.init()          # CH13, PM3
try:          # one-time cleanup: the old "Trade on" limit is gone, so forget its saved choice and the "paused" note it left on each broker
    st.x("DELETE FROM kv WHERE k LIKE 'trade_on:%'")
    for _r in st.q("SELECT k,v FROM kv WHERE k LIKE 'why:%'") or []:
        if '"other platform"' in str(_r['v']): st.x('DELETE FROM kv WHERE k=?', (_r['k'],))
except Exception as _e: print('trade-on cleanup skipped', str(_e)[:80])

@app.errorhandler(Exception)
def _boom(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException): return e
    import traceback; print('500', request.path, repr(e)[:300]); traceback.print_exc(); return jsonify(error='Something hiccuped (%s). Please try again.' % type(e).__name__), 500
EA_KEY = os.getenv('EA_KEY', ''); ADMINS = {e.strip().lower() for e in os.getenv('ADMIN_EMAILS', '').split(',') if e.strip()}
from . import manual_close, burst_scope, btc_switch, markets, course, roadmap, guide, deriv_oauth, testlab
from . import quickprofit          # QP1: take small profits
from . import recount          # WK1: recount open trades
from . import mt5_markets          # PL6: which markets this account's MT5 bot trades
from . import eafile          # EA1: the SpaceXBridge code and its version, served inside the app
from . import openrisk          # Section 2: total stop-loss ceiling for a managed account size
from . import inbox as inbox_mod          # TB1: in-app notification inbox
from . import userlim, risk_alerts, system_alerts, report_alerts, nudge_alerts, security_alerts, lag, multi, automarkets, prefs, scale, burst, burst_free, burst_look, groupcap, cycle, authmail, binance, binance_bot, stake, envcheck, presets, streakreq, sharecode
_last_scan = {}

def _same(a, b): return hmac.compare_digest(str(a).encode('utf-8'), str(b).encode('utf-8'))     # str compare_digest crashes on non-ASCII
def _j(force=False):
    """The JSON body as a dict. Anything else (a list, a number, no body) becomes {} so a bad request cannot crash a route."""
    j = request.get_json(force=force, silent=True)
    return j if isinstance(j, dict) else {}
def _ea_who():
    """Who is calling the EA routes: '' = the owner's own EA (EA_KEY), a uid = that subscriber's personal key, None = refused."""
    k = request.headers.get('X-EA-Key', '')
    if EA_KEY and _same(k, EA_KEY): return ''
    return links.by_key(k) if k else None
def _paid(uid):
    r = st.q('SELECT email,plan_until FROM users WHERE uid=?', (uid,), True)
    return bool(r) and ((r['plan_until'] or 0) > time.time() or (r['email'] or '').lower() in ADMINS)

def user():
    h = request.headers.get('Authorization', '')
    u = sbauth.verify(h[7:]) if h.startswith('Bearer ') else None
    if not u: return None
    security_alerts.signin(u['uid'], u.get('last_sign_in'))          # N6e: kind 50
    if not st.q('SELECT 1 FROM users WHERE uid=?', (u['uid'],), True):
        new = st.x('INSERT INTO users(uid,email,name,created,onboarded) VALUES(?,?,?,?,0) ON CONFLICT(uid) DO NOTHING', (u['uid'], u['email'], u['name'], int(time.time())), count=True)
        if new == 1 and u.get('verified'):      # welcome email: first sign-in only, verified email only (Section 9a)
            try:
                from . import mailer; mailer.welcome(u['uid'])
            except Exception as e: print('welcome failed', e)
    u['admin'] = bool(u.get('verified')) and u['email'].lower() in ADMINS      # an unverified email can never be admin
    row = st.q('SELECT plan_until FROM users WHERE uid=?', (u['uid'],), True); u['plan_until'] = row['plan_until'] or 0
    u['active'] = u['admin'] or u['plan_until'] > time.time()
    return u

_OWNER = {'uid': '', 'email': '', 'name': 'Owner', 'verified': True, 'admin': True, 'active': True, 'plan_until': 0}     # who the admin access pass stands for
def need(admin=False, active=False, verified=False):
    def deco(f):
        @functools.wraps(f)
        def w(*a, **k):
            if admin and ap.valid(request.headers.get('X-Admin-Pass', '')): return f(_OWNER, *a, **k)     # admin access pass: admin routes only
            u = user()
            if not u: return jsonify(error='sign in required'), 401
            if (verified or admin) and not u.get('verified'): return jsonify(error='verify your email first'), 403
            if admin and not u['admin']: return jsonify(error='admin only'), 403
            if active and not u['active']: return jsonify(error='subscription required'), 402
            return f(u, *a, **k)
        return w
    return deco

# ---------------- static / config ----------------
@app.get('/')
def home(): return send_from_directory('../static', 'index.html')

@app.get('/sw.js')
def sw_js():
    """OF1: the offline worker. Never cached by the browser, allowed to cover the whole site."""
    r = send_from_directory('../static', 'sw.js', mimetype='application/javascript'); r.headers['Cache-Control'] = 'no-cache'; r.headers['Service-Worker-Allowed'] = '/'; return r

@app.get('/offline.html')
def offline_html(): return send_from_directory('../static', 'offline.html')

@app.get('/favicon.ico')
def favicon(): return send_from_directory('../static/brand', 'favicon.ico')
@app.get('/healthz')
def hz():
    try: st.q('SELECT 1')          # keeps the database connection warm; a failure here must never fail the health check
    except Exception as e: print('healthz db:', repr(e)[:120])
    return 'ok'

def _why(e):
    """A database error in plain words. Never the raw text (it can hold the database address or user)."""
    s = str(e).lower()
    for k, m in (('password authentication failed', 'the database password is wrong (DATABASE_URL)'), ('tenant or user not found', 'the database user or project was not found (DATABASE_URL), or the Supabase project is paused'),
                 ('could not translate host', 'the database address is wrong (DATABASE_URL)'), ('timeout expired', 'the database did not answer in time (is the Supabase project paused?)'),
                 ('timed out', 'the database did not answer in time (is the Supabase project paused?)'), ('ssl connection has been closed', 'the connection dropped while the server slept'),
                 ('too many', 'too many database connections'), ('connection refused', 'the database refused the connection (is the Supabase project paused?)')):
        if k in s: return m
    return type(e).__name__

@app.get('/api/health/deep')
def hz_deep():
    """Open this in the phone browser: it says in plain words which part is broken. No secrets, no names, only ok or a reason."""
    import requests
    from . import mailer
    out = {}
    try: st.q('SELECT 1'); out['database'] = 'ok'
    except Exception as e: out['database'] = _why(e)
    if sbauth.configured():
        try:
            r = requests.get(sbauth._url() + '/auth/v1/health', headers={'apikey': sbauth._anon()}, timeout=6)
            out['sign_in'] = 'ok' if r.status_code == 200 else 'Supabase answered %s (is the project paused?)' % r.status_code
        except Exception as e: out['sign_in'] = 'cannot reach Supabase (%s)' % type(e).__name__
    else: out['sign_in'] = 'not set up (SUPABASE_URL, SUPABASE_ANON_KEY)'
    out['email'] = 'ok' if mailer.configured() else 'not set up (RESEND_API_KEY, MAIL_FROM)'
    out['sign_up_mode'] = authmail.mode()
    return jsonify(out)
@app.get('/config.js')
def cfgjs():
    return Response(f'window.SXB={{sb:{json.dumps(sbauth.public_config())},mail:{json.dumps(authmail.mode())},gid:{json.dumps(os.getenv("GOOGLE_WEB_CLIENT_ID", ""))},plans:{json.dumps(pay.plans())}}};', mimetype='application/javascript')

# ---------------- EA bridge ----------------
def _scan(sym, uid=''):
    _scan_tf(sym, uid, 'M15', 'H1')
    if prefs.get(uid)['fast'] and not automode.on(): _scan_tf(sym, uid, 'M5', 'M15')          # fast scan: the same strategies on 5-minute candles, 15-minute candles as the higher chart
    try: _burst_scan(sym, uid)
    except Exception as e: print('burst scan failed', sym, str(e)[:120])

def _scan_tf(sym, uid, tf, hi):
    k = (uid, sym) if tf == 'M15' else (uid, sym, tf)
    if time.time() - _last_scan.get(k, 0) < 20: return
    _last_scan[k] = time.time()
    m15 = bars.get(sym, tf, uid); h1 = bars.get(sym, hi, uid)          # (names kept from the 15-minute code: m15 = the main candles, h1 = the higher chart)
    if not m15:
        if tf != 'M15': botstate.note(uid, sym, 'nosetup', '5-minute candles have not arrived yet. Update the EA, then give it a minute.')
        return
    key = (f'lastbar:{uid}:{sym}' if uid else f'lastbar:{sym}') + ('' if tf == 'M15' else ':' + tf)
    if st.get(key) == str(m15[-1]['t']): return          # already evaluated this candle
    st.put(key, m15[-1]['t'])
    ok, why = risk.global_gate(uid=uid)
    if ok and risk.crypto_open(uid) and risk.weekend_skip(sym): ok, why = False, 'weekend/Friday-night risk'          # the gate passed only because a BTC market is listed: gold and forex still wait
    if ok and risk.weekday_skip(sym, uid=uid): return          # B1: Bitcoin weekends-only mode, Bitcoin rests on weekdays
    if not ok: botstate.note(uid, sym, 'gate', why); risk_alerts.gate(uid, why, sym); return
    risk_alerts.watch(uid)
    off = {x for x in (st.get('strategies_off') or '').split(',') if x}
    if st.get('auto_disable') == '1': off |= stats.losers(int(st.fget('auto_disable_min_trades')), uid)
    solo = {x for x in (st.get('strategies_solo') or '').split(',') if x}
    orf = stats.regime_off(uid) if (st.get('regime_switch') == '1' or prefs.get(uid)['regime']) else None          # R3: strategies that keep losing in this kind of market (off unless the owner switches it on)
    off, solo, mc = prefs.apply(uid, off, solo, int(st.fget('min_confluence')))
    off, solo, mc = automode.lock(off, solo, mc)          # auto mode: the tested setup, whatever else is saved
    if automode.on(): orf = None
    info = {}; s = brain.evaluate(m15, h1, mc, automode.rr(), off, solo=solo, info=info, off_reg=orf, max_stop=automode.max_stop())
    if not s: botstate.note(uid, sym, 'nosetup', rgm.note_text(info)); return
    if tf != 'M15': s.setdefault('why', {})['tf'] = tf
    ok, why = risk.symbol_gate(sym, s['side'], uid=uid)
    if not ok: print('skip', sym, s['side'], why); botstate.note(uid, sym, 'skip', why); risk_alerts.gate(uid, why, sym); return
    n = multi.entries(uid, s['score'], s['strategy']); base = links.risk(uid) if uid else st.fget('risk_pct')          # R8: 1 unless the owner allows more and the setup is strong
    n, rp = openrisk.fit(uid, base, n)          # Section 2: a managed size opens fewer entries so ALL open entries together stay under the stop-loss ceiling; unmanaged = exactly as before
    if n < 1: botstate.note(uid, sym, 'gate', 'open stop-loss ceiling reached'); return
    rz = rsn.pack(s)
    sid = st.x('INSERT INTO signals(symbol,side,entry,sl,tp,risk_pct,strategy,score,status,created,uid,reason) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
         (sym, s['side'], s['entry'], s['sl'], s['tp'], rp, s['strategy'], s['score'], 'pending', int(time.time()), uid or None, rz))
    sbauth.notify(f"{s['side'].upper()} {sym}", si.alert_body(s['strategy'], s['entry'], s['sl'], s['tp']), key=f'sig{sid}-new', only=uid or None)
    lag.created(sid, m15[-1]['t'], uid)
    if n <= 1: stake.mark(sid, uid, s.get('score'), s.get('adx'))          # Section 1: bigger Deriv stake on strong setups
    if n <= 1: automode.mark(sid, uid, 1)          # Section 5: Auto mode USD target on a single position (a group of one)
    if n > 1:
        st.x('UPDATE signals SET grp=? WHERE id=?', (sid, sid))
        for _ in range(n - 1):
            sib = st.x('INSERT INTO signals(symbol,side,entry,sl,tp,risk_pct,strategy,score,status,created,uid,grp,reason) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                       (sym, s['side'], s['entry'], s['sl'], s['tp'], rp, s['strategy'], s['score'], 'pending', int(time.time()), uid or None, sid, rz))
            lag.created(sib, m15[-1]['t'], uid)
        print('multi-entry', sym, s['side'], n, 'entries at', rp, 'percent each')
        if not groupcap.mark(sid, uid, n): automode.mark(sid, uid, n)          # the person's own group target wins; else the Auto mode USD target (Section 5)
    botstate.note(uid, sym, 'signal')
    learn.log(uid, 'signal', s['strategy'], sym, s['side'], data={'score': s['score'], 'adx': s['adx'], 'entry': s['entry']})
    if not uid: assist.announce(sid); wa.announce(sid)          # phone-mode people get the signal with their own lot size; PM3: so do the WhatsApp groups that are switched on

def _burst_scan(sym, uid=''):
    """Burst mode: after the quiet minutes, take a quick chance. One strategy is enough (min_conf 1); the ADX regime filter, the stop-distance check,
    the news lock, currency exposure and every loss limit still apply. 5-minute candles when the EA sends them, else 15-minute."""
    if not burst.get(uid)['on']: return
    if automode.on() and not burst.plan_active(uid): burst_look.note(uid, 'Auto mode is ON, so burst is paused. Switch Auto mode off to let burst trade.'); return          # BX1
    k = (uid, sym, 'burst')
    if time.time() - _last_scan.get(k, 0) < 20: return
    _last_scan[k] = time.time()
    ok, why = burst.look(uid)
    if not ok or (risk.crypto_open(uid) and risk.weekend_skip(sym)): return
    if risk.weekday_skip(sym, uid=uid): return          # B1: Bitcoin weekends-only mode
    m5 = bars.get(sym, 'M5', uid)
    if m5 and len(m5) < 120 and len(bars.get(sym, 'M15', uid)) >= 120: m5 = []          # BT11: too few 5-minute candles for the strategies (a fresh EA start or restart), the 15-minute ones have enough
    tf, hi = ('M5', 'M15') if m5 else ('M15', 'H1')
    m = m5 or bars.get(sym, 'M15', uid); h = bars.get(sym, hi, uid)
    if not m: burst_look.note(uid, sym + ': no candles received yet.'); return          # BT5
    key = f'lastbar:{uid}:{sym}:burst'
    mm = burst.get(uid)['minute']          # BT7: trade every minute: one look a minute instead of one per candle
    stamp = int(time.time() // 60) if mm else m[-1]['t']
    if st.get(key) == str(stamp): return          # already looked at this candle (or this minute)
    st.put(key, stamp)
    if mm and burst_free.used(uid, minute=True) >= burst_free.per_hour(True): burst_look.note(uid, sym + ': every-minute cap reached (%d of %d groups this hour).' % (burst_free.used(uid, minute=True), burst_free.per_hour(True))); return          # BT7
    off = {x for x in (st.get('strategies_off') or '').split(',') if x}
    if st.get('auto_disable') == '1': off |= stats.losers(int(st.fget('auto_disable_min_trades')), uid)
    solo = {x for x in (st.get('strategies_solo') or '').split(',') if x}
    orf = stats.regime_off(uid) if (st.get('regime_switch') == '1' or prefs.get(uid)['regime']) else None
    off, solo, _mc = prefs.apply(uid, off, solo, 1)
    info = {}; s = brain.evaluate(m, h, 1, st.fget('rr'), off, solo=solo, info=info, off_reg=orf)
    if not s: s = burst_free.setup(uid, m, minute=mm)          # BT4: no strategy setup, so plain momentum, capped per hour (BT7: every minute)
    if not s: burst_look.note(uid, sym + ': ' + (info.get('text') or 'No strategy setup.') + ' ' + burst_look.free_words(uid, m, mm)); return          # BT5
    ok, why = risk.symbol_gate(sym, s['side'], uid=uid, cool=False)
    if not ok: print('burst skip', sym, s['side'], why); burst_look.note(uid, sym + ': a ' + s['side'] + ' chance was found but it stayed out. ' + botstate._words(why)); return          # BT5
    pl, why = burst.plan(uid, s['score'], n=burst.get(uid)['minute_n'] if mm else None)
    if not pl: print('burst skip', sym, why); burst_look.note(uid, sym + ': a chance was found but ' + str(why) + '.'); return          # BT5
    s.setdefault('why', {})['burst'] = {'kind': pl['kind'], 'n': pl['n'], 'each': pl['each'], 'tf': tf}
    ids = burst.create(uid, sym, s, pl, rsn.pack(s))
    if s.get('free') and not mm: burst_free.mark(uid)          # BT4: counts toward the hourly cap
    if mm: burst_free.mark(uid, minute=True)          # BT7: counts toward the every-minute hourly cap
    sbauth.notify(f"BURST {s['side'].upper()} {sym}", si.alert_body(s['strategy'], s['entry'], s['sl'], s['tp']), key=f'sig{ids[0]}-new', only=uid or None)
    for i in ids: lag.created(i, m[-1]['t'], uid)
    print('burst', pl['kind'], sym, s['side'], pl['n'], 'entries', pl['each'], 'USD each')
    burst_look.note(uid, '%s: opened a %s burst of %d %s entries%s.' % (sym, pl['kind'], pl['n'], s['side'], ' (no strategy setup, momentum only)' if s.get('free') else ''))          # BT5
    botstate.note(uid, sym, 'signal')
    learn.log(uid, 'signal', s['strategy'], sym, s['side'], data={'score': s['score'], 'adx': s['adx'], 'entry': s['entry'], 'burst': pl['kind'], 'n': pl['n']})
    if not uid: assist.announce(ids[0]); wa.announce(ids[0])          # PM3

@app.post('/api/ea/sync')
def ea_sync():
    who = _ea_who()
    if who is None: return jsonify(error='bad key'), 401
    d = _j(True); a = d.get('account') if isinstance(d.get('account'), dict) else {}; bz = d.get('bars') if isinstance(d.get('bars'), dict) else {}
    sy = presets.clean_sym(a.get('sym'))          # S3: optional min-lot facts from a newer EA
    if who:
        if not _paid(who): return jsonify(signal=None, bot=False, expired=True, symbols=st.get('symbols'))          # plan ended: nothing is stored or traded
        a = {k: a[k] for k in ('balance', 'equity', 'open', 'demo', 'allow_live', 'login', 'ver') if k in a}                   # only the fields we know
        ok = {x.strip() for x in (st.get('symbols') or '').split(',') if x.strip()}
        ok |= set(mt5_markets.get(who)); bz = {s: v for s, v in list(bz.items())[:12] if s in ok or s.upper() in ok}          # MK3: a market the person ticked is accepted too                                                        # only the owner's symbol list
    if 'ver' in a and not re.fullmatch(r'\d{1,2}\.\d{1,3}', str(a.get('ver'))): a.pop('ver')          # EA1: only a plain version number is kept
    a.pop('sym', None)
    if sy: a['sym'] = sy          # S3: only checked numbers are kept; an old EA sends none and nothing changes
    st.set_acct(a, who)
    try:          # CY4: a next group that had to wait for the account snapshot to catch up is tried again now
        from . import mt5_cycle; mt5_cycle.retry(who)
    except Exception as e: print('cycle retry failed', str(e)[:120])
    for sym, tfs in bz.items():
        for tf, rows in (tfs.items() if isinstance(tfs, dict) else ()):
            if who and (tf not in ('M5', 'M15', 'H1') or not isinstance(rows, list)): continue
            try: bars.merge(sym, tf, rows[:500] if who else rows, uid=who)
            except (TypeError, ValueError, IndexError) as e: print('bad bars from EA', sym, tf, e)
    if bz: lag.got(who, 'ea')
    for sym in bz:
        if not mt5_markets.allowed(who, sym): continue          # PL6: a market this account did not choose gets no new signals (open trades are never touched)
        try: _scan(sym, who)
        except Exception as e: print('scan failed', sym, str(e)[:120])
    now = int(time.time())
    st.x("UPDATE signals SET status='expired' WHERE status IN('pending','sent') AND created<? AND COALESCE(uid,'')=?", (now - 180, who))
    s = st.q("SELECT id,symbol,side,sl,tp,risk_pct,score FROM signals WHERE status='pending' AND COALESCE(uid,'')=? ORDER BY id LIMIT 1", (who,), one=True)
    if s and who and risk.bot_on(who) and not links.bot_on(who): s = None          # R7: the bot is on only for Deriv, so this signal is for Deriv; the MT5 bridge never sees it (the MT5 bridge itself ignores the bot flag)
    bk = burst.basket(s, who) if s else None          # a burst group goes out ALL AT ONCE as one basket (the old way would send one entry per poll)
    if bk and manual_close.on(who): bk.update(tgt=manual_close.FAR, gb=0, tp=manual_close.far_tp(bk['side'], bk['sl'], bk['tp']))          # MC1: the owner closes the profits
    if bk:
        for i in bk['ids'].split(','): st.x("UPDATE signals SET status='sent' WHERE id=?", (int(i),)); lag.stamp(int(i), 'sent')
        bk['max_lot'] = burst.strength_cap(who, bk.get('kind') == 'big'); bk['max_lot_soft'] = burst.max_lot_soft(who); bk['tiny_pct'] = burst.tiny_pct(who)          # LC1/LS1: the person's biggest lot (0.06 unless they raised it)
        bk['stake_pct'] = 0.0          # Section 2: a burst basket is many small entries, it never gets a big stake
        return jsonify(signal=None, basket=bk, bot=links.bot_on(who), symbols=st.get('symbols'), qp=quickprofit.usd_for(who), ea_latest=eafile.version())
    if s: st.x("UPDATE signals SET status='sent' WHERE id=?", (s['id'],)); lag.stamp(s['id'], 'sent')
    if s and manual_close.on(who): s = dict(s, tp=manual_close.far_tp(s['side'], s['sl'], s['tp']))          # MC1
    if s: s = dict(s); s['stake_pct'] = stake.pct(s['id']); s['stake_max_risk_pct'] = stake.max_risk(); s['lot'] = burst.eff_lot(who); s['max_lot'] = burst.strength_cap(who, burst.is_perfect(s.get('score'))); s['max_lot_soft'] = burst.max_lot_soft(who); s['tiny_pct'] = burst.tiny_pct(who)          # LC1/LS1          # Section 2: the EA sizes a strong setup by margin share (0 = normal sizing)
    return jsonify(signal=s, bot=links.bot_on(who), symbols=st.get('symbols'), qp=quickprofit.usd_for(who), ea_latest=eafile.version())

@app.post('/api/ea/report')
def ea_report():
    who = _ea_who()
    if who is None: return jsonify(error='bad key'), 401
    d = _j(True); stt = d.get('status'); only = who or None
    aud = {'only': who} if who else {'admins': True}      # a subscriber's own EA: only that person. The OWNER's EA: only the admins' phones (subscribers get the signal alert, kind 7, and their own EA's results)
    try: sid = int(d.get('id'))
    except (TypeError, ValueError): return jsonify(ok=True)
    if not st.q("SELECT 1 FROM signals WHERE id=? AND COALESCE(uid,'')=?", (sid, who), True): return jsonify(ok=True)      # not this caller's trade: change nothing, reveal nothing
    if stt == 'open': lag.stamp(sid, 'opened')
    if stt == 'open': st.x("UPDATE signals SET status='open',ticket=?,lots=?,fill=?,broker='MT5' WHERE id=?", (str(d.get('ticket')), d.get('lots'), d.get('price'), sid))
    elif stt == 'rejected': st.x("UPDATE signals SET status='rejected',note=? WHERE id=?", (str(d.get('reason'))[:120], sid))
    elif stt == 'closed':
        st.x("UPDATE signals SET status='closed',pnl=?,closed=? WHERE id=?", (d.get('pnl'), int(time.time()), sid))
        if str(d.get('reason')) in ('tp', 'sl', 'manual', 'bot', 'basket', 'quick', 'other'): st.put('closedby:%d' % sid, str(d.get('reason')))      # only what the bridge really reported
        try: px = float(d.get('price'))
        except (TypeError, ValueError): px = 0.0
        if 0 < px < 1e9: st.put('exitpx:%d' % sid, px)          # Section 4: the closing price the EA read from the closing deal (an old EA sends none)
    if stt in ('open', 'closed'):
        s = st.q('SELECT * FROM signals WHERE id=?', (sid,), True)
        if s:
            if stt == 'closed': learn.log(who, 'closed', s['strategy'], s['symbol'], s['side'], s['pnl'], {'reason': str(d.get('reason') or '')})
            bg = s.get('grp') if s.get('grp') and burst.meta(s['grp']) else None          # a burst group: ONE alert for the whole group, not one per entry
            kk = f'bg{bg}-{stt}' if bg else f'sig{sid}-{stt}'
            try: gp = float(d['gpnl']) if bg and d.get('gpnl') is not None else s['pnl']
            except (TypeError, ValueError): gp = s['pnl']
            title = f"{s['symbol']} {'burst ' if bg else ''}{'opened' if stt == 'open' else 'closed'}"
            body = f"{s['side'].upper()} lots {s['lots']}" if stt == 'open' else f"{'Burst ' if bg else ''}P/L {gp}"
            if bg and (burst.meta(bg) or {}).get('k') == 'multi': title = title.replace(' burst ', ' group '); body = body.replace('Burst ', 'Group ', 1)          # a normal group is not a burst
            if bg and (burst.meta(bg) or {}).get('k') == 'multi' and int((burst.meta(bg) or {}).get('n') or 2) < 2: title = title.replace(' burst ', ' ').replace(' group ', ' '); body = body.replace('Group ', '', 1)          # a group of one reads as a plain trade
            sbauth.notify(title, body, key=kk, only=only)
            if stt == 'open': push.notify(1, kk, sym=s['symbol'], side=s['side'], entry=s['fill'] or s['entry'], sl=s['sl'], tp=s['tp'], risk=s['risk_pct'], strategy=s['strategy'], **aud)
            else: push.notify({'tp': 2, 'sl': 3}.get(str(d.get('reason')), 4), kk, sym=s['symbol'], pnl=gp, **aud)
    if stt in ('be', 'partial', 'pending'):          # N4: the EA reports these; the trade row itself is not changed
        sy = (st.q('SELECT symbol FROM signals WHERE id=?', (sid,), True) or {}).get('symbol', '')
        if stt == 'be': push.notify(5, f'sig{sid}-be', sym=sy, **aud)
        elif stt == 'partial': push.notify(6, f'sig{sid}-partial-{int(time.time() // 60)}', sym=sy, pnl=d.get('pnl'), **aud)
        else: push.notify(9, f'sig{sid}-pending-{str(d.get("state") or "")[:20]}', sym=sy, state=str(d.get('state') or '')[:20], **aud)
    if stt == 'closed' and str(d.get('reason')) == 'basket':          # CY4: the last entry of a group the EA closed at its target may start the next group
        try:
            from . import mt5_cycle; mt5_cycle.after_close(who, sid, d.get('price'))
        except Exception as e: print('cycle failed', str(e)[:120])
    if stt == 'rejected':
        rs = str(d.get('reason') or '')[:80]; sy = (st.q('SELECT symbol FROM signals WHERE id=?', (sid,), True) or {}).get('symbol', '')
        if rs == 'spread too wide': push.notify(25, f'spread-{sy}-{int(time.time() // 600)}', sym=sy, **aud)          # N5: the EA's exact phrase; one alert per market per 10 minutes (a burst rejects many ids at once)
        else: push.notify(8, f'sig{sid}-skipped', sym=sy, reason=rs, **aud)
    return jsonify(ok=True)

# ---------------- phone notifications ----------------
@app.get('/notif/<name>.png')
def notif_png(name):
    b = notifart.png(name)
    return Response(b, mimetype='image/png', headers={'Cache-Control': 'public, max-age=86400'}) if b else ('', 404)


@app.post('/api/push/token')
@need()
def push_token(u):
    j = _j()
    try: push.save_token(u['uid'], j.get('token'), j.get('platform') or 'android')
    except ValueError as e: return jsonify(error=str(e)), 400
    return jsonify(ok=True)

@app.post('/api/push/unregister')
@need()
def push_unreg(u):
    t = str(_j().get('token') or '')
    if t and st.q('SELECT 1 FROM push_tokens WHERE token=? AND uid=?', (t, u['uid']), True): push.drop_token(t)
    return jsonify(ok=True)

@app.post('/api/admin/push/test')
@need(admin=True)
def push_test(u):
    if not push.configured(): return jsonify(error=push.explain('FCM not configured'), devices=0), 400
    n, why = push.send(u['uid'], 1, 'Test notification. If you can read this, phone alerts work.', title='spaceXBot test', force=True)
    dev = len(push.tokens(u['uid']))
    return jsonify(sent=n, reason=why, devices=dev) if n else (jsonify(error=push.explain(why), devices=dev), 400)

# ---------------- app API ----------------
@app.get('/api/me')
@need()
def me(u):
    nudge_alerts.seen(u['uid'], bool(u.get('verified')))          # N6d: kind 45
    sc = _mine(u); a = st.acct(sc); online = time.time() - a.get('seen', 0) < 120
    out = {'uid': u['uid'], 'email': u['email'], 'verified': bool(u.get('verified')), 'admin': u['admin'], 'active': u['active'], 'plan_until': u['plan_until'], **accounts.view(u['uid'])}
    out['name'] = out['name'] or u.get('name') or u['email'].split('@')[0]
    if u['active']:
        since = st.day_start()
        out.update(bot=links.bot_on(sc), ea_online=online, account=a if u['admin'] else {'demo': a.get('demo')},
                   today=st.q("SELECT COUNT(*) n, COALESCE(SUM(pnl),0) pnl FROM signals WHERE created>=? AND COALESCE(uid,'')=?", (since, sc), True))
        if not u['admin']: out['link'] = links.view(u['uid'])
        if u['admin']: out['settings'] = {k: st.get(k) for k in st.DEFAULTS}
    return jsonify(out)

@app.post('/api/me/profile')
@need()
def me_profile(u):
    try: accounts.update(u['uid'], _j())
    except ValueError as e: return jsonify(error=str(e)), 400
    return jsonify(ok=True)

@app.delete('/api/me')
@need()
def me_delete(u):
    if u['admin']: return jsonify(error='Admin accounts cannot be deleted here.'), 400
    accounts.erase(u['uid']); sbauth.delete_user(u['uid']); return jsonify(ok=True)

@app.post('/api/me/signout-others')
@need()
def me_signout(u):
    ok = sbauth.revoke(u['uid'])
    if ok: security_alerts.notice(u['uid'], 'Your other devices were signed out')          # N6e
    return jsonify(ok=ok)

@app.get('/api/signals')
@need(active=True)
def signals(u):
    rows = st.q("SELECT id,symbol,side,entry,sl,tp,strategy,score,status,created,pnl FROM signals WHERE COALESCE(uid,'')=? ORDER BY id DESC LIMIT 50", (_mine(u),))
    for r in rows: r['strategy_name'] = si.label(r['strategy'])          # readable name for the app; 'strategy' keeps the raw id
    return jsonify(rows)

# ---------------- each subscriber's own MT5 link ----------------
def _mine(u):
    """The data scope of this person: '' (the owner's own EA) for admins, their own link for everyone else."""
    return '' if u['admin'] else u['uid']

@app.get('/api/link')
@need(verified=True)
def link_get(u):
    if u['admin']: return jsonify(linked=False, admin=True)
    return jsonify(links.view(u['uid']))

@app.post('/api/link/key')
@need(verified=True, active=True)
def link_key(u):
    if u['admin']: return jsonify(error='Admins use the main EA key (EA_KEY).'), 400
    had = bool(links.get(u['uid'])); key = links.new_key(u['uid'])
    security_alerts.notice(u['uid'], 'Your MT5 key was replaced' if had else 'An MT5 key was created')          # N6e (the notice never carries the key)
    return jsonify(key=key, **links.view(u['uid']))      # the only time the key is shown

def _link_edit(u, fn):
    if u['admin']: return jsonify(error='Admins use the main EA key (EA_KEY).'), 400
    if not links.get(u['uid']): return jsonify(error='Make your key first.'), 400
    try: fn()
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, **{k: v for k, v in _j().items() if k in ('mode', 'on', 'risk')}})
    return jsonify(links.view(u['uid']))

@app.post('/api/link/mode')
@need(verified=True)
def link_mode(u):
    j = _j(); m = j.get('mode')
    if m == 'real':
        if not u['active']: return jsonify(error='subscription required'), 402
        if not roadmap.real_allowed(u['uid'], bool(u['admin'])): return jsonify(error=roadmap.why(u['uid'], bool(u['admin']))), 403          # C3: the road to Real
        if j.get('confirm') != 'REAL': return jsonify(error='Type REAL to confirm. Real mode trades real money.'), 400
    was = links.view(u['uid']).get('mode'); r = _link_edit(u, lambda: links.set_mode(u['uid'], m))
    if not isinstance(r, tuple): system_alerts.switched(u['uid'], was, m)          # N6b: kind 31
    return r

@app.post('/api/link/bot')
@need(verified=True)
def link_bot(u):
    on = _j().get('on') is True
    if on and not u['active']: return jsonify(error='subscription required'), 402
    if on and assist.is_on(u['uid']): return jsonify(error='Turn off Phone mode first, so the same signal is not traded twice.'), 400
    return _link_edit(u, lambda: links.set_bot(u['uid'], on))

@app.post('/api/link/risk')
@need(verified=True)
def link_risk(u): return _link_edit(u, lambda: links.set_risk(u['uid'], _j().get('risk')))

@app.delete('/api/link')
@need(verified=True)
def link_del(u):
    if not u['admin']:
        had = bool(links.get(u['uid'])); links.drop(u['uid'])
        if had: security_alerts.notice(u['uid'], 'Your MT5 link was removed')          # N6e
    return jsonify(ok=True)

# ---------------- broker connections (Deriv, Binance, MT5 brokers). Keys are encrypted; nothing secret is ever returned ----------------
@app.get('/api/brokers')
@need(verified=True)
def brokers_get(u): return jsonify(brokers=bk.view(u['uid']), catalog=bk.catalog(), ready=bk.ready())

@app.post('/api/brokers/<name>')
@need(verified=True, active=True)
def brokers_put(u, name):
    try: bk.save(u['uid'], name, _j())
    except ValueError as e: return jsonify(error=str(e)), 400
    except RuntimeError as e: return jsonify(error=str(e)), 503
    security_alerts.notice(u['uid'], '%s was connected' % bk.canon(name))          # N6e
    return jsonify(brokers=bk.view(u['uid']))

def _not_deriv(n, what):
    """Plain words for 'this broker has no <what>' (what = check | switch | bot). MT5 brokers trade through the MT5 app; Binance trades on the testnet only."""
    if bk.CATALOG.get(n) == 'mt5': t = {'check': 'MT5 brokers are checked by your MT5 app, not here. See the Connect your MT5 card.', 'switch': 'This broker trades through the MT5 app. Change its mode on the Connect your MT5 card.', 'bot': 'This broker trades through the MT5 app. Use the Connect your MT5 card.'}[what]
    elif n == 'Binance': t = {'switch': 'Binance trades on the testnet (demo) only for now, so it has no demo or real switch.', 'bot': 'Use the Binance card to start its bot.'}[what]
    else: t = 'Unknown broker'
    return jsonify(error=t), 400

@app.post('/api/brokers/<name>/verify')
@need(verified=True, active=True)
def brokers_verify(u, name):
    n = bk.canon(name)
    if n not in ('Deriv', 'Binance'): return _not_deriv(n, 'check')
    ok, msg = deriv.verify(u['uid']) if n == 'Deriv' else binance_bot.verify(u['uid']) if bk.mode(u['uid'], 'Binance') == 'demo' else binance.verify(u['uid'])          # 5B-2b: Binance demo = testnet key
    return jsonify(ok=ok, message=msg, brokers=bk.view(u['uid']))

@app.post('/api/brokers/<name>/mode')
@need(verified=True)
def brokers_mode(u, name):
    """Demo / Real switch for ONE broker connection (Deriv). Real needs a plan and the word REAL. ANY switch stops that bot."""
    n = bk.canon(name)
    if n != 'Deriv': return _not_deriv(n, 'switch')
    j = _j(); m = j.get('mode')
    if m not in ('demo', 'real'): return jsonify(error='mode must be demo or real'), 400
    if not st.q("SELECT 1 FROM broker_links WHERE uid=? AND broker='Deriv'", (u['uid'],), True): return jsonify(error='Save your Deriv token first.'), 400
    if m == 'real':
        if not u['active']: return jsonify(error='subscription required'), 402
        if not roadmap.real_allowed(u['uid'], bool(u['admin'])): return jsonify(error=roadmap.why(u['uid'], bool(u['admin']))), 403          # C3: the road to Real
        if j.get('confirm') != 'REAL': return jsonify(error='Type REAL to confirm. Real mode trades real money.'), 400
    was = bk.mode(u['uid'], n); bk.set_mode(u['uid'], n, m); bk.set_why(u['uid'], n, 'bot off'); system_alerts.switched(u['uid'], was, m)          # N6b: kind 31; learn.log(u['uid'], 'setting', data={'path': request.path, 'mode': m})
    try: deriv.refresh(u['uid'])
    except Exception: pass
    return jsonify(brokers=bk.view(u['uid']))

@app.post('/api/brokers/<name>/bot')
@need(verified=True)
def brokers_bot(u, name):
    """Start / stop the bot for ONE broker connection. Deriv only for now (the MT5 brokers trade through the MT5 app). Works for admins too:
    it needs no MT5 key. Starting needs an active plan, a checked token, and Phone mode off (so a signal is never traded twice)."""
    n = bk.canon(name)
    if n not in ('Deriv', 'Binance'): return _not_deriv(n, 'bot')
    on = _j().get('on') is True; r = st.q("SELECT status FROM broker_links WHERE uid=? AND broker=?", (u['uid'], n), True); what = 'token' if n == 'Deriv' else 'key'
    if on:
        if not r: return jsonify(error='Save your %s %s first.' % (n, what)), 400
        if not u['active']: return jsonify(error='subscription required'), 402
        if r['status'] != 'verified': return jsonify(error='Your %s is not checked yet. Save it again to check it.' % what), 400
        if assist.is_on(u['uid']): return jsonify(error='Turn off Phone mode first, so the same signal is not traded twice.'), 400
        if n == 'Binance' and bk.mode(u['uid'], n) == 'real': return jsonify(error='Real-money Binance trading is not available yet.'), 400
    bk.set_bot(u['uid'], n, on); learn.log(u['uid'], 'setting', data={'path': request.path, 'on': on})
    if on: (deriv if n == 'Deriv' else binance_bot).kick(u['uid'], _scan, _paid)
    else: bk.set_why(u['uid'], n, 'bot off')
    return jsonify(brokers=bk.view(u['uid']))

@app.delete('/api/brokers/<name>')
@need(verified=True)
def brokers_del(u, name):
    n = bk.canon(name)
    if not n: return jsonify(error='Unknown broker'), 400
    if bk.drop(u['uid'], n): security_alerts.notice(u['uid'], '%s was disconnected' % n)          # N6e
    return jsonify(brokers=bk.view(u['uid']))

# ---------------- phone mode (assist): signals for people with only a phone ----------------
# ---- PM3: WhatsApp group delivery. The bridge program (the bot's own WhatsApp number) uses /api/wa/* with the secret key; the owner uses /api/admin/wa* ----
def _wa_auth():
    """None when the bridge's key is right, else the error answer."""
    if not wa.key_set(): return jsonify(error='The server has no usable WA_BRIDGE_KEY yet (it must be at least 16 characters).'), 503
    if not wa.key_ok(request.headers.get('X-WA-Key', '')): return jsonify(error='bad key'), 401
    return None

@app.post('/api/wa/groups')
def wa_groups():
    """The bridge sends the groups the bot number is in."""
    bad = _wa_auth()
    if bad: return bad
    n = wa.sync_groups(_j().get('groups')); st.put('wa_seen', int(time.time()))
    return jsonify(ok=True, groups=n)

@app.post('/api/wa/command')
def wa_command():
    """The bridge forwards a group message typed by the bot number itself: only the exact words .start signals / .stop signals count."""
    bad = _wa_auth()
    if bad: return bad
    j = _j(); cmd = wa.CMDS.get(str(j.get('text') or '').strip().lower())
    if j.get('from_me') is not True or not cmd: return jsonify(ok=False, reply='')
    ok, reply = wa.command(j.get('jid'), cmd)
    return jsonify(ok=ok, reply=reply)

@app.get('/api/wa/outbox')
def wa_outbox():
    """The bridge asks for the messages to send (each is handed out once, and offered again if it is not confirmed)."""
    bad = _wa_auth()
    if bad: return bad
    try: lim = int(request.args.get('limit') or 10)
    except ValueError: lim = 10
    return jsonify(messages=wa.claim(lim))

@app.post('/api/wa/ack')
def wa_ack():
    bad = _wa_auth()
    if bad: return bad
    j = _j(); return jsonify(ok=wa.ack(j.get('id'), j.get('ok') is True, j.get('err')))

@app.get('/api/admin/wa')
@need(admin=True)
def admin_wa(u):
    return jsonify(**wa.status())

@app.post('/api/admin/wa')
@need(admin=True)
def admin_wa_set(u):
    """The owner's choices: {on: true/false, sources: both/burst/bot, groups: {jid: true/false}}. Everything is checked before anything is saved."""
    j = _j()
    if 'on' in j and not isinstance(j['on'], bool): return jsonify(error='on must be true or false'), 400
    if 'sources' in j and j['sources'] not in assist.SOURCES: return jsonify(error='sources must be both, burst or bot'), 400
    if 'groups' in j and not (isinstance(j['groups'], dict) and all(isinstance(v, bool) for v in j['groups'].values())): return jsonify(error='groups must be {group id: true or false}'), 400
    if 'on' in j: st.put('wa_on', '1' if j['on'] else '0')
    if 'sources' in j: st.put('wa_sources', j['sources'])
    if 'groups' in j: wa.set_groups(j['groups'])
    return jsonify(**wa.status())

@app.post('/api/admin/wa/test')
@need(admin=True)
def admin_wa_test(u):
    ok, why = wa.test(_j().get('jid'))
    return (jsonify(ok=True, message=why) if ok else (jsonify(error=why), 400))

@app.get('/api/assist')
@need(verified=True)
def assist_get(u):
    if u['admin']: return jsonify(admin=True)
    s = assist.get(u['uid']); why = ''
    if not u['active']: why = 'Phone mode needs an active plan.'
    elif assist.other_bots(u['uid']): why = 'Your %s bot is on. Stop it first to use phone mode.' % assist.other_bots(u['uid'])[0]          # PM1: MT5, Deriv or Binance
    out = {**s, 'active': u['active'], 'why': why, 'sources': assist.sources()}          # PM2: the owner's choice, so the card can say it
    if u['active'] and s['on']: out.update(feed=assist.feed(u['uid']), stats=assist.stats(u['uid']), running=assist.running(u['uid']))
    return jsonify(out)

def _assist_do(u, fn):
    if u['admin']: return jsonify(error='The owner uses the EA, not phone mode.'), 400
    try: return jsonify(fn())
    except ValueError as e: return jsonify(error=str(e)), 400

@app.post('/api/assist/settings')
@need(verified=True, active=True)
def assist_set(u):
    j = _j(); on = j.get('on') if isinstance(j.get('on'), bool) else None
    was = assist.is_on(u['uid']); r = _assist_do(u, lambda: assist.save(u['uid'], on, j.get('balance'), j.get('risk')))
    if on is not None and on != was and not isinstance(r, tuple): system_alerts.monitor(u['uid'], on)          # N6b: kind 30
    return r

@app.post('/api/assist/take')
@need(verified=True, active=True)
def assist_take(u):
    if not u['admin'] and not assist.is_on(u['uid']): return jsonify(error='Turn phone mode on first.'), 400
    return _assist_do(u, lambda: assist.take(u['uid'], _j().get('id'), acct=_j().get('acct')))

@app.post('/api/assist/skip')
@need(verified=True)
def assist_skip(u): return _assist_do(u, lambda: assist.skip(u['uid'], _j().get('id')))

@app.post('/api/assist/result')
@need(verified=True)
def assist_result(u):
    j = _j(); return _assist_do(u, lambda: assist.result(u['uid'], j.get('id'), j.get('outcome'), j.get('pnl')))

@app.post('/api/admin/pass')
def admin_pass():
    """Trade the admin access pass for a 12-hour signed pass (backend/adminpass.py). Wrong tries are limited."""
    ip = (request.headers.get('X-Forwarded-For', '').split(',')[0].strip() or request.remote_addr or '?')
    tok, why, wait = ap.attempt(str(_j().get('code', ''))[:200], ip)
    if why == 'ok': return jsonify(token=tok, ttl=ap.TTL)
    if why == 'off': return jsonify(error='The access pass is not set up on this server.'), 400
    if why == 'locked': return jsonify(error='Too many wrong tries. Try again in %d minutes.' % (wait // 60 + 1)), 429
    return jsonify(error='Wrong access pass.'), 401

@app.post('/api/admin/settings')
@need(admin=True)
def admin_set(u):
    j = _j()
    for k, lo, hi in (('risk_pct', 0.1, 2.0), ('rr', 1.0, 4.0), ('max_stop_atr', 0.8, 5.0), ('auto_positions', 1, 5), ('stake_very_pct', 0, 50), ('stake_strong_pct', 0, 50), ('stake_max_risk_pct', 0.5, 25),
                     ('max_open', 1, 10), ('max_daily_loss_pct', 0, 20), ('max_weekly_loss_pct', 0, 40), ('max_losing_streak', 0, 20), ('streak_cooldown_h', 0, 72),
                     ('burst_ceiling', 2, 30), ('burst_big_score', 2, 10), ('burst_free_per_hour', 0, 12), ('burst_minute_per_hour', 1, 60), ('min_confluence', 1, 6), ('multi_min_score', 2, 10), ('auto_disable_min_trades', 5, 500),
                     ('auto_markets_max', 0, 10), ('max_trades_day', 0, 100), ('auto_target_usd', 0, 1000), ('practice_trades_needed', 0, 100),
                     ('news_before_min', 0, 240), ('news_after_min', 0, 240), ('cooldown_min', 0, 1440), ('max_ccy_exposure', 0, 10), ('multi_entries', 1, 10), ('regime_min_trades', 5, 500)):          # AU1: the six numbers that had no field, checked before anything is saved
                               # the three auto-mode numbers: checked before anything is saved
        if k in j:
            try: v = float(j[k])
            except (TypeError, ValueError): return jsonify(error='%s must be a number' % k), 400
            if not lo <= v <= hi: return jsonify(error='%s must be between %g and %g' % (k, lo, hi)), 400
    for k in ('btc_sunday_bounce', 'btc_short_pullback', 'orb_session', 'screen_on', 'chat_on', 'no_open_cap', 'manual_close'):          # BTC 6B switches: 0 or 1 only, checked before anything is saved
        if k in j and str(j[k]) not in ('0', '1'): return jsonify(error='%s must be 0 or 1' % k), 400
    if 'phone_sources' in j and j['phone_sources'] not in assist.SOURCES: return jsonify(error='phone_sources must be both, burst or bot'), 400          # PM2: checked before anything is saved
    for k, v in j.items():
        if k in st.DEFAULTS and k != 'plans': st.put(k, v)          # plans have their own checked route (/api/admin/plans)
    return jsonify({k: st.get(k) for k in st.DEFAULTS})

@app.get('/api/status')
@need(active=True)
def status(u):
    """Everything the Bot tab's gates card shows, from the real gate code."""
    sc = _mine(u); a = st.acct(sc); now = time.time(); bal = float(a.get('balance') or 0); since = risk.day_since(sc)
    dpnl = st.q("SELECT COALESCE(SUM(pnl),0) p FROM signals WHERE closed>=? AND COALESCE(uid,'')=?", (since, sc), True)['p']
    ok, why = risk.global_gate(uid=sc)
    nh = news.next_high(now)
    return jsonify(bot=links.bot_on(sc), ea_online=now - a.get('seen', 0) < 120, can_trade=ok, why=why,
                   day_loss_pct=round(max(0, -dpnl) / bal * 100, 2) if bal else 0, day_loss_limit=userlim.val(sc, 'daily_loss'),
                   open=risk.open_count(sc, a), max_open=limits.max_open(sc), news_next=nh, news_loaded=news.loaded(),
                   news_lock=max(userlim.news(sc)) > 0, exposure=risk.exposure(sc), demo=a.get('demo'),
                   strategies=[f.__name__ for f in __import__('backend.strategies', fromlist=['ALL']).ALL], off=[x for x in (st.get('strategies_off') or '').split(',') if x])

@app.get('/api/news')
def news_list():
    """FD3: public, read-only. The real week's high and medium impact events still ahead (same feed as the news lock). loaded=false means the feed could not be read yet."""
    ev = news.upcoming()
    return jsonify(loaded=news.loaded(), events=ev)

@app.get('/api/bridge')
@need(verified=True)
def bridge_api(u):
    """Section 7: is the MT5 bridge reporting, which account, demo or real, and plain setup help (nothing made up)."""
    site = (os.getenv('BASE_URL') or '').strip().rstrip('/')
    if not site.startswith('http'): site = request.host_url.rstrip('/'); site = site.replace('http://', 'https://') if 'localhost' not in site and '127.0.0.1' not in site else site
    return jsonify(bridge.describe(u['uid'], bool(u['admin']), _paid(u['uid']), site))

def _site():
    site = (os.getenv('BASE_URL') or '').strip().rstrip('/')
    if not site.startswith('http'): site = request.host_url.rstrip('/'); site = site.replace('http://', 'https://') if 'localhost' not in site and '127.0.0.1' not in site else site
    return site

def _installed_ver(u):
    a = st.acct('' if u['admin'] else u['uid']) or {}; v = str(a.get('ver') or '')
    return v if re.fullmatch(r'\d{1,2}\.\d{1,3}', v) else None

@app.get('/api/ea/info')
@need(verified=True, active=True)
def ea_info(u):
    """EA1: the newest SpaceXBridge version, what changed, the version this person's MT5 reports, and click-by-click steps. Subscribers (and the owner) only."""
    site = _site(); out = eafile.info(site, _installed_ver(u)); out['steps'] = eafile.steps(site, bool(u['admin'])); out['site'] = site
    return jsonify(out)

@app.get('/api/ea/code')
@need(verified=True, active=True)
def ea_code(u):
    """EA1: the MQ5 source to paste into MetaEditor (always the newest). Subscribers (and the owner) only. The personal key is never in it."""
    src = eafile.code(_site()); r = jsonify(version=eafile.version(src), code=src)
    r.headers['Cache-Control'] = 'no-store'; return r

@app.get('/api/connections')
@need(verified=True)
def connections_api(u):
    """Section R2: for Deriv and for the MT5 bridge: really connected or not, the checks, and the first thing to fix (nothing made up, no secrets)."""
    site = (os.getenv('BASE_URL') or '').strip().rstrip('/')
    if not site.startswith('http'): site = request.host_url.rstrip('/'); site = site.replace('http://', 'https://') if 'localhost' not in site and '127.0.0.1' not in site else site
    return jsonify(connwhy.snapshot(u['uid'], bool(u['admin']), _paid(u['uid']), site))

@app.get('/api/botstate')
@need(verified=True)
def botstate_api(u):
    """Section 4: is the bot running, and if it is not trading, why (plain words, from the real gates)."""
    out = botstate.explain(u['uid'], bool(u['admin']), _paid(u['uid']))
    try: out['fix'] = botstate.fix_for(out.get('code'), u['uid'])          # SF1
    except Exception as e: print('fix_for failed', str(e)[:80])
    d = st.q("SELECT 1 FROM broker_links WHERE uid=? AND broker='Deriv'", (u['uid'],), True)
    if d:
        row = next((r for r in bk.view(u['uid']) if r['name'] == 'Deriv'), {})
        out['deriv'] = {'on': bool(bk.bot_flag(u['uid'], 'Deriv')), 'why': row.get('why')}
    return jsonify(out)

@app.get('/api/screen/status')
@need(verified=True)
def screen_status(u):
    """SC1: is the screen assistant on, and how many reads are left today (trade and learn)."""
    return jsonify(screenread.status(u['uid'], bool(u['active'])))

@app.post('/api/screen/read')
@need(verified=True)
def screen_read(u):
    """SC1: one picture (base64 JPEG) in, the AI's read of the chart plus what the bot says about it out. Nothing is placed. The picture is never stored."""
    if (request.content_length or 0) > screenread.MAX_BODY: return jsonify(error='That picture is too big. Send one under about 600 KB.'), 413
    j = _j(); code, out = screenread.handle(u['uid'], str(j.get('context') or 'trade'), bool(u['active']), j.get('image'))
    return jsonify(out), code

@app.get('/api/chat/status')
@need(verified=True)
def chat_status(u):
    """CH3: is the chat on, may this person use it, how many messages are left today. Never shows a key."""
    return jsonify(chatmodel.status(u['uid'], True, bool(u.get('admin'))))          # CH5: the owner also sees the day's totals (numbers only)

@app.post('/api/chat')
@need(verified=True)
def chat_send(u):
    """CH3: the typed conversation in, the answer streamed back as server-sent events ({t} pieces, then {done}). Paid plans only, daily cap, nothing stored but a count."""
    if (request.content_length or 0) > chatmodel.MAX_BODY_ATT: return jsonify(error='That message is too long.'), 413
    j = _j()          # CH6: a big body is allowed only when pictures or a PDF come with it
    if (request.content_length or 0) > chatmodel.MAX_BODY and not (j.get('pdfs') or j.get('images')): return jsonify(error='That message is too long.'), 413
    code, out = chatmodel.prepare(u['uid'], True, j)
    if code != 200: return jsonify(error=out), code
    site = (os.getenv('BASE_URL') or '').strip().rstrip('/')          # CH4: same site address the Connect tab uses
    return Response(stream_with_context(chatmodel.sse(out, system=chatmodel.system_for(u['uid'], bool(u.get('admin')), _paid(u['uid']), site) + chatextra.system(u['uid'], bool(u.get('admin')), j, out), actor=(None if (j.get('docs') or j.get('pdfs') or j.get('images')) else (u['uid'], bool(u.get('admin')))))), mimetype='text/event-stream', headers={'Cache-Control': 'no-cache, no-transform', 'X-Accel-Buffering': 'no'})

@app.post('/api/chat/act')
@need(verified=True)
def chat_act(u):
    """CH7: the person taps Confirm (or Cancel) on a card the chat showed. One pending change per person, single use, 10 minutes. Only the short list in backend/chatact.py can ever be applied."""
    from . import chatact
    if not chatmodel.on(): return jsonify(error='The chat is switched off right now.'), 503
    j = _j(); code, out = chatact.confirm(u['uid'], bool(u.get('admin')), j.get('id'), j.get('cancel') is True)
    return jsonify(out), code

@app.get('/api/chat/strategies')
@need(verified=True)
def chat_strats(u):
    """CH13: this person's saved strategies (their own only; all are OFF and demo only)."""
    return jsonify(strategies=stratlab.listing(u['uid']))

@app.delete('/api/chat/strategies/<name>')
@need(verified=True)
def chat_strat_del(u, name):
    """CH13: delete one saved strategy of this person. Works even when the chat is switched off."""
    return jsonify(ok=True, removed=stratlab.delete(u['uid'], name))

@app.get('/api/chat/saved')
@need(verified=True)
def chat_saved_list(u):
    """CH8: this person's saved chats (titles only), newest first. Only their own."""
    return jsonify(chats=chatsave.listing(u['uid']))

@app.get('/api/chat/saved/<cid>')
@need(verified=True)
def chat_saved_get(u, cid):
    """CH8: one saved chat of this person. Somebody else's chat (or an unknown id) is simply not found."""
    r = chatsave.get(u['uid'], cid)
    return (jsonify(r), 200) if r else (jsonify(error='That chat was not found.'), 404)

@app.post('/api/chat/saved')
@need(verified=True)
def chat_saved_put(u):
    """CH8: save or update one chat: {id?, messages:[{role, content}]}. Typed words and answers only (never attachments)."""
    if (request.content_length or 0) > 300_000: return jsonify(error='That chat is too long to save.'), 413
    j = _j(); code, out = chatsave.save(u['uid'], j.get('id'), j.get('messages'))
    return jsonify(out), code

@app.delete('/api/chat/saved/<cid>')
@need(verified=True)
def chat_saved_del(u, cid):
    """CH8: delete one saved chat of this person."""
    return jsonify(ok=True, removed=chatsave.delete(u['uid'], cid))

@app.delete('/api/chat/saved')
@need(verified=True)
def chat_saved_clear(u):
    """CH8: the Clear button: delete every saved chat of this person. Works even when the chat is switched off."""
    return jsonify(ok=True, removed=chatsave.clear(u['uid']))

@app.get('/api/course')
@need(verified=True)
def course_get(u):
    """C2: the learning path. Lessons unlock one by one; the right answers stay on the server."""
    return jsonify(course.view(u['uid']))

@app.post('/api/course/quiz')
@need(verified=True)
def course_quiz(u):
    j = _j()
    try: r = course.grade(u['uid'], str(j.get('lesson') or ''), j.get('answers'))
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, 'lesson': str(j.get('lesson'))[:20], 'score': r['score']})
    return jsonify(r)

@app.get('/api/admin/testlab')
@need(admin=True)
def testlab_list(u):
    """Test Lab: the fake cases, only for an admin and only while TEST_LAB=1."""
    return jsonify(on=testlab.enabled(), cases=testlab.cases() if testlab.enabled() else [])

@app.post('/api/admin/testlab/run')
@need(admin=True)
def testlab_run(u):
    """Test Lab: hands back the words of one fake case. Writes nothing, trades nothing."""
    r, why = testlab.run(_j().get('case'))
    if why: return jsonify(error=why), (403 if not testlab.enabled() else 400)
    return jsonify(r)

@app.get('/api/deriv/login')
@need(verified=True)
def deriv_login(u):
    """C-AUTH 1: the address of Deriv's own login page for this person (PKCE, trade scope only)."""
    url, why = deriv_oauth.start(u['uid'])
    if why: return jsonify(error=why), 503
    return jsonify(url=url)

@app.get('/auth/deriv/callback')
def deriv_callback():
    """Deriv sends the browser back here. The person is found from the one-time state, never from the address."""
    ok, _ = deriv_oauth.finish(request.args.get('state', ''), request.args.get('code', ''), request.args.get('error', ''))
    return redirect('/?deriv=' + ('ok' if ok else 'fail') + '#connect')

@app.get('/api/deriv/login-status')
@need(verified=True)
def deriv_login_status(u): return jsonify(deriv_oauth.status(u['uid']))

@app.get('/api/guide')
@need(verified=True)
def guide_get(u):
    """C4: the cartoon how-to steps (same text the PDF guide will use)."""
    return jsonify(guide.view())

@app.get('/api/path')
@need(verified=True)
def path_get(u):
    """C3: the road to Real (lessons + practice trades), badges, and which ones are new."""
    return jsonify(roadmap.view(u['uid'], bool(u['admin'])))

@app.post('/api/path/seen')
@need(verified=True)
def path_seen(u):
    return jsonify(ok=True, seen=roadmap.seen(u['uid']))

def _binance_bot(u, on):
    """5B-2b: the Bot tab's Start / Stop for Binance (testnet). None if fine, or (message, status). Stop never fails."""
    r = st.q("SELECT status FROM broker_links WHERE uid=? AND broker='Binance'", (u['uid'],), True)
    if not r: return ('Save your Binance testnet key on the Connect tab first.', 400) if on else None
    if on and r['status'] != 'verified': return 'Your Binance key is not checked yet. Save it again to check it.', 400
    if on and bk.mode(u['uid'], 'Binance') == 'real': return 'Real-money Binance trading is not available yet.', 400
    bk.set_bot(u['uid'], 'Binance', on)
    if on: binance_bot.kick(u['uid'], _scan, _paid)
    else: bk.set_why(u['uid'], 'Binance', 'bot off')
    return None

def _deriv_bot(u, on):
    """The Bot tab's Start / Stop also drives Deriv when this person has a Deriv token. None if fine, or (message, status) if it cannot start."""
    r = st.q("SELECT status FROM broker_links WHERE uid=? AND broker='Deriv'", (u['uid'],), True)
    if not r: return None
    if on and r['status'] != 'verified': return 'Your Deriv token is not checked yet. Save it again to check it.', 400
    bk.set_bot(u['uid'], 'Deriv', on)
    if on: deriv.kick(u['uid'], _scan, _paid)
    else: bk.set_why(u['uid'], 'Deriv', 'bot off')
    return None

@app.post('/api/bot')
@need(verified=True)
def bot_switch(u):
    """Section 4: the Bot tab's Start / Stop. The owner switches the owner's EA; everyone else switches their own link (plan and Phone-mode rules as before)."""
    on = _j().get('on') is True
    m5 = dv = True          # Start / Stop reaches every platform this person has connected; nothing is paused for choosing another
    bn = (not on) or bool(st.q("SELECT 1 FROM broker_links WHERE uid=? AND broker='Binance'", (u['uid'],), True))
    if u['admin']:
        if m5: st.put('bot_enabled', '1' if on else '0')
        learn.log(u['uid'], 'setting', data={'path': request.path, 'on': on})
        if dv: _deriv_bot(u, on)
        be = _binance_bot(u, on) if bn else None
        if be: return jsonify(error=be[0]), be[1]
        return jsonify(ok=True, **botstate.explain(u['uid'], True))
    if on and not u['active']: return jsonify(error='subscription required'), 402
    if on and assist.is_on(u['uid']): return jsonify(error='Turn off Phone mode first, so the same signal is not traded twice.'), 400
    has_mt5 = bool(links.get(u['uid']))
    if not has_mt5 and not st.q("SELECT 1 FROM broker_links WHERE uid=? AND broker IN('Deriv','Binance')", (u['uid'],), True): return jsonify(error='Make your MT5 key on the Connect tab first.'), 400
    if has_mt5 and m5: links.set_bot(u['uid'], on)
    err = _deriv_bot(u, on) if dv else None
    err = err or (_binance_bot(u, on) if bn else None)
    if err and not (has_mt5 and m5): return jsonify(error=err[0]), err[1]
    learn.log(u['uid'], 'setting', data={'path': request.path, 'on': on})
    return jsonify(ok=True, **botstate.explain(u['uid'], False, _paid(u['uid'])))

@app.get('/api/live')
@need(verified=True)
def live_api(u):
    """Section 3: the person's own live numbers (balance, equity, today, open trades). No secrets in the answer."""
    return jsonify(livestats.snapshot(u['uid'], bool(u['admin'])))

@app.get('/api/activity')
@need(verified=True)
def activity_api(u):
    """AC1: what the bot is doing right now + the live feed of its checks, for the Journal tab."""
    return jsonify(activity.snapshot(u['uid'], bool(u['admin']), _paid(u['uid'])))

@app.get('/api/journal')
@need(verified=True)
def journal_api(u):
    """Section 6: the person's own closed trades + the numbers from them. ?broker=Deriv|MT5 (default all), ?result=win|loss (list only; the numbers always cover every trade)."""
    return jsonify(journal.snapshot(u['uid'], bool(u['admin']), request.args.get('broker', ''), request.args.get('result', 'all')))

@app.get('/api/pnl')
@need(verified=True)
def pnl_api(u):
    """Section 9A: the person's own profit and loss (today, 7 days, all time, win rate, profit curve) from their closed trades. ?broker=Deriv|MT5 (default all)."""
    return jsonify(pnlcard.snapshot(u['uid'], bool(u['admin']), request.args.get('broker', '')))

@app.post('/api/pnl/reset')
@need(verified=True)
def pnl_reset_api(u):
    """Section 6: the Reset today button. Only moves where 'today' starts for this person's Profit and loss card and Live card. Nothing is deleted and the
    risk limits keep reading the real day. {"undo": true} puts the day back. ?broker is not needed: the body may carry {"broker": "Deriv"} for the card's picker."""
    j = _j()
    if j.get('undo'): pnlreset.clear(u['uid'])
    else: pnlreset.reset(u['uid'])
    return jsonify(pnlcard.snapshot(u['uid'], bool(u['admin']), str(j.get('broker') or '')[:20]))

@app.post('/api/admin/clear-trades')
@need(admin=True)
def clear_trades_api(u):
    """Owner only: delete this owner's FINISHED trades (closed / cancelled / expired) so the Journal and Stats restart from zero. Open and waiting trades are
    kept. Rows another person's phone-mode log still points at are kept too. Body must be {"confirm": "CLEAR"}. Not undoable."""
    j = _j()
    if str(j.get('confirm') or '') != 'CLEAR': return jsonify(error='send {"confirm": "CLEAR"}'), 400
    uid = u['uid'] or ''
    base = "FROM signals WHERE COALESCE(uid,'') IN (?,?) AND COALESCE(status,'') NOT IN (?,?,?)"
    args = ('', uid, 'open', 'pending', 'sent')
    try: ids = [r['id'] for r in st.q('SELECT id ' + base + ' AND id NOT IN (SELECT sid FROM assist_log WHERE uid<>?)', args + (uid,))]
    except Exception: ids = [r['id'] for r in st.q('SELECT id ' + base, args)]
    n = 0
    for i in range(0, len(ids), 200):
        part = ids[i:i + 200]; ph = ','.join('?' * len(part))
        n += st.x('DELETE FROM signals WHERE id IN (%s)' % ph, tuple(part), count=True) or 0
        st.x('DELETE FROM kv WHERE k IN (%s)' % ph, tuple('closedby:%s' % x for x in part))
    if uid:
        try: st.x('DELETE FROM assist_log WHERE uid=?', (uid,))
        except Exception: pass
    st.x('DELETE FROM kv WHERE k=?', ('pnlreset:%s' % uid,))
    return jsonify(ok=True, trades=n)

def _may_reset(u):
    """RS1: the owner, or anyone on a confirmed demo account. A real account keeps its loss limits."""
    return bool(u['admin']) or st.acct(u['uid'] or '').get('demo') is True

@app.post('/api/risk/reset-day')
@need(verified=True)
def risk_reset_day_api(u):
    """RS1: today's loss count starts again from now. The daily loss limit stays on for every new loss."""
    if not _may_reset(u): return jsonify(error='On a real account the daily loss limit cannot be restarted here. Ask the owner.'), 403
    uid = _mine(u); st.put('dayok:' + uid, int(time.time()) + 1)
    return jsonify(ok=True)

@app.post('/api/stats/reset')
@need(verified=True)
def stats_reset_api(u):
    """RS1: a person deletes THEIR OWN finished trades and starts from zero. Open and waiting trades stay. Owner: use Clear all trades."""
    if u['admin']: return jsonify(error='Owner: use Clear all trades.'), 400
    if not _may_reset(u): return jsonify(error='On a real account the stats cannot be reset here. Ask the owner.'), 403
    uid = u['uid'] or ''
    if not uid: return jsonify(error='No account'), 400
    ids = [r['id'] for r in st.q("SELECT id FROM signals WHERE COALESCE(uid,'')=? AND COALESCE(status,'') NOT IN (?,?,?)", (uid, 'open', 'pending', 'sent'))]
    n = 0
    for i in range(0, len(ids), 200):
        part = ids[i:i + 200]; ph = ','.join('?' * len(part))
        n += st.x('DELETE FROM signals WHERE id IN (%s)' % ph, tuple(part), count=True) or 0
        st.x('DELETE FROM kv WHERE k IN (%s)' % ph, tuple('closedby:%s' % x for x in part))
    for k in ('pnlreset:%s' % uid, 'dayok:%s' % uid):
        st.x('DELETE FROM kv WHERE k=?', (k,))
    return jsonify(ok=True, trades=n)

@app.post('/api/stats/restart')
@need(verified=True)
def stats_restart_api(u):
    """RS2: the Journal numbers count from now. {"undo": true} counts everything again. Deletes nothing and touches no limit."""
    key = 'statsfrom:%s' % (u['uid'] or '')
    if _j().get('undo'): st.x('DELETE FROM kv WHERE k=?', (key,))
    else: st.put(key, int(time.time()) + 1)
    return jsonify(ok=True)

@app.get('/api/mylimits')
@need(verified=True)
def mylimits_api(u):
    """RS5: this person's own limits, with the plain-words guide for each."""
    return jsonify(userlim.view(_mine(u)))

@app.post('/api/mylimits')
@need(verified=True)
def mylimits_save_api(u):
    """RS5: save this person's limits ({key: number}, 0 = off) or go back to the start values ({"reset": true})."""
    j = _j(); uid = _mine(u)
    try: return jsonify(userlim.reset(uid) if j.get('reset') else userlim.save(uid, j))
    except ValueError as e: return jsonify(error=str(e)), 400

@app.get('/api/trade/<int:tid>')
@need(verified=True)
def trade_api(u, tid):
    """Section 9B: one of the person's own closed trades with the prices the server really stored and the candles it still holds (the pop-up chart)."""
    d = tradeview.detail(u['uid'], bool(u['admin']), tid)
    return (jsonify(d), 200) if d else (jsonify(error='trade not found'), 404)

@app.get('/api/stats')
@need(active=True)
def stats_api(u): return jsonify(summary=stats.summary(_mine(u)), by_strategy=stats.by_strategy(_mine(u)))

@app.get('/api/admin/brain')
@need(admin=True)
def admin_brain(u): return jsonify(summary=learn.summary(), by_strategy=learn.by_strategy())

@app.get('/api/admin/strategies')
@need(admin=True)
def admin_strategies(u):
    """Every strategy with a readable name, description, group, on/off, and the results of all users' closed trades."""
    from . import strategies as S
    off = {x for x in (st.get('strategies_off') or '').split(',') if x}
    solo = {x for x in (st.get('strategies_solo') or '').split(',') if x}
    return jsonify(si.listing([f.__name__ for f in S.ALL], S.TREND, S.REVERSION, off, learn.by_strategy(), solo))

@app.get('/api/regimes')
@need(verified=True)
def regimes_mine(u):
    """SW2: strategy switching by market type, in plain view. The automatic part (ADX limits from brain.evaluate) always runs; the learned switch is the owner's
    setting OR this person's own choice (prefs 'regime'), and Auto settings turns it off. Rows = this person's closed trades by strategy and market type."""
    import inspect
    from . import strategies as S
    sc = _mine(u); mine = bool(prefs.get(sc)['regime']); owner = st.get('regime_switch') == '1'; auto = bool(automode.on()); on = (owner or mine) and not auto
    mt = max(stats.MIN_FLOOR, int(st.fget('regime_min_trades'))); weak = stats.regime_off(sc, mt); rows = []
    for n, cells in sorted(stats.by_regime(sc).items()):
        for rg, c in sorted(cells.items()):
            w = rg in weak.get(n, ()); rows.append(dict(c, strategy=n, name=si.name(n), group=si.group(n, S.TREND, S.REVERSION), regime=rg, weak=w, paused=bool(w and on)))
    mk, age = '', None; last = botstate._last(sc)
    if last:
        m = re.search(r'Market: [^.]*\.', str(last.get('w') or ''))
        if m: mk = m.group(0); age = max(0, int(time.time()) - int(last.get('t') or 0))
    pr = inspect.signature(brain.evaluate).parameters
    return jsonify(owner=owner, mine=mine, auto=auto, active=on, min_trades=mt, adx_quiet=pr['adx_trend_min'].default, adx_strong=pr['adx_rev_max'].default, market=mk, market_age=age, rows=rows)

@app.get('/api/admin/regimes')
@need(admin=True)
def admin_regimes(u):
    """R3: how each strategy did in each market regime (the owner's closed trades that saved their regime), and which ones the learned switch has turned off."""
    mt = max(stats.MIN_FLOOR, int(st.fget('regime_min_trades'))); off = stats.regime_off(_mine(u), mt); rows = []
    for n, cells in sorted(stats.by_regime(_mine(u)).items()):
        for rg, c in sorted(cells.items()): rows.append(dict(c, strategy=n, name=si.name(n), regime=rg, off=rg in off.get(n, ())))
    return jsonify(switch=st.get('regime_switch') == '1', min_trades=mt, rows=rows)

@app.post('/api/admin/plans')
@need(admin=True)
def admin_plans(u):
    try: return jsonify(pay.set_plans(_j().get('plans') or []))
    except (ValueError, TypeError, KeyError, AttributeError): return jsonify(error='bad plans'), 400

@app.get('/api/admin/feed')
@need(admin=True)
def admin_feed_get(u): return jsonify(feed.status())

@app.post('/api/admin/feed')
@need(admin=True)
def admin_feed_set(u):
    j = _j()
    if j.get('check'): return jsonify(feed.check())
    if 'on' in j:
        if not isinstance(j['on'], bool): return jsonify(error='on must be true or false'), 400
        st.put('feed_on', '1' if j['on'] else '0')
        if j['on']: threading.Thread(target=lambda: feed.tick(_scan), daemon=True).start()       # first round now, not in a minute
    return jsonify(feed.status())

@app.get('/api/admin/screenmodel')
@need(admin=True)
def admin_screenmodel_get(u): return jsonify(screenread.vm.status())

@app.post('/api/admin/screenmodel')
@need(admin=True)
def admin_screenmodel_set(u):
    """SC1b: pick the AI provider / model that reads chart pictures, or {check:true} to test it. Keys are env vars on Render and never pass through here."""
    j = _j()
    if j.get('check'): return jsonify(screenread.check_model())
    ok, err = screenread.vm.configure(j)
    if not ok: return jsonify(error=err), 400
    return jsonify(screenread.vm.status())

@app.get('/api/admin/btc')
@need(admin=True)
def admin_btc_get(u): return jsonify(btc_switch.status())

@app.post('/api/admin/btc')
@need(admin=True)
def admin_btc_set(u):
    j = _j()
    if 'on' in j:
        if not isinstance(j['on'], bool): return jsonify(error='on must be true or false'), 400
        if 'weekend_only' in j and not isinstance(j['weekend_only'], bool): return jsonify(error='weekend_only must be true or false'), 400
        btc_switch.set_on(j['on'], j.get('weekend_only', True))
    return jsonify(btc_switch.status())

@app.get('/api/admin/markets')
@need(admin=True)
def admin_markets_get(u): return jsonify(markets.status())

@app.post('/api/admin/markets')
@need(admin=True)
def admin_markets_set(u):
    j = _j()
    if 'weekend_only' in j and not isinstance(j['weekend_only'], bool): return jsonify(error='weekend_only must be true or false'), 400
    if 'symbols' in j:
        try: markets.set_symbols(j['symbols'], j.get('weekend_only'))
        except ValueError as e: return jsonify(error=str(e)), 400
    return jsonify(markets.status())

@app.get('/api/admin/weekend')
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
def limits_get(u): return jsonify(limits.view(_mine(u)))

@app.post('/api/limits')
@need(verified=True)
def limits_set(u):
    j = _j()
    try: out = limits.save(_mine(u), j.get('max_trades'), j.get('streak'), j.get('max_open'), j.get('ceiling') if u['admin'] else None)
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, **{k: v for k, v in j.items() if k in ('max_trades', 'streak', 'max_open', 'ceiling')}})
    return jsonify(out)

@app.get('/api/prefs')
@need(verified=True)
def prefs_get(u):
    sc = _mine(u); from . import strategies as S
    p = prefs.get(sc); hot = scale.hot(sc)
    return jsonify(prefs=p, strategies=[{'id': f.__name__, 'name': si.name(f.__name__), 'about': si.desc(f.__name__)} for f in S.ALL],
                   ceiling=limits.ceiling(), scale_now={'on': hot[0], 'why': hot[1]}, owner_entries=multi._g('multi_entries', 1))

@app.post('/api/prefs')
@need(verified=True)
def prefs_set(u):
    j = _j()
    try: out = prefs.save(_mine(u), j)
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, **{k: v for k, v in j.items() if k in ('min_conf', 'entries', 'alone', 'scale')}})
    return jsonify(prefs=out)

@app.get('/api/markets')
@need(verified=True)
def mk_get(u): return jsonify(mt5_markets.view('' if u.get('admin') else u['uid']))          # PL6: the owner's own MT5 EA runs under scope ''

@app.post('/api/markets')
@need(verified=True)
def mk_set(u):
    j = _j(); sc = '' if u.get('admin') else u['uid']
    if not isinstance(j, dict): return jsonify(error='Send the choice as an object'), 400
    try:
        if isinstance(j.get('markets'), list): mt5_markets.set_list(sc, j['markets'])          # MK3: the ticked list
        else: mt5_markets.switch(sc, j.get('to', ''), j.get('mode', 'only'))
    except ValueError as e: return jsonify(error=str(e)), 400
    return jsonify(mt5_markets.view(sc))

@app.get('/api/burst')
@need(verified=True)
def burst_get(u): return jsonify(burst.view(burst_scope.scope(u)))          # BT9

@app.post('/api/burst')
@need(verified=True)
def burst_set(u):
    j = _j()
    sc = burst_scope.scope(u)          # BT9
    try: out = burst.save(sc, j)
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, **{k: v for k, v in j.items() if k in burst.KEYS}})
    return jsonify(burst.view(sc))

@app.get('/api/presets')
@need(verified=True)
def presets_get(u): return jsonify(presets.status(_mine(u)))          # the owner gets owner=True and no tap (backend/presets.py)

@app.post('/api/presets')
@need(verified=True)
def presets_set(u):
    j = _j(); sc = _mine(u)
    if not isinstance(j, dict): return jsonify(error='Send the choice as an object'), 400
    try: out = presets.undo(sc) if j.get('undo') is True else presets.apply(sc, j.get('tier'))
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, 'preset': 'undo' if j.get('undo') is True else out['active']})
    return jsonify(out)

# ---------------- share code: copy all my bot settings to a friend's account (backend/sharecode.py) ----------------
def _share_scopes(u): return _mine(u), burst_scope.scope(u)          # same scopes the cards use: prefs / limits / group / cycle, and the burst card

@app.get('/api/sharecode')
@need(verified=True)
def share_status(u):
    sc, bsc = _share_scopes(u); return jsonify(sharecode.status(sc, bsc))

@app.post('/api/sharecode/make')
@need(verified=True)
def share_make(u):
    sc, bsc = _share_scopes(u)
    return jsonify(sharecode.make(sc, bsc, _j().get('name')))

@app.post('/api/sharecode/check')
@need(verified=True)
def share_check(u):
    sc, bsc = _share_scopes(u)
    try: return jsonify(sharecode.check(sc, bsc, _j().get('code')))
    except ValueError as e: return jsonify(error=str(e)), 400

@app.post('/api/sharecode/load')
@need(verified=True)
def share_load(u):
    sc, bsc = _share_scopes(u)
    try: out = sharecode.load(sc, bsc, _j().get('code'))
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, 'sharecode': 'load'})
    return jsonify(out)

@app.post('/api/sharecode/undo')
@need(verified=True)
def share_undo(u):
    sc, bsc = _share_scopes(u)
    try: out = sharecode.undo(sc, bsc)
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, 'sharecode': 'undo'})
    return jsonify(out)

@app.get('/api/streak')
@need(verified=True)
def streak_get(u): return jsonify(streakreq.status(_mine(u)))          # the person's losing-streak pause and their request (backend/streakreq.py)

@app.post('/api/streak/request')
@need(verified=True)
def streak_ask(u):
    try: out = streakreq.request(_mine(u))
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path})
    return jsonify(out)

@app.get('/api/admin/streak')
@need(admin=True)
def streak_list(u): return jsonify(streakreq.listing())

@app.post('/api/admin/streak')
@need(admin=True)
def streak_decide(u):
    j = _j()
    if not isinstance(j.get('uid'), str) or not isinstance(j.get('approve'), bool): return jsonify(error='Send uid and approve (true or false)'), 400
    try: out = streakreq.decide(j['uid'], j['approve'], j.get('note', ''))
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'] or 'owner', 'setting', data={'path': request.path, 'approve': j['approve'], 'for': j['uid']})
    return jsonify(out)

@app.get('/api/live/why')          # LIVE2: why is the phone notification not showing
@need(verified=True)
def live_why(u):
    from . import live
    ok, why = live.explain(u['uid']); return jsonify(ok=ok, why=why)

@app.get('/api/groupcap')
@need(verified=True)
def gcap_get(u): return jsonify(groupcap.view(_mine(u)))

@app.post('/api/groupcap')
@need(verified=True)
def gcap_set(u):
    j = _j()
    try: groupcap.save(_mine(u), j)
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, **{k: v for k, v in j.items() if k in groupcap.KEYS}})
    return jsonify(groupcap.view(_mine(u)))

@app.get('/api/inbox')          # TB1: the bell at the top of the app
@need()
def inbox_get(u): return jsonify(inbox_mod.view(u['uid']))

@app.post('/api/inbox/seen')
@need()
def inbox_seen(u):
    inbox_mod.mark_seen(u['uid']); return jsonify(inbox_mod.view(u['uid']))

@app.post('/api/inbox/clear')
@need()
def inbox_clear(u):
    inbox_mod.clear(u['uid']); return jsonify(inbox_mod.view(u['uid']))

@app.get('/api/quickprofit')          # QP1: take small profits
@need(verified=True)
def qp_get(u): return jsonify(quickprofit.view(_mine(u)))

@app.post('/api/quickprofit')
@need(verified=True)
def qp_set(u):
    j = _j()
    try: quickprofit.save(_mine(u), j)
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, **{k: v for k, v in j.items() if k in quickprofit.KEYS}})
    return jsonify(quickprofit.view(_mine(u)))

@app.get('/api/cycle')          # CY1: Auto-cycle choices
@need(verified=True)
def cycle_get(u): return jsonify(cycle.view(_mine(u)))

@app.post('/api/cycle')
@need(verified=True)
def cycle_set(u):
    j = _j()
    try: cycle.save(_mine(u), j)
    except ValueError as e: return jsonify(error=str(e)), 400
    learn.log(u['uid'], 'setting', data={'path': request.path, **{k: v for k, v in j.items() if k in cycle.KEYS}})
    return jsonify(cycle.view(_mine(u)))

@app.post('/api/admin/testprice')
@need(admin=True)
def admin_testprice(u):
    j = _j()
    try: return jsonify(pay.set_test_plan(j.get('kes'), j.get('usd'), 1 if j.get('days') is None else j.get('days'), bool(j.get('off'))))
    except (ValueError, TypeError, KeyError, AttributeError): return jsonify(error='Enter KES 1 or more, USD 0.01 or more, and days 1 to 3650'), 400

@app.post('/api/admin/grant')
@need(admin=True)
def admin_grant(u):
    j = _j(); em = str(j.get('email', '')).strip().lower()
    try: days = int(j.get('days', 0))
    except (TypeError, ValueError): days = 0
    r = st.q('SELECT uid FROM users WHERE lower(email)=?', (em,), True)
    if not r or not (0 < days <= 3650): return jsonify(error='user not found (they must sign in once) or bad days'), 400
    pay.activate(r['uid'], None, days); return jsonify(ok=True)

@app.get('/api/admin/subscribers')
@need(admin=True)
def admin_subs(u):
    names = {p['id']: p['name'] for p in pay.plans()}
    rows = st.q("SELECT u.email,u.name,u.plan_until,u.created,(SELECT p.plan FROM payments p WHERE p.uid=u.uid AND p.status='paid' ORDER BY p.created DESC LIMIT 1) AS plan "
                "FROM users u ORDER BY u.plan_until DESC, u.created DESC LIMIT 200")
    return jsonify([{'email': r['email'] or '', 'name': r['name'] or '', 'plan_until': int(r['plan_until'] or 0), 'created': int(r['created'] or 0),
                     'plan': names.get(r['plan'], r['plan'] or '')} for r in rows])

@app.post('/api/admin/revoke')
@need(admin=True)
def admin_revoke(u):
    em = str(_j().get('email', '')).strip().lower()
    n = st.x('UPDATE users SET plan_until=0 WHERE lower(email)=?', (em,), True)
    return jsonify(ok=True) if n else (jsonify(error='user not found'), 400)

# ---------------- payments ----------------
@app.get('/api/admin/health')
@need(admin=True)
def admin_health(u):
    h = pay.health(); bad = list(h.get('problems') or [])
    if not bk.ready(): bad.append('BROKER_KEY is missing (16+ characters). Nobody can link a Deriv or Binance key.')
    if not deriv.ON(): bad.append('DERIV_APP_ID (or DERIV_CLIENT_ID) is missing. The Deriv bot cannot trade for anyone.')
    try: beat = int(st.get('deriv:beat') or 0)
    except ValueError: beat = 0
    rows = envcheck.report()
    return jsonify(dict(h, ok=not bad, problems=bad, deriv_loop_last=beat or None, deriv_loop_ago=int(time.time()) - beat if beat else None, env=rows, env_count=envcheck.summary(rows)))

@app.get('/api/admin/lag')
@need(admin=True)
def admin_lag(u): return jsonify(lag.report())

@app.get('/api/admin/markets')
@need(admin=True)
def admin_markets(u): return jsonify(automarkets.status())

@app.get('/api/admin/payments')
@need(admin=True)
def admin_payments(u):
    """Owner: the last 50 payment attempts with status and the gateway's own words, so a failing number can be explained."""
    mask = lambda s: (s[:4] + '***' + s[-2:]) if s and len(s) > 6 else (s or '')
    rows = st.q('SELECT ref,uid,provider,plan,amount,status,created,extra,phone FROM payments ORDER BY created DESC LIMIT 50')
    return jsonify(payments=[{'ref': r['ref'], 'uid': r['uid'], 'provider': r['provider'], 'plan': r['plan'], 'amount': r['amount'], 'status': r['status'],
                              'created': r['created'], 'reason': r['extra'], 'phone': mask(r.get('phone') or ''), 'detail': st.get('paylog:' + r['ref']) or ''} for r in rows])

@app.get('/api/plans')
def plans(): return jsonify(pay.plans())

@app.post('/api/pay/mpesa')
@need()
def p_mpesa(u):
    j = _j()
    try: return jsonify(ref=pay.stk_push(u['uid'], j.get('plan'), j.get('phone')), msg='Check your phone for the M-Pesa prompt')
    except ValueError as e: return jsonify(error=str(e)), 400
    except PermissionError as e: return jsonify(error=str(e)), 429
    except RuntimeError as e: return jsonify(error=str(e)), 502

@app.post('/api/auth/send-email')
def auth_send_email():
    """Supabase 'Send Email' auth hook: delivers the sign-up / password-reset code through Resend. Refuses anything not signed with SEND_EMAIL_HOOK_SECRET."""
    raw = request.get_data()
    if not authmail.verify(request.headers, raw): return jsonify(error={'http_code': 401, 'message': 'bad signature'}), 401
    try: p = json.loads(raw or b'{}')
    except ValueError: p = {}
    ok, why = authmail.send(p, request.headers.get('webhook-id', ''))
    if ok: return jsonify({}), 200
    print('auth email failed:', why)
    return jsonify(error={'http_code': 500, 'message': 'We could not send the email'}), 500

def _ip(): return request.headers.get('X-Forwarded-For', '').split(',')[0].strip() or request.remote_addr or '?'

@app.post('/api/auth/mail/code')
def auth_mail_code():
    """Resend mode: email a fresh sign-up or password-reset code. Open route, so it is slowed per email and per address."""
    if authmail.mode() != 'resend': return jsonify(error='Not enabled.'), 404
    j = _j(); kind = 'recovery' if j.get('type') == 'recovery' else 'signup'
    c, m = authmail.deliver(j.get('email'), kind, _ip())
    return (jsonify(ok=True), 200) if c == 200 else (jsonify(error=m), c)

@app.post('/api/auth/mail/signup')
def auth_mail_signup():
    """Resend mode: create the account unconfirmed, then email the 6-digit code through Resend (Supabase sends nothing)."""
    if authmail.mode() != 'resend': return jsonify(error='Not enabled.'), 404
    j = _j(); em = str(j.get('email') or '').strip().lower(); pw = str(j.get('password') or '')
    if '@' not in em or len(em) > 200: return jsonify(error='Enter a valid email address.'), 400
    if len(pw) < 6 or len(pw) > 200: return jsonify(error='Choose a stronger password (at least 6 characters).'), 400
    ok, m = authmail.create_user(j.get('name'), em, pw, j.get('dob'), j.get('gender'))
    if not ok: return jsonify(error='That email already has an account. Log in instead.' if m == 'exists' else m, code='user_already_exists' if m == 'exists' else None), (409 if m == 'exists' else 400)
    c, m = authmail.deliver(em, 'signup', _ip())
    return (jsonify(ok=True), 200) if c == 200 else (jsonify(error=m), c)

@app.post('/api/webhooks/payhero')
@app.post('/api/pay/payhero/callback')
def p_cb():
    sec = pay.cb_secret()
    if not sec or not _same(request.args.get('s', ''), sec): return 'no', 403
    cb = pay.parse_webhook(request.get_json(force=True, silent=True) or {})
    print('finoq webhook:', cb['ref'] or '(no ref)', cb['status'] or '?', 'amount', cb['amount'] or '?')
    if not cb['ref']: return jsonify(ok=True)
    try: return jsonify(ok=True, result=pay.settle_deposit(cb))
    except Exception as e: print('settle failed', cb['ref'], e); return jsonify(ok=False, error='retry'), 500     # non-2xx makes the gateway retry

@app.post('/api/pay/paypal')
@need(verified=True)
def p_pp(u):
    try: ref, url = pay.paypal_create(u['uid'], _j().get('plan'), 'card' if _j().get('mode') == 'card' else 'paypal'); return jsonify(ref=ref, url=url)
    except ValueError as e: return jsonify(error=str(e)), 400
    except RuntimeError as e: return jsonify(error=str(e)), 503
    except Exception as e: print('paypal create failed', e); return jsonify(error='PayPal is unavailable right now'), 502

@app.get('/api/pay/paypal/return')
def p_pp_ret():
    try: p = pay.paypal_capture(request.args.get('token', ''))
    except Exception as e: print('paypal return failed', e); p = None
    s = p['status'] if p else ''
    return redirect('/?paid=' + ('ok' if s == 'paid' else 'wait' if s == 'pending' else 'fail') + ('&ref=' + p['ref'] if p else ''))

@app.get('/api/pay/status')
@need()
def p_status(u):
    p = st.q('SELECT * FROM payments WHERE ref=? AND uid=?', (request.args.get('ref'), u['uid']), True)
    if not p: return jsonify(status='unknown')
    # webhook missed or slow? ask the gateway at most every 15s
    if p['status'] == 'pending' and p['checkout_id'] and time.time() - (p['last_check'] or 0) > 15 and time.time() - p['created'] > 10:
        try: (pay.check_status if p['provider'] == 'finoq' else pay.paypal_recover)(p)
        except Exception as e: print('status check failed', e)
        p = st.q('SELECT * FROM payments WHERE ref=?', (p['ref'],), True)
    return jsonify(status=p['status'], plan=p['plan'], amount=p['amount'], currency=p['currency'], receipt=p['receipt'], reason=p['extra'] if p['status'] == 'failed' else None)

def _reconciler():
    while True:
        time.sleep(120)
        try: pay.reconcile()
        except Exception as e: print('reconcile loop', e)
threading.Thread(target=_reconciler, daemon=True).start()

try: feed.start(_scan)
except Exception as e: print('[feed] not started', e)
try: automarkets.start()
except Exception as e: print('[markets] loop not started', e)
try: deriv.start(_scan, _paid)
except Exception as e: print('deriv loop not started', e)
try: binance_bot.start(_scan, _paid)          # 5B-2b: Binance testnet bot (every BINANCE_EVERY seconds, default 60)
except Exception as e: print('binance loop not started', e)
try:
    from . import live, market_alerts; market_alerts.register(); risk_alerts.register(); system_alerts.register(); __import__('backend.update_alerts', fromlist=['x']).register(); report_alerts.register(); nudge_alerts.register(); alerts.start()
    live.start()
except Exception as e: print('[live] not started', e)
