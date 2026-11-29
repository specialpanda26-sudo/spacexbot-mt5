"""Section 4: what the bot is really doing, in plain words. Nothing here is made up: it reads the real switch, the EA's last
heartbeat, the real risk gates and the note the scanner leaves after each candle ('scan:<uid>:<symbol>')."""
import json, time
from . import store as st, links, risk, brokers as bk

PLAIN = {
    'bot off': 'The bot is stopped. Tap Start bot.',
    'EA offline': 'MT5 is not talking to the server. Open MT5 on your computer and check the SpaceX bridge is running.',
    'real account needs Real mode and live trading allowed': 'This is a real account. Real mode and live trading must both be switched on first.',
    'live account not allowed in EA': 'This is a live account and live trading is not allowed in the MT5 bridge settings.',
    'weekend/Friday-night risk': 'Markets are closed or too risky now (weekend or Friday night). It waits.',
    'max open positions': 'It already has the most open trades it is allowed. It waits for one to close.',
    'max trades today': 'It reached the most trades allowed for today. It starts again tomorrow.',
    'daily loss limit hit': 'The daily loss limit was reached. It stops for the rest of the day to protect the account.',
    'weekly loss limit hit': 'The weekly loss limit was reached. It stops until next week to protect the account.',
    'symbol cooldown': 'It just traded this market. It waits a while before the next one.',
    'plan ended': 'Your plan has ended. Renew it to trade.',
    'learning path not finished': 'Real trading is locked until you finish the lessons and the practice trades. See Road to Real on Home. Demo trading is open.',
}
SCAN = {
    'nosetup': 'Looked at the market. No good setup yet, so it did not trade. That is normal.',
    'signal': 'Found a setup and sent it to MT5.',
}

def note(uid, sym, code, why=''):
    """Called by the scanner after each candle. code: nosetup | signal | gate | skip."""
    try: st.put('scan:%s:%s' % (uid or '', sym), json.dumps({'t': int(time.time()), 'c': code, 'w': str(why)[:300]}))
    except Exception as e: print('scan note failed', str(e)[:80])
    try:
        from . import activity
        t = scan_text({'c': code, 'w': why})
        activity.log(uid, ('Checked %s: ' % sym if code == 'nosetup' else '%s: ' % sym) + t, 'trade' if code == 'signal' else 'wait' if code in ('gate', 'skip') else 'check')
    except Exception as e: print('activity note failed', str(e)[:80])

def scan_text(j):
    """AC1: one scanner note in plain words (also used for the Journal 'markets' list)."""
    c, w = j.get('c'), str(j.get('w') or '').strip()
    if c == 'signal': return 'Found a setup and sent it.'
    if c == 'nosetup': return 'No good setup yet.' + (' ' + w if w else '')
    return _words(w)

def _last(uid):
    best = None
    for r in st.q("SELECT v FROM kv WHERE k LIKE ?", ('scan:%s:%%' % (uid or ''),)):
        try: j = json.loads(r['v'])
        except (TypeError, ValueError): continue
        if isinstance(j, dict) and (best is None or j.get('t', 0) > best.get('t', 0)): best = j
    return best

