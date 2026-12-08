"""Five objective, rule-based strategies taken from the trading-engine blueprint (Addendum A).
Same contract as backend/strategies.py: fn(m15, h1) -> {'side','sl','name'} or None, on CLOSED candles (t = UTC epoch of the open).

OPT-IN: nothing in the bot changes unless the environment variable QUANT_STRATS=1 is set (then they join strategies.ALL like any other
strategy). tools/quantlab.py sets it for itself, so you can test them without touching the running bot. Prove them first:
    python tools/quantlab.py XAUUSD_M15.csv XAUUSD_H1.csv --point 0.01 --only=liq_sweep,crt_purge,vol_squeeze,asia_fade,donchian_break
Every tunable number is in PARAMS below. Change a value, re-run quantlab, compare. Each variant you try counts as another strategy
tried (the Deflated Sharpe in quantlab is only honest if you pass the same --only list and count your variants), so tweak with a reason,
not by hunting for the best-looking number. Sessions use fixed UTC hours (no daylight-saving shift): London opens 07:00 UTC in
summer and 08:00 UTC in winter, so test summer and winter separately."""
import datetime as dt
from .indicators import ema, atr, bollinger

PARAMS = {
    # liq_sweep: fade a stop-run beyond the rolling extreme of the last `lookback` candles (blueprint 4.1)
    'liq_sweep': dict(lookback=48, eps_atr=0.05, wick_ratio=1.5, body_floor_atr=0.05, sl_atr=0.10, vol_z=1.5, min_range_atr=0.6),
    # crt_purge: previous complete H4 candle is the dealing range; fade a purge of its high/low that closes back inside (blueprint 4.2)
    'crt_purge': dict(block_secs=14400, min_range_htf_atr=0.8, sl_atr=0.10, use_equilibrium_target=False),
    # vol_squeeze: Bollinger width in its lowest `squeeze_pct` of the last `rank_window` candles, then the first close outside the band
    'vol_squeeze': dict(bb_n=20, bb_k=2.0, rank_window=100, squeeze_pct=0.20, body_atr=0.6, sl_atr=1.5),
    # asia_fade: fade a sweep of the Asian range (00:00 to `asia_end` UTC) during London (`start`..`end` UTC)
    'asia_fade': dict(asia_end=7, start=7, end=11, eps_atr=0.05, sl_atr=0.10, min_range_atr=0.5, max_range_atr=6.0, min_asia_candles=12),
    # donchian_break: first close beyond the `channel`-candle high/low, with the EMA50/200 trend (time-series momentum proxy)
    'donchian_break': dict(channel=96, body_atr=0.5, sl_atr=2.0),
}

def _up_dn(m, h):
    c = [x['c'] for x in m]; e50, e200 = ema(c, 50)[-1], ema(c, 200)[-1]
    up, dn = e50 > e200 and c[-1] > e200, e50 < e200 and c[-1] < e200
    if len(h) >= 200:
        hc = [x['c'] for x in h]; a, b = ema(hc, 50)[-1], ema(hc, 200)[-1]; up &= a > b; dn &= a < b
    return up, dn

def _vol_ok(m, z):
    """Tick-volume z-score gate. Skipped (always true) when the feed carries no volume."""
    v = [x.get('v') or 0 for x in m[-51:]]
    if len(v) < 51 or v[-1] <= 0 or sum(v[:-1]) <= 0: return True
    prev = v[:-1]; mu = sum(prev) / len(prev); sd = (sum((x - mu) ** 2 for x in prev) / len(prev)) ** 0.5
    return sd > 0 and (v[-1] - mu) / sd >= z

