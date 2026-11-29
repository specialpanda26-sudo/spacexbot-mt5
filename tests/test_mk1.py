"""Section MK1 checks (owner, Nov 29): markets picker. Any crypto market (Bitcoin, Ethereum and more) runs on weekends; the picker saves the Symbols setting.
Run: python tests/test_mk1.py"""
import os, sys, glob, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); DB = os.path.join(HERE, 'mk1_test.db')
os.environ.update(DEV_AUTH='1', EA_KEY='k', ADMIN_EMAILS='boss@x.com', DB_PATH=DB, PAYHERO_CALLBACK_SECRET='s', BASE_URL='http://t')
for f in glob.glob(DB + '*'): os.remove(f)
sys.path.insert(0, ROOT)
from backend import app as APPM
from backend.app import app
from backend import store as st, risk, markets, assist, feed, btc_switch, deriv_sym
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
def at(y, m, d, h, mi=0): return dt.datetime(y, m, d, h, mi, tzinfo=dt.timezone.utc).timestamp()
WED = at(2026, 11, 18, 12); SAT = at(2026, 11, 21, 12)
def lst(): return [x for x in (st.get('symbols') or '').split(',') if x]
T('ETHUSD and its broker spellings are crypto', all(risk.is_crypto(x) for x in ('ETHUSD', 'ETHUSDm', 'ethusd', 'ETHUSD.a', 'LTCUSD', 'XRPUSD')))
T('gold, forex and junk are not crypto', not any(risk.is_crypto(x) for x in ('XAUUSD', 'EURUSD', 'USDJPY', '', None, 'ETHEUR')))
T('crypto_base maps a spelling to its base', risk.crypto_base('ETHUSDm') == 'ETHUSD' and risk.crypto_base('XAUUSD') == '')
st.put('symbols', 'XAUUSD,ETHUSD'); st.put('crypto_weekend', '1'); st.put('btc_mode', 'always')
T('Saturday: Ethereum is not skipped, gold is', not risk.weekend_skip('ETHUSD', SAT) and risk.weekend_skip('XAUUSD', SAT))
T('Saturday gate: the bot keeps looking because ETH is listed', risk.crypto_open())
st.put('symbols', 'XAUUSD,EURUSD'); T('no crypto listed: the weekend rule still stops everything', not risk.crypto_open())
st.put('symbols', 'XAUUSD,ETHUSD'); st.put('btc_mode', 'weekend')
T('weekends-only mode: Ethereum rests on a Wednesday, not on Saturday', risk.weekday_skip('ETHUSD', WED) and not risk.weekday_skip('ETHUSD', SAT))
T('Deriv name of Ethereum is cryETHUSD', deriv_sym.name('ETHUSD') == 'cryETHUSD')
st.put('btc_contract', '1'); st.put('contract_ETHUSD', '')
T('Ethereum lot size: 1 coin per lot by default', abs(assist.per_lot_loss('ETHUSD', 3000, 2950) - 50) < 1e-6)
st.put('contract_ETHUSD', '10'); T('setting contract_ETHUSD changes the size', abs(assist.per_lot_loss('ETHUSDm', 3000, 2950) - 500) < 1e-6)
st.put('contract_ETHUSD', 'junk'); T('a bad contract_ETHUSD falls back to 1', assist.crypto_contract('ETHUSD') == 1.0)
st.put('btc_contract', '0.1'); T('Bitcoin still uses btc_contract', abs(assist.per_lot_loss('BTCUSD', 60000, 59500) - 50) < 1e-6); st.put('btc_contract', '1')
os.environ['FEED_MAP'] = 'XAUUSD:GC=F'; m = feed.parse_map()
T('an old FEED_MAP still gets the crypto prices', m.get('ETHUSD') == 'ETH-USD' and m.get('BTCUSD') == 'BTC-USD' and m.get('XAUUSD') == 'GC=F' and 'EURUSD' not in m)
os.environ['FEED_MAP'] = 'ETHUSD:MYETH'; T('a FEED_MAP entry for a coin wins over the default', feed.parse_map()['ETHUSD'] == 'MYETH'); os.environ.pop('FEED_MAP')
T('a map passed in as text is used exactly as given', feed.parse_map('XAUUSD:GC=F') == {'XAUUSD': 'GC=F'})
st.put('symbols', 'XAUUSD'); st.put('crypto_weekend', ''); st.put('btc_mode', '')
s = markets.set_symbols(['XAUUSD', 'BTCUSD', 'ETHUSD'])
T('picker saves the list in order', lst() == ['XAUUSD', 'BTCUSD', 'ETHUSD'])
T('picking crypto turns the weekend exemption on, weekends-only by default', st.get('crypto_weekend') == '1' and st.get('btc_mode') == 'weekend' and s['crypto_on'] and s['mode'] == 'weekend')
markets.set_symbols(['XAUUSD', 'ETHUSD'], False); T('weekend_only False = every day', st.get('btc_mode') == 'always')
markets.set_symbols(['XAUUSD', 'ETHUSD']); T('weekend_only left out keeps the mode', st.get('btc_mode') == 'always')
s = markets.set_symbols(['EURUSD', 'XAUUSD']); T('gold and forex only: crypto is off, mode untouched', not s['crypto_on'] and lst() == ['EURUSD', 'XAUUSD'] and st.get('btc_mode') == 'always')
s = markets.set_symbols(['xauusd', 'XAUUSD', ' btcusd ']); T('duplicates (any case) and spaces are cleaned', lst() == ['xauusd', 'btcusd'])
st.put('symbols', 'XAUUSD,MYCUSTOM'); T('a custom market typed in Symbols is shown, not lost', markets.status()['custom'] == ['MYCUSTOM'])
for bad in ([], ['bad name!'], ['A'], ['X' * 30], 'XAUUSD', ['XAUUSD'] + ['M%d_USD' % i for i in range(9)]):
    try: markets.set_symbols(bad); ok = False
    except ValueError: ok = True
    T('refused: %s' % ('too many' if isinstance(bad, list) and len(bad) > 5 else repr(bad)), ok)
T('a refused save leaves the list alone', lst() == ['XAUUSD', 'MYCUSTOM'])
st.put('symbols', 'XAUUSD,ETHUSD'); btc_switch.set_on(True); T('Bitcoin switch on adds BTCUSD even when Ethereum is listed', lst() == ['XAUUSD', 'ETHUSD', 'BTCUSD'])
btc_switch.set_on(False); T('Bitcoin switch off keeps Ethereum', lst() == ['XAUUSD', 'ETHUSD'])
c = app.test_client()
r = c.get('/api/admin/markets'); T('markets endpoint needs the admin (401/403 without)', r.status_code in (401, 403))
r = c.post('/api/admin/markets', json={'symbols': ['XAUUSD']}); T('save needs the admin', r.status_code in (401, 403))
APP = open(os.path.join(ROOT, 'backend', 'app.py'), encoding='utf-8').read()
T('both routes are admin-only', "@app.get('/api/admin/markets')\n@need(admin=True)" in APP and "@app.post('/api/admin/markets')\n@need(admin=True)" in APP)
BS = open(os.path.join(ROOT, 'backend', 'botstate.py'), encoding='utf-8').read()
T('the weekend message tells the owner where to switch it on', 'tick Bitcoin or Ethereum' in BS)
print('\n%d/%d passed' % (sum(1 for _, o in R if o), len(R))); sys.exit(0 if all(o for _, o in R) else 1)
