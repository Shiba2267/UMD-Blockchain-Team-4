"""Deep dive 2: publication-time zoom, candidate smart wallets outside top-10, copy-trade edge, upset events, capacity ex-wash."""
import pandas as pd, numpy as np
pd.set_option('display.width', 260); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 300); pd.set_option('display.max_colwidth', 48)
D = 'polymarket-history/data/'; O = 'strategy/data_ext/'
tr = pd.read_csv(D + 'top10_traders.csv'); a = pd.read_parquet(O + 'tape_enriched.parquet')
m = pd.read_csv(D + 'markets.csv'); ev = pd.read_csv(O + 'event_ref.csv')
a['dt'] = pd.to_datetime(a.ts, unit='s'); a['d'] = np.where(a.dir > 0, 'long', 'short')
WASH = ['0x6fbe7de4342f3afa55a20d848b10ab8e3c071b01', '0x04f77f740822669d8abce04c5fdaf2c1b21d184a']
washtx = set(a[a.wallet.isin(WASH) & (a.usd > 1000)].tx)
a = a[~a.tx.isin(washtx)].copy()
a['contested'] = a.pe.between(.05, .95) & (~a.post_decided.fillna(False).astype(bool))
def H(s): print('\n' + '=' * 8 + ' ' + s + ' ' + '=' * 8)

