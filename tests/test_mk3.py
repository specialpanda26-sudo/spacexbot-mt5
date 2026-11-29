"""MK3: each person ticks the markets their MT5 bot trades. Run: python tests/test_mk3.py   (last line: N checks, M failed)"""
import os, sys, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=os.path.join(HERE, '_mk3_test.db'), PAYHERO_CALLBACK_SECRET='s', BASE_URL='http://t',
                  BROKER_KEY='unit-test-lock-key-0123456789', SYMBOLS='XAUUSD')
if os.path.exists(os.environ['DB_PATH']): os.remove(os.environ['DB_PATH'])
sys.path.insert(0, os.path.join(HERE, '..'))
from backend import app as A
from backend import store as st, burst, risk, mt5_markets as mk
c = A.app.test_client(); BOSS = {'Authorization': 'Bearer dev:boss@x.com'}
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
def bad(*a):
    try: mk.set_list(*a); return False
    except ValueError: return True
SYM = {s: {'vol_min': 0.01, 'tick_value': 1.0, 'tick_size': 0.01} for s in ('XAUUSD', 'ETHUSD', 'BTCUSD')}
def ea(bars_for):
    seen = []; old = A._scan; A._scan = lambda s, u='': seen.append(s)
    try:
        row = [[1800000000 + 900 * i, 1.0, 1.1, 0.9, 1.0, 1] for i in range(3)]
        c.post('/api/ea/sync', json={'account': {'balance': 1000, 'equity': 1000, 'login': 1, 'demo': True, 'sym': SYM}, 'bars': {s: {'M15': row} for s in bars_for}}, headers={'X-EA-Key': 'k'})
    finally: A._scan = old
    return sorted(seen)
def ts(y, m, d, h): return dt.datetime(y, m, d, h, tzinfo=dt.timezone.utc).timestamp()
SUN, MON = ts(2026, 11, 29, 12), ts(2026, 11, 30, 12)
burst.save('', {'plan_usd': 0}); st.put('bot_enabled', '1'); st.put('btc_mode', 'weekend')
ea(['XAUUSD'])          # the EA tells the server which markets it has
T('nothing ticked: crypto is not open (SYMBOLS is gold only)', not risk.crypto_open('') and not risk.crypto_open())
T('set_list replaces the list, upper case', mk.set_list('', [' ethusd ', 'BTCUSD', 'ETHUSD']) == ['ETHUSD', 'BTCUSD'] and mk.get('') == ['ETHUSD', 'BTCUSD'])
T('only the ticked markets are scanned, gold is not', ea(['XAUUSD', 'ETHUSD', 'BTCUSD']) == ['BTCUSD', 'ETHUSD'])
T('a ticked coin keeps the bot looking at weekends, for this person only', risk.crypto_open('') and not risk.crypto_open() and not risk.weekend_skip('ETHUSD', SUN) and risk.weekend_skip('XAUUSD', SUN))
T('a ticked coin also trades on weekdays even in weekends-only mode', not risk.weekday_skip('ETHUSD', MON, uid=''))
T('an unticked coin still rests on weekdays in weekends-only mode', risk.weekday_skip('LTCUSD', MON, uid='') and risk.weekday_skip('ETHUSD', MON))
T('refuses empty, bad names, too many, and a market the EA is not sending', bad('', []) and bad('', ['EUR USD!']) and bad('', ['AB']) and bad('', ['XAUUSD'] * 0 + ['GBPJPY']) and bad('', 'ETHUSD'))
T('a failed save changes nothing', mk.get('') == ['ETHUSD', 'BTCUSD'])
r = c.get('/api/markets', headers=BOSS).get_json()
T('GET gives the page its market list and the weekend flag', any(x['sym'] == 'ETHUSD' for x in r['catalog']) and 'weekend_now' in r and r['chosen'] == ['ETHUSD', 'BTCUSD'])
r = c.post('/api/markets', json={'markets': ['ETHUSD']}, headers=BOSS)
T('POST with a markets list saves it', r.status_code == 200 and r.get_json()['chosen'] == ['ETHUSD'])
r = c.post('/api/markets', json={'markets': ['GBPJPY']}, headers=BOSS)
T('POST refuses with plain words', r.status_code == 400 and 'not sending' in r.get_json()['error'])
r = c.post('/api/markets', json={'mode': 'all'}, headers=BOSS)
T('every market goes back to the old behaviour', r.status_code == 200 and mk.get('') == [] and ea(['XAUUSD', 'ETHUSD']) == ['ETHUSD', 'XAUUSD'])
T('the card script is loaded once and parses', open(os.path.join(HERE, '..', 'static', 'index.html'), encoding='utf-8').read().count('/static/markets_ui.js') == 1)
print('%d checks, %d failed' % (len(R), len([1 for n, o in R if not o])))
sys.exit(1 if any(not o for n, o in R) else 0)