def fix_for(code, uid=''):
    """SF1: the setting behind a stop reason -> {name, value, hint, view, card, label} or None. view/card say where it lives in the app (None = nothing to open)."""
    from . import userlim
    c = str(code or '')
    if not c or c in ('watching', 'starting', 'nosetup', 'signal'): return None
    def lim(key, hint):
        s = userlim.SPEC[key]; v = userlim.val(uid, key); v = int(v) if v == int(v) else v
        return {'name': s['label'], 'value': 'off' if v == 0 else str(v), 'hint': hint, 'view': 'bot', 'card': 'My limits', 'label': s['label']}
    def other(name, value, hint, view, card=None): return {'name': name, 'value': value, 'hint': hint, 'view': view, 'card': card, 'label': name}
    if c == 'bot off': return other('Start bot', 'off', 'Tap Start bot on Home.', 'home')
    if c == 'EA offline': return other('MT5 bridge', 'not connected', 'Not a setting: open MT5 on your computer and check the SpaceX bridge is running.', 'connect')
    if c.startswith('real account needs'): return other('Real mode and live trading', 'off', 'Switch Real mode on and allow live trading in the MT5 bridge, or use a demo account.', 'connect')
    if c == 'live account not allowed in EA': return other('Allow live trading (MT5 bridge)', 'off', 'Allow live trading in the MT5 bridge settings, or use a demo account.', 'connect')
    if c == 'learning path not finished': return other('Road to Real', 'not finished', 'Finish the lessons and practice trades, or trade on a demo account.', 'home')
    if c == 'plan ended': return other('Your plan', 'ended', 'Renew your plan to trade.', 'profile')
    if c == 'weekend/Friday-night risk': return other('Weekend and Friday-night pause', 'on', 'Gold and forex are closed on weekends. To trade on Saturday and Sunday, open the Admin panel and turn on Trade on weekends, or find Markets, tick Bitcoin or Ethereum and press Save.', None)
    if c == 'max open positions': return lim('max_open', 'Raise it, or put 0 for no limit.')
    if c == 'max trades today': return lim('max_trades', 'Raise it, or put 0 for no daily limit.')
    if c == 'daily loss limit hit': return lim('daily_loss', 'Raise it, or put 0 to switch it off. The count restarts at 00:00 UTC (3:00 AM Kenya time).')
    if c == 'weekly loss limit hit': return lim('weekly_loss', 'Raise it, or put 0 to switch it off. The count restarts Monday 00:00 UTC.')
    if c.endswith('losses in a row: cooling down'): return lim('streak', 'Put 0 to switch it off, or lower the rest hours below it.')
    if c == 'symbol cooldown': return lim('cooldown', 'Put 0 so the same market can trade again at once.')
    if 'exposure already at limit' in c: return lim('same_dir', 'Raise it, or put 0 for no cap.')
    if c.startswith('news:'): return lim('news_min', 'Put 0 to trade through news, or use fewer minutes.')
    return None

def _words(why): why = str(why or ''); return PLAIN.get(why) or ('Waiting: %s.' % why if why else 'Waiting for a safe moment.')

def _deriv(uid):
    """The person's Deriv connection row (no secrets), or None."""
    try: return next((r for r in bk.view(uid) if r['name'] == 'Deriv'), None)
    except Exception: return None

def _dbot(uid):
    from . import deriv
    try: return bool(deriv._bot(uid))
    except Exception: return False

def _deriv_state(uid, dv):
    """What the bot is doing on Deriv, from the note the Deriv loop saves after every round (brokers.REASONS)."""
    if not _dbot(uid): return {'running': False, 'state': 'stopped', 'why': PLAIN['bot off'], 'code': 'bot off', 'broker': 'Deriv'}
    code = dv.get('why_code'); out = {'running': True, 'broker': 'Deriv', 'checked': dv.get('why_t')}
    if code == 'ok': out.update(state='watching', code='watching', why='Connected to Deriv and watching. It checks the market each time a new 15-minute candle closes.')
    elif code: out.update(state='waiting', code=code, why=dv.get('why') or 'Waiting.')
    else: out.update(state='waiting', code='starting', why='Deriv is connected. The first check runs within a minute.')
    return out

def _binance_state(uid):
    """5B-2b: what the bot is doing on Binance (testnet), from the note the Binance loop saves after every round (brokers.REASONS)."""
    try: b = next((r for r in bk.view(uid) if r['name'] == 'Binance'), None)
    except Exception: b = None
    if not b: return {'running': False, 'state': 'stopped', 'why': 'Binance is chosen but no key is saved. Save your testnet key on the Connect tab.', 'code': 'no key', 'broker': 'Binance'}
    if not b.get('bot'): return {'running': False, 'state': 'stopped', 'why': PLAIN['bot off'], 'code': 'bot off', 'broker': 'Binance'}
    code = b.get('why_code'); out = {'running': True, 'broker': 'Binance', 'checked': b.get('why_t')}
    if code == 'ok': out.update(state='watching', code='watching', why='Connected to Binance (testnet, fake money) and watching. It checks the market each time a new 15-minute candle closes.')
    elif code: out.update(state='waiting', code=code, why=b.get('why') or 'Waiting.')
    else: out.update(state='waiting', code='starting', why='Binance is connected. The first check runs within a minute.')
    return out

