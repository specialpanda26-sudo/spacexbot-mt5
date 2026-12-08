"""quantlab: honest backtester for the bot's REAL strategies (backend.strategies.ALL), built to answer one question:
"is there an edge after costs, or is this luck?"

What it does that tools/backtest.py does not:
  1. Costs: buys fill at the ASK (bid + spread), sells at the BID, stops fill with slippage, optional commission.
     Spread comes from the MT5 export's spread column (needs --point) or a fixed --spread in price units.
  2. Realistic entry: the signal is read on a CLOSED candle, the trade is entered at the NEXT candle's open
     (the live bot sends a market order after the candle closes), with the signal's own SL/TP kept as they are.
  3. No look-ahead on H1: only H1 candles that have fully closed by the M15 signal's close are shown to strategies.
  4. Statistics per strategy: win% vs breakeven win%, average R, t-stat, bootstrap 95% CI, profit factor,
     Deflated Sharpe Ratio (corrects for trying many strategies), Benjamini-Hochberg adjusted p-value.
  5. Walk-forward: results per fold, plus "select on the past, trade the future" (what picking last period's winners really earns).
  6. Monte Carlo on the trade sequence: 95th-percentile drawdown and risk of ruin at your risk %.
  7. A PASS/FAIL gate per strategy (thresholds in GATES below). Default answer is FAIL until the data says otherwise.

Usage (run from the repo root):
  python tools/quantlab.py XAUUSD_M15.csv [XAUUSD_H1.csv] --point 0.01
  Flags: --spread=0.25 (fixed spread, price units, used when the CSV has no spread column) --slip=0.05 (price units per fill)
         --comm=0 (round-turn commission, price units) --rr=2 --folds=6 --risk=1 --ruin=50 --mc=10000
         --only=a,b --jobs=4 --cooldown=4 --min-conf=1,2,3 --out=quantlab_report.json --trades=trades.csv --no-cache
CSV: MT5 export (date time open high low close tickvol vol spread), tab or comma separated. Times are treated as UTC:
convert broker server time to UTC before exporting, or session strategies will be off by 2-3 hours.
Test on data the strategies were NOT designed on, and use at least a year of M15. Numbers below ~200 trades prove nothing."""
import sys, os, csv, json, math, pickle, hashlib, datetime as dt
os.environ['QUANT_STRATS'] = '1'                    # make the opt-in strategies visible to this tool only (the live bot is untouched)
from statistics import NormalDist
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, '.')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
try:
    import numpy as np
except Exception:                                    # numpy is optional: Monte Carlo falls back to fewer pure-python runs
    np = None

START = 300                                          # first bar a strategy may trade (dual_thrust needs 300 candles)
WINDOW = 400                                         # candles shown to strategies, same as tools/backtest.py
H1_WINDOW = 300
NORM = NormalDist()
GATES = dict(min_trades=200, min_avg_r=0.10, ci_low_above=0.0, min_dsr=0.95, min_pos_folds=0.60)

# ---------------------------------------------------------------- data
FMT = ['%Y.%m.%d %H:%M:%S', '%Y.%m.%d %H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M']
def _t(s):
    for f in FMT:
        try: return dt.datetime.strptime(s, f)
        except ValueError: pass
    raise ValueError(s)

def load(path):
    """-> list of candles {t,o,h,l,c,v,sp}. t = UTC epoch of the candle OPEN. sp = spread in points or None."""
    rows = []
    with open(path, newline='', encoding='utf-8-sig') as f: text = f.read()
    delim = '\t' if '\t' in text.splitlines()[0] else ','
    for r in csv.reader(text.splitlines(), delimiter=delim):
        try:
            if ':' in r[1]: t = _t(r[0] + ' ' + r[1]); o, h, l, c = map(float, r[2:6]); sp = float(r[8]) if len(r) > 8 and r[8] != '' else None
            else: t = _t(r[0]); o, h, l, c = map(float, r[1:5]); sp = None
        except Exception: continue
        rows.append({'t': int(t.replace(tzinfo=dt.timezone.utc).timestamp()), 'o': o, 'h': h, 'l': l, 'c': c, 'v': 0, 'sp': sp})
    rows.sort(key=lambda x: x['t'])
    out = []
    for x in rows:                                   # drop duplicate timestamps
        if out and x['t'] == out[-1]['t']: continue
        out.append(x)
    return out

