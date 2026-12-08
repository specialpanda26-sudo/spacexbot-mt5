"""Tests for tools/quantlab.py and backend/quant_strats.py. Run: python tests/test_quantlab.py"""
import os, sys, math, random, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tools')); os.chdir(ROOT)
import quantlab as ql
import subprocess
from backend import strategies as S, brain, quant_strats as qs

R = []
def T(name, ok): R.append((name, bool(ok)))
def close(x, y, tol=1e-9): return x is not None and abs(x - y) < tol
def bar(o, h, l, c, t=0, sp=None): return {'t': t, 'o': o, 'h': h, 'l': l, 'c': c, 'v': 0, 'sp': sp}
def ts(y, mo, d, h=0, mi=0): return int(dt.datetime(y, mo, d, h, mi, tzinfo=dt.timezone.utc).timestamp())

def synth(n, seed=1, start=ts(2026, 1, 5), price=2000.0):
    """Random-walk M15 candles, weekdays only, volatility clustering, NO edge by construction (used as the null test)."""
    rnd = random.Random(seed); out = []; t = start; p = price; vol = 0.0008
    while len(out) < n:
        if dt.datetime.fromtimestamp(t, dt.timezone.utc).weekday() >= 5: t += 900; continue
        vol = 0.9 * vol + 0.1 * 0.0008 + 0.08 * abs(rnd.gauss(0, 0.0008)); o = p; path = [o]
        for _ in range(4): path.append(path[-1] * (1 + rnd.gauss(0, vol / 2)))
        c = path[-1]; h = max(path) * (1 + abs(rnd.gauss(0, vol / 4))); l = min(path) * (1 - abs(rnd.gauss(0, vol / 4)))
        out.append({'t': t, 'o': o, 'h': h, 'l': l, 'c': c, 'v': 0, 'sp': 25.0}); p = c; t += 900
    return out

# ---------------------------------------------------------------- simulator
# buy: signal on candle 0, entered at open of candle 1 (100.0), stop 98, target 104. No costs.
m = [bar(100, 100, 100, 100), bar(100, 101, 99.5, 100.5), bar(100.5, 104.5, 100, 104)]
r = ql.sim_trade(m, 0, 'buy', 98, 104)
T('buy: target hit = +2R', r and close(r['R'], 2.0) and r['exit_i'] == 2)
m = [bar(100, 100, 100, 100), bar(100, 101, 97.5, 98), bar(98, 99, 97, 98)]
r = ql.sim_trade(m, 0, 'buy', 98, 104); T('buy: stop hit = -1R', r and close(r['R'], -1.0))
m = [bar(100, 100, 100, 100), bar(100, 110, 90, 100)]
r = ql.sim_trade(m, 0, 'buy', 98, 104); T('both levels in one candle -> stop first (pessimistic)', r and close(r['R'], -1.0))
m = [bar(100, 100, 100, 100), bar(100, 100.5, 99.5, 100), bar(96, 97, 95, 96)]
r = ql.sim_trade(m, 0, 'buy', 98, 104); T('gap through the stop fills at the open (-2R)', r and close(r['R'], -2.0))
m = [bar(100, 100, 100, 100), bar(97, 99, 96, 98)]
T('gapped past the stop at entry -> trade skipped', ql.sim_trade(m, 0, 'buy', 98, 104) is None)
# costs: spread 0.5 on a buy: entry 100.5, stop 98 -> risk 2.5; target 104 -> pnl 3.5 -> +1.4R (not +2R)
m = [bar(100, 100, 100, 100), bar(100, 101, 99.5, 100.5), bar(100.5, 104.5, 100, 104)]
r = ql.sim_trade(m, 0, 'buy', 98, 104, spread_fixed=0.5); T('buy pays the spread (entry at the ask)', r and close(r['R'], 3.5 / 2.5))
r = ql.sim_trade(m, 0, 'buy', 98, 104, slip=0.1); T('slippage makes a winner smaller', r and r['R'] < 2.0)
m = [bar(100, 100, 100, 100), bar(100, 101, 97.5, 98)]
r0 = ql.sim_trade(m, 0, 'buy', 98, 104); r1 = ql.sim_trade(m, 0, 'buy', 98, 104, slip=0.2); T('slippage makes a loser bigger than -1R', r1['R'] < r0['R'])
# sell: entry at the bid 100, stop 102, target 96. Candles are bids; the ask = bid + spread, so the stop is hit at high + spread
m = [bar(100, 100, 100, 100), bar(100, 101.6, 99, 100), bar(100, 100.5, 95, 96)]
r = ql.sim_trade(m, 0, 'sell', 102, 96, spread_fixed=0.5); T('sell: stop is triggered on the ask (high + spread >= stop)', r and close(r['R'], -1.0))
r = ql.sim_trade(m, 0, 'sell', 102, 96, spread_fixed=0.0); T('sell: same candle without spread does not stop out', r and r['R'] > 0)
m = [bar(100, 100, 100, 100), bar(100, 100.5, 99.5, 100), bar(100, 100.5, 95.4, 96)]
r = ql.sim_trade(m, 0, 'sell', 102, 96, spread_fixed=0.5); T('sell: target is reached on the ask (low + spread <= target)', r and close(r['R'], 2.0))
m = [bar(100, 100, 100, 100), bar(100, 100.5, 99.5, 100), bar(100, 100.5, 95.7, 96)]
r = ql.sim_trade(m, 0, 'sell', 102, 96, spread_fixed=0.5); T('sell: a low of 95.7 is only 96.2 on the ask, target NOT hit', r and r['R'] < 2.0)
m = [bar(100, 100, 100, 100)] + [bar(100, 100.4, 99.6, 100)] * 5
r = ql.sim_trade(m, 0, 'buy', 98, 104, max_bars=3); T('time exit closes at market', r and r['bars'] == 4 and close(r['R'], 0.0))
m = [bar(100, 100, 100, 100, sp=40), bar(100, 101, 99.5, 100.5, sp=40), bar(100.5, 104.5, 100, 104, sp=40)]
r = ql.sim_trade(m, 0, 'buy', 98, 104, point=0.01); T('spread column x point is used', r and close(r['R'], (104 - 100.4) / 2.4))

