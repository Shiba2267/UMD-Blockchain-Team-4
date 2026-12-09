from a01_common import *
m=load_markets()
print("rows",len(m),"unique market_id",m.market_id.nunique(),"cond",m.condition_id.nunique(),"tok",m.yes_token_id.nunique(),"events",m.event_id.nunique())
print("label types x traded:\n",pd.crosstab([m.is_slot,m.is_other],m.traded))
print("named zero-vol:",(m.named&~m.traded).sum()," traded named:",(m.named&m.traded).sum())
m['tdate']=m.apply(title_date,axis=1)
ev=m.groupby('event_id').agg(family=('family','first'),rank=('rank','first'),title=('event_title','first'),wed=('week_end_date','first'),tdate=('tdate','first'),
  n=('market_id','size'),named=('named','sum'),traded=('traded','sum'),slots=('is_slot','sum'),other=('is_other','sum'),nwon=('won','sum'),closed=('closed','min'),anyclosed=('closed','max'),
  open_min=('open','min'),open_max=('open','max'),close_min=('close','min'),close_max=('close','max'),vol=('volume_shares','sum')).reset_index()
w=m[m.won==1].groupby('event_id').agg(win_label=('label','first'),win_close=('close','first'),win_vol=('volume_shares','first'),win_named=('named','first'),nwin=('label','size'))
ev=ev.merge(w,on='event_id',how='left').sort_values(['family','rank','tdate'])
ev['tdate_dow']=ev.tdate.dt.day_name().str[:3]; ev['wed_dow']=pd.to_datetime(ev.wed).dt.day_name().str[:3]
ev.to_csv(T+r"\events.csv",index=False)
print(ev.groupby(['family','rank']).agg(events=('event_id','size'),resolved=('closed','sum'),markets=('n','sum'),named=('named','sum'),traded=('traded','sum'),slots=('slots','sum'),other=('other','sum'),first=('tdate','min'),last=('tdate','max'),vol=('vol','sum'),zero_vol_events=('vol',lambda s:(s==0).sum())))
print("title date dow:\n",pd.crosstab([ev.family],ev.tdate_dow)); print("week_end_date dow:\n",pd.crosstab([ev.family],ev.wed_dow))
print("wed - tdate days:\n",pd.crosstab(ev.family,(pd.to_datetime(ev.wed)-ev.tdate).dt.days))
# missing weeks: by resolution-week grid
for (f,r),g in ev.groupby(['family','rank']):
    d=g.tdate.sort_values().reset_index(drop=True)
    # snap to week index
    wk=((d-pd.Timestamp('2025-01-04')).dt.days+ (3 if f!='billboard_hot100' else 0))//7
    full=set(range(wk.min(),wk.max()+1)); miss=sorted(full-set(wk)); dup=wk[wk.duplicated()].tolist()
    md=[(pd.Timestamp('2025-01-04')+pd.Timedelta(days=7*k)).date().isoformat() for k in miss]
    print(f,r,"n",len(d),"span weeks",len(full),"missing",len(miss),"(Sat of missing wk:",md,") dup",dup)
print("nwon dist:",ev.nwon.value_counts().to_dict()," partially closed events:",((ev.closed==0)&(ev.anyclosed==1)).sum())
print("winner not named (Other/slot):\n",ev[(ev.nwon==1)&(~ev.win_named.astype(bool))][['family','rank','title','win_label','vol']])
print("winner zero-volume:\n",ev[(ev.nwon==1)&(ev.win_vol==0)][['family','rank','title','win_label','vol','traded']])
print("low-volume events (<1000):\n",ev[ev.vol<1000][['family','rank','title','vol','traded','closed']])
print("open events:\n",ev[ev.closed==0][['family','rank','title','wed','open_min','vol','traded','anyclosed']])