H('A. Publication-time zoom: contested USD (all wallets, ex-wash) in 10-min bins 12:00-16:00 UTC, by US DST regime')
dst = (a.dt >= '2026-03-08 07:00') & (a.dt < '2026-11-01 06:00'); a['regime'] = np.where(dst, 'US_DST(EDT)', 'US_std(EST)')
c = a[a.contested & a.family.str.startswith('spotify')].copy(); c['mins'] = c.dt.dt.hour * 60 + c.dt.dt.minute
z = c[c.mins.between(12 * 60, 16 * 60 - 1)].copy(); z['bin'] = (z.mins // 10 * 10).map(lambda v: f'{v // 60:02d}:{v % 60:02d}')
x = z.pivot_table(index='bin', columns='regime', values='usd', aggfunc='sum').fillna(0); tot = c.groupby('regime').usd.sum()
print((100 * x / tot).round(2).to_string()); print('(values = % of that regime\'s total contested Spotify USD; a uniform 10-min bin would be 0.69%)')
P = pd.concat([pd.read_csv(D + f'prices_{f}.csv', usecols=['ts', 'market_id', 'yes_price']).assign(family=f) for f in ['spotify_global', 'spotify_us']]).sort_values(['market_id', 'ts'])
P['dd'] = P.groupby('market_id').yes_price.diff().abs(); P['prev'] = P.groupby('market_id').yes_price.shift(); Q = P[P.prev.between(.03, .97) & P.dd.notna()].copy()
Q['dt'] = pd.to_datetime(Q.ts, unit='s'); Q['mins'] = Q.dt.dt.hour * 60 + Q.dt.dt.minute; Q['regime'] = np.where((Q.dt >= '2026-03-08 07:00') & (Q.dt < '2026-11-01 06:00'), 'US_DST(EDT)', 'US_std(EST)')
Q['hr'] = Q.dt.dt.hour; x = Q.pivot_table(index='regime', columns='hr', values='dd', aggfunc='sum'); print('price-move share by hour and regime (Spotify families)'); print((100 * x.div(x.sum(axis=1), axis=0)).round(1).to_string())
Q['dow'] = Q.dt.dt.day_name().str[:3]; z = Q[Q.hr.between(13, 15)]; print('share of ALL Spotify price movement that happens 13:00-15:59 UTC by weekday:'); print((100 * z.groupby('dow').dd.sum() / Q.dd.sum()).round(1).to_dict(), 'total', round(100 * z.dd.sum() / Q.dd.sum(), 1))

H('B. Candidate smart wallets: profiles (closed events, ex-wash)')
names = ['shovelingdigging', 'KimchiCapital', 'macrosteaks', 'kokoroko', 'chaosj88', 'gmgmgmgmg', 'ageg43oiklbd', 'hegtw', 'mistreciberatit', 'ThePortrait', 'Gaditima', 'Ross1212']
ac = a[a.mclosed == 1].copy()
for h in [1, 6, 24]: ac[f'e{h}'] = 100 * ac.dir * (ac[f'p{h}'] - ac.pe)
ac['eres'] = 100 * ac.dir * (ac.won - ac.pe)
ac['copy1'] = 100 * ac.dir * (ac.won - ac.p1)       # follower enters at sampled price ~1h later, holds to resolution
ac['copy6'] = 100 * ac.dir * (ac.won - ac.p6)
rows = []
for n in names:
    w = ac[ac.name == n]; wc = w[w.contested & w.p1.notna() & w.p24.notna()]
    if len(wc) == 0: continue
    sh = wc['size']; evp = wc.assign(v=wc.eres * sh).groupby('event_id').v.sum() / 100
    cp = wc.assign(v=wc.copy1 * sh).groupby('event_id').v.sum() / 100
    hrs = wc.groupby(wc.dt.dt.hour).usd.sum()
    rows.append({'name': n, 'events': w.event_id.nunique(), 'usd': w.usd.sum(), 'pnl': w.pnl.sum(), 'c_n': len(wc), 'c_usd': wc.usd.sum(), 'c_pnl': wc.pnl.sum(), 'long%': 100 * wc[wc.dir > 0].usd.sum() / wc.usd.sum(),
                 'avg_pe': np.average(wc.pe, weights=sh), 'e1': np.average(wc.e1, weights=sh), 'e6': np.average(wc.e6, weights=sh), 'e24': np.average(wc.e24, weights=sh), 'eres': np.average(wc.eres, weights=sh),
                 't_eres': evp.mean() / (evp.std() / np.sqrt(len(evp))) if len(evp) > 2 else np.nan, 'copy1h': np.average(wc.copy1, weights=sh), 'copy6h': np.average(wc.copy6, weights=sh),
                 't_copy1h': cp.mean() / (cp.std() / np.sqrt(len(cp))) if len(cp) > 2 else np.nan, 'usd%_13-15utc': 100 * hrs.reindex([13, 14, 15]).sum() / hrs.sum(),
                 'glob%': 100 * wc[wc.family == 'spotify_global'].usd.sum() / wc.usd.sum(), 'us%': 100 * wc[wc.family == 'spotify_us'].usd.sum() / wc.usd.sum(), 'bb%': 100 * wc[wc.family == 'billboard_hot100'].usd.sum() / wc.usd.sum(), 'rank2%': 100 * wc[wc['rank'] == 2].usd.sum() / wc.usd.sum()})
print(pd.DataFrame(rows).set_index('name').round(2).T.to_string())
print('baseline ALL wallets contested (ex-wash): n', int(ac.contested.sum()), {k: round(np.average(ac[ac.contested & ac.p1.notna()][k], weights=ac[ac.contested & ac.p1.notna()]['size']), 2) for k in ['e1', 'e24', 'eres', 'copy1']})
# multiple testing context
wev = ac.groupby(['wallet', 'event_id']).pnl.sum().reset_index(); st = wev.groupby('wallet').pnl.agg(n='size', t=lambda z: z.mean() / (z.std() / np.sqrt(len(z))) if len(z) > 2 and z.std() > 0 else np.nan)
big = st[st.n >= 20]; print('wallets with >=20 closed events:', len(big), ' t>=2:', int((big.t >= 2).sum()), ' t<=-2:', int((big.t <= -2).sum()), ' median t', round(big.t.median(), 2))
for n in ['KimchiCapital', 'macrosteaks', 'mistreciberatit']:
    w = ac[ac.name == n]; e = w.groupby('event_id').agg(pnl=('pnl', 'sum'), usd=('usd', 'sum'), n=('usd', 'size'), first=('dt', 'min')).join(ev.set_index('event_id')[['family', 'rank', 'week_end_date', 'win_label']])
    print(n, 'by family/rank'); print(e.groupby(['family', 'rank']).agg(ev=('pnl', 'size'), usd=('usd', 'sum'), pnl=('pnl', 'sum'), win=('pnl', lambda z: (z > 0).mean())).round(2).to_string())
    print(' top3/bottom2 events'); print(pd.concat([e.sort_values('pnl').tail(3), e.sort_values('pnl').head(2)]).round(0).to_string())
    wc = w[w.contested]; wc = wc.assign(pb=pd.cut(wc.pe, [0, .1, .3, .5, .7, .9, 1]))
    print(' contested by price bucket x dir'); print(wc.pivot_table(index='pb', columns='d', values=['usd', 'pnl'], aggfunc='sum', observed=False).round(0).to_string())
    print(' contested usd by dow', wc.groupby(wc.dt.dt.day_name().str[:3]).usd.sum().round(0).to_dict()); print(' h_to_res quantiles', wc.h_to_res.quantile([.1, .5, .9]).round(1).to_dict())
w = ac[ac.name == 'mistreciberatit']; be = w.groupby('event_id').pnl.sum().idxmax()
print('mistreciberatit best event detail:'); print(w[w.event_id == be].groupby(['label', 'side', 'outcome', 'won']).agg(n=('usd', 'size'), sh=('size', 'sum'), usd=('usd', 'sum'), px=('price', 'mean'), pnl=('pnl', 'sum'), t0=('dt', 'min'), t1=('dt', 'max')).round(3).sort_values('pnl').to_string())

H('C. Upset events: biggest transfers')
e = ac.groupby('event_id').agg(gross=('pnl', lambda z: z[z > 0].sum()), usd=('usd', lambda z: z.sum() / 2)).join(ev.set_index('event_id')[['family', 'rank', 'week_end_date', 'win_label']])
wl = ac.groupby(['event_id', 'wallet']).pnl.sum(); e['sum_wallet_gains'] = wl[wl > 0].groupby('event_id').sum()
print(e.sort_values('sum_wallet_gains', ascending=False).head(8).round(0).to_string())
for eid in e.sort_values('sum_wallet_gains', ascending=False).head(2).index:
    mk = m[(m.event_id == eid)]; mk = mk[mk.market_id.isin(a.market_id)]
    print('event', eid, ev.set_index('event_id').loc[eid, ['family', 'week_end_date', 'win_label']].tolist())
    Pm = pd.concat([pd.read_csv(D + f'prices_{f}.csv', usecols=['ts', 'market_id', 'yes_price']) for f in [ev.set_index('event_id').loc[eid, 'family']]])
    Pm = Pm[Pm.market_id.isin(mk.market_id)]; Pm['day'] = pd.to_datetime(Pm.ts, unit='s').dt.floor('12h')
    top = mk.sort_values('volume_shares', ascending=False).head(4); pv = Pm[Pm.market_id.isin(top.market_id)].groupby(['day', 'market_id']).yes_price.last().unstack(); pv.columns = [top.set_index('market_id').label[c][:22] for c in pv.columns]
    print(pv.round(3).to_string())

H('D. Capacity ex-wash')
e = a.groupby(['family', 'rank', 'event_id']).agg(usd=('usd', lambda z: z.sum() / 2)).reset_index(); e['c_usd'] = e.event_id.map(a[a.contested].groupby('event_id').usd.sum() / 2).fillna(0)
print(e.groupby(['family', 'rank']).agg(events=('usd', 'size'), usd_med=('usd', 'median'), usd_mean=('usd', 'mean'), c_med=('c_usd', 'median'), c_mean=('c_usd', 'mean'), c_p25=('c_usd', lambda z: z.quantile(.25)), c_p75=('c_usd', lambda z: z.quantile(.75))).round(0).to_string())
e = e.join(ev.set_index('event_id').week_end_date, on='event_id'); last = e[pd.to_datetime(e.week_end_date) >= '2026-08-01']
print('since 2026-08-01:'); print(last.groupby(['family', 'rank']).agg(events=('usd', 'size'), usd_med=('usd', 'median'), c_med=('c_usd', 'median'), c_p25=('c_usd', lambda z: z.quantile(.25)), c_p75=('c_usd', lambda z: z.quantile(.75))).round(0).to_string())
al = a[a.contested].assign(day=lambda q: q.dt.dt.floor('D')); dv = (al.groupby(['family', 'event_id', 'day']).usd.sum() / 2)
print('contested one-sided USD per event-day (ex-wash):'); print(dv.groupby('family').describe(percentiles=[.5, .9]).round(0).to_string())
c13 = al[al.dt.dt.hour.between(13, 15) & al.family.str.startswith('spotify')]; print('Spotify contested one-sided USD traded 13-15 UTC per event-day: ', (c13.groupby(['event_id', 'day']).usd.sum() / 2).describe(percentiles=[.5, .9]).round(0).to_dict())
print('total one-sided USD all events ex-wash', round(a.usd.sum() / 2), ' contested', round(a[a.contested].usd.sum() / 2), ' share contested', round(a[a.contested].usd.sum() / a.usd.sum(), 3))
sd = a[a.name == 'shovelingdigging']; sdc = sd[sd.contested]; evs = sdc.groupby('event_id').usd.sum(); tot = a[a.contested].groupby('event_id').usd.sum() / 2
print('shovelingdigging contested USD as share of event contested one-sided volume: median', round((evs / tot.reindex(evs.index)).median(), 3), 'p90', round((evs / tot.reindex(evs.index)).quantile(.9), 3))