def liq_sweep(m, h):
    """Price pierces the rolling high/low by a little, closes back inside, with a long rejection wick: fade it."""
    p = PARAMS['liq_sweep']; k = p['lookback']
    if len(m) < k + 20: return None
    b = m[-1]; a = atr(m)[-1]
    if not a: return None
    hi = max(x['h'] for x in m[-k - 1:-1]); lo = min(x['l'] for x in m[-k - 1:-1])
    if hi - lo < p['min_range_atr'] * a: return None
    body = max(abs(b['c'] - b['o']), p['body_floor_atr'] * a); top, bot = max(b['o'], b['c']), min(b['o'], b['c'])
    if b['h'] > hi + p['eps_atr'] * a and b['c'] < hi and (b['h'] - top) >= p['wick_ratio'] * body and _vol_ok(m, p['vol_z']):
        return {'side': 'sell', 'sl': b['h'] + p['sl_atr'] * a, 'name': 'liq_sweep'}
    if b['l'] < lo - p['eps_atr'] * a and b['c'] > lo and (bot - b['l']) >= p['wick_ratio'] * body and _vol_ok(m, p['vol_z']):
        return {'side': 'buy', 'sl': b['l'] - p['sl_atr'] * a, 'name': 'liq_sweep'}

def _blocks(m, secs):
    """Group candles into time blocks (H4 by default). -> ordered list of (block_start, [candles])."""
    out = []; cur = None
    for x in m:
        s = x['t'] - x['t'] % secs
        if cur is None or cur[0] != s: cur = (s, []); out.append(cur)
        cur[1].append(x)
    return out

def crt_purge(m, h):
    """Candle Range Theory: the previous complete H4 candle is the box. A candle that pierces its high (or low) and closes back
    inside is a purge; fade it toward the other side of the box (blueprint 4.2)."""
    p = PARAMS['crt_purge']; secs = p['block_secs']; per = secs // 900
    if len(m) < 300: return None
    blocks = _blocks(m, secs); b = m[-1]
    if len(blocks) < 17 or blocks[-1][0] != b['t'] - b['t'] % secs: return None
    full = [(s, cs) for s, cs in blocks[:-1] if len(cs) >= per - 2]            # complete higher-timeframe candles only
    if len(full) < 16 or full[-1][0] != blocks[-2][0]: return None              # the block right before this one must be complete
    htf = [{'o': cs[0]['o'], 'h': max(x['h'] for x in cs), 'l': min(x['l'] for x in cs), 'c': cs[-1]['c']} for _, cs in full]
    ha = atr(htf)[-1]; H, L = htf[-1]['h'], htf[-1]['l']; rng = H - L; a = atr(m)[-1]
    if not ha or not a or rng < p['min_range_htf_atr'] * ha: return None
    cur = blocks[-1][1][:-1]                                                    # earlier candles of this same block
    for x in cur:                                                               # one purge per box and side
        if (x['h'] > H and x['c'] < H) or (x['l'] < L and x['c'] > L): return None
    if b['h'] > H and L < b['c'] < H:
        r = {'side': 'sell', 'sl': b['h'] + p['sl_atr'] * a, 'name': 'crt_purge'}
        if p['use_equilibrium_target']: r['tp'] = L + 0.5 * rng
        return r
    if b['l'] < L and L < b['c'] < H:
        r = {'side': 'buy', 'sl': b['l'] - p['sl_atr'] * a, 'name': 'crt_purge'}
        if p['use_equilibrium_target']: r['tp'] = L + 0.5 * rng
        return r

def vol_squeeze(m, h):
    """Volatility compression then expansion: the first strong close outside the Bollinger band after a squeeze."""
    p = PARAMS['vol_squeeze']; n = p['bb_n']
    if len(m) < p['rank_window'] + n + 5: return None
    c = [x['c'] for x in m]; mid, up, lo = bollinger(c, n, p['bb_k']); a = atr(m)[-1]; b = m[-1]
    if not a: return None
    w = [(u - l) / md if md else 0.0 for u, l, md in zip(up, lo, mid)]
    ref = sorted(w[-p['rank_window'] - 2:-2]); prior = w[-2]
    if not ref or prior > ref[max(0, int(p['squeeze_pct'] * len(ref)) - 1)]: return None     # prior candle must be in the squeeze
    if abs(b['c'] - b['o']) < p['body_atr'] * a: return None
    if b['c'] > up[-2] and m[-2]['c'] <= up[-2] and b['c'] > b['o']: return {'side': 'buy', 'sl': b['c'] - p['sl_atr'] * a, 'name': 'vol_squeeze'}
    if b['c'] < lo[-2] and m[-2]['c'] >= lo[-2] and b['c'] < b['o']: return {'side': 'sell', 'sl': b['c'] + p['sl_atr'] * a, 'name': 'vol_squeeze'}

