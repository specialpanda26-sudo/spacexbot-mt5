"""Export MT5 history to CSVs that tools/quantlab.py reads, with broker server time converted to UTC.
Windows only (the MetaTrader5 Python package talks to your running MT5 terminal). Not tested inside the sandbox this was written in:
run it once and CHECK the times (see 'Verify' below) before trusting any session-based result.

  pip install MetaTrader5
  python tools/export_mt5.py XAUUSD --years 3 --out data
  -> data/XAUUSD_M15.csv and data/XAUUSD_H1.csv  (tab separated: date time open high low close tickvol vol spread_points)
  python tools/quantlab.py data/XAUUSD_M15.csv data/XAUUSD_H1.csv --point 0.01 --slip 0.05

Flags: --years N | --from YYYY-MM-DD --to YYYY-MM-DD | --out DIR | --server-offset-hours H | --dst us|none
Time conversion: MT5 stamps candles in the broker's server time. Most brokers use GMT+2 in winter and GMT+3 in summer, switching on US
daylight-saving dates. By default the script reads the current offset from the live tick; if it is 2 or 3 it applies that US-DST rule to
history, otherwise it applies the fixed offset. Override with --server-offset-hours (winter offset) and --dst if your broker differs.
Verify: the candle containing a US data release (NFP, first Friday of the month, 13:30 UTC in summer / 13:30 UTC in winter as well,
8:30 New York) should show its big range at 13:30 UTC in the exported file in BOTH summer and winter. If it moves by an hour between
seasons, the DST rule is wrong for your broker.
Note: broker history is limited (often a few years of M15). For longer history add Dukascopy data and compare it with this file.
Points per price unit differ by symbol: gold with 2 decimals is --point 0.01, 5-digit FX pairs are 0.00001, 3-digit JPY pairs 0.001."""
import sys, os, time, datetime as dt
from zoneinfo import ZoneInfo

NY = ZoneInfo('America/New_York')

def arg(argv, key, default=None):
    for i, a in enumerate(argv):
        if a == key and i + 1 < len(argv): return argv[i + 1]
        if a.startswith(key + '='): return a.split('=', 1)[1]
    return default

def to_utc(server_ts, winter_off, dst):
    """Server 'epoch' (really server wall clock stamped as UTC) -> true UTC epoch."""
    if dst == 'us':
        guess = dt.datetime.fromtimestamp(server_ts - (winter_off + 1) * 3600, dt.timezone.utc)
        summer = bool(guess.astimezone(NY).dst())
        return server_ts - (winter_off + (1 if summer else 0)) * 3600
    return server_ts - winter_off * 3600

def main(argv):
    pos = [argv[0]] if argv and not argv[0].startswith('--') else []
    if not pos: raise SystemExit(__doc__)
    sym = pos[0]
    try: import MetaTrader5 as mt5
    except ImportError: raise SystemExit('Install it first:  pip install MetaTrader5   (Windows only, MT5 terminal must be running and logged in)')
    if not mt5.initialize(): raise SystemExit('Could not connect to MT5: %s' % (mt5.last_error(),))
    if not mt5.symbol_select(sym, True): raise SystemExit('Symbol %s not found in Market Watch. Use the exact broker name (e.g. XAUUSD, XAUUSDm).' % sym)
    off_arg = arg(argv, '--server-offset-hours'); dst = arg(argv, '--dst')
    if off_arg is not None: winter_off = int(float(off_arg)); dst = dst or 'us'
    else:
        tick = mt5.symbol_info_tick(sym); off = round((tick.time - time.time()) / 1800) / 2 if tick else None
        if off is None: raise SystemExit('No live tick to read the server offset from. Pass --server-offset-hours.')
        if off in (2, 3): winter_off = 2; dst = dst or 'us'
        else: winter_off = int(off); dst = dst or 'none'
        print('detected broker offset GMT%+g -> using winter offset %d, dst rule %s' % (off, winter_off, dst))
    end = dt.datetime.fromisoformat(arg(argv, '--to')).replace(tzinfo=dt.timezone.utc) if arg(argv, '--to') else dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    start = dt.datetime.fromisoformat(arg(argv, '--from')).replace(tzinfo=dt.timezone.utc) if arg(argv, '--from') else end - dt.timedelta(days=365 * float(arg(argv, '--years', 3)))
    out = arg(argv, '--out', 'data'); os.makedirs(out, exist_ok=True)
    for name, tf in (('M15', mt5.TIMEFRAME_M15), ('H1', mt5.TIMEFRAME_H1)):
        rates = mt5.copy_rates_range(sym, tf, start, end)
        if rates is None or len(rates) == 0: print('%s: no data (%s). Scroll the chart back in MT5 to download history, then retry.' % (name, mt5.last_error())); continue
        path = os.path.join(out, '%s_%s.csv' % (sym, name)); n = 0; last = None
        with open(path, 'w', encoding='utf-8') as f:
            for r in rates:
                u = to_utc(int(r['time']), winter_off, dst)
                if last is not None and u <= last: continue                       # a DST fall-back can repeat an hour: keep the first, drop duplicates
                last = u; d = dt.datetime.fromtimestamp(u, dt.timezone.utc)
                f.write('%s\t%s\t%.5f\t%.5f\t%.5f\t%.5f\t%d\t%d\t%d\n' % (d.strftime('%Y.%m.%d'), d.strftime('%H:%M:%S'), r['open'], r['high'], r['low'], r['close'], r['tick_volume'], r['real_volume'], r['spread'])); n += 1
        first = dt.datetime.fromtimestamp(to_utc(int(rates[0]['time']), winter_off, dst), dt.timezone.utc).date()
        print('%s: %d candles %s to %s -> %s' % (name, n, first, d.date(), path))
    mt5.shutdown()

if __name__ == '__main__':
    main(sys.argv[1:])
