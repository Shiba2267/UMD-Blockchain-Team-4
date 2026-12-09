"""Top-10 wallet audit: PnL recompute, style, timing, post-trade drift, sizes. Run 03_build_tape.py and 03_prep.py first."""
import pandas as pd, numpy as np
pd.set_option('display.width', 260); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 300); pd.set_option('display.max_colwidth', 60)
D = 'polymarket-history/data/'; O = 'strategy/data_ext/'
tr = pd.read_csv(D + 'top10_traders.csv'); t = pd.read_parquet(O + 'top10_enriched.parquet'); a = pd.read_parquet(O + 'tape_enriched.parquet')
m = pd.read_csv(D + 'markets.csv'); ev = pd.read_csv(O + 'event_ref.csv')
t['dt'] = pd.to_datetime(t.ts, unit='s'); order = tr.username.tolist()
def H(s): print('\n' + '=' * 8 + ' ' + s + ' ' + '=' * 8)

H('1. PnL recompute (mark-to-resolution; open mkts at last_yes_price) vs Polymarket reported')
g = t.groupby('username')
pn = pd.DataFrame({'fills': g.size(), 'usd': g.usd.sum(), 'pnl_all': g.pnl.sum(),
                   'pnl_closed': t[t.mclosed == 1].groupby('username').pnl.sum(), 'pnl_open_mtm': t[t.mclosed == 0].groupby('username').pnl.sum(),
                   'usd_open': t[t.mclosed == 0].groupby('username').usd.sum()}).reindex(order).fillna(0)
pn['reported'] = tr.set_index('username').polymarket_reported_pnl_usd; pn['diff'] = pn.pnl_all - pn.reported
pn['roi_on_buyusd_%'] = 100 * pn.pnl_all / tr.set_index('username').buy_usd
print(pn.round(1))
pe = t[t.mclosed == 1].groupby(['username', 'event_id']).agg(pnl=('pnl', 'sum'), usd=('usd', 'sum')).reset_index()
s = pe.groupby('username').agg(events=('pnl', 'size'), win_rate=('pnl', lambda x: (x > 0).mean()), mean=('pnl', 'mean'), med=('pnl', 'median'), std=('pnl', 'std'), best=('pnl', 'max'), worst=('pnl', 'min')).reindex(order)
s['t_stat'] = s['mean'] / (s['std'] / np.sqrt(s.events))
s['top3_share'] = pe.groupby('username').pnl.apply(lambda x: x.nlargest(3).sum() / x.sum() if x.sum() != 0 else np.nan)
print(s.round(2))
print('pnl by family/rank'); print(t.pivot_table(index='username', columns=['family', 'rank'], values='pnl', aggfunc='sum').reindex(order).round(0))
print('usd by family/rank'); print(t.pivot_table(index='username', columns=['family', 'rank'], values='usd', aggfunc='sum').reindex(order).round(0))
inv = t.assign(q=np.where(t.side == 'BUY', t.size_shares, -t.size_shares)).groupby(['username', 'market_id', 'outcome']).q.sum()
print('token positions net-short from fills (evidence of conversion/split):'); print(inv[inv < -1].groupby('username').agg(['size', 'sum']).round(0))

H('2. Style: price levels, direction, pre/post-decided')
t['bucket'] = pd.cut(t.pe, [0, .02, .1, .3, .7, .9, .98, 1.0001], include_lowest=True)
x = t.pivot_table(index='username', columns='bucket', values='usd', aggfunc='sum', observed=False).reindex(order)
print('share of USD by YES-equivalent price bucket'); print((100 * x.div(x.sum(1), axis=0)).round(1))
x = t.assign(d=np.where(t.dir > 0, 'longYes', 'shortYes')).pivot_table(index='username', columns='d', values='usd', aggfunc='sum').reindex(order)
print((100 * x.div(x.sum(1), axis=0)).round(1))
print('token price paid on BUYs: quantiles'); print(t[t.side == 'BUY'].groupby('username').price.quantile([.1, .5, .9]).unstack().reindex(order).round(3))
x = t.assign(pd_=t.post_decided.map({True: 'post', False: 'pre'})).pivot_table(index='username', columns='pd_', values=['usd', 'pnl'], aggfunc='sum').reindex(order)
print('pre/post winner-decided (winner>=0.95 for good)'); print(x.round(0))
print('contested fills (0.1<=pe<=0.9 & pre-decided): usd, pnl, n')
c = t[(t.pe.between(.1, .9)) & (~t.post_decided)]
print(c.groupby('username').agg(n=('usd', 'size'), usd=('usd', 'sum'), pnl=('pnl', 'sum'), sh=('size_shares', 'sum')).reindex(order).round(0))
print('role (tx heuristic) share of USD'); x = t.pivot_table(index='username', columns='role', values='usd', aggfunc='sum').reindex(order); print((100 * x.div(x.sum(1), axis=0)).round(1))
print('pnl by role'); print(t.pivot_table(index='username', columns='role', values='pnl', aggfunc='sum').reindex(order).round(0))