def asia_fade(m, h):
    """London-session fade of a sweep of the Asian range: pierce beyond it, close back inside, trade back toward the range."""
    p = PARAMS['asia_fade']
    if len(m) < 120: return None
    b = m[-1]; t = dt.datetime.fromtimestamp(b['t'], dt.timezone.utc)
    if not (p['start'] <= t.hour < p['end']): return None
    day = t.date(); d = lambda x: dt.datetime.fromtimestamp(x['t'], dt.timezone.utc)
    asia = [x for x in m if d(x).date() == day and d(x).hour < p['asia_end']]
    if len(asia) < p['min_asia_candles']: return None
    hi, lo = max(x['h'] for x in asia), min(x['l'] for x in asia); a = atr(m)[-1]
    if not a or not (p['min_range_atr'] * a <= hi - lo <= p['max_range_atr'] * a): return None
    today = [x for x in m[:-1] if d(x).date() == day and d(x).hour >= p['asia_end']]
    swept_hi = lambda x: x['h'] > hi + p['eps_atr'] * a and x['c'] < hi
    swept_lo = lambda x: x['l'] < lo - p['eps_atr'] * a and x['c'] > lo
    if swept_hi(b) and b['c'] > lo and not any(swept_hi(x) for x in today): return {'side': 'sell', 'sl': b['h'] + p['sl_atr'] * a, 'name': 'asia_fade'}
    if swept_lo(b) and b['c'] < hi and not any(swept_lo(x) for x in today): return {'side': 'buy', 'sl': b['l'] - p['sl_atr'] * a, 'name': 'asia_fade'}

def donchian_break(m, h):
    """First close beyond the N-candle channel in the direction of the EMA50/200 trend (turtle-style trend following)."""
    p = PARAMS['donchian_break']; k = p['channel']
    if len(m) < max(220, k + 5): return None
    b, pv = m[-1], m[-2]; a = atr(m)[-1]
    if not a or abs(b['c'] - b['o']) < p['body_atr'] * a: return None
    hi = max(x['h'] for x in m[-k - 1:-1]); lo = min(x['l'] for x in m[-k - 1:-1]); hi_p = max(x['h'] for x in m[-k - 2:-2]); lo_p = min(x['l'] for x in m[-k - 2:-2])
    up, dn = _up_dn(m, h)
    if up and b['c'] > hi and pv['c'] <= hi_p: return {'side': 'buy', 'sl': b['c'] - p['sl_atr'] * a, 'name': 'donchian_break'}
    if dn and b['c'] < lo and pv['c'] >= lo_p: return {'side': 'sell', 'sl': b['c'] + p['sl_atr'] * a, 'name': 'donchian_break'}

QUANT = [liq_sweep, crt_purge, vol_squeeze, asia_fade, donchian_break]
QUANT_NAMES = {f.__name__ for f in QUANT}
QUANT_REVERSION = {'liq_sweep', 'crt_purge', 'asia_fade'}        # skipped in strong trends (ADX above 28)
QUANT_TREND = {'donchian_break'}                                 # skipped in dead ranges (ADX below 18)
# vol_squeeze is in neither group on purpose: compression is exactly when ADX is low, so the trend filter would block it.

QUANT_INFO = {
    'liq_sweep': ('Liquidity sweep', 'Price pierces the last 12 hours high or low, closes back inside with a long rejection wick: fade the stop-run.'),
    'crt_purge': ('CRT purge', 'Previous 4-hour candle is the box. Price pokes outside it and closes back inside: trade back into the box.'),
    'vol_squeeze': ('Volatility squeeze', 'Bollinger bands pinch to a 100-candle low, then the first strong close outside the band: trade the expansion.'),
    'asia_fade': ('Asia range fade', 'During London, price sweeps the Asian high or low and closes back inside: fade it back into the range.'),
    'donchian_break': ('Channel breakout', 'First close beyond the 24-hour high or low in the direction of the EMA 50/200 trend.'),
}
