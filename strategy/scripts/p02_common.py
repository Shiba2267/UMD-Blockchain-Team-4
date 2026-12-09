"""Shared loader for the Polymarket calibration study (02). Builds a 10-min forward-filled panel + event table."""
import pandas as pd, numpy as np, os, re
ROOT = r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
D = os.path.join(ROOT, "polymarket-history", "data")
OUT = os.path.join(ROOT, "strategy", "audit", "02_tables")
os.makedirs(OUT, exist_ok=True)
FAMS = ['spotify_global', 'spotify_us', 'billboard_hot100']
BIN = 600


def load():
    m = pd.read_csv(os.path.join(D, 'markets.csv'))
    m['open'] = pd.to_datetime(m.open_time_utc)
    m['close'] = pd.to_datetime(m.close_time_utc)
    P = pd.concat([pd.read_csv(os.path.join(D, f'prices_{f}.csv'), usecols=['ts', 'market_id', 'yes_price']) for f in FAMS], ignore_index=True)
    P['b'] = P.ts // BIN
    P = P.sort_values(['market_id', 'ts']).drop_duplicates(['market_id', 'b'], keep='last')
    m['has_px'] = m.market_id.isin(set(P.market_id))
    w = m[m.won == 1].drop_duplicates('event_id').set_index('event_id')
    ev = m.groupby('event_id').agg(family=('family', 'first'), rank=('rank', 'first'), title=('event_title', 'first'),
                                   week_end_date=('week_end_date', 'first'), open_min=('open', 'min'),
                                   closed=('closed', 'min'), n_px=('has_px', 'sum')).reset_index()
    ev['t_res'] = ev.event_id.map(w.close)
    ev['winner'] = ev.event_id.map(w.label)
    ev['winner_id'] = ev.event_id.map(w.market_id)
    ev['winner_has_px'] = ev.event_id.map(w.has_px)
    ev['resolved'] = ev.t_res.notna()

    # calendar anchor A = 00:00 UTC of the Friday right after the tracking week (tracking = the 7 days before A)
    def anchor(r):
        if not r.resolved:
            return pd.NaT
        if r.family.startswith('spotify'):
            d = r.t_res.normalize()
            return d - pd.Timedelta(days=(d.dayofweek - 4) % 7)  # Friday on/before resolution
        mo = re.search(r'Week of (\w+) (\d+)', r.title)
        wd = pd.Timestamp(r.week_end_date)
        cands = [pd.Timestamp(f'{mo.group(1)} {mo.group(2)} {y}') for y in (wd.year - 1, wd.year, wd.year + 1)]
        X = min(cands, key=lambda c: abs((c - wd).days))  # Saturday chart date
        return X - pd.Timedelta(days=8)  # Friday after tracking week (tracking Fri X-15 .. Thu X-9)
    ev['A'] = ev.apply(anchor, axis=1)
    return m, P, ev


def panel(P):
    """dict market_id -> (b0, np.array of ffilled prices on consecutive 10-min bins)"""
    out = {}
    for mid, g in P.groupby('market_id', sort=False):
        b = g.b.values
        p = g.yes_price.values
        arr = np.full(b[-1] - b[0] + 1, np.nan)
        arr[b - b[0]] = p
        idx = np.where(~np.isnan(arr), np.arange(len(arr)), 0)
        np.maximum.accumulate(idx, out=idx)
        out[mid] = (int(b[0]), arr[idx])
    return out


def asof(pan, mid, t_epoch, max_dead_bins=6):
    """last price in a bin strictly before the bin containing t (no look-ahead).
    NaN if market not yet priced, or its series ended > max_dead_bins before t."""
    if mid not in pan:
        return np.nan
    b0, arr = pan[mid]
    k = int(t_epoch // BIN) - 1 - b0
    if k < 0:
        return np.nan
    if k >= len(arr):
        return np.nan if k - len(arr) + 1 > max_dead_bins else arr[-1]
    return arr[k]


def cboot_mean(val, cl, B=4000, seed=0):
    """cluster bootstrap for mean(val): returns mean, lo, hi, n, n_clusters"""
    val = np.asarray(val, float)
    if len(val) == 0:
        return (np.nan, np.nan, np.nan, 0, 0)
    cl = pd.factorize(np.asarray(cl))[0]
    G = cl.max() + 1
    s = np.bincount(cl, val, G)
    c = np.bincount(cl, minlength=G).astype(float)
    if G < 2:
        return (val.mean(), np.nan, np.nan, len(val), G)
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, G, (B, G))
    bs = s[ix].sum(1) / c[ix].sum(1)
    return (val.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(val), G)