def h1_closed_index(m15, h1):
    """For each M15 bar i: how many H1 candles have FULLY closed by the end of that M15 candle (no look-ahead)."""
    out = []; k = 0
    for b in m15:
        end = b['t'] + 900
        while k < len(h1) and h1[k]['t'] + 3600 <= end: k += 1
        out.append(k)
    return out

# ---------------------------------------------------------------- signal generation (parallel, per strategy)
_D = {}
def _init(m15, h1, h1k, ax):
    _D.update(m15=m15, h1=h1, h1k=h1k, ax=ax)

def _hits_for(name):
    """Run ONE strategy on every bar, applying the brain's ADX regime filter. -> [(i, side, sl, tp|None, ax)]"""
    from backend.strategies import ALL, REVERSION, TREND
    fn = {f.__name__: f for f in ALL}[name]; m15, h1, h1k, ax = _D['m15'], _D['h1'], _D['h1k'], _D['ax']
    out = []
    for i in range(START, len(m15) - 1):
        w = m15[max(0, i - WINDOW): i + 1]; k = h1k[i]; hh = h1[max(0, k - H1_WINDOW): k]
        try: r = fn(w, hh)
        except Exception: r = None
        if not r: continue
        a = ax[i]
        if a and r['name'] in REVERSION and a > 28.0: continue
        if a and r['name'] in TREND and a < 18.0: continue
        out.append((i, r['side'], float(r['sl']), r.get('tp'), a, bool(r.get('solo'))))
    return out

def adx_series(m15):
    from backend.indicators import adx
    out = [0.0] * len(m15)
    for i in range(START, len(m15)): out[i] = adx(m15[max(0, i - WINDOW): i + 1])[-1]
    return out

def gen_hits(m15, h1, names, jobs, cache_path=None):
    key = hashlib.md5((str(len(m15)) + str(m15[-1]['t']) + str(len(h1)) + ','.join(sorted(names))).encode()).hexdigest()
    if cache_path and os.path.exists(cache_path):
        try:
            c = pickle.load(open(cache_path, 'rb'))
            if c.get('key') == key: print('using cached signals', cache_path); return c['hits'], c['ax']
        except Exception: pass
    h1k = h1_closed_index(m15, h1); ax = adx_series(m15); hits = {}
    if jobs > 1:
        with ProcessPoolExecutor(max_workers=jobs, initializer=_init, initargs=(m15, h1, h1k, ax)) as ex:
            for n, res in zip(names, ex.map(_hits_for, names)): hits[n] = res; print('  %-20s %5d raw signals' % (n, len(res)), flush=True)
    else:
        _init(m15, h1, h1k, ax)
        for n in names: hits[n] = _hits_for(n); print('  %-20s %5d raw signals' % (n, len(hits[n])), flush=True)
    if cache_path:
        try: pickle.dump({'key': key, 'hits': hits, 'ax': ax}, open(cache_path, 'wb'))
        except Exception: pass
    return hits, ax

def build_signals(hits, names, m15, min_conf=1, rr=2.0, max_stop=3.5):
    """Mirror of backend.brain.evaluate after the strategies ran: side majority, widest stop, 0.5..max_stop ATR stop gate, rr target.
    solo test = names=[one strategy], min_conf=1. -> sorted [(i, side, sl, tp, 'a+b')]"""
    from backend.indicators import atr
    byi = {}
    for n in names:
        for (i, side, sl, tp, a, solo) in hits.get(n, []): byi.setdefault(i, []).append((n, side, sl, tp, solo))
    sigs = []
    for i in sorted(byi):
        hs = byi[i]; buys = [x for x in hs if x[1] == 'buy']; sells = [x for x in hs if x[1] == 'sell']
        if len(buys) == len(sells): continue
        grp, side = (buys, 'buy') if len(buys) > len(sells) else (sells, 'sell')
        if len(grp) < min_conf and not any(x[4] for x in grp): continue          # a strategy flagged solo may trade alone
        entry = m15[i]['c']; a = atr(m15[max(0, i - WINDOW): i + 1])[-1]
        sl = min(x[2] for x in grp) if side == 'buy' else max(x[2] for x in grp); dist = abs(entry - sl)
        if not (0.5 * a <= dist <= max_stop * a): continue
        tp = entry + rr * dist if side == 'buy' else entry - rr * dist
        if len(grp) == 1 and grp[0][3]:
            t = grp[0][3]
            if (side == 'buy' and t > entry) or (side == 'sell' and t < entry): tp = float(t)
        sigs.append((i, side, sl, tp, '+'.join(x[0] for x in grp)))
    return sigs

