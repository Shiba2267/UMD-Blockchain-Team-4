import warnings; warnings.filterwarnings('ignore')
from a01_common import *
m=load_markets(); p=load_prices(); t=pd.read_parquet(DER+r"\trades_all.parquet")
R=pd.read_csv(T+r"\event_classified.csv",parse_dates=['t_open','t_res','trk_start','trk_end','tdate','t_conv99','t_conv95'])
sn=pd.read_parquet(DER+r"\snapshots.parquet").merge(m[['market_id','won','family','rank']],on='market_id').merge(R[['event_id','t_open','closed','win_priced']],on='event_id')
sn=sn[(sn.closed==1)&(sn.t>=sn.t_open+pd.Timedelta(hours=24))]
bins=[0,.02,.05,.1,.2,.35,.5,.65,.8,.9,.95,.98,1]
for k in ['trk+3.5d','trk+5d','trk_end','res-24h']:
    x=sn[sn.point==k]; x['b']=pd.cut(x.px,bins)
    c=x.groupby('b',observed=True).agg(n=('won','size'),px=('px','mean'),won=('won','mean')).round(3); c['edge_yes']=(c.won-c.px).round(3)
    print("CALIBRATION @",k,"markets",len(x),"events",x.event_id.nunique()); print(c.T.to_string())
# simple strategy sanity: buy every fav at ref; pnl per $1 at mid
print("fav at ref: mean price",R.favp_ref.mean().round(3),"win rate",R.favwon_ref.mean().round(3),"n",R.favwon_ref.notna().sum())
# chart publication time-of-day: when final convergence happens within last 6h
rr=R[(R.closed==1)&R.win_priced&(R.h_conv99<8)]
rr['c99_hr']=rr.t_conv99.dt.hour+rr.t_conv99.dt.minute/60; rr['c99_dow']=rr.t_conv99.dt.day_name().str[:3]
print("t_conv99 UTC hour when it occurs <8h before res:\n",rr.groupby('family').c99_hr.describe(percentiles=[.1,.5,.9]).round(1)[['count','10%','50%','90%']]); print(pd.crosstab(rr.family,rr.c99_dow))
print("gap between winner >=0.99-for-good and formal close (h):",R[(R.closed==1)&R.win_priced].groupby('family').h_conv99.describe(percentiles=[.25,.5,.75]).round(1)[['25%','50%','75%']].to_dict('index'))
# spread proxy >24h after open
tx=t.groupby(['market_id','transaction_hash']).agg(usd=('usd','sum'),ts=('timestamp','first'),yes_px=('yes_px','mean'),event_id=('event_id','first')).reset_index(); tx['usd']/=2
tx=tx.merge(R[['event_id','t_open','t_res','family']],on='event_id'); tx['dt']=pd.to_datetime(tx.ts,unit='s')
tx=tx[(tx.dt>tx.t_open+pd.Timedelta(hours=24))&(tx.dt<tx.t_res-pd.Timedelta(hours=1))]
a=pd.merge_asof(tx.sort_values('ts'),p[['market_id','ts','yes_price']].sort_values('ts'),on='ts',by='market_id',direction='backward',tolerance=1800).dropna(subset=['yes_price'])
a['dev']=(a.yes_px-a.yes_price).abs(); a['mz']=pd.cut(a.yes_price,[0,.05,.2,.8,.95,1],labels=['<.05','.05-.2','.2-.8','.8-.95','>.95'])
print("SPREAD PROXY (fills >24h after open, >1h before res) |fill-mid|:\n",a.groupby('mz',observed=True).dev.describe(percentiles=[.25,.5,.75,.9]).round(4)[['count','25%','50%','75%','90%']])
print(" by family in .2-.8:",a[a.mz=='.2-.8'].groupby('family').dev.median().round(4).to_dict())
# activity: fills per market-day in contested zone
a['day']=a.dt.dt.floor('D'); z=a[(a.yes_price>.1)&(a.yes_price<.9)]
print("fills/day per market when mid in (.1,.9): quantiles",z.groupby(['market_id','day']).size().quantile([.25,.5,.75,.9]).to_dict()," USD/day:",z.groupby(['market_id','day']).usd.sum().quantile([.25,.5,.75,.9]).round(0).to_dict())
# spot checks
def path(eid,labs=None,pts=8):
    mm=m[m.event_id==eid]; x=p[p.market_id.isin(mm.market_id)].merge(mm[['market_id','label','won']],on='market_id')
    x['t']=pd.to_datetime(x.ts,unit='s').dt.floor('12h'); pv=x.groupby(['t','label']).yes_price.last().unstack().round(3)
    keep=pv.max().sort_values(ascending=False).index[:4]; print(mm.event_title.iloc[0],"| winner:",mm[mm.won==1].label.tolist()); print(pv[keep].rename(columns=lambda c:c[:22]).to_string())
for eid in R[(R.family=='spotify_us')&(R.tdate.isin(['2026-05-01','2026-10-16']))].event_id: path(eid)
path(R[(R.family=='billboard_hot100')&(R.tdate=='2026-06-13')].event_id.iloc[0])
