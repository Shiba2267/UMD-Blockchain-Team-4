from a01_common import *
R=pd.read_csv(T+r"\event_timeline.csv",parse_dates=['t_open','t_res','trk_start','trk_end','tdate','close_min','close_max','t_conv95','t_conv99','t_conv80'])
S=pd.read_parquet(DER+r"\event_sums.parquet")
H=pd.Timedelta(hours=1)
R['open_vs_trkstart_h']=(R.t_open-R.trk_start)/H; R['res_vs_trkend_h']=(R.t_res-R.trk_end)/H; R['life_h']=(R.t_res-R.t_open)/H
R['open_dow']=R.t_open.dt.day_name().str[:3]; R['res_dow']=R.t_res.dt.day_name().str[:3]; R['res_hr']=R.t_res.dt.hour+R.t_res.dt.minute/60
R['era']=np.where(R.tdate<'2026-04-01','A:<Apr26',np.where(R.tdate<'2026-07-15','B:Apr-mid Jul','C:>=mid Jul'))
print("=== TIMELINE: offsets (hours) by family (rank pooled)")
for c in ['open_vs_trkstart_h','res_vs_trkend_h','life_h','res_hr']:
    print(c); print(R.groupby(['family','era'])[c].describe(percentiles=[.1,.5,.9]).round(1)[['count','min','10%','50%','90%','max']])
print(pd.crosstab([R.family],R.open_dow)); print(pd.crosstab([R.family],R.res_dow))
print("resolution outliers (res_vs_trkend_h) spotify >30h or bb >130h or <80:"); 
o=R[((R.family!='billboard_hot100')&((R.res_vs_trkend_h>30)|(R.res_vs_trkend_h<12)))|((R.family=='billboard_hot100')&((R.res_vs_trkend_h>125)|(R.res_vs_trkend_h<80)))]
print(o[['family','rank','title','t_open','t_res','res_vs_trkend_h','win_label']].to_string())
print("market close stragglers: (close_max-close_min) hours:",((R.close_max-R.close_min)/H).describe(percentiles=[.5,.9,.95,.99]).round(2).to_dict())
print("=== late-added markets (first price >6h after event open): events with any:",(R.n_late>0).sum(),"of",len(R),"; total late mkts",R.n_late.sum())
print(R.groupby('family').n_late.agg(['sum',lambda s:(s>0).sum()]))
print("=== EVENT SUM of named Yes mids")
print("pooled 10-min obs:",S['sum'].describe(percentiles=[.01,.05,.25,.5,.75,.95,.99]).round(3).to_dict())
print(S.groupby(['family','rank'])['sum'].describe(percentiles=[.05,.25,.5,.75,.95]).round(3))
S['phase']=pd.cut(S.h_to_res,[-1,1,6,24,72,120,1e4],labels=['<1h','1-6h','6-24h','1-3d','3-5d','>5d'])
print(S.groupby('phase',observed=True)['sum'].describe(percentiles=[.05,.5,.95]).round(3))
S['ph2']=pd.cut(S.h_from_open,[-1,1,6,24,1e4],labels=['open<1h','1-6h','6-24h','>24h']); print(S.groupby('ph2',observed=True)['sum'].describe(percentiles=[.05,.5,.95]).round(3))
print("share of obs: sum>1.00:",(S['sum']>1.0).mean().round(3)," >1.02:",(S['sum']>1.02).mean().round(3)," >1.05:",(S['sum']>1.05).mean().round(3)," <0.98:",(S['sum']<.98).mean().round(3)," <0.95:",(S['sum']<.95).mean().round(3)," <0.90:",(S['sum']<.9).mean().round(3))
print("event-level mean sum: ",R.sum_mean.describe(percentiles=[.05,.5,.95]).round(3).to_dict())
print("events with mean sum<0.9:\n",R[R.sum_mean<0.9][['family','rank','title','sum_mean','sum_min','win_label','win_priced']].to_string())
print("events where sum max>1.10:",(R.sum_max>1.10).sum(),"; sum min<0.80:",(R.sum_min<0.8).sum())
print("=== CONVERGENCE of priced winner (hours before resolution that price was last below thr)")
rr=R[(R.closed==1)&R.win_priced]
for thr in (50,80,90,95,99):
    print(thr, rr.groupby('family')[f'h_conv{thr}'].describe(percentiles=[.1,.25,.5,.75,.9]).round(1)[['count','min','10%','25%','50%','75%','90%','max']].to_string())
rr=rr.assign(c95_vs_trkend_h=(rr.t_conv95-rr.trk_end)/H, c95_dow=rr.t_conv95.dt.day_name().str[:3], c95_hr=rr.t_conv95.dt.hour)
print("t_conv95 relative to tracking-week end (h):"); print(rr.groupby('family').c95_vs_trkend_h.describe(percentiles=[.1,.25,.5,.75,.9]).round(1))
print("share of events where winner >=0.95 for good BEFORE tracking week ended:",rr.groupby('family').apply(lambda g:(g.c95_vs_trkend_h<0).mean()).round(3).to_dict())
print("share where winner >=0.95 for good only in final 6h / 1h before resolution:",rr.groupby('family').apply(lambda g:((g.h_conv95<6).mean().round(3),(g.h_conv95<1).mean().round(3))).to_dict())
print(pd.crosstab(rr.family,rr.c95_dow))
print("=== WINNER PRICE at reference points (resolved events; unlisted/Other winner counted as 0)")
rs=R[R.closed==1]
pts=['open+1h','trk+1d','trk+2d','trk+3d','trk+3.5d','trk+4d','trk+5d','trk+6d','trk_end','trk_end+1d','trk_end+2d','trk_end+3d','res-48h','res-24h','res-12h','res-6h','res-3h','res-1h']
out=[]
for f,g in rs.groupby('family'):
    for k in pts:
        c=g[f'wp@{k}'].dropna()
        if len(c)<5: continue
        out.append(dict(family=f,point=k,n=len(c),wp_med=c.median(),wp_mean=c.mean(),lt50=(c<.5).mean(),lt80=(c<.8).mean(),lt95=(c<.95).mean(),fav_won=g.loc[c.index,f'favwon@{k}'].mean(),favp_mean=g.loc[c.index,f'favp@{k}'].mean(),sum_med=g.loc[c.index,f'sum@{k}'].median()))
o=pd.DataFrame(out).round(3); print(o.to_string()); o.to_csv(T+r"\winner_price_by_point.csv",index=False)
R.to_csv(T+r"\event_timeline.csv",index=False)
