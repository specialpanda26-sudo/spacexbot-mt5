"""Section MK1 (markets picker, server side). Run from the project folder: python apply_mk1.py  (safe to run twice)."""
def edit(path, pairs):
    s = open(path, encoding='utf-8').read(); o = s
    for old, new in pairs:
        if new in s: continue
        assert old in s, path + ': text not found: ' + old[:60]
        s = s.replace(old, new, 1)
    if s != o: open(path, 'w', encoding='utf-8').write(s)
    print('ok', path)

edit('backend/risk.py', [
 ("CRYPTO = ('BTCUSD',)          # markets that never close (prefix match, so BTCUSDm, BTCUSD.a, BTCUSDT count too)",
  "CRYPTO = ('BTCUSD', 'ETHUSD', 'LTCUSD', 'XRPUSD', 'SOLUSD', 'BNBUSD', 'DOGEUSD', 'ADAUSD', 'BCHUSD')          # markets that never close (prefix match, so BTCUSDm, ETHUSD.a, BTCUSDT count too)"),
 ("def is_crypto(sym): return str(sym or '').strip().upper().startswith(CRYPTO)",
  "def is_crypto(sym): return str(sym or '').strip().upper().startswith(CRYPTO)\n\ndef crypto_base(sym):\n    \"\"\"'ETHUSDm' -> 'ETHUSD', 'XAUUSD' -> ''.\"\"\"\n    s = str(sym or '').strip().upper()\n    for c in CRYPTO:\n        if s.startswith(c): return c\n    return ''"),
])
edit('backend/assist.py', [
 ("def init():\n", "def crypto_contract(sym):\n    \"\"\"Coins per 1.00 lot for a crypto market: Bitcoin uses btc_contract(); any other coin uses the setting contract_<BASE> (e.g. contract_ETHUSD), else 1.\"\"\"\n    b = risk.crypto_base(sym)\n    if b == 'BTCUSD' or not b: return btc_contract()\n    try: x = float(st.get('contract_' + b) or 1.0)\n    except (TypeError, ValueError): return 1.0\n    return x if math.isfinite(x) and 0 < x <= 100000 else 1.0\n\ndef init():\n"),
 ("    if risk.is_crypto(s): return d * btc_contract()                 # BTCUSD, BTCUSDm, BTCUSD.a: NOT a forex pair",
  "    if risk.is_crypto(s): return d * crypto_contract(s)             # BTCUSD, ETHUSDm, BTCUSD.a: NOT a forex pair"),
])
edit('backend/feed.py', [
 ("BTCUSD:BTC-USD'   #", "BTCUSD:BTC-USD,ETHUSD:ETH-USD,LTCUSD:LTC-USD,XRPUSD:XRP-USD,SOLUSD:SOL-USD,BNBUSD:BNB-USD,DOGEUSD:DOGE-USD,ADAUSD:ADA-USD,BCHUSD:BCH-USD'   #"),
 ("        if a and b: out[a] = b\n    return out",
  "        if a and b: out[a] = b\n    # MK1: a Render FEED_MAP written before the markets picker must not hide the crypto prices (not when a string is passed in)\n    for part in ([] if explicit else DEFAULT_MAP.split(',')):\n        a, b = part.split(':', 1)\n        if risk.is_crypto(a): out.setdefault(a, b)\n    return out"),
 ("    s = os.getenv('FEED_MAP', DEFAULT_MAP) if s is None else s; out = {}", "    explicit = s is not None; s = os.getenv('FEED_MAP', DEFAULT_MAP) if s is None else s; out = {}"),
])
edit('backend/btc_switch.py', [
 ("def _list(): return", "def _btc(x): return risk.crypto_base(x) == 'BTCUSD'\n\ndef _list(): return"),
 ("    listed = [x for x in _list() if risk.is_crypto(x)]", "    listed = [x for x in _list() if _btc(x)]"),
 ("        if not any(risk.is_crypto(x) for x in syms): syms.append(BTC)", "        if not any(_btc(x) for x in syms): syms.append(BTC)"),
 ("        syms = [x for x in syms if not risk.is_crypto(x)]\n        if not syms: syms = [x for x in str(st.DEFAULTS.get('symbols') or 'XAUUSD').split(',') if x.strip() and not risk.is_crypto(x)] or ['XAUUSD']",
  "        syms = [x for x in syms if not _btc(x)]\n        if not syms: syms = [x for x in str(st.DEFAULTS.get('symbols') or 'XAUUSD').split(',') if x.strip() and not risk.is_crypto(x)] or ['XAUUSD']"),
])
edit('backend/botstate.py', [
 ("'Not a setting you can change: the markets are closed. A Bitcoin market in Symbols keeps the bot looking.', None)",
  "'Gold and forex are closed on weekends. To trade on Saturday and Sunday, open the Admin panel, find Markets, tick Bitcoin or Ethereum and press Save.', None)"),
])
edit('backend/app.py', [
 ("from . import manual_close, burst_scope, btc_switch,", "from . import manual_close, burst_scope, btc_switch, markets,"),
 ("@app.get('/api/limits')\n@need(verified=True)\ndef limits_get(u)",
  "@app.get('/api/admin/markets')\n@need(admin=True)\ndef admin_markets_get(u): return jsonify(markets.status())\n\n@app.post('/api/admin/markets')\n@need(admin=True)\ndef admin_markets_set(u):\n    j = _j()\n    if 'weekend_only' in j and not isinstance(j['weekend_only'], bool): return jsonify(error='weekend_only must be true or false'), 400\n    if 'symbols' in j:\n        try: markets.set_symbols(j['symbols'], j.get('weekend_only'))\n        except ValueError as e: return jsonify(error=str(e)), 400\n    return jsonify(markets.status())\n\n@app.get('/api/limits')\n@need(verified=True)\ndef limits_get(u)"),
])
edit('tests/test_ds1.py', [("T('ETHUSD -> frxETHUSD (not in risk.CRYPTO)', ds.name('ETHUSD') == 'frxETHUSD')", "T('ETHUSD -> cryETHUSD (crypto since MK1)', ds.name('ETHUSD') == 'cryETHUSD')")])
edit('tests/test_wknd9.py', [("for x in ('XAUUSD', 'EURUSD', 'GBPJPY', '', None, 'ETHUSD'))", "for x in ('XAUUSD', 'EURUSD', 'GBPJPY', '', None, 'ETHEUR'))"),
                              ("is_crypto: gold, forex, empty and ETH are not", "is_crypto: gold, forex and empty are not")])
edit('tests/test_feed2.py', [("set(m) == {'XAUUSD', 'EURUSD', 'GBPUSD', 'USDJPY', 'BTCUSD'} and m['BTCUSD'] == 'BTC-USD')", "{'XAUUSD', 'EURUSD', 'GBPUSD', 'USDJPY', 'BTCUSD', 'ETHUSD'} <= set(m) and m['BTCUSD'] == 'BTC-USD' and m['ETHUSD'] == 'ETH-USD')")])
