"""Deep dives: info-arrival hours, shovelingdigging, Snoorrason, influenz baskets, wash pair, all-wallet leaderboard, capacity."""
import pandas as pd, numpy as np, sys
sys.path.insert(0, 'strategy/scripts')
pd.set_option('display.width', 260); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 300); pd.set_option('display.max_colwidth', 48)
D = 'polymarket-history/data/'; O = 'strategy/data_ext/'
tr = pd.read_csv(D + 'top10_traders.csv'); t = pd.read_parquet(O + 'top10_enriched.parquet'); a = pd.read_parquet(O + 'tape_enriched.parquet')
m = pd.read_csv(D + 'markets.csv'); ev = pd.read_csv(O + 'event_ref.csv')
P = pd.concat([pd.read_csv(D + f'prices_{f}.csv', usecols=['ts', 'market_id', 'yes_price']).assign(family=f) for f in ['spotify_global', 'spotify_us', 'billboard_hot100']])
P = P.sort_values(['market_id', 'ts']).reset_index(drop=True)
t['dt'] = pd.to_datetime(t.ts, unit='s'); a['dt'] = pd.to_datetime(a.ts, unit='s')
def H(s): print('\n' + '=' * 8 + ' ' + s + ' ' + '=' * 8)

H('A. When does information arrive? sum |d yes_price| per 10-min step by UTC hour (share of total, %), markets 0.03-0.97')
P['d'] = P.groupby('market_id').yes_price.diff().abs(); P['prev'] = P.groupby('market_id').yes_price.shift()
Q = P[P.prev.between(.03, .97) & P.d.notna()].copy(); Q['dt'] = pd.to_datetime(Q.ts, unit='s'); Q['hr'] = Q.dt.dt.hour; Q['dow'] = Q.dt.dt.day_name().str[:3]
x = Q.pivot_table(index='family', columns='hr', values='d', aggfunc='sum'); print((100 * x.div(x.sum(axis=1), axis=0)).round(1).to_string())
x = Q.pivot_table(index='family', columns='dow', values='d', aggfunc='sum')[['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']]; print((100 * x.div(x.sum(axis=1), axis=0)).round(1).to_string())
print('big jumps (|d|>=0.10 in 10 min) by hour:'); print(Q[Q.d >= .10].pivot_table(index='family', columns='hr', values='d', aggfunc='size').fillna(0).astype(int).to_string())
print('all-wallet tape USD by UTC hour (%), contested fills'); c = a[a.pe.between(.05, .95)]
x = c.assign(hr=c.dt.dt.hour).pivot_table(index='family', columns='hr', values='usd', aggfunc='sum'); print((100 * x.div(x.sum(axis=1), axis=0)).round(1).to_string())