# ---------------------------------------------------------------- statistics
T('breakeven win rate: 2R winners, 1R losers = 33.3%', close(ql.breakeven_win(2.0, 1.0), 1 / 3))
T('max drawdown in R', close(ql.max_dd_r([1, 1, -1, -1, -1, 2]), 3.0))
T('t-stat of a constant positive series is large', ql.tstat([0.2 + 0.01 * (i % 3) for i in range(100)]) > 10)
T('t-stat of an empty/short list is 0', ql.tstat([]) == 0.0 and ql.tstat([1.0]) == 0.0)
d1, s0 = ql.deflated_sharpe(0.2, 400, 0.0, 3.0, 0.0, 1)
T('DSR: one trial, strong Sharpe -> near 1, benchmark 0', d1 > 0.99 and s0 == 0.0)
d2, s2 = ql.deflated_sharpe(0.0, 400, 0.0, 3.0, 0.01, 50)
T('DSR: zero Sharpe among 50 trials is below 0.5 (luck)', d2 < 0.5 and s2 > 0)
d3, _ = ql.deflated_sharpe(0.08, 150, 0.0, 3.0, 0.004, 30); d4, _ = ql.deflated_sharpe(0.08, 150, 0.0, 3.0, 0.004, 3)
T('DSR falls as more strategies are tried', d3 < d4)
adj = ql.bh_adjust([0.01, 0.04, 0.03, 0.5]); T('BH adjusted p-values: monotone and >= raw', all(a >= p for a, p in zip(adj, [0.01, 0.04, 0.03, 0.5])) and adj[0] <= adj[2] <= adj[1])
mc = ql.monte_carlo([1.0, -1.0] * 50, risk_pct=1.0, ruin_dd=50.0, sims=500)
T('Monte Carlo: breakeven series, small risk -> tiny ruin chance', mc and mc['ruin'] == 0.0 and mc['dd95'] < 15)
mc = ql.monte_carlo([-1.0] * 60 + [0.5] * 10, risk_pct=5.0, ruin_dd=50.0, sims=500)
T('Monte Carlo: losing series at 5% risk -> ruin', mc and mc['ruin'] > 90)
w = ql.select_on_past({'a': [{'i': 400, 'exit_i': 410, 'R': 1.0}] * 40 + [{'i': 5000, 'exit_i': 5010, 'R': -1.0}] * 10}, 6000, 2, min_prior=30)
T('select-on-past: picks a strategy that was good before, reports it lost after', w['n_oos'] == 10 and w['oos_avg_r'] < 0 and w['is_avg_r'] > 0)