def _quiet_for(sc, now):
    """' Last signal: 3 h ago.' for this scope, or '' when it never had one."""
    r = st.q("SELECT MAX(created) c FROM signals WHERE COALESCE(uid,'')=?", (sc or '',), True) or {}
    c = r.get('c')
    if not c: return ''
    s = max(0, int(now - c)); t = '%d min' % (s // 60) if s < 5400 else '%d h' % round(s / 3600) if s < 129600 else '%d days' % round(s / 86400)
    return ' Last signal: %s ago.' % t

def _quiet_min(sc, now):
    r = st.q("SELECT MAX(created) c FROM signals WHERE COALESCE(uid,'')=?", (sc or '',), True) or {}
    return int(max(0, now - r['c']) // 60) if r.get('c') else None

def _scan_words(n, sc='', now=None):
    """The scanner note in words. A 'nosetup' note that carries a reason says WHY nothing was taken; an older note (no reason) keeps the standard sentence."""
    base = SCAN[n['c']]
    if n.get('c') != 'nosetup' or not n.get('w'): return base
    return 'Looked at the market. No good setup yet. ' + str(n['w']).strip() + _quiet_for(sc, now or time.time())

def explain(uid, admin, paid=True, now=None):
    """-> {running, state, why, checked}. state: stopped | waiting | watching. Scope is the owner's EA for admins, the person's own link otherwise."""
    now = now or time.time(); sc = '' if admin else uid
    running = links.bot_on(sc); a = st.acct(sc); out = {'running': running, 'checked': None}
    if not admin and not paid: out.update(state='stopped', why=PLAIN['plan ended'], code='plan ended'); return out
    if not running and not _dbot(uid) and bk.bot_flag(uid, 'Binance'): out.update(_binance_state(uid)); return out          # only Binance is running
    mt5_up = bool(a.get('seen')) and now - a.get('seen', 0) <= 120 and a.get('src') != 'deriv'          # R7: a Deriv snapshot is not the MT5 bridge talking
    dv = None if mt5_up else _deriv(uid)
    if dv is not None and (_dbot(uid) or not running): out.update(_deriv_state(uid, dv)); return out          # Deriv is the one that is running (or nothing is): say so, not "MT5 is not talking"
    if not running: out.update(state='stopped', why=PLAIN['bot off'], code='bot off'); return out
    if not a.get('seen') or now - a.get('seen', 0) > 120: out.update(state='waiting', why=PLAIN['EA offline'], code='EA offline'); return out
    ok, why = risk.global_gate(now, uid=sc)
    if not ok: out.update(state='waiting', why=_words(why) + (risk.open_note(sc, a, now) if why == 'max open positions' else ''), code=why); return out
    n = _last(sc)
    if n and n.get('c') == 'skip':
        out.update(checked=n['t'], state='waiting', why=_words(n.get('w') or ''), code=n.get('w'))
    elif n and n.get('c') in SCAN:
        out.update(checked=n['t'], state='watching', why=_scan_words(n, sc, now), code=n['c'])
    elif n:
        # an old 'gate' note (for example 'bot off' left while it was stopped): the live gates above just passed, so it is stale.
        # No market was looked at then, so it is not shown as a market check either.
        out.update(state='watching', why='Connected and watching. It checks the market each time a new 15-minute candle closes.', code='watching')
    else: out.update(state='watching', why='Connected and watching. It checks the market each time a new 15-minute candle closes.', code='watching')
    out['quiet_min'] = _quiet_min(sc, now)
    return out