H('B. shovelingdigging deep dive')
s = t[t.username == 'shovelingdigging'].copy(); s['rank'] = s['rank'].astype(int)
print(s.groupby(['side', 'outcome']).agg(n=('usd', 'size'), usd=('usd', 'sum'), pnl=('pnl', 'sum'), px=('price', 'median')).round(1))
print('by family/rank'); print(s.groupby(['family', 'rank']).agg(n=('usd', 'size'), ev=('event_id', 'nunique'), usd=('usd', 'sum'), pnl=('pnl', 'sum')).round(0))
s['pb'] = pd.cut(s.pe, [0, .1, .3, .5, .7, .9, .98, 1.001]); s['d'] = np.where(s.dir > 0, 'long', 'short')
print('pnl / usd by yes-eq price bucket x direction'); print(s.pivot_table(index='pb', columns='d', values=['usd', 'pnl', 'size_shares'], aggfunc='sum', observed=False).round(0))
se = s[s.mclosed == 1].groupby('event_id').agg(pnl=('pnl', 'sum'), usd=('usd', 'sum'), n=('usd', 'size'), first=('dt', 'min')).join(ev.set_index('event_id')[['family', 'rank', 'week_end_date', 'win_label']])
print('worst 6 / best 6 events'); print(se.sort_values('pnl').head(6).round(0).to_string()); print(se.sort_values('pnl').tail(6).round(0).to_string())
print('event pnl: n', len(se), 'sum', se.pnl.sum().round(0), 'mean', se.pnl.mean().round(1), 't', (se.pnl.mean() / (se.pnl.std() / np.sqrt(len(se)))).round(2), 'ex-worst t', (lambda z: z.mean() / (z.std() / np.sqrt(len(z))))(se.pnl.drop(se.pnl.idxmin())).round(2), 'median', se.pnl.median().round(1))
print('first half vs second half of events (chronological):', se.sort_values('first').pnl.iloc[:len(se) // 2].sum().round(0), se.sort_values('first').pnl.iloc[len(se) // 2:].sum().round(0))
se['mo'] = se['first'].dt.to_period('M').astype(str); print(se.groupby('mo').agg(ev=('pnl', 'size'), pnl=('pnl', 'sum'), usd=('usd', 'sum'), win=('pnl', lambda z: (z > 0).mean())).round(2).T.to_string())
# did he back the eventual winner?
lb = s[(s.dir > 0) & (s.mclosed == 1) & (~s.post_decided)]
print('long-Yes pre-decided: share of USD on eventual winner', round(lb[lb.won == 1].usd.sum() / lb.usd.sum(), 3), 'avg yes price paid (sh-wtd)', round(np.average(lb.pe, weights=lb.size_shares), 3), 'realised win freq (sh-wtd)', round(np.average(lb.won, weights=lb.size_shares), 3), 'n', len(lb))
sb = s[(s.dir < 0) & (s.mclosed == 1) & (~s.post_decided)]
print('short-Yes pre-decided: avg yes-eq price (sh-wtd)', round(np.average(sb.pe, weights=sb.size_shares), 3), 'realised win freq', round(np.average(sb.won, weights=sb.size_shares), 3), 'n', len(sb))
# price rank within event at entry, and prior momentum
ev_m = m.groupby('event_id').market_id.apply(list)
Pg = {k: (g.ts.values, g.yes_price.values) for k, g in P.groupby('market_id')}
def px_at(mk, ts):
    if mk not in Pg: return np.nan
    i = np.searchsorted(Pg[mk][0], ts, side='right') - 1
    return Pg[mk][1][i] if i >= 0 else np.nan
def feats(df):
    rk, mom6, mom24 = [], [], []
    for r in df.itertuples():
        ps = {k: px_at(k, r.ts) for k in ev_m[r.event_id]}; me = ps.get(r.market_id, np.nan)
        rk.append(np.nan if np.isnan(me) else 1 + sum(1 for k, v in ps.items() if k != r.market_id and not np.isnan(v) and v > me))
        mom6.append(me - px_at(r.market_id, r.ts - 6 * 3600)); mom24.append(me - px_at(r.market_id, r.ts - 24 * 3600))
    return df.assign(prk=rk, mom6=mom6, mom24=mom24)
c = feats(s[s.pe.between(.05, .95) & (~s.post_decided)])
c['prkc'] = c.prk.clip(upper=4)
print('contested fills: by price-rank of the song within event at entry (1=market favourite) x direction x market rank')
print(c.groupby(['rank', 'd', 'prkc']).agg(n=('usd', 'size'), usd=('usd', 'sum'), pnl=('pnl', 'sum'), pe=('pe', 'mean')).round(2).to_string())
for nm, col in [('6h', 'mom6'), ('24h', 'mom24')]:
    z = c.dropna(subset=[col]); print(f'prior {nm} price change in trade direction (cents): sh-wtd mean', round(100 * np.average(z[col] * z.dir, weights=z.size_shares), 2), 'share of USD with prior move in his direction', round(z[(z[col] * z.dir) > 0].usd.sum() / z.usd.sum(), 3), 'flat', round(z[(z[col] * z.dir) == 0].usd.sum() / z.usd.sum(), 3))
c['hr'] = c.dt.dt.hour; c['dow'] = c.dt.dt.day_name().str[:3]
print('contested USD by dow x family'); print(c.pivot_table(index='family', columns='dow', values='usd', aggfunc='sum')[['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']].round(0).to_string())
print('contested USD by hour x family'); print(c.pivot_table(index='family', columns='hr', values='usd', aggfunc='sum').fillna(0).round(0).astype(int).to_string())
print('contested pnl by dow x family'); print(c.pivot_table(index='family', columns='dow', values='pnl', aggfunc='sum')[['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']].round(0).to_string())
# drift measured from the LAST fill of each parent cluster (removes own-sweep effect)
c2 = s[s.pe.between(.05, .95) & (~s.post_decided)].copy(); c2['cl'] = (c2.ts // 3600)
lastf = c2.sort_values('ts').groupby(['market_id', 'dir', 'cl']).tail(1)
tot = c2.groupby(['market_id', 'dir', 'cl']).size_shares.sum().rename('clsh'); lastf = lastf.join(tot, on=['market_id', 'dir', 'cl'])
for h in [1, 6, 24]: print(f'cluster-last-fill drift e{h} (cents, cluster-share-wtd):', round(100 * np.average(lastf.dir * (lastf[f'p{h}'] - lastf.pe), weights=lastf.clsh), 2), end=' | ')
print('n clusters', len(lastf))
# Spotify daily data test (global only): was the song he bought the week-to-date streams leader among listed songs?
try:
    from importlib import import_module
    C4 = import_module('04_common'); sp = C4.load_spotify()
    mk = pd.read_csv(O + '04_spotify_global_market_songkey.csv'); mk = mk[mk.match_type == 'exact'][['market_id', 'event_id', 'song_key', 'title_date']]
    mk['thu'] = pd.to_datetime(mk.title_date)
    daily = sp.groupby(['song_key', 'date']).streams.sum()
    def wtd_rank(df, lag_days):
        out = []
        for r in df.itertuples():
            k = mk[mk.market_id == r.market_id]
            if k.empty: out.append((np.nan, np.nan, np.nan)); continue
            thu = k.thu.iloc[0]; fri = thu - pd.Timedelta(days=6); known_to = min(thu, (r.dt - pd.Timedelta(days=lag_days)).normalize())
            if known_to < fri: out.append((0, np.nan, np.nan)); continue
            keys = mk[mk.event_id == r.event_id].song_key.unique(); tot = {}
            for kk in keys:
                try: v = daily.loc[kk]; tot[kk] = v[(v.index >= fri) & (v.index <= known_to)].sum()
                except KeyError: tot[kk] = 0.0
            me = tot[k.song_key.iloc[0]]; rk = 1 + sum(1 for kk, v in tot.items() if v > me)
            srt = sorted(tot.values(), reverse=True); out.append(((known_to - fri).days + 1, rk, len(keys)))
        return pd.DataFrame(out, index=df.index, columns=['days_known', 'wtd_rank', 'n_keys'])
    g = c[(c.family == 'spotify_global')].copy()
    for lag in [1, 2]:
        w = wtd_rank(g, lag); z = g.join(w); z = z[z.days_known > 0].dropna(subset=['wtd_rank'])
        z['is_target'] = z.wtd_rank == z['rank']
        print(f'[lag={lag}d publication] global contested fills matched w/ >=1 day known: n={len(z)} usd={z.usd.sum():.0f} (of {g.usd.sum():.0f})')
        print(z.groupby(['rank', 'd']).apply(lambda q: pd.Series({'n': len(q), 'usd': q.usd.sum(), 'usd_share_song_is_wtd_rank==market_rank': q[q.is_target].usd.sum() / q.usd.sum(), 'pnl': q.pnl.sum(), 'pnl_when_target': q[q.is_target].pnl.sum(), 'pnl_when_not': q[~q.is_target].pnl.sum(), 'mean_days_known': q.days_known.mean()}), include_groups=False).round(2).to_string())
    # baseline: all other wallets' contested fills, same test, lag 2
    oa = a[(a.family == 'spotify_global') & a.pe.between(.05, .95) & (~a.post_decided) & (a.wallet != s.wallet.iloc[0])].copy(); oa['d'] = np.where(oa.dir > 0, 'long', 'short'); oa['rank'] = oa['rank'].astype(int)
    oa = oa.sample(min(len(oa), 6000), random_state=1); w = wtd_rank(oa, 2); z = oa.join(w); z = z[z.days_known > 0].dropna(subset=['wtd_rank']); z['is_target'] = z.wtd_rank == z['rank']
    print('baseline other wallets (sample), lag=2d'); print(z.groupby(['rank', 'd']).apply(lambda q: pd.Series({'n': len(q), 'usd': q.usd.sum(), 'usd_share_target': q[q.is_target].usd.sum() / q.usd.sum(), 'pnl_per_usd': q.pnl.sum() / q.usd.sum()}), include_groups=False).round(3).to_string())
except Exception as e:
    import traceback; traceback.print_exc()

H('C. Snoorrason')
z = t[t.username == 'Snoorrason']
print(z.groupby(['side', 'outcome']).agg(n=('usd', 'size'), usd=('usd', 'sum'), sh=('size_shares', 'sum'), pnl=('pnl', 'sum'), px=('price', 'median')).round(1))
ze = z.groupby('event_id').agg(pnl=('pnl', 'sum'), usd=('usd', 'sum'), n=('usd', 'size'), first=('dt', 'min'), last=('dt', 'max')).join(ev.set_index('event_id')[['family', 'week_end_date', 'win_label']]); print(ze.sort_values('pnl').round(0).to_string())
be = ze.pnl.idxmax(); print('best event fills by market:'); print(z[z.event_id == be].groupby(['label', 'side', 'outcome', 'won']).agg(n=('usd', 'size'), sh=('size_shares', 'sum'), usd=('usd', 'sum'), px=('price', 'mean'), pnl=('pnl', 'sum'), t0=('dt', 'min'), t1=('dt', 'max')).round(2).to_string())

H('D. influenz.eth basket structure / Ross1212 / zzzx2 worst events')
z = t[t.username == 'influenz.eth']; b = z.groupby(['event_id', 'ts']).agg(n_mk=('market_id', 'nunique'), sum_no_px=('price', 'sum'), sh_min=('size_shares', 'min'), sh_max=('size_shares', 'max'), usd=('usd', 'sum')).reset_index()
b = b.join(m.groupby('event_id').size().rename('n_listed'), on='event_id')
print('baskets (same-second groups): n', len(b), 'markets per basket quantiles', b.n_mk.quantile([.1, .5, .9]).to_dict(), 'share of USD in baskets with >=3 markets', round(b[b.n_mk >= 3].usd.sum() / b.usd.sum(), 3))
bb = b[(b.n_mk >= 3)]; bb = bb.assign(payout_if_winner_inside=bb.n_mk - 1); bb['edge_per_set'] = bb.payout_if_winner_inside - bb.sum_no_px
print('multi-market baskets: (n_mk-1) - sum(No px) quantiles', bb.edge_per_set.quantile([.05, .25, .5, .75, .95]).round(4).to_dict(), 'equal-size baskets share', round(((bb.sh_max / bb.sh_min) < 1.02).mean(), 3))
for u in ['Ross1212', 'zzzx2', 'Billy-Ray']:
    z = t[t.username == u]; ze = z.groupby('event_id').pnl.sum(); we = ze.idxmin()
    print(u, 'worst event', ev.set_index('event_id').loc[we, ['family', 'rank', 'week_end_date', 'win_label']].tolist(), round(ze.min(), 0))
    print(z[z.event_id == we].groupby(['label', 'side', 'outcome', 'won']).agg(n=('usd', 'size'), sh=('size_shares', 'sum'), usd=('usd', 'sum'), px=('price', 'mean'), pnl=('pnl', 'sum'), t0=('dt', 'min'), t1=('dt', 'max')).round(2).sort_values('pnl').head(4).to_string())

H('E. wash pair anasheDispatch/crawMetox')
z = t[t.volume_rank.isin([2, 4])]; big = z[z.usd > 1000]
print('big fills', len(big), 'usd', big.usd.sum().round(0), 'distinct tx', big.tx.nunique(), 'tx where both wallets appear', (big.groupby('tx').wallet.nunique() == 2).sum(), 'time span', big.dt.min(), big.dt.max())
print('sum of yes-eq prices across the 6 songs they crossed at:', big.groupby('market_id').pe.mean().round(3).tolist(), 'market gamma volume_shares of those markets:', m.set_index('market_id').loc[big.market_id.unique(), 'volume_shares'].tolist())
ot = a[a.market_id.isin(big.market_id.unique()) & ~a.wallet.isin(z.wallet.unique())]
print('other wallets in those markets: fills', len(ot), 'usd', ot.usd.sum().round(0), ' mean yes-eq px by market', ot.groupby('market_id').pe.mean().round(3).tolist())
pp = P[P.market_id.isin(big.market_id.unique()) & P.ts.between(big.ts.min() - 1800, big.ts.max() + 1800)]; print('sampled prices around the wash window:'); print(pp.pivot_table(index='ts', columns='market_id', values='yes_price').round(3).to_string())

H('F. All-wallet leaderboard from full tape (closed events only; fills mark-to-resolution)')
ac = a[a.mclosed == 1]
w = ac.groupby('wallet').agg(name=('name', 'last'), usd=('usd', 'sum'), fills=('usd', 'size'), events=('event_id', 'nunique'), pnl=('pnl', 'sum'), first=('dt', 'min'), last=('dt', 'max'))
print('wallets', len(w), 'sum pnl (should be ~0, zero-sum w/o fees):', w.pnl.sum().round(2), ' total usd both sides', w.usd.sum().round(0))
print('profitable wallets share', (w.pnl > 0).mean().round(3), ' pnl of top10-by-volume', w.loc[w.index.isin(tr.wallet)].pnl.sum().round(0))
wev = ac.groupby(['wallet', 'event_id']).pnl.sum().reset_index(); st = wev.groupby('wallet').pnl.agg(win=lambda z: (z > 0).mean(), t=lambda z: z.mean() / (z.std() / np.sqrt(len(z))) if len(z) > 2 and z.std() > 0 else np.nan, worst='min', best='max')
w = w.join(st); w['roi%'] = 100 * w.pnl / w.usd; w['top10vol'] = w.index.isin(tr.wallet)
cont = ac[ac.pe.between(.05, .95) & (~ac.post_decided)]; w = w.join(cont.groupby('wallet').agg(c_usd=('usd', 'sum'), c_pnl=('pnl', 'sum')))
tk = ac[ac.role == 'taker'].groupby('wallet').usd.sum(); mkr = ac[ac.role == 'maker'].groupby('wallet').usd.sum(); w['taker_share_classified'] = (tk / (tk + mkr.reindex(tk.index).fillna(0))).reindex(w.index)
cols = ['name', 'usd', 'fills', 'events', 'pnl', 'roi%', 'win', 't', 'best', 'worst', 'c_usd', 'c_pnl', 'taker_share_classified', 'first', 'last', 'top10vol']
w['w8'] = w.index.str[:8]
print('TOP 20 by PnL'); print(w.sort_values('pnl', ascending=False).head(20)[['w8'] + cols].round(2).to_string(index=False))
print('BOTTOM 12 by PnL'); print(w.sort_values('pnl').head(12)[['w8'] + cols].round(2).to_string(index=False))
print('consistent winners: events>=20, t>=2'); print(w[(w.events >= 20) & (w.t >= 2)].sort_values('pnl', ascending=False).head(20)[['w8'] + cols].round(2).to_string(index=False))
w.sort_values('pnl', ascending=False).to_csv(O + '03_wallet_leaderboard.csv')
print('pnl by role (all wallets, closed):', ac.groupby('role').pnl.sum().round(0).to_dict(), ' usd by role', ac.groupby('role').usd.sum().round(0).to_dict())

H('G. Capacity / liquidity from full tape (one-sided USD = usd/2)')
ac2 = a.copy(); ac2['contested'] = ac2.pe.between(.05, .95) & (~ac2.post_decided.fillna(False))
e = ac2.groupby(['family', 'rank', 'event_id']).agg(usd=('usd', lambda z: z.sum() / 2), c_usd=('usd', lambda z: 0), wallets=('wallet', 'nunique')).reset_index()
e['c_usd'] = e.event_id.map(ac2[ac2.contested].groupby('event_id').usd.sum() / 2).fillna(0)
print('per-event one-sided USD volume (all / contested-phase 0.05-0.95 pre-decided):'); print(e.groupby(['family', 'rank']).agg(events=('usd', 'size'), usd_med=('usd', 'median'), usd_mean=('usd', 'mean'), c_med=('c_usd', 'median'), c_mean=('c_usd', 'mean'), c_p25=('c_usd', lambda z: z.quantile(.25)), c_p75=('c_usd', lambda z: z.quantile(.75)), wallets_med=('wallets', 'median')).round(0).to_string())
e = e.join(ev.set_index('event_id').week_end_date, on='event_id'); e['q'] = pd.to_datetime(e.week_end_date).dt.to_period('Q').astype(str)
print('median contested one-sided USD per event by quarter'); print(e.pivot_table(index=['family', 'rank'], columns='q', values='c_usd', aggfunc='median').round(0).to_string())
print('median total one-sided USD per event by quarter'); print(e.pivot_table(index=['family', 'rank'], columns='q', values='usd', aggfunc='median').round(0).to_string())
tk = ac2[(ac2.role == 'taker') & ac2.contested]
print('taker-order USD size in contested phase (classified multi-fill takers only; biased large):'); print(tk.groupby('family').usd.describe(percentiles=[.5, .75, .9, .99]).round(1).to_string())
al = ac2[ac2.contested]; print('all contested fills USD (per wallet-row):'); print(al.groupby('family').usd.describe(percentiles=[.5, .75, .9, .99]).round(1).to_string())
# sweep: for taker tx, range of maker yes-eq prices vs taker usd
mk_rows = ac2[(ac2.role == 'maker') & ac2.contested]; sw = mk_rows.groupby('tx').agg(lo=('pe', 'min'), hi=('pe', 'max'), n=('pe', 'size')); tkx = tk.set_index('tx')[['usd', 'family']].join(sw, how='inner'); tkx['sweep_c'] = 100 * (tkx.hi - tkx.lo)
tkx['sz'] = pd.cut(tkx.usd, [0, 25, 100, 250, 500, 1000, 1e9]); print('price range swept inside one taker order (cents), by taker USD size:'); print(tkx.groupby('sz', observed=False).agg(n=('usd', 'size'), sweep_med=('sweep_c', 'median'), sweep_mean=('sweep_c', 'mean'), sweep_p90=('sweep_c', lambda z: z.quantile(.9)), levels=('n', 'mean')).round(2).to_string())
# contested daily volume by day-of-week relative
al = al.assign(day=al.dt.dt.floor('D')); dv = al.groupby(['family', 'event_id', 'day']).usd.sum() / 2
print('contested one-sided USD per event-day:'); print(dv.groupby('family').describe(percentiles=[.5, .9]).round(0).to_string())
top = ac2[ac2.contested].groupby('wallet').usd.sum().sort_values(ascending=False); print('contested volume concentration: top10 wallets share', round(top.head(10).sum() / top.sum(), 3), 'top50', round(top.head(50).sum() / top.sum(), 3), 'wallets', len(top))
