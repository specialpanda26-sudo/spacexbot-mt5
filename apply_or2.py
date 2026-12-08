"""OR2: section bars on Home, Connect and Profile (OR1 did the Bot tab). Run from the repo folder: python apply_or2.py (safe to run twice). Needs OR1 applied and the new static/organize.js."""
import sys
def edit(path, old, new, marker):
    s = open(path, encoding='utf-8').read()
    if marker in s: print('skip (already there):', path, marker[:40]); return
    if s.count(old) != 1: print('STOP: cannot find exactly once in', path, '->', old[:60]); sys.exit(1)
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, 1)); print('edited', path)
def append(path, text, marker):
    s = open(path, encoding='utf-8').read()
    if marker in s: print('skip (already there):', path, marker[:40]); return
    open(path, 'w', encoding='utf-8').write(s.rstrip('\n') + '\n' + text); print('edited', path)
edit('tests/test_or1.py', 'const c = (id, ts, cls) => L.classify(id, ts, cls);', 'const c = (id, ts, cls) => L.classify("bot", id, ts, cls);', 'L.classify("bot"')
edit('tests/test_or1.py', '.orgx button[data-c=" + c + "]', '#view-bot .orgx button[data-c=" + c + "]', '#view-bot .orgx button[data-c=')
edit('tests/test_or1.py', '\\\'.orgx button[aria-pressed="true"]\\\'', '\\\'#view-bot .orgx button[aria-pressed="true"]\\\'', '#view-bot .orgx button[aria-pressed')
edit('tests/test_or1.py', 'sxOrg.current()', 'sxOrg.bot.current()', 'sxOrg.bot.current()')
edit('tests/test_or1.py', 'document.querySelector(".orgx").getBoundingClientRect()', 'document.querySelector("#view-bot .orgx").getBoundingClientRect()', '"#view-bot .orgx").getBounding')
append('docs/HANDOFF.md', '''
## Section OR2 (section bars on Home, Connect, Profile) DONE
- static/organize.js now runs a CONFIG per page (same bar and same rules as the Bot tab, OR1): Home = Today / Learn / Plan; Connect = Connection / MT5 / Phone mode; Profile = You / Alerts / Security. Each page remembers its own choice (localStorage sxb_org_home / sxb_org_connect / sxb_org_profile; the Bot tab keeps sxb_orgcat). window.sxOrg is now {bot, home, connect, profile}, each with pick / current / apply.
- Home: Today = buddy card, live account, profit and loss, Daily goals + Safety checks; Learn = guide, course, road; Plan = subscription, properties, the brokers line. Connect: Connection = why/Platforms/Your broker/analysis; MT5 = Connect your MT5 + the EA card; Phone mode = Phone mode + the running trades card. Profile: You = Personal details + Trading profile; Alerts = Notifications; Security = Security + Privacy and data + Account. The Profile top block (avatar, strength) is always shown. The Profile page is rebuilt with innerHTML on every change; the bar is put back by the observer (flicker not checked on a phone).
- Market and Trades already have their own tabs and are left alone. The Admin panel was already split into Main settings and a collapsed Advanced block (S4S) and was NOT changed.
- Placement rules live at the top of organize.js (CONFIG.<page>.byid / rules): a NEW card on one of these pages needs a title word or an id there, otherwise it is always shown. tests/test_or1.py (Bot) and tests/test_or2.py (the other three). Not seen on a real phone.
''', 'Section OR2')
