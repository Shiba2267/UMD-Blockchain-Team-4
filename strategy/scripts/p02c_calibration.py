"""02: calibration, favourite-longshot (H3), Brier/log-loss by horizon. Output -> strategy/audit/02_tables/"""
import pandas as pd, numpy as np, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p02_common as C
import statsmodels.api as sm
import warnings; warnings.filterwarnings('ignore')
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 600)
pd.set_option('display.float_format', lambda x: f'{x:.4f}')
m, P, ev = C.load(); pan = C.panel(P)
evr = ev[ev.resolved].copy()
print('resolved events', len(evr), 'of', len(ev)); print(evr.groupby(['family', 'rank']).size())
mk = m[m.has_px & m.event_id.isin(evr.event_id)].merge(evr[['event_id', 't_res', 'A']], on='event_id')
mk['won'] = mk.won.astype(int)
ep = lambda t: t.value // 10**9 if t.unit == 'ns' else int(t.timestamp())
H = {'7d': 168, '5d': 120, '3d': 72, '2d': 48, '1d': 24, '12h': 12, '6h': 6, '1h': 1}
rows = []
for r in mk.itertuples():
    tres = int(r.t_res.timestamp()); A = int(r.A.timestamp())
    for k, h in H.items():
        t = tres - h * 3600
        rows.append((r.market_id, r.event_id, r.family, r.rank, r.won, 'res-' + k, t, C.asof(pan, r.market_id, t)))
    cal = {'T1_Sat12': -6 * 24 + 12, 'T2_Sun12': -5 * 24 + 12, 'T3_Mon12': -4 * 24 + 12, 'T4_Tue12': -3 * 24 + 12,
           'T5_Wed12': -2 * 24 + 12, 'T6_Thu12': -24 + 12, 'T7_Fri00': 0, 'P1_Fri12': 12}
    if r.family == 'billboard_hot100':
        cal.update({'P2_Sat12': 36, 'P3_Sun12': 60, 'P4_Mon12': 84})
    for k, h in cal.items():
        t = A + h * 3600
        if t >= tres:
            continue  # never sample at/after formal resolution
        rows.append((r.market_id, r.event_id, r.family, r.rank, r.won, 'cal-' + k, t, C.asof(pan, r.market_id, t)))
S = pd.DataFrame(rows, columns=['market_id', 'event_id', 'family', 'rank', 'won', 'pt', 't', 'p']).dropna(subset=['p'])
S['wk'] = S.event_id.map(evr.set_index('event_id').t_res.dt.strftime('%G-%V'))  # cluster tying all charts/ranks resolving the same ISO week
S['sum_p'] = S.groupby(['pt', 'event_id']).p.transform('sum')
S['coh'] = S.sum_p.between(0.90, 1.10)   # known at sample time -> legitimate filter
TAG = os.environ.get('TAG', 'all')
if TAG == 'all':
    S.to_csv(os.path.join(C.OUT, 'samples.csv'), index=False)
if TAG == 'coh':
    S = S[S.coh].copy()
if TAG == 'coh_r1':
    S = S[S.coh & (S['rank'] == 1)].copy()
print('TAG', TAG, 'rows', len(S), 'events', S.event_id.nunique())
order = ['res-' + k for k in H] + ['cal-' + k for k in ['T1_Sat12', 'T2_Sun12', 'T3_Mon12', 'T4_Tue12', 'T5_Wed12', 'T6_Thu12', 'T7_Fri00', 'P1_Fri12', 'P2_Sat12', 'P3_Sun12', 'P4_Mon12']]
print('n week-clusters', S.wk.nunique())
ss = S.groupby(['family', 'rank', 'pt', 'event_id']).agg(sum_p=('p', 'sum'), n=('p', 'size'), maxp=('p', 'max')).reset_index()
print('\n== sum of Yes prices across listed songs (unpriced "Other" excluded); decided = max price >= .95')
t = ss.groupby(['pt']).agg(n_ev=('sum_p', 'size'), med_sum=('sum_p', 'median'), mean_sum=('sum_p', 'mean'), p10=('sum_p', lambda s: s.quantile(.1)),
                           p90=('sum_p', lambda s: s.quantile(.9)), decided=('maxp', lambda s: (s >= .95).mean()), fav_lt70=('maxp', lambda s: (s < .7).mean())).reindex(order)
