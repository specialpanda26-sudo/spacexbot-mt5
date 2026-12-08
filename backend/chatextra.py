"""CH14: chat extras. Explain this trade, the daily summary, the risk coach, Teach me mode, Swahili and English.
All of it is words added to the system text of ONE answer; nothing here changes a setting, places a trade or stores anything.
- FACTS (explain / today / coach) are read-only numbers from the person's OWN account (journal, connections, limits), built here, and added only when the typed question is about trades, the day or risk
  (keyword check), so ordinary questions do not carry them. A failing part is left out (only the error TYPE is printed). The numbers are computed here; the model is told not to invent others.
- The risk coach states facts and sums (for example what 3 and 5 losses in a row cost at the current risk) and flags a few plain things (risk above 2%, no daily limit, a very small balance).
  A change to the risk or a limit still goes through the CH7 Confirm card. Never a promise, never "safe".
- lang: auto (the language the person writes in), en, sw. mode: '' or teach. Anything else = the default (no error, no effect).
- Nothing here prints a person's words."""
import re, time

LANGS = ('auto', 'en', 'sw')
MODES = ('', 'teach')
MAXFACTS = 1800
HIGH_RISK = 1.0          # percent per trade above which the coach says it is high (the app allows 0.1 to 2)
SMALL = 100.0            # balance (USD) under which the coach talks about a small account
TINY = 30.0
WANT = re.compile(r'trade|biashara|explain|eleza|summary|muhtasari|today|leo\b|last 24|risk|hatari|balance|salio|\blots?\b|loss|win\b|wins\b|profit|faida|hasara|small account|akaunti|limit|kikomo', re.I)


def pick(j):
    """The page's lang and mode -> (lang, mode), always valid."""
    j = j if isinstance(j, dict) else {}
    lang = j.get('lang') if j.get('lang') in LANGS else 'auto'
    mode = j.get('mode') if j.get('mode') in MODES else ''
    return lang, mode


def lang_rule(lang):
    if lang == 'sw': return 'Language: reply in Swahili (simple, clear Kiswahili), even if the person writes English. Keep numbers, market symbols and the names of buttons and tabs as they appear in the app.'
    if lang == 'en': return 'Language: reply in English, even if the person writes Swahili.'
    return ''


def teach_rule():
    return ('Teach me mode is ON. Teach ONE idea per answer: name it, explain it in 3 or 4 short sentences, give one small example with made-up numbers and say they are made up, then ask ONE short question to check the person understood. '
            'If you do not know their level, ask first. Good ideas to teach, in this order: demo and real accounts, risk per trade, stop loss, lot size, why the bot says no, win rate and reward, drawdown, why strategies must agree, how to read the bot\'s reasons. '
            'Never say a lesson or a strategy will make money. Never tell the person to buy or sell something.')


def _safe(name, fn):
    try: return fn() or []
    except Exception as e: print('chat extra part failed', name, type(e).__name__); return []


def explain(uid, admin):
    """Plain facts about the latest closed trades and the open ones, with the bot's own reasons (from backend/reasons.py through the journal)."""
    from . import journal
    from .chatsnap import _t, _m
    j = journal.snapshot(uid, admin, limit=3)
    out = []
    for r in (j.get('rows') or [])[:3]:
        why = '; '.join(_t(x, 110) for x in (r.get('why_lines') or [])[:3])
        how = '; '.join('%s: %s' % (_t(h.get('name'), 30), _t(h.get('about'), 90)) for h in (r.get('how') or [])[:2])
        out.append('Closed trade: %s %s, strategy %s, lots %s, entry %s, stop %s, target %s, result %s%s%s%s.' % (
            _t(r.get('symbol'), 12), _t(r.get('side'), 5), _t(r.get('strategy_name'), 40), _t(r.get('lots'), 8), _t(r.get('fill') or r.get('entry'), 12), _t(r.get('sl'), 12), _t(r.get('tp'), 12),
            _m(r.get('pnl')), (', closed by ' + _t(r.get('closed_by'), 20)) if r.get('closed_by') else '', (' | why the bot took it: ' + why) if why else '', (' | what the strategy does: ' + how) if how else ''))
    for o in (j.get('open') or [])[:2]:
        why = '; '.join(_t(x, 110) for x in (o.get('why_lines') or [])[:3])
        out.append('Open trade: %s %s, strategy %s, entry %s, stop %s, target %s%s.' % (_t(o.get('symbol'), 12), _t(o.get('side'), 5), _t(o.get('strategy_name'), 40), _t(o.get('fill') or o.get('entry'), 12), _t(o.get('sl'), 12), _t(o.get('tp'), 12), (' | why: ' + why) if why else ''))
    return out or ['No trades to explain yet.']