# ---------------------------------------------------------------- trade simulation with costs
def sim_trade(m, i, side, sl, tp, spread_fixed=0.0, point=0.0, slip=0.0, comm=0.0, max_bars=200):
    """Signal read on closed candle i, entered at the OPEN of candle i+1. Candles are BID prices; ask = bid + spread.
    buy : fills at ask + slip; stop/target are hit on the bid; stop fills slip worse (gap: at the open).
    sell: fills at bid - slip; stop/target are hit on the ask; stop fills slip worse (gap: at the open).
    Stop is checked before target when one candle touches both (pessimistic). R is measured against the real entry-to-stop distance.
    -> dict(R, exit_i, bars, entry) or None when the trade cannot be taken."""
    e = i + 1
    if e >= len(m): return None
    def sp_at(b): return b['sp'] * point if (b.get('sp') is not None and point > 0) else spread_fixed
    buy = side == 'buy'; sp0 = sp_at(m[e])
    entry = m[e]['o'] + sp0 + slip if buy else m[e]['o'] - slip
    risk = abs(entry - sl)
    if risk <= 1e-12 or (buy and entry <= sl) or (not buy and entry >= sl): return None      # gapped past the stop: skip
    exit_px = None; last = min(len(m) - 1, e + max_bars); j = e
    for j in range(e, last + 1):
        b = m[j]; sp = sp_at(b)
        if buy:
            if j > e and b['o'] <= sl: exit_px = b['o']; break
            if b['l'] <= sl: exit_px = sl - slip; break
            if b['h'] >= tp: exit_px = tp; break
        else:
            if j > e and b['o'] + sp >= sl: exit_px = b['o'] + sp; break
            if b['h'] + sp >= sl: exit_px = sl + slip; break
            if b['l'] + sp <= tp: exit_px = tp; break
    if exit_px is None: b = m[last]; j = last; exit_px = b['c'] if buy else b['c'] + sp_at(b)      # out of time: close at market
    pnl = (exit_px - entry) if buy else (entry - exit_px)
    return {'R': (pnl - comm) / risk, 'exit_i': j, 'bars': j - e + 1, 'entry': entry}

def run_trades(m, sigs, cooldown=4, **cost):
    """One trade at a time (same as tools/backtest.py), `cooldown` candles of rest after each exit."""
    out = []; free = 0
    for (i, side, sl, tp, strat) in sigs:
        if i < free: continue
        r = sim_trade(m, i, side, sl, tp, **cost)
        if not r: continue
        out.append({'i': i, 'side': side, 'strat': strat, 'R': r['R'], 'exit_i': r['exit_i'], 't': m[i]['t']}); free = r['exit_i'] + cooldown
    return out

# ---------------------------------------------------------------- statistics
def mean(x): return sum(x) / len(x) if x else 0.0
def sd(x):
    if len(x) < 2: return 0.0
    mu = mean(x); return math.sqrt(sum((v - mu) ** 2 for v in x) / (len(x) - 1))
def skew_kurt(x):
    n = len(x)
    if n < 4: return 0.0, 3.0
    mu = mean(x); s2 = sum((v - mu) ** 2 for v in x) / n
    if s2 <= 0: return 0.0, 3.0
    s = math.sqrt(s2); return sum(((v - mu) / s) ** 3 for v in x) / n, sum(((v - mu) / s) ** 4 for v in x) / n

def tstat(x):
    s = sd(x); return mean(x) / (s / math.sqrt(len(x))) if len(x) > 1 and s > 0 else 0.0
def p_one_sided(t): return 1.0 - NORM.cdf(t)         # normal approximation, fine from ~30 trades

def boot_ci(x, n_boot=2000, seed=7):
    import random
    if len(x) < 10: return (float('nan'), float('nan'))
    rnd = random.Random(seed); n = len(x); ms = sorted(mean([x[rnd.randrange(n)] for _ in range(n)]) for _ in range(n_boot))
    return ms[int(0.025 * n_boot)], ms[int(0.975 * n_boot)]