print(t)
ss.to_csv(os.path.join(C.OUT, f'event_sum_prices_{TAG}.csv'), index=False)
print(ss.groupby(['family', 'rank', 'pt']).agg(n_ev=('sum_p', 'size'), med_sum=('sum_p', 'median'), decided=('maxp', lambda s: (s >= .95).mean())).unstack('pt').reindex(columns=order, level=1).T.to_string())

edges = [0, .02, .05, .10, .20, .40, .60, .80, .90, .95, .98, 1.0001]
labs = ['0-2', '2-5', '5-10', '10-20', '20-40', '40-60', '60-80', '80-90', '90-95', '95-98', '98-100']
S['bk'] = pd.cut(S.p, edges, labels=labs, right=False)


def calib(df, cl, col='bk'):
    out = []
    for b, g in df.groupby(col, observed=True):
        mu, lo, hi, n, G = C.cboot_mean(g.won - g.p, g[cl])
        out.append(dict(bucket=b, n=n, clusters=G, wins=int(g.won.sum()), mean_p=g.p.mean(), win_rate=g.won.mean(), edge=mu, lo=lo, hi=hi))
    return pd.DataFrame(out)


allc = []
for pt in order:
    d = S[S.pt == pt]
    c = calib(d, 'wk'); c.insert(0, 'pt', pt); c.insert(1, 'grp', 'ALL'); allc.append(c)
    for (f, rk), g in d.groupby(['family', 'rank']):
        c = calib(g, 'event_id'); c.insert(0, 'pt', pt); c.insert(1, 'grp', f'{f}#{rk}'); allc.append(c)
    for rk, g in d.groupby('rank'):
        c = calib(g, 'wk'); c.insert(0, 'pt', pt); c.insert(1, 'grp', f'rank{rk}'); allc.append(c)
CAL = pd.concat(allc); CAL.to_csv(os.path.join(C.OUT, f'calibration_buckets_{TAG}.csv'), index=False)
print('\n== pooled calibration (cluster = resolution ISO week)')
for pt in ['res-5d', 'res-3d', 'res-2d', 'res-1d', 'res-12h', 'res-6h', 'cal-T1_Sat12', 'cal-T3_Mon12', 'cal-T5_Wed12', 'cal-T6_Thu12', 'cal-P1_Fri12']:
    print(pt); print(CAL[(CAL.pt == pt) & (CAL.grp == 'ALL')].drop(columns=['pt', 'grp']).to_string(index=False))

S['cb'] = pd.cut(S.p, [0, .10, .60, 1.0001], labels=['long<10', 'mid10-60', 'fav>=60'], right=False)
out = []
for pt in order:
    for key, g0 in [('ALL', S[S.pt == pt])] + [(f'{f}#{rk}', g) for (f, rk), g in S[S.pt == pt].groupby(['family', 'rank'])]:
        c = calib(g0, 'wk' if key == 'ALL' else 'event_id', 'cb'); c.insert(0, 'pt', pt); c.insert(1, 'grp', key); out.append(c)
CB = pd.concat(out); CB.to_csv(os.path.join(C.OUT, f'calibration_coarse_{TAG}.csv'), index=False)
print('\n== coarse buckets pooled'); print(CB[CB.grp == 'ALL'].drop(columns='grp').to_string(index=False))
print('\n== coarse buckets by family#rank')
print(CB[(CB.grp != 'ALL') & CB.pt.isin(['res-3d', 'res-1d', 'cal-T3_Mon12', 'cal-T5_Wed12'])].to_string(index=False))


def lrc(d, cl):
    d = d[(d.p > 0.001) & (d.p < 0.999)]
    if d.won.nunique() < 2 or len(d) < 20:
        return None
    x = np.log(d.p / (1 - d.p)); X = sm.add_constant(x.values)
    try:
        r = sm.GLM(d.won.values, X, family=sm.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d[cl])[0]})
    except Exception as e:
        return None
    return dict(n=len(d), clusters=d[cl].nunique(), a=r.params[0], a_se=r.bse[0], b=r.params[1], b_se=r.bse[1], z_b_eq_1=(r.params[1] - 1) / r.bse[1])


out = []
for pt in order:
    d = S[S.pt == pt]
    grp = [('ALL', d, 'wk'), ('ALL_undecided(max<.95)', d[d.groupby('event_id').p.transform('max') < .95], 'wk')]
    grp += [(f'{f}#{rk}', g, 'event_id') for (f, rk), g in d.groupby(['family', 'rank'])]
    for key, g, cl in grp:
        r = lrc(g, cl)
        if r:
            out.append(dict(pt=pt, grp=key, **r))