# ---------------------------------------------------------------- no look-ahead on the H1 filter
m15 = [bar(1, 1, 1, 1, t=3600 * 10 + 900 * k) for k in range(8)]; h1 = [bar(1, 1, 1, 1, t=3600 * 10), bar(1, 1, 1, 1, t=3600 * 11)]
k = ql.h1_closed_index(m15, h1)
T('H1 candle 10:00 is visible only once the 10:45 M15 candle has closed', k[2] == 0 and k[3] == 1)
T('H1 candle 11:00 is visible only after 11:45 closes', k[6] == 1 and k[7] == 2)

# ---------------------------------------------------------------- new strategies fire on hand-built setups
flat = lambda t0, n, mid=100.0: [bar(mid, mid + 0.5, mid - 0.5, mid, t=t0 + 900 * j) for j in range(n)]
t0 = ts(2026, 1, 12, 0, 0)
m = flat(t0, 100) + [bar(100.2, 102.5, 100.1, 100.3, t=t0 + 900 * 100)]
r = qs.liq_sweep(m, []); T('liq_sweep: stop-run above the range with a long wick -> sell', r and r['side'] == 'sell' and r['sl'] > 102.5)
m = flat(t0, 100) + [bar(99.8, 99.9, 97.5, 99.7, t=t0 + 900 * 100)]
r = qs.liq_sweep(m, []); T('liq_sweep: stop-run below -> buy', r and r['side'] == 'buy' and r['sl'] < 97.5)
m = flat(t0, 100) + [bar(100, 100.4, 99.6, 100.1, t=t0 + 900 * 100)]
T('liq_sweep: nothing in a quiet candle', qs.liq_sweep(m, []) is None)

def blocks_series(extra):
    out = []; base = ts(2026, 1, 12, 0, 0)
    for b in range(20):                                    # 20 complete H4 candles, each 95..105
        for j in range(16):
            t = base + b * 14400 + j * 900
            out.append(bar(100, 105 if j == 0 else 101, 95 if j == 1 else 99, 100, t=t))
    start = base + 20 * 14400
    for j, x in enumerate(extra): out.append({**x, 't': start + j * 900})
    return out
quiet = [bar(100, 101, 99, 100)] * 3
m = blocks_series(quiet + [bar(103, 106.5, 102.5, 103.5)]); r = qs.crt_purge(m, [])
T('crt_purge: purge of the previous H4 high that closes back inside -> sell', r and r['side'] == 'sell')
m = blocks_series(quiet + [bar(97, 97.5, 93.5, 96.5)]); r = qs.crt_purge(m, [])
T('crt_purge: purge of the previous H4 low -> buy', r and r['side'] == 'buy')
m = blocks_series([bar(103, 106.5, 102.5, 103.5)] + quiet + [bar(103, 106.5, 102.5, 103.5)])
T('crt_purge: only one purge per box and side', qs.crt_purge(m, []) is None)
m = blocks_series(quiet + [bar(103, 106.5, 107, 107)]); T('crt_purge: a close outside the box is a breakout, not a purge', qs.crt_purge(m, []) is None)

rnd = random.Random(3); wide = []
for j in range(150):
    c = 100 + rnd.uniform(-1.5, 1.5); wide.append(bar(c, c + 1.0, c - 1.0, c + rnd.uniform(-0.5, 0.5), t=t0 + 900 * j))
tight = [bar(100 + (0.02 if j % 2 else -0.02), 100.1, 99.9, 100 + (0.02 if j % 2 else -0.02), t=t0 + 900 * (150 + j)) for j in range(40)]
brk = bar(100.0, 100.9, 99.95, 100.85, t=t0 + 900 * 190)
r = qs.vol_squeeze(wide + tight + [brk], []); T('vol_squeeze: strong close above a squeezed band -> buy', r and r['side'] == 'buy')
T('vol_squeeze: no signal without a squeeze', qs.vol_squeeze(wide + [bar(100, 101, 99.9, 100.9, t=t0 + 900 * 150)], []) is None)

