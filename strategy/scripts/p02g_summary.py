"""02: compact summary tables for the report + trade-vs-series gap conditional on coherent books."""
import pandas as pd, numpy as np, sys, os, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p02_common as C
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 600)
pd.set_option('display.float_format', lambda x: f'{x:.4f}')
O = C.OUT
pts = ['res-5d', 'res-3d', 'res-2d', 'res-1d', 'res-12h', 'res-6h', 'cal-T2_Sun12', 'cal-T3_Mon12', 'cal-T4_Tue12', 'cal-T5_Wed12', 'cal-T6_Thu12', 'cal-T7_Fri00', 'cal-P1_Fri12']
for tag in ['coh']:
    c = pd.read_csv(os.path.join(O, f'calibration_buckets_{tag}.csv'))
    print('== fine calibration, coherent, pooled ALL');
    for pt in ['res-3d', 'cal-T3_Mon12', 'cal-T5_Wed12']:
        print(pt); print(c[(c.grp == 'ALL') & (c.pt == pt)].drop(columns=['pt', 'grp']).to_string(index=False))
    f = pd.read_csv(os.path.join(O, f'favourite_edge_{tag}.csv'))
    print('== favourite edge (coherent) any-price favourite'); print(f[(f.favbucket == 'any') & f.grp.isin(['ALL', 'rank1', 'rank2']) & f.pt.isin(pts)].to_string(index=False))
    print('== favourite edge by price bucket, ALL'); print(f[(f.favbucket != 'any') & (f.grp == 'ALL') & f.pt.isin(pts)].to_string(index=False))
    print('== favourite edge by family#rank'); print(f[(f.favbucket == 'any') & f.grp.str.contains('#') & f.pt.isin(['res-3d', 'cal-T3_Mon12', 'cal-T5_Wed12'])].to_string(index=False))
    b = pd.read_csv(os.path.join(O, f'brier_logloss_{tag}.csv'))
    print('== brier ALL'); print(b[b.grp == 'ALL'].drop(columns='grp').to_string(index=False))
    print(b[(b.grp != 'ALL') & b.pt.isin(['res-5d', 'res-3d', 'res-1d', 'cal-T3_Mon12', 'cal-T5_Wed12', 'cal-T7_Fri00'])][['pt', 'grp', 'n_events', 'brier_mkt', 'logloss_mkt', 'brier_event', 'be_lo', 'be_hi', 'brier_event_uniform', 'mean_winner_p', 'fav_hit']].to_string(index=False))
    l = pd.read_csv(os.path.join(O, f'logit_recalibration_{tag}.csv'))
    print('== logit slopes by family#rank (coherent)'); print(l[l.grp.str.contains('#') & l.pt.isin(['res-3d', 'cal-T3_Mon12', 'cal-T5_Wed12'])].to_string(index=False))
b = pd.read_csv(os.path.join(O, 'brier_logloss_all.csv')); print('== brier ALL (no coherence filter)'); print(b[b.grp == 'ALL'].drop(columns='grp').to_string(index=False))

# longshot bucket pooled across the pre-specified points: one obs per market-point, cluster by week
S = pd.read_csv(os.path.join(O, 'samples.csv'))
print('\n== longshots & favourites at 3 pre-specified points (coherent), cluster = resolution week')
for pt in ['res-3d', 'cal-T3_Mon12', 'cal-T5_Wed12']:
    d = S[(S.pt == pt) & S.coh]
    for lab, g in [('p<2c', d[d.p < .02]), ('2-10c', d[(d.p >= .02) & (d.p < .10)]), ('10-40c', d[(d.p >= .10) & (d.p < .40)]), ('40-60c', d[(d.p >= .4) & (d.p < .6)]), ('60-90c', d[(d.p >= .6) & (d.p < .9)]), ('90-98c', d[(d.p >= .9) & (d.p < .98)]), ('>=98c', d[d.p >= .98])]:
        mu, lo, hi, n, G = C.cboot_mean(g.won - g.p, g.wk)
        print(f'{pt:14s} {lab:7s} n={n:5d} clusters={G:3d} wins={int(g.won.sum()):4d} mean_p={g.p.mean():.4f} win_rate={g.won.mean():.4f} edge={mu:+.4f} [{lo:+.4f},{hi:+.4f}]  SE~{(hi - lo) / 3.92:.4f}  MDE80~{2.8 * (hi - lo) / 3.92:.4f}')

# trade vs series conditional on coherence at trade time
m, P, ev = C.load(); pan = C.panel(P)
T = pd.read_csv(os.path.join(C.D, 'top10_trades.csv'))
T['yes_eq'] = np.where(T.outcome.str.lower() == 'yes', T.price, 1 - T.price)
mids = m[m.has_px].groupby('event_id').market_id.apply(list); m2e = m.set_index('market_id').event_id
ps = []; ss = []
for r in T.itertuples():
    eid = m2e.get(r.market_id)
    ps.append(C.asof(pan, r.market_id, r.ts)); ss.append(np.nansum([C.asof(pan, x, r.ts) for x in mids.get(eid, [])]))
T['p_series'] = ps; T['esum'] = ss; T['coh'] = T.esum.between(.9, 1.1)
T['gap'] = T.yes_eq - T.p_series
T['bull'] = np.where((T.outcome.str.lower() == 'yes') == (T.side == 'BUY'), 1, -1)
T['cost'] = T.bull * T.gap    # >0: trade done at a worse price than the series print
T['lvl'] = pd.cut(T.p_series, [0, .02, .1, .4, .6, .9, .98, 1.01], right=False)
print('\n== top-10-wallet fills vs last series print (>=10 min old), by price level and coherence of the event book')
print('rows', len(T), 'matched', T.p_series.notna().sum(), 'coherent share', T.coh.mean())
print(T.dropna(subset=['p_series']).groupby(['coh', 'lvl'], observed=True).agg(n=('gap', 'size'), usd=('usd', 'sum'), med_abs_gap=('gap', lambda s: s.abs().median()), p75_abs_gap=('gap', lambda s: s.abs().quantile(.75)), p90_abs_gap=('gap', lambda s: s.abs().quantile(.9)), mean_cost=('cost', 'mean'), med_cost=('cost', 'median')).to_string())
print(T.groupby('coh').agg(n=('gap', 'size'), usd=('usd', 'sum')).to_string())