H('3. Timing')
t['dow'] = t.dt.dt.day_name().str[:3]; t['hr'] = t.dt.dt.hour
x = t.pivot_table(index='username', columns='dow', values='usd', aggfunc='sum').reindex(order)[['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']]
print('USD share by day of week (UTC)'); print((100 * x.div(x.sum(1), axis=0)).round(1))
x = t.assign(hb=pd.cut(t.hr, [-1, 3, 7, 11, 15, 19, 23], labels=['00-03', '04-07', '08-11', '12-15', '16-19', '20-23'])).pivot_table(index='username', columns='hb', values='usd', aggfunc='sum', observed=False).reindex(order)
print('USD share by UTC hour block'); print((100 * x.div(x.sum(1), axis=0)).round(1))
for fam in ['spotify_global', 'spotify_us', 'billboard_hot100']:
    f = t[t.family == fam]
    print(fam, 'hours since event open / hours to resolution (fill quantiles)')
    print(f.groupby('username').agg(n=('usd', 'size'), open_med=('h_since_open', 'median'), res_q10=('h_to_res', lambda s: s.quantile(.1)), res_med=('h_to_res', 'median'), res_q90=('h_to_res', lambda s: s.quantile(.9))).reindex(order).round(1))
x = t.assign(b=pd.cut(t.h_to_res, [-1e9, 0, 6, 24, 48, 96, 168, 1e9], labels=['after_res', '0-6h', '6-24h', '1-2d', '2-4d', '4-7d', '>7d'])).pivot_table(index='username', columns='b', values='usd', aggfunc='sum', observed=False).reindex(order)
print('USD share by time to resolution'); print((100 * x.div(x.sum(1), axis=0)).round(1))
x = t.assign(b=pd.cut(t.h_since_open, [-1e9, 1, 6, 24, 72, 1e9], labels=['<1h', '1-6h', '6-24h', '1-3d', '>3d'])).pivot_table(index='username', columns='b', values='usd', aggfunc='sum', observed=False).reindex(order)
print('USD share by time since event open'); print((100 * x.div(x.sum(1), axis=0)).round(1))
print('activity by month (USD)'); print(t.assign(mo=t.dt.dt.to_period('M').astype(str)).pivot_table(index='username', columns='mo', values='usd', aggfunc='sum').reindex(order).round(0).fillna(0).astype(int).to_string())

H('4. Post-trade drift: dir*(P(t+h) - trade yes-eq price), cents/share')
for h in [1, 6, 24]:
    t[f'e{h}'] = t['dir'] * (t[f'p{h}'] - t.pe) * 100; t[f'm{h}'] = t['dir'] * (t[f'p{h}'] - t.p0) * 100
t['cost0'] = t['dir'] * (t.pe - t.p0) * 100; t['eres'] = t['dir'] * (t.won - t.pe) * 100
def drift(df, label):
    rows = []
    for u in order:
        d = df[(df.username == u) & df.p0.notna() & df.p24.notna()]
        if len(d) < 5: continue
        w = d.size_shares
        r = {'user': u, 'n': len(d), 'sh': w.sum(), 'cost_vs_p0': np.average(d.cost0, weights=w)}
        for h in [1, 6, 24]: r[f'e{h}'] = np.average(d[f'e{h}'], weights=w)
        dr = d[d.mclosed == 1]; r['e_res'] = np.average(dr.eres, weights=dr.size_shares) if len(dr) else np.nan
        r['m24_vs_p0'] = np.average(d.m24, weights=w)
        evp = d.assign(v=d.e24 * w).groupby('event_id').v.sum(); r['n_ev'] = len(evp)
        r['t_e24_evclust'] = evp.mean() / (evp.std() / np.sqrt(len(evp))) if len(evp) > 2 else np.nan
        evr = dr.assign(v=dr.eres * dr.size_shares).groupby('event_id').v.sum()
        r['t_eres_evclust'] = evr.mean() / (evr.std() / np.sqrt(len(evr))) if len(evr) > 2 else np.nan
        r['hit24_unw'] = (d.e24 > 0).mean()
        rows.append(r)
    print(label); print(pd.DataFrame(rows).set_index('user').round(2))
drift(t, 'ALL fills (share-weighted)')
drift(t[t.pe.between(.05, .95)], 'fills with 0.05<=yes-eq price<=0.95')
drift(t[t.pe.between(.05, .95) & (~t.post_decided)], '0.05-0.95 and before winner decided')
drift(t[t.pe.between(.05, .95) & (~t.post_decided) & (t.role == 'taker')], 'same, taker-classified only')
drift(t[t.pe.between(.05, .95) & (~t.post_decided) & (t.role == 'maker')], 'same, maker-classified only')
ot = a[~a.wallet.isin(tr.wallet) & a.pe.between(.05, .95) & (~a.post_decided) & a.p24.notna()].copy()
for h in [1, 6, 24]: ot[f'e{h}'] = ot['dir'] * (ot[f'p{h}'] - ot.pe) * 100
ot['eres'] = ot['dir'] * (ot.won - ot.pe) * 100
for r_, d in ot.groupby('role'):
    print('baseline other wallets role=', r_, 'n', len(d), {k: round(np.average(d[k], weights=d['size']), 2) for k in ['e1', 'e6', 'e24', 'eres']})

H('5. Trade sizes')
print('top10 fill USD quantiles'); print(t.groupby('username').usd.describe(percentiles=[.5, .9, .99]).reindex(order).round(1))
t['hrb'] = t.ts // 3600
po = t.groupby(['username', 'market_id', 'dir', 'hrb']).agg(usd=('usd', 'sum'), sh=('size_shares', 'sum'), pe=('pe', 'mean')).reset_index()
print('parent order (wallet x market x dir x hour) USD quantiles'); print(po.groupby('username').usd.describe(percentiles=[.5, .9, .99]).reindex(order).round(1))
pd_ = t.groupby(['username', 'event_id']).usd.sum(); print('USD per event'); print(pd_.groupby('username').describe(percentiles=[.5, .9]).reindex(order).round(0))
