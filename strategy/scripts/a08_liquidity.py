import warnings; warnings.filterwarnings('ignore')
from a01_common import *
m=load_markets(); t=pd.read_parquet(DER+r"\trades_all.parquet"); p=load_prices()
R=pd.read_csv(T+r"\event_classified.csv",parse_dates=['t_open','t_res','trk_start','trk_end','tdate'])
mv=pd.read_csv(T+r"\market_trade_volume.csv")
# ---- reported volume (shares) distributions, with missing volume patched from trades
mv['shares']=np.where(mv.volume_shares>0,mv.volume_shares,mv.shares_tr.fillna(0)); mv['usd']=mv.usd_tr
real=mv[mv.shares>0]
print("markets with shares>0 after patch:",len(real)," total shares",round(real.shares.sum())," total USD (resolved events only, from fills)",round(real.usd.sum()))
print("per-market shares quantiles:",real.shares.quantile([.1,.25,.5,.75,.9,.99]).round(0).to_dict())
print("per-market USD quantiles:",real.usd.quantile([.1,.25,.5,.75,.9,.99]).round(0).to_dict())
print("markets with USD <100:",(real.usd<100).mean().round(3)," <1000:",(real.usd<1000).mean().round(3)," >10k:",(real.usd>10000).mean().round(3))
e=real.groupby('event_id').agg(shares=('shares','sum'),usd=('usd','sum'),tx=('tx','sum'),top_mkt_share=('usd',lambda s:s.max()/s.sum() if s.sum()>0 else np.nan)).reset_index().merge(R[['event_id','family','rank','tdate','contested','cls']],on='event_id',how='left')
e=e.merge(m.groupby('event_id').agg(family2=('family','first'),rank2=('rank','first')),on='event_id'); 
er=e[e.tdate.notna()]
print("EVENT USD by family/rank (resolved):\n",er.groupby(['family','rank']).usd.describe(percentiles=[.1,.25,.5,.75,.9]).round(0)[['count','min','10%','25%','50%','75%','90%','max']], "\n totals:\n",er.groupby(['family','rank']).agg(usd=('usd','sum'),shares=('shares','sum'),fills=('tx','sum')).round(0))
er['q']=pd.PeriodIndex(er.tdate,freq='Q').astype(str)
print("EVENT USD by quarter x family (median | sum | n):\n",er.groupby(['q','family']).usd.agg(['count','median','sum']).round(0).unstack('family'))
print("top 10 events by USD:\n",er.nlargest(10,'usd')[['family','rank','tdate','usd','shares','tx','cls']].round(0).to_string(index=False))
print("USD concentration: top 10 events share of total:",round(er.nlargest(10,'usd').usd.sum()/er.usd.sum(),3)," top 20:",round(er.nlargest(20,'usd').usd.sum()/er.usd.sum(),3))
print("events with USD<2k:",(er.usd<2000).sum(),"; <5k:",(er.usd<5000).sum(),"; <10k:",(er.usd<10000).sum(),"; >=25k:",(er.usd>=25000).sum(),"of",len(er))
print("last 12 weeks (tdate>=2026-08-15) median event USD by fam/rank:\n",er[er.tdate>='2026-08-15'].groupby(['family','rank']).usd.agg(['count','median','min','max']).round(0))
e.to_csv(T+r"\event_volume.csv",index=False)
# ---- fills: size and timing
t['dt']=pd.to_datetime(t.timestamp,unit='s')
tx=t.groupby(['market_id','transaction_hash']).agg(usd=('usd','sum'),shares=('size','sum'),ts=('timestamp','first'),yes_px=('yes_px','mean'),event_id=('event_id','first')).reset_index(); tx['usd']/=2; tx['shares']/=2
print("fills (tx x market):",len(tx)," USD per fill quantiles:",tx.usd.quantile([.25,.5,.75,.9,.99]).round(2).to_dict()," mean",round(tx.usd.mean(),2))
tx=tx.merge(R[['event_id','t_open','t_res','trk_start','trk_end','family']],on='event_id'); tx['dt']=pd.to_datetime(tx.ts,unit='s')
tx['h_to_res']=(tx.t_res-tx.dt).dt.total_seconds()/3600
tx['ph']=pd.cut(tx.h_to_res,[-1e5,0,1,6,24,72,120,1e5],labels=['after res','<1h','1-6h','6-24h','1-3d','3-5d','>5d'])
print("USD share by time-to-resolution:\n",(tx.groupby(['family','ph'],observed=True).usd.sum().unstack('family')/tx.groupby('family').usd.sum()).round(3))
tx['zone']=pd.cut(tx.yes_px,[-.01,.02,.1,.3,.7,.9,.98,1.01],labels=['<=.02','.02-.1','.1-.3','.3-.7','.7-.9','.9-.98','>.98'])
print("USD share by Yes-equivalent trade price zone:\n",(tx.groupby('zone',observed=True).usd.sum()/tx.usd.sum()).round(3).to_dict())
print("SHARES share by zone:",(tx.groupby('zone',observed=True).shares.sum()/tx.shares.sum()).round(3).to_dict())
mid=tx[(tx.yes_px>.1)&(tx.yes_px<.9)&(tx.h_to_res>0)]
em=mid.groupby('event_id').usd.sum().reindex(R[R.closed==1].event_id).fillna(0)
print("per-event USD traded at Yes px in (0.1,0.9) before resolution: quantiles",em.quantile([.1,.25,.5,.75,.9]).round(0).to_dict()," sum",round(em.sum()))
# ---- effective spread proxy: |fill yes px - last sampled mid (previous 10-min sample)|
pp=p[['market_id','ts','yes_price']].sort_values('ts'); a=tx.sort_values('ts')
a=pd.merge_asof(a,pp,on='ts',by='market_id',direction='backward',tolerance=1800)
a=a[a.yes_price.notna()&(a.h_to_res>0)]; a['dev']=(a.yes_px-a.yes_price).abs()
a['mz']=pd.cut(a.yes_price,[0,.05,.2,.8,.95,1],labels=['<.05','.05-.2','.2-.8','.8-.95','>.95'])
print("fills matched to a mid sample within 30min:",len(a),"of",len(tx))
print("|fill - prior sampled mid| by mid zone (unweighted quantiles):\n",a.groupby('mz',observed=True).dev.describe(percentiles=[.25,.5,.75,.9]).round(4)[['count','25%','50%','75%','90%']])
a['wdev']=a.dev*a.usd; print("USD-weighted mean |dev| by zone:",(a.groupby('mz',observed=True).wdev.sum()/a.groupby('mz',observed=True).usd.sum()).round(4).to_dict())
a['q']=pd.PeriodIndex(a.dt,freq='Q').astype(str); print("median |dev| in .2-.8 zone by quarter:",a[a.mz=='.2-.8'].groupby('q').dev.median().round(4).to_dict())
# wallets
w=t.groupby('proxy_wallet').usd.sum().sort_values(ascending=False)
print("unique wallets:",len(w)," top10 share of wallet-side USD:",round(w.head(10).sum()/w.sum(),3)," top50:",round(w.head(50).sum()/w.sum(),3))