def max_dd_r(x):
    eq = pk = dd = 0.0
    for v in x: eq += v; pk = max(pk, eq); dd = max(dd, pk - eq)
    return dd

def deflated_sharpe(sr, T, skew, kurt, sr_var, n_trials):
    """Bailey & Lopez de Prado. sr = per-trade Sharpe (mean/sd of R). Returns (DSR probability, benchmark SR0).
    SR0 is the best Sharpe you would expect from n_trials strategies with ZERO true edge. DSR near 1 = real; near 0.5 or below = luck."""
    g = 0.5772156649
    sr0 = 0.0
    if n_trials > 1 and sr_var > 0:
        sr0 = math.sqrt(sr_var) * ((1 - g) * NORM.inv_cdf(1 - 1 / n_trials) + g * NORM.inv_cdf(1 - 1 / (n_trials * math.e)))
    den = math.sqrt(max(1e-12, 1 - skew * sr + (kurt - 1) / 4 * sr * sr))
    return NORM.cdf((sr - sr0) * math.sqrt(max(T - 1, 1)) / den), sr0

def bh_adjust(ps):
    """Benjamini-Hochberg adjusted p-values (false-discovery-rate control), same order as input."""
    m = len(ps); order = sorted(range(m), key=lambda k: ps[k]); adj = [0.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        k = order[rank - 1]; prev = min(prev, ps[k] * m / rank); adj[k] = prev
    return adj

def breakeven_win(avg_win_r, avg_loss_r):
    """Win rate at which expectancy is zero, from the AVERAGE winner and loser actually seen (costs included)."""
    return avg_loss_r / (avg_win_r + avg_loss_r) if (avg_win_r + avg_loss_r) > 0 else float('nan')

def summarize(R):
    n = len(R); w = [x for x in R if x > 0]; l = [-x for x in R if x <= 0]
    gp, gl = sum(w), sum(l); sk, ku = skew_kurt(R); s = sd(R)
    lo, hi = boot_ci(R)
    return dict(n=n, win=100 * len(w) / n if n else 0.0, be_win=100 * breakeven_win(mean(w), mean(l)) if w and l else float('nan'),
                avg_r=mean(R), sd=s, t=tstat(R), ci_lo=lo, ci_hi=hi, pf=(gp / gl) if gl > 0 else float('inf'),
                max_dd_r=max_dd_r(R), sharpe=(mean(R) / s) if s > 0 else 0.0, skew=sk, kurt=ku)

# ---------------------------------------------------------------- walk-forward
def fold_of(i, n_bars, k):
    return max(0, min(k - 1, int((i - START) / max(1, n_bars - START) * k)))

def per_fold(trades, n_bars, k):
    f = [[] for _ in range(k)]
    for t in trades: f[fold_of(t['i'], n_bars, k)].append(t['R'])
    return [(len(x), mean(x)) for x in f]

def select_on_past(by_strat, n_bars, k, min_prior=30):
    """For each fold after the first: trade only the strategies whose results BEFORE the fold were positive (n >= min_prior).
    Compares what they earned before (in-sample) to what they earned after (out-of-sample). WFE = OOS avg R / IS avg R."""
    oos, is_, base = [], [], []
    for f in range(1, k):
        start = START + int((n_bars - START) * f / k)
        for name, tr in by_strat.items():
            prior = [t['R'] for t in tr if t['exit_i'] < start]; now = [t['R'] for t in tr if fold_of(t['i'], n_bars, k) == f]
            base += now
            if len(prior) >= min_prior and mean(prior) > 0: oos += now; is_ += prior
    return dict(n_oos=len(oos), oos_avg_r=mean(oos), oos_t=tstat(oos), is_avg_r=mean(is_), n_is=len(is_),
                wfe=(mean(oos) / mean(is_)) if is_ and mean(is_) > 0 else float('nan'), all_oos_avg_r=mean(base), n_all=len(base))

# ---------------------------------------------------------------- Monte Carlo
def monte_carlo(R, risk_pct=1.0, ruin_dd=50.0, sims=10000, seed=11):
    """Reshuffle the trade order. Equity compounds at risk_pct per trade. -> dd95 (95th pct max drawdown %), ruin prob %, median end equity x."""
    n = len(R)
    if n < 10: return None
    f = risk_pct / 100.0
    if np is not None:
        rng = np.random.default_rng(seed); a = np.array(R, dtype=float)
        idx = np.argsort(rng.random((sims, n)), axis=1); eq = np.cumprod(1 + f * a[idx], axis=1)
        pk = np.maximum.accumulate(eq, axis=1); dd = (1 - eq / pk).max(axis=1) * 100
        return dict(dd95=float(np.percentile(dd, 95)), ruin=float((dd >= ruin_dd).mean() * 100), med_end=float(np.median(eq[:, -1])), sims=sims)
    import random
    rnd = random.Random(seed); sims = min(sims, 1500); dds, ends = [], []
    for _ in range(sims):
        x = R[:]; rnd.shuffle(x); e = pk = 1.0; d = 0.0
        for v in x: e *= 1 + f * v; pk = max(pk, e); d = max(d, 1 - e / pk)
        dds.append(d * 100); ends.append(e)
    dds.sort(); ends.sort()
    return dict(dd95=dds[int(0.95 * sims)], ruin=100 * sum(1 for d in dds if d >= ruin_dd) / sims, med_end=ends[sims // 2], sims=sims)

# ---------------------------------------------------------------- slices (exploratory only)
def session(ts):
    h = dt.datetime.fromtimestamp(ts, dt.timezone.utc).hour
    return 'Asia 00-07' if h < 7 else 'London 07-12' if h < 12 else 'New York 12-21' if h < 21 else 'Late 21-24'

# ---------------------------------------------------------------- main report
def evaluate_all(m15, h1, args):
    from backend.strategies import ALL
    all_names = [f.__name__ for f in ALL]; names = args['only'] or all_names
    bad = [n for n in names if n not in all_names]
    if bad: raise SystemExit('Unknown strategy: ' + ', '.join(bad))
    n_bars = len(m15); cost = dict(spread_fixed=args['spread'], point=args['point'], slip=args['slip'], comm=args['comm'])
    print('Generating signals for %d strategies on %d candles (this is the slow part; cached afterwards)...' % (len(names), n_bars))
    hits, ax = gen_hits(m15, h1, names, args['jobs'], None if args['no_cache'] else '.quantlab_cache.pkl')
    rows = {}; by_strat = {}
    for n in names:
        sigs = build_signals(hits, [n], m15, 1, args['rr'])
        by_strat[n] = run_trades(m15, sigs, args['cooldown'], **cost)
    combos = {}
    for mc in args['min_conf']:
        sigs = build_signals(hits, names, m15, mc, args['rr']); combos['CONFLUENCE>=%d' % mc] = run_trades(m15, sigs, args['cooldown'], **cost)
    series = dict(by_strat); series.update(combos)
    for name, tr in series.items():
        if tr: rows[name] = summarize([t['R'] for t in tr])
    # multiple-testing correction across everything tried
    tested = [r for r in rows.values() if r['n'] >= 20]; n_trials = max(1, len(tested))
    sr_var = (sd([r['sharpe'] for r in tested]) ** 2) if len(tested) > 1 else 0.0
    ps = [p_one_sided(r['t']) for r in rows.values()]; adj = bh_adjust(ps) if ps else []
    for (name, r), p, pa in zip(rows.items(), ps, adj):
        r['p'] = p; r['p_bh'] = pa
        r['dsr'], r['sr0'] = deflated_sharpe(r['sharpe'], r['n'], r['skew'], r['kurt'], sr_var, n_trials)
        pf = per_fold(series[name], n_bars, args['folds']); r['folds'] = pf
        used = [a for (c, a) in pf if c >= 5]; r['pos_folds'] = (sum(1 for a in used if a > 0) / len(used)) if used else 0.0
        fails = []
        if r['n'] < GATES['min_trades']: fails.append('only %d trades (need %d)' % (r['n'], GATES['min_trades']))
        if r['avg_r'] < GATES['min_avg_r']: fails.append('avg R %+.2f below %+.2f' % (r['avg_r'], GATES['min_avg_r']))
        if not (r['ci_lo'] > GATES['ci_low_above']): fails.append('95%% CI reaches %+.2f' % r['ci_lo'])
        if r['dsr'] < GATES['min_dsr']: fails.append('deflated Sharpe %.2f (luck not ruled out)' % r['dsr'])
        if r['pos_folds'] < GATES['min_pos_folds']: fails.append('positive in %.0f%% of folds' % (100 * r['pos_folds']))
        r['verdict'] = 'PASS' if not fails else 'FAIL'; r['fails'] = fails
    wf = select_on_past(by_strat, n_bars, args['folds'])
    mcs = {n: monte_carlo([t['R'] for t in series[n]], args['risk'], args['ruin'], args['mc']) for n in rows if rows[n]['n'] >= 30}
    pooled = [t for tr in by_strat.values() for t in tr]; slices = {}
    for label, fn in (('session', lambda t: session(t['t'])), ('regime', lambda t: 'trending (ADX>28)' if ax[t['i']] > 28 else 'quiet (ADX<18)' if ax[t['i']] < 18 else 'moderate')):
        g = {}
        for t in pooled: g.setdefault(fn(t), []).append(t['R'])
        slices[label] = {k: dict(n=len(v), avg_r=mean(v), win=100 * sum(1 for x in v if x > 0) / len(v)) for k, v in sorted(g.items())}
    return dict(rows=rows, wf=wf, mc=mcs, slices=slices, n_trials=n_trials, series=series, n_bars=n_bars,
                span=(m15[0]['t'], m15[-1]['t']), cost=cost, args=args)

def fmt_date(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%d')

def print_report(res):
    a = res['args']; c = res['cost']
    print('\n' + '=' * 100)
    print('DATA   %s to %s, %d M15 candles' % (fmt_date(res['span'][0]), fmt_date(res['span'][1]), res['n_bars']))
    print('COSTS  spread %s%s | slippage %g | commission %g | entry = next candle open | exit: %gR target, stop first' % (
        ('from CSV x point %g' % c['point']) if c['point'] > 0 else ('fixed %g' % c['spread_fixed']), '', c['slip'], c['comm'], a['rr']))
    print('TRIED  %d strategies/combos (the Deflated Sharpe is corrected for this)' % res['n_trials'])
    print('=' * 100)
    print('%-20s %5s %6s %6s %7s %6s %17s %6s %6s %6s  %s' % ('strategy', 'n', 'win%', 'BE%', 'avgR', 't', '95% CI (avgR)', 'DSR', 'p(BH)', 'folds+', 'verdict'))
    for name, r in sorted(res['rows'].items(), key=lambda kv: -kv[1]['avg_r']):
        be = '%5.1f' % r['be_win'] if r['be_win'] == r['be_win'] else '  n/a'
        print('%-20s %5d %6.1f %6s %+7.3f %6.2f %+8.2f..%+6.2f %6.2f %6.2f %5.0f%%  %s' % (
            name, r['n'], r['win'], be, r['avg_r'], r['t'], r['ci_lo'], r['ci_hi'], r['dsr'], r['p_bh'], 100 * r['pos_folds'], r['verdict']))
    passed = [n for n, r in res['rows'].items() if r['verdict'] == 'PASS']
    print('\nPASSED ALL GATES: ' + (', '.join(passed) if passed else 'none'))
    print('Gates: n>=%(min_trades)d, avgR>=%(min_avg_r)+.2f after costs, 95%% CI above %(ci_low_above)g, Deflated Sharpe>=%(min_dsr).2f, positive in >=%(min_pos_folds).0f%% of folds' % dict(GATES, min_pos_folds=100 * GATES['min_pos_folds']))
    w = res['wf']
    print('\nWALK-FORWARD "pick last period\'s winners, trade the next period"  (%d folds)' % a['folds'])
    print('  picked strategies: before %+.3fR (n=%d)  ->  after %+.3fR (n=%d, t=%.2f)   WFE %s   [gate: >= 0.50]' % (
        w['is_avg_r'], w['n_is'], w['oos_avg_r'], w['n_oos'], w['oos_t'], ('%.2f' % w['wfe']) if w['wfe'] == w['wfe'] else 'n/a'))
    print('  all strategies pooled, no selection: %+.3fR (n=%d)' % (w['all_oos_avg_r'], w['n_all']))
    print('\nMONTE CARLO (%g%% risk per trade, trade order reshuffled)  ruin = drawdown >= %g%%' % (a['risk'], a['ruin']))
    for n, m in sorted(res['mc'].items(), key=lambda kv: kv[1]['dd95'] if kv[1] else 0):
        if m: print('  %-20s 95th pct max drawdown %5.1f%%   ruin %5.1f%%   median end equity x%.2f' % (n, m['dd95'], m['ruin'], m['med_end']))
    print('\nEXPLORATORY SLICES (all solo trades pooled; slicing adds look-ahead luck, do not trade on these alone)')
    for label, g in res['slices'].items():
        for k, v in g.items(): print('  %-8s %-20s n=%-5d win %5.1f%%  avgR %+.3f' % (label, k, v['n'], v['win'], v['avg_r']))

def arg_val(argv, key, default, cast=float):
    for a in argv:
        if a.startswith(key + '='):
            try: return cast(a.split('=', 1)[1])
            except ValueError: raise SystemExit('Bad value for ' + key)
    return default

VALUE_FLAGS = {'--spread', '--point', '--slip', '--comm', '--rr', '--folds', '--risk', '--ruin', '--mc', '--jobs', '--cooldown', '--only', '--min-conf', '--out', '--trades'}

def normalize(argv):
    """Let people type '--point 0.01' as well as '--point=0.01'."""
    out = []; i = 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE_FLAGS:
            if i + 1 >= len(argv): raise SystemExit('Missing value for ' + a)
            out.append(a + '=' + argv[i + 1]); i += 2
        else: out.append(a); i += 1
    return out

def parse(argv):
    argv = normalize(argv)
    pos = [a for a in argv if not a.startswith('--')]
    if not pos: raise SystemExit(__doc__)
    only = arg_val(argv, '--only', '', str); mc = arg_val(argv, '--min-conf', '1,2,3', str)
    return pos, dict(spread=arg_val(argv, '--spread', 0.0), point=arg_val(argv, '--point', 0.0), slip=arg_val(argv, '--slip', 0.0), comm=arg_val(argv, '--comm', 0.0),
                     rr=arg_val(argv, '--rr', 2.0), folds=int(arg_val(argv, '--folds', 6)), risk=arg_val(argv, '--risk', 1.0), ruin=arg_val(argv, '--ruin', 50.0),
                     mc=int(arg_val(argv, '--mc', 10000)), jobs=int(arg_val(argv, '--jobs', max(1, min(4, os.cpu_count() or 1)))), cooldown=int(arg_val(argv, '--cooldown', 4)),
                     only=[x.strip() for x in only.split(',') if x.strip()], min_conf=[int(x) for x in mc.split(',') if x.strip()],
                     out=arg_val(argv, '--out', '', str), trades=arg_val(argv, '--trades', '', str), no_cache='--no-cache' in argv)

def main(argv):
    pos, args = parse(argv); m15 = load(pos[0]); h1 = load(pos[1]) if len(pos) > 1 else []
    if len(m15) < START + 500: raise SystemExit('Need at least %d M15 candles, found %d.' % (START + 500, len(m15)))
    if args['point'] <= 0 and args['spread'] <= 0 and any(x.get('sp') for x in m15[:200]):
        print('NOTE: the CSV has a spread column but --point was not given, so it is ignored and spread is 0 (results will be too good). Use --point 0.01 (gold) or 0.00001 (5-digit FX).')
    if args['point'] <= 0 and args['spread'] <= 0 and args['slip'] <= 0: print('WARNING: zero costs. Pass --point (with a spread column) or --spread and --slip, or the result is meaningless.')
    res = evaluate_all(m15, h1, args); print_report(res)
    if args['out']:
        slim = {k: v for k, v in res.items() if k not in ('series',)}
        json.dump(slim, open(args['out'], 'w'), indent=1, default=str); print('\nreport written to', args['out'])
    if args['trades']:
        with open(args['trades'], 'w', newline='') as f:
            w = csv.writer(f); w.writerow(['series', 'strategy', 'time_utc', 'side', 'R'])
            for name, tr in res['series'].items():
                for t in tr: w.writerow([name, t['strat'], dt.datetime.fromtimestamp(t['t'], dt.timezone.utc).strftime('%Y-%m-%d %H:%M'), t['side'], round(t['R'], 4)])
        print('trades written to', args['trades'])

if __name__ == '__main__':
    main(sys.argv[1:])