day = ts(2026, 1, 13, 0, 0); hist = flat(day - 900 * 150, 150, 100.0)
asia = [bar(100, 101, 99, 100, t=day + 900 * j) for j in range(28)]                      # 00:00 to 06:45, range 99..101
mid = [bar(100, 100.5, 99.5, 100, t=day + 900 * j) for j in range(28, 33)]               # 07:00 to 08:00
m = hist + asia + mid + [bar(100.6, 102.2, 100.5, 100.8, t=day + 900 * 33)]
r = qs.asia_fade(m, []); T('asia_fade: London sweep of the Asian high closing back inside -> sell', r and r['side'] == 'sell')
m = hist + asia + [bar(100.6, 102.2, 100.5, 100.8, t=day + 900 * 28)] + mid[:2] + [bar(100.6, 102.2, 100.5, 100.8, t=day + 900 * 31)]
T('asia_fade: second sweep of the same side the same day is ignored', qs.asia_fade(m, []) is None)
m = hist + asia + mid + [bar(100.6, 102.2, 100.5, 100.8, t=day + 900 * 33 + 3600 * 6)]
T('asia_fade: outside the London window nothing fires', qs.asia_fade(m, []) is None)

up = [bar(100 + 0.5 * j, 100.5 + 0.5 * j, 99.8 + 0.5 * j, 100.3 + 0.5 * j, t=t0 + 900 * j) for j in range(250)]
peak = up[-1]['h']; cons = [bar(peak - 1, peak, peak - 1.6, peak - 1.0, t=t0 + 900 * (250 + j)) for j in range(49)]
brk = bar(peak - 1, peak + 1.8, peak - 1.1, peak + 1.6, t=t0 + 900 * 299)
r = qs.donchian_break(up + cons + [brk], []); T('donchian_break: first close above the 24h high in an uptrend -> buy', r and r['side'] == 'buy')
T('donchian_break: no signal inside the channel', qs.donchian_break(up + cons, []) is None)

# ---------------------------------------------------------------- registration + safety
names = {f.__name__ for f in S.ALL}
T('all five new strategies are registered', qs.QUANT_NAMES <= names and len(qs.QUANT_NAMES) == 5)
def fresh(code):
    env = {k: v for k, v in os.environ.items() if k != 'QUANT_STRATS'}
    return subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env, capture_output=True, text=True).stdout.strip()
T('bot unchanged: without QUANT_STRATS the new strategies are not registered', fresh('from backend import strategies as S; print(sorted(f.__name__ for f in S.ALL if f.__name__ in ("liq_sweep","crt_purge","vol_squeeze","asia_fade","donchian_break")))') == '[]')
T('new strategies get a readable name once registered', all(n in __import__('backend.strategy_info', fromlist=['INFO']).INFO for n in qs.QUANT_NAMES))

# ---------------------------------------------------------------- parity: quantlab signals == brain.evaluate signals (same candles, min_conf=1)
data = synth(760, 7); legacy = [f.__name__ for f in S.ALL if f.__name__ not in qs.QUANT_NAMES]
ql.START = 300; ax = ql.adx_series(data); ql._init(data, [], [0] * len(data), ax)
hits = {n: ql._hits_for(n) for n in legacy}
mine = {(i, s[1], round(s[2], 5)) for s in [(x[0], x[1], x[2], x[3], x[4]) for x in ql.build_signals(hits, legacy, data, 1, 2.0)] for i in [s[0]]}
theirs = set()
for i in range(300, len(data) - 1):
    r = brain.evaluate(data[max(0, i - ql.WINDOW): i + 1], [], min_conf=1, off=tuple(qs.QUANT_NAMES))
    if r: theirs.add((i, r['side'], round(r['sl'], 5)))
T('parity: quantlab builds the same signals as brain.evaluate (%d vs %d)' % (len(mine), len(theirs)), mine == theirs)

# ---------------------------------------------------------------- null test: no edge on random data -> nothing may PASS
args = dict(spread=0.0, point=0.01, slip=0.05, comm=0.0, rr=2.0, folds=4, risk=1.0, ruin=50.0, mc=300, jobs=1, cooldown=4,
            only=sorted(qs.QUANT_NAMES) + ['ema_pullback', 'bb_reversion', 'macd_cross'], min_conf=[1], out='', trades='', no_cache=True)
res = ql.evaluate_all(synth(3500, 11), [], args)
T('null test: random walk + costs -> no strategy passes the gates', all(r['verdict'] == 'FAIL' for r in res['rows'].values()))
T('null test: pooled average R after costs is not positive', sum(r['avg_r'] * r['n'] for r in res['rows'].values()) <= 0)

bad = [n for n, ok in R if not ok]
for n, ok in R: print(('PASS ' if ok else 'FAIL ') + n)
print('\n%d/%d passed' % (len(R) - len(bad), len(R)))
sys.exit(1 if bad else 0)
