"""OR1: Bot tab organised with a category bar. Run from the repo folder: python apply_or1.py (safe to run twice). Needs static/organize.js first."""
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

edit('static/index.html', '<script src="/static/chat_live.js"></script>', '<script src="/static/chat_live.js"></script><script src="/static/organize.js"></script>', 'organize.js')
append('docs/HANDOFF.md', '''
## Section OR1 (Bot tab organised: category bar) DONE
- Owner: the app is too long to scroll; organise it, keep the look. static/organize.js (+ tests/test_or1.py, apply_or1.py). ONE bar at the top of the Bot tab: Overview / Trading / Safety / Tools (site .seg look). Only the cards of the chosen section show; the others get class orgx-off (display none). Nothing is moved or rewritten, so every card keeps working; the choice is remembered (localStorage sxb_orgcat).
- Placement: by card id, then by the card's own headings (rules at the top of organize.js). The first grid (Strategy + Risk limits + Safety gates) shows in Trading AND Safety. "Find a setting" is shown in every section. A card the file cannot place is always shown. A jump from Find a setting / the Bot status card to a hidden card (it calls scrollIntoView) opens that card's section first.
- When a NEW card is added to the Bot tab, check which section it lands in (add its title words to RULES or its id to BYID in organize.js).
- NOT done (next, OR2): the same for Home, Connect, Profile and the Admin panel; a card-by-card review of what really belongs where. Not seen on a real phone.
''', 'Section OR1')
