"""Exact maker/taker analysis using API taker flags (03_taker_flags.parquet). Closed events only (182)."""
import pandas as pd, numpy as np
pd.set_option('display.width', 260); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 300)
D = 'polymarket-history/data/'; O = 'strategy/data_ext/'
tr = pd.read_csv(D + 'top10_traders.csv'); a = pd.read_parquet(O + 'tape_enriched.parquet'); f = pd.read_parquet(O + '03_taker_flags.parquet')
k = set(zip(f.tx, f.wallet)); a['taker'] = [(x, y) in k for x, y in zip(a.tx, a.wallet)]; a['rl'] = np.where(a.taker, 'taker', 'maker')
a['dt'] = pd.to_datetime(a.ts, unit='s')
WASH = ['0x6fbe7de4342f3afa55a20d848b10ab8e3c071b01', '0x04f77f740822669d8abce04c5fdaf2c1b21d184a']
washtx = set(a[a.wallet.isin(WASH) & (a.usd > 1000)].tx); a['wash'] = a.tx.isin(washtx)
a['contested'] = a.pe.between(.05, .95) & (~a.post_decided.fillna(False).astype(bool))
a.to_parquet(O + 'tape_enriched_roles.parquet', index=False)
def H(s): print('\n' + '=' * 8 + ' ' + s + ' ' + '=' * 8)
H('1. All wallets: PnL by exact role (closed events)')
x = a[~a.wash].groupby('rl').agg(rows=('usd', 'size'), usd=('usd', 'sum'), pnl=('pnl', 'sum')); x['pnl_per_usd_%'] = 100 * x.pnl / x.usd; print(x.round(2))
x = a[~a.wash & a.contested].groupby('rl').agg(rows=('usd', 'size'), usd=('usd', 'sum'), sh=('size', 'sum'), pnl=('pnl', 'sum')); x['cents_per_share'] = 100 * x.pnl / x.sh; print('contested only'); print(x.round(2))
a['pb'] = pd.cut(a.pe, [0, .02, .05, .2, .5, .8, .95, .98, 1.0001], include_lowest=True)
c = a[~a.wash & a.taker]; x = c.groupby(['pb', np.where(c.dir > 0, 'taker_buys_yes_exposure', 'taker_sells_yes_exposure')], observed=False).agg(sh=('size', 'sum'), usd=('usd', 'sum'), pnl=('pnl', 'sum')); x['cents_per_share'] = 100 * x.pnl / x.sh
print('taker PnL by yes-eq price bucket and direction (favourite-longshot check from the tape)'); print(x.round(2).to_string())
H('2. Top-10 and candidate wallets by exact role')
names = tr.username.tolist() + ['KimchiCapital', 'macrosteaks', 'kokoroko', 'chaosj88', 'gmgmgmgmg', 'ageg43oiklbd', 'mistreciberatit']
w = a[a.name.isin(names)]
x = w.pivot_table(index='name', columns='rl', values=['usd', 'pnl'], aggfunc='sum').reindex(names).fillna(0); x[('share', 'taker_usd%')] = 100 * x[('usd', 'taker')] / (x[('usd', 'taker')] + x[('usd', 'maker')]); print(x.round(0).to_string())
wc = w[w.contested]; x = wc.pivot_table(index='name', columns='rl', values=['usd', 'pnl', 'size'], aggfunc='sum').reindex(names).fillna(0)
x[('cps', 'maker')] = 100 * x[('pnl', 'maker')] / x[('size', 'maker')]; x[('cps', 'taker')] = 100 * x[('pnl', 'taker')] / x[('size', 'taker')]; print('contested only (cps = cents/share to resolution)'); print(x.drop(columns='size', level=0).round(1).to_string())
H('3. Follow-the-taker test (contested, ex-wash): edge of entering at sampled price 1h after their fill, hold to resolution, by wallet, taker fills only')
rows = []
for n in names:
    z = wc[(wc.name == n) & wc.taker & wc.p1.notna() & (~wc.wash)]
    if len(z) < 20: continue
    z = z.assign(cp=z.dir * (z.won - z.p1) * z['size'], own=z.dir * (z.won - z.pe) * z['size'], d1=z.dir * (z.p1 - z.pe) * z['size'])
    e = z.groupby('event_id').agg(cp=('cp', 'sum'), own=('own', 'sum'))
    rows.append({'name': n, 'n': len(z), 'events': len(e), 'sh': z['size'].sum(), 'own_cps': 100 * z.own.sum() / z['size'].sum(), 'drift1h_cps': 100 * z.d1.sum() / z['size'].sum(), 'copy1h_cps': 100 * z.cp.sum() / z['size'].sum(), 'copy_usd': z.cp.sum(),
                 't_own': e.own.mean() / (e.own.std() / np.sqrt(len(e))), 't_copy': e.cp.mean() / (e.cp.std() / np.sqrt(len(e))), 'copy_win_events': (e.cp > 0).mean()})
print(pd.DataFrame(rows).set_index('name').round(2).to_string())
# time split for the two best candidates
for n in ['KimchiCapital', 'macrosteaks', 'shovelingdigging']:
    z = wc[(wc.name == n) & wc.p1.notna()]; z = z.assign(own=z.dir * (z.won - z.pe) * z['size'], cp=z.dir * (z.won - z.p1) * z['size']); e = z.groupby('event_id').agg(own=('own', 'sum'), cp=('cp', 'sum'), t=('ts', 'min')).sort_values('t'); h = len(e) // 2
    print(n, 'contested own pnl first half / second half of events:', round(e.own.iloc[:h].sum()), round(e.own.iloc[h:].sum()), '| copy1h:', round(e.cp.iloc[:h].sum()), round(e.cp.iloc[h:].sum()))
H('4. Capacity with exact taker orders (contested, ex-wash)')
t = a[a.contested & a.taker & (~a.wash)]
print(t.groupby('family').usd.describe(percentiles=[.5, .75, .9, .95, .99]).round(1).to_string())
mk = a[a.contested & (~a.taker) & (~a.wash)].groupby('tx').agg(lo=('pe', 'min'), hi=('pe', 'max'), lv=('pe', 'size'))
tx = t.set_index('tx')[['usd', 'family', 'pe']].join(mk, how='left'); tx['sweep'] = 100 * (tx.hi - tx.lo); tx['sz'] = pd.cut(tx.usd, [0, 25, 100, 250, 500, 1000, 1e9])
print('price range swept within one taker order (cents) by order USD:'); print(tx.groupby('sz', observed=False).agg(n=('usd', 'size'), share_usd=('usd', lambda z: z.sum() / tx.usd.sum()), sweep_med=('sweep', 'median'), sweep_mean=('sweep', 'mean'), sweep_p90=('sweep', lambda z: z.quantile(.9)), levels=('lv', 'mean')).round(2).to_string())
recent = t[t.dt >= '2026-08-01']; print('since 2026-08-01 taker orders/day in contested phase per event:', recent.groupby(['event_id', recent.dt.dt.floor('D')]).size().describe().round(1).to_dict())
print('since 2026-08-01 taker order USD quantiles:', recent.usd.quantile([.5, .9, .99]).round(1).to_dict(), ' count', len(recent))