LR = pd.DataFrame(out); LR.to_csv(os.path.join(C.OUT, f'logit_recalibration_{TAG}.csv'), index=False)
print('\n== logistic recalibration: won ~ a + b*logit(p)  (b>1: favourites underpriced / longshots overpriced)')
print(LR[LR.grp.str.startswith('ALL')].to_string(index=False))
print(LR[~LR.grp.str.startswith('ALL') & LR.pt.isin(['res-3d', 'res-1d', 'cal-T3_Mon12', 'cal-T5_Wed12'])].to_string(index=False))

fav = S.loc[S.groupby(['pt', 'event_id']).p.idxmax()].copy()
fav.to_csv(os.path.join(C.OUT, f'favourites_{TAG}.csv'), index=False)
out = []
for pt in order:
    d = fav[fav.pt == pt]
    grp = [('ALL', d, 'wk'), ('rank1', d[d['rank'] == 1], 'wk'), ('rank2', d[d['rank'] == 2], 'wk')] + [(f'{f}#{rk}', g, 'event_id') for (f, rk), g in d.groupby(['family', 'rank'])]
    for key, g, cl in grp:
        for lab, gg in [('any', g), ('fav<.60', g[g.p < .6]), ('fav.60-.90', g[(g.p >= .6) & (g.p < .9)]), ('fav.90-.98', g[(g.p >= .9) & (g.p < .98)]), ('fav>=.98', g[g.p >= .98])]:
            if len(gg) == 0:
                continue
            mu, lo, hi, n, G = C.cboot_mean(gg.won - gg.p, gg[cl])
            out.append(dict(pt=pt, grp=key, favbucket=lab, n_events=n, clusters=G, fav_wins=int(gg.won.sum()), mean_price=gg.p.mean(), win_rate=gg.won.mean(),
                            edge_per_share=mu, lo=lo, hi=hi, roi=(gg.won - gg.p).sum() / gg.p.sum()))
FV = pd.DataFrame(out); FV.to_csv(os.path.join(C.OUT, f'favourite_edge_{TAG}.csv'), index=False)
print('\n== H3 buy-the-favourite at series price (no costs)'); print(FV[FV.grp.isin(['ALL', 'rank1', 'rank2'])].to_string(index=False))
print(FV[(FV.favbucket == 'any') & ~FV.grp.isin(['ALL', 'rank1', 'rank2'])].to_string(index=False))

S['pc'] = S.p.clip(1e-3, 1 - 1e-3)
S['brier'] = (S.p - S.won) ** 2; S['ll'] = -(S.won * np.log(S.pc) + (1 - S.won) * np.log(1 - S.pc))
out = []
for pt in order:
    d = S[S.pt == pt]
    for key, g in [('ALL', d)] + [(f'{f}#{rk}', g) for (f, rk), g in d.groupby(['family', 'rank'])]:
        e = g.groupby('event_id').agg(bs=('brier', 'sum'), n=('p', 'size'), maxp=('p', 'max')).reset_index()
        e['wp'] = e.event_id.map(g[g.won == 1].set_index('event_id').p)
        e['wk'] = e.event_id.map(g.drop_duplicates('event_id').set_index('event_id').wk)
        mu, lo, hi, n, G = C.cboot_mean(e.bs, e.wk if key == 'ALL' else e.event_id)
        q = 1 / g.groupby('event_id').p.transform('size')
        out.append(dict(pt=pt, grp=key, n_events=len(e), n_mkts=len(g), brier_mkt=g.brier.mean(), logloss_mkt=g.ll.mean(), brier_event=mu, be_lo=lo, be_hi=hi,
                        brier_event_uniform=((q - g.won) ** 2).groupby(g.event_id).sum().mean(),
                        winner_priced=int(e.wp.notna().sum()), mean_winner_p=e.wp.mean(), median_winner_p=e.wp.median(),
                        winner_logloss=-np.log(e.wp.dropna().clip(1e-3)).mean(), fav_hit=g.loc[g.groupby('event_id').p.idxmax()].won.mean()))
BR = pd.DataFrame(out); BR.to_csv(os.path.join(C.OUT, f'brier_logloss_{TAG}.csv'), index=False)
print('\n== Brier / log-loss'); print(BR[BR.grp == 'ALL'].to_string(index=False))
print(BR[(BR.grp != 'ALL')][['pt', 'grp', 'n_events', 'brier_mkt', 'logloss_mkt', 'brier_event', 'be_lo', 'be_hi', 'brier_event_uniform', 'mean_winner_p', 'fav_hit']].to_string(index=False))
