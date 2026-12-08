"""Markets picker (Section MK1, owner request Nov 29): choose the markets the bot trades from a list (Gold, forex, Bitcoin, Ethereum and more).
Crypto markets never close, so any crypto market in the list also runs on Saturday and Sunday while gold and forex rest (risk.py).
 - set_symbols(list, weekend_only=None): saves the Symbols setting (1 to 8 markets). When a crypto market is in the list the weekend exemption is turned on
   (crypto_weekend = 1). weekend_only True/False sets btc_mode ('weekend' = crypto only Friday 20:00 UTC to Sunday night, 'always' = every day); None keeps it.
 - status(): the list for the page (each catalog market with on/off) plus any custom market the owner typed in the Symbols setting.
Honest limits: on MT5 the EA only sends candles for the markets in ITS OWN Symbols input, and the broker must offer the market. Lot size for a coin other than Bitcoin uses
1 coin per lot unless the setting contract_<SYMBOL> (e.g. contract_ETHUSD) says otherwise: check Specification > Contract size in MT5."""
import re
from . import store as st, risk

MAX = 8                                   # Deriv and Binance loops read at most 8 markets
OK = re.compile(r'^[A-Za-z0-9._]{3,14}$')
CATALOG = [('XAUUSD', 'Gold', 'metal'), ('EURUSD', 'Euro / US dollar', 'forex'), ('GBPUSD', 'Pound / US dollar', 'forex'), ('USDJPY', 'US dollar / Yen', 'forex'),
           ('AUDUSD', 'Australian dollar / US dollar', 'forex'), ('USDCAD', 'US dollar / Canadian dollar', 'forex'), ('USDCHF', 'US dollar / Swiss franc', 'forex'),
           ('BTCUSD', 'Bitcoin', 'crypto'), ('ETHUSD', 'Ethereum', 'crypto'), ('LTCUSD', 'Litecoin', 'crypto'), ('XRPUSD', 'Ripple (XRP)', 'crypto'),
           ('SOLUSD', 'Solana', 'crypto'), ('BNBUSD', 'BNB', 'crypto'), ('DOGEUSD', 'Dogecoin', 'crypto'), ('ADAUSD', 'Cardano', 'crypto'), ('BCHUSD', 'Bitcoin Cash', 'crypto')]

def _list(): return [x.strip() for x in (st.get('symbols') or '').split(',') if x.strip()]

def status(now=None):
    cur = _list(); up = {x.upper() for x in cur}; cat = {c[0] for c in CATALOG}
    return {'markets': [{'sym': s, 'name': n, 'kind': k, 'on': s in up, 'weekend': k == 'crypto'} for s, n, k in CATALOG],
            'custom': [x for x in cur if x.upper() not in cat], 'symbols': ','.join(cur), 'max': MAX,
            'crypto_on': any(risk.is_crypto(x) for x in cur) and st.get('crypto_weekend') != '0',
            'mode': 'weekend' if st.get('btc_mode') == 'weekend' else 'always', 'weekend_now': risk.weekend_shut(now)}

def set_symbols(syms, weekend_only=None):
    if not isinstance(syms, list): raise ValueError('markets must be a list')
    out = []
    for x in syms:
        x = str(x or '').strip()
        if not x: continue
        if not OK.match(x): raise ValueError('"%s" is not a market name' % x[:20])
        if x.upper() not in {o.upper() for o in out}: out.append(x)
    if not out: raise ValueError('pick at least one market')
    if len(out) > MAX: raise ValueError('pick at most %d markets' % MAX)
    st.put('symbols', ','.join(out))
    if any(risk.is_crypto(x) for x in out):
        st.put('crypto_weekend', '1')
        if weekend_only is not None: st.put('btc_mode', 'weekend' if weekend_only else 'always')
        elif st.get('btc_mode') not in ('weekend', 'always'): st.put('btc_mode', 'weekend')
    return status()