def today(uid, admin, now=None):
    """The last 24 hours (the app does not know the person's time zone, so it says 24 hours, not 'today')."""
    from . import journal
    from .chatsnap import _m
    now = int(now or time.time()); j = journal.snapshot(uid, admin, limit=50, now=now)
    rows = [r for r in (j.get('rows') or []) if isinstance(r.get('t'), (int, float)) and r['t'] >= now - 86400]
    w = [r for r in rows if r.get('pnl') is not None and r['pnl'] > 0]; net = sum(r['pnl'] for r in rows if isinstance(r.get('pnl'), (int, float)))
    out = ['Last 24 hours: %d closed trades, %d wins, %d losses, net %s; open now: %d.' % (len(rows), len(w), len(rows) - len(w), _m(net), len(j.get('open') or []))]
    if len(rows) >= 50: out.append('(There may be more than 50 trades; only the latest 50 were counted.)')
    return out


def _balance(uid, admin):
    from . import connwhy
    for r in (connwhy.snapshot(uid, admin, True, '').get('rows') or []):
        b = r.get('balance')
        if isinstance(b, (int, float)) and not isinstance(b, bool) and b == b and b > 0: return float(b)
    return None


def coach(uid, admin):
    """Risk numbers for THIS person, with sums done here. A change still needs the Change card (CH7)."""
    from . import burst, links, userlim
    out = []; bal = _balance(uid, admin); scope = '' if admin else uid
    risk = None
    try:
        if links.get(uid): risk = float(links.risk(uid))
    except Exception as e: print('chat extra risk failed', type(e).__name__)
    if bal is not None: out.append('Balance: $%.2f. Automatic lot ceiling for this balance: %g lots.' % (bal, burst.tier_cap(bal)))
    if risk is not None:
        loss3 = (1 - (1 - risk / 100.0) ** 3) * 100; loss5 = (1 - (1 - risk / 100.0) ** 5) * 100
        out.append('Risk per trade: %g%%%s. Losing 3 trades in a row at this risk costs about %.1f%% of the balance, 5 in a row about %.1f%%.' % (risk, (' (about $%.2f)' % (bal * risk / 100.0)) if bal else '', loss3, loss5))
    dl = userlim.val(scope, 'daily_loss')
    out.append('%s: %s.' % (userlim.SPEC['daily_loss']['label'], ('%g' % dl) if dl else 'off'))
    flags = []
    if risk is not None and risk > HIGH_RISK: flags.append('risk per trade is above %g%%, so a few losses in a row take a larger share of the balance' % HIGH_RISK)
    if not dl: flags.append('no daily loss limit is set')
    if bal is not None and bal < TINY: flags.append('under $%g the smallest lot can risk more than the percent set, so the real risk may be higher than the number above' % TINY)
    elif bal is not None and bal < SMALL: flags.append('this is a small account: a few losses in a row take a large share of it')
    out.append('Flags: ' + ('; '.join(flags) + '.' if flags else 'none from these numbers.'))
    return out


def facts(uid, admin, text, now=None):
    """The facts block for ONE answer, or '' when the question is not about trades, the day or risk."""
    if not WANT.search(str(text or '')[:1000]): return ''
    lines = _safe('explain', lambda: explain(uid, admin)) + _safe('today', lambda: today(uid, admin, now)) + _safe('coach', lambda: coach(uid, admin))
    if not lines: return ''
    head = ('FACTS FOR THIS ANSWER (read-only, from the person\'s own account, worked out by the app). Use only these numbers; never invent others. '
            'Explain a trade from the reasons and numbers given, in plain words, and say what you do not know. For a daily summary give at most 5 short sentences. '
            'For a risk check give the facts, the flags and ONE next step; a change to a limit or the risk is only suggested with the Change card, never done. '
            'Never promise profit and never call anything safe.')
    return (head + '\n' + '\n'.join('- ' + l for l in lines))[:MAXFACTS]


def system(uid, admin, j, msgs, now=None):
    """Everything CH14 adds to the system text of one answer ('' when it adds nothing). msgs = the checked conversation."""
    lang, mode = pick(j); parts = []
    if lang_rule(lang): parts.append(lang_rule(lang))
    if mode == 'teach': parts.append(teach_rule())
    last = ''
    for m in reversed(msgs or []):
        if isinstance(m, dict) and m.get('role') == 'user': last = str(m.get('content') or ''); break
    f = facts(uid, admin, last, now)
    if f: parts.append(f)
    return ('\n\n' + '\n\n'.join(parts)) if parts else ''
