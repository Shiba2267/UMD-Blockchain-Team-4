"""02: are early / thin prices real? Sum-of-Yes-prices coherence through the life of an event; stale share; trade-vs-series gap."""
import pandas as pd, numpy as np, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p02_common as C
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 600)
pd.set_option('display.float_format', lambda x: f'{x:.4f}')
m, P, ev = C.load()
P = P.merge(m[['market_id', 'event_id', 'family', 'rank', 'won', 'volume_shares', 'label']], on='market_id')
P['e_open'] = P.event_id.map(ev.set_index('event_id').open_min.apply(lambda t: t.timestamp()))
P['hrs'] = (P.ts - P.e_open) / 3600
# 1. price distribution in first hours of an event
for lo, hi in [(0, 6), (6, 24), (24, 48), (48, 96), (96, 1e9)]:
    d = P[(P.hrs >= lo) & (P.hrs < hi)]
    print(f'hours since event open [{lo},{hi}): n={len(d)}  share==0.5: {(d.yes_price == 0.5).mean():.4f}  share in[.45,.55]: {d.yes_price.between(.45, .55).mean():.4f}  mean price {d.yes_price.mean():.4f}')
# markets whose first price is exactly .5
first = P.sort_values('ts').groupby('market_id').first()
print('first print == 0.5:', (first.yes_price == 0.5).mean(), ' first print in [.45,.55]:', first.yes_price.between(.45, .55).mean(), 'n', len(first))
print(first.groupby(first.volume_shares > 0).yes_price.describe())
# 2. event sum over time (hourly since event open)
P['h'] = np.floor(P.hrs).astype(int)
last = P.sort_values('ts').groupby(['event_id', 'market_id', 'h']).yes_price.last().reset_index()
es = last.groupby(['event_id', 'h']).agg(sum_p=('yes_price', 'sum'), n=('yes_price', 'size')).reset_index()
es = es.merge(ev[['event_id', 'family', 'rank']], on='event_id')
print('\n== event sum of Yes prices by hours since event open (all events)')
print(es[es.h.isin([0, 1, 2, 3, 6, 12, 18, 24, 36, 48, 72, 96, 120, 144])].groupby('h').sum_p.describe(percentiles=[.1, .25, .5, .75, .9]).to_string())
# time until event sum first inside [0.9,1.1] and stays for 6 consecutive hours
def t_coh(g):
    ok = g.sum_p.between(0.9, 1.1).values
    h = g.h.values
    for i in range(len(ok)):
        if ok[i:i + 6].all() and len(ok[i:i + 6]) == 6:
            return h[i]
    return np.nan
tc = es.sort_values('h').groupby('event_id').apply(t_coh).rename('h_coh').reset_index().merge(ev[['event_id', 'family', 'rank']], on='event_id')
print('\n== hours from event open until sum of prices is within [0.9,1.1] for 6 straight hours')
print(tc.groupby(['family', 'rank']).h_coh.describe(percentiles=[.25, .5, .75, .9]).to_string())
print('never coherent:', tc.h_coh.isna().sum())
# 3. staleness: share of time a market's price is unchanged over the trailing 6h / 24h, by price level
P = P.sort_values(['market_id', 'ts'])
P['chg'] = P.groupby('market_id').yes_price.diff().fillna(0) != 0
P['last_chg_ts'] = P.ts.where(P.chg).groupby(P.market_id).ffill()
P['age_h'] = (P.ts - P.last_chg_ts) / 3600
P['lvl'] = pd.cut(P.yes_price, [0, .02, .1, .4, .6, .9, .98, 1.01], right=False)
print('\n== hours since the price series last changed (per 10-min obs), by price level')
print(P.groupby('lvl', observed=True).age_h.describe(percentiles=[.5, .9, .99]).to_string())
print('share of obs with unchanged price for >=6h:', (P.age_h >= 6).mean(), ' >=24h:', (P.age_h >= 24).mean())
print(P[P.yes_price.between(.1, .9)].assign(stale6=lambda d: d.age_h >= 6).groupby('family').stale6.mean())
# 4. trades by top-10 wallets vs the price series
T = pd.read_csv(os.path.join(C.D, 'top10_trades.csv'))
print('\ntrades', T.shape, T.outcome.value_counts().to_dict(), T.side.value_counts().to_dict())
T['yes_eq'] = np.where(T.outcome.str.lower() == 'yes', T.price, 1 - T.price)
T = T.sort_values('ts'); Ps = P[['ts', 'market_id', 'yes_price']].sort_values('ts')
a = pd.merge_asof(T, Ps.rename(columns={'ts': 'ts_prev', 'yes_price': 'p_prev'}), left_on='ts', right_on='ts_prev', by='market_id', direction='backward', allow_exact_matches=False)
a = pd.merge_asof(a, Ps.rename(columns={'ts': 'ts_next', 'yes_price': 'p_next'}), left_on='ts', right_on='ts_next', by='market_id', direction='forward')
a['d_prev'] = a.yes_eq - a.p_prev; a['d_next'] = a.yes_eq - a.p_next
print('matched prev', a.p_prev.notna().mean(), 'next', a.p_next.notna().mean())
print('|trade - previous series print| :', a.d_prev.abs().describe(percentiles=[.5, .75, .9, .95, .99]).to_dict())
print('|trade - next series print|     :', a.d_next.abs().describe(percentiles=[.5, .75, .9, .95, .99]).to_dict())
a['lvl'] = pd.cut(a.p_prev, [0, .02, .1, .4, .6, .9, .98, 1.01], right=False)
print(a.groupby('lvl', observed=True).agg(n=('d_prev', 'size'), med_abs=('d_prev', lambda s: s.abs().median()), p90_abs=('d_prev', lambda s: s.abs().quantile(.9)), usd=('usd', 'sum')).to_string())
# signed: is the trade "buy yes-equivalent"? BUY Yes or SELL No... SELL No is selling the No token => bullish Yes
a['bull'] = np.where((a.outcome.str.lower() == 'yes') == (a.side == 'BUY'), 1, -1)
a['signed_prev'] = a.bull * a.d_prev
print('signed (bullish-direction) trade price minus previous print: mean', a.signed_prev.mean(), 'median', a.signed_prev.median(), ' -> positive = pays up vs series')
print(a.groupby('lvl', observed=True).signed_prev.agg(['mean', 'median', 'size']).to_string())
a['hrs_open'] = (a.ts - a.market_id.map(P.groupby('market_id').e_open.first())) / 3600
print('trades by hours since event open:', pd.cut(a.hrs_open, [0, 6, 24, 48, 96, 1e9]).value_counts().sort_index().to_dict())
