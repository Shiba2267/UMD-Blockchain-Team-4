from a01_common import *
m=load_markets(); p=load_prices()
ev=pd.read_csv(T+r"\events.csv",parse_dates=['tdate','open_min','open_max','close_min','close_max','win_close'])
p['t']=pd.to_datetime(p.ts,unit='s').dt.floor('10min')
p=p.merge(m[['market_id','event_id']],on='market_id')
rows=[]; sums=[]; snaps=[]
H=pd.Timedelta(hours=1)
for eid,g in p.groupby('event_id'):
    e=ev[ev.event_id==eid].iloc[0]; fam=e.family
    pv=g.pivot_table(index='t',columns='market_id',values='yes_price',aggfunc='last').sort_index()
    idx=pd.date_range(pv.index.min(),pv.index.max(),freq='10min'); pv=pv.reindex(idx)
    first={c:pv[c].first_valid_index() for c in pv}; last={c:pv[c].last_valid_index() for c in pv}
    pv=pv.ffill()
    for c in pv: pv.loc[pv.index>last[c],c]=np.nan   # no extrapolation after a market's own last sample
    mm=m[m.event_id==eid].set_index('market_id')
    wins=mm.index[mm.won==1].tolist(); w=wins[0] if wins and wins[0] in pv.columns else None
    resolved=e.closed==1
    # resolution time: winner's close if priced else earliest close in event
    t_res=(mm.loc[w,'close'] if w is not None else e.close_min) if resolved else pd.NaT
    # tracking week (UTC-day convention; see report caveat)
    if fam=='billboard_hot100':
        ts_=e.tdate-pd.Timedelta(days=15); te=e.tdate-pd.Timedelta(days=8)
    else:
        ref=(e.close_min if resolved else pd.Timestamp('2026-11-13 17:00'))
        F=(ref-pd.Timedelta(hours=5)).normalize()   # ET-ish date of resolution
        F=F-pd.Timedelta(days=(F.dayofweek-4)%7)       # snap back to Friday
        ts_=F-pd.Timedelta(days=7); te=F
    t_open=pv.index.min()
    # event sum (only while >=2 markets alive and before earliest market close)
    end_sum=min(e.close_min,pv.index.max()) if resolved else pv.index.max()
    s=pv.loc[:end_sum].sum(axis=1,min_count=1); nalive=pv.loc[:end_sum].notna().sum(axis=1)
    sd=pd.DataFrame({'event_id':eid,'t':s.index,'sum':s.values,'n':nalive.values,'top':pv.loc[:end_sum].max(axis=1).values})
    sd['h_to_res']=((t_res-sd.t)/H) if resolved else np.nan
    sd['h_from_open']=(sd.t-t_open)/H
    sums.append(sd)
    r=dict(event_id=eid,t_open=t_open,t_res=t_res,trk_start=ts_,trk_end=te,n_priced=pv.shape[1],
           n_late=sum((first[c]-t_open)>pd.Timedelta(hours=6) for c in pv),win_priced=w is not None,
           sum_mean=s.mean(),sum_med=s.median(),sum_min=s.min(),sum_max=s.max(),
           sum_gt102=(s>1.02).mean(),sum_lt098=(s<0.98).mean(),sum_lt090=(s<0.90).mean())
    def at(t):
        if pd.isna(t) or t<pv.index.min() or t>pv.index.max(): return None
        return pv.loc[:t].iloc[-1]
    pts={'open+1h':t_open+H,'trk+1d':ts_+pd.Timedelta(days=1),'trk+2d':ts_+pd.Timedelta(days=2),'trk+3d':ts_+pd.Timedelta(days=3),'trk+3.5d':ts_+pd.Timedelta(days=3.5),
         'trk+4d':ts_+pd.Timedelta(days=4),'trk+5d':ts_+pd.Timedelta(days=5),'trk+6d':ts_+pd.Timedelta(days=6),'trk_end':te,'trk_end+1d':te+pd.Timedelta(days=1),'trk_end+2d':te+pd.Timedelta(days=2),'trk_end+3d':te+pd.Timedelta(days=3)}
    if resolved:
        for h in (48,24,12,6,3,1): pts[f'res-{h}h']=t_res-h*H
    for k,t in pts.items():
        row=at(t)
        if row is None: continue
        if resolved and t>=t_res: continue
        row=row.dropna()
        if row.empty: continue
        fav=row.idxmax(); srt=row.sort_values(ascending=False)
        r[f'wp@{k}']=row.get(w,np.nan) if w is not None else (0.0 if resolved else np.nan)
        r[f'favp@{k}']=srt.iloc[0]; r[f'fav2p@{k}']=srt.iloc[1] if len(srt)>1 else np.nan
        r[f'favwon@{k}']=float(fav==w) if resolved else np.nan
        r[f'sum@{k}']=row.sum()
        for mid,px in row.items(): snaps.append((eid,mid,k,t,px))
    if resolved and w is not None:
        ws=pv[w].loc[:t_res].dropna()
        for thr in (0.5,0.8,0.9,0.95,0.99):
            below=ws[ws<thr]
            tl=(below.index.max()+pd.Timedelta(minutes=10)) if len(below) else ws.index.min()
            r[f'h_conv{int(thr*100)}']=(t_res-tl)/H
            r[f't_conv{int(thr*100)}']=tl
        r['w_min']=ws.min(); r['w_first']=ws.iloc[0]
        # min of winner price during second half of market life
        r['w_min_after_trk3.5']=ws.loc[ts_+pd.Timedelta(days=3.5):].min() if (ws.index>=ts_+pd.Timedelta(days=3.5)).any() else np.nan
    rows.append(r)
R=pd.DataFrame(rows).merge(ev[['event_id','family','rank','title','tdate','closed','vol','win_label','named','traded','close_min','close_max']],on='event_id')
R.to_csv(T+r"\event_timeline.csv",index=False)
S=pd.concat(sums).merge(ev[['event_id','family','rank','closed']],on='event_id'); S.to_parquet(DER+r"\event_sums.parquet")
pd.DataFrame(snaps,columns=['event_id','market_id','point','t','px']).to_parquet(DER+r"\snapshots.parquet")
print(len(R),"events with prices; resolved",(R.closed==1).sum())
