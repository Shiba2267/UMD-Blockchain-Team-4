import pandas as pd, numpy as np, os
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',200)
D=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\polymarket-history\data"
m=pd.read_csv(os.path.join(D,'markets.csv'))
print(m.shape); print(m.dtypes)
m['open']=pd.to_datetime(m.open_time_utc); m['close']=pd.to_datetime(m.close_time_utc)
a=m[m.volume_shares>0]
print('active',len(a), 'placeholders',len(m)-len(a))
print(a.groupby(['family','rank']).agg(ev=('event_id','nunique'),mk=('market_id','nunique'),closed=('closed','sum'),won=('won','sum'),wonna=('won',lambda s:s.isna().sum())))
# winners per event
ev=m.groupby(['family','rank','event_id','week_end_date']).agg(n=('market_id','size'),nact=('volume_shares',lambda s:(s>0).sum()),wins=('won','sum'),wonna=('won',lambda s:s.isna().sum()),closed=('closed','min'),open_min=('open','min'),close_min=('close','min'),close_max=('close','max'),close_med=('close','median'),vol=('volume_shares','sum')).reset_index()
print(ev.wins.value_counts(dropna=False))
print(ev[ev.wins!=1])
# winners among placeholders?
print('winner with zero volume:', ((m.won==1)&(m.volume_shares==0)).sum())
print(m[(m.won==1)&(m.volume_shares==0)][['family','rank','week_end_date','label']])
# winner's close time vs week_end_date
w=m[m.won==1].copy()
w['wed']=pd.to_datetime(w.week_end_date)
w['close_minus_wed_h']=(w.close-w.wed).dt.total_seconds()/3600
w['open_minus_wed_d']=(w.open-w.wed).dt.total_seconds()/86400
w['close_dow']=w.close.dt.day_name(); w['wed_dow']=w.wed.dt.day_name(); w['open_dow']=w.open.dt.day_name()
print(w.groupby(['family','rank']).agg(n=('market_id','size'),cmin=('close_minus_wed_h','min'),cmed=('close_minus_wed_h','median'),cmax=('close_minus_wed_h','max'),omin=('open_minus_wed_d','min'),omed=('open_minus_wed_d','median'),omax=('open_minus_wed_d','max')))
print(w.groupby(['family','wed_dow']).size()); print(w.groupby(['family','close_dow']).size()); print(w.groupby(['family','open_dow']).size())
print(w.groupby('family').close.apply(lambda s:s.dt.hour.value_counts().sort_index().to_dict()))
# loser close times relative to winner
ev2=m[m.volume_shares>0].merge(w[['event_id','close']].rename(columns={'close':'wclose'}),on='event_id')
ev2['d']=(ev2.close-ev2.wclose).dt.total_seconds()/3600
print(ev2[ev2.won==0].groupby('family').d.describe())
print(m[['last_yes_price']].describe()); print(a.groupby('won').last_yes_price.describe())
print(a.volume_shares.describe())
for f in ['spotify_global','spotify_us','billboard_hot100']:
    p=pd.read_csv(os.path.join(D,f'prices_{f}.csv'))
    print(f,p.shape,p.timestamp_utc.min(),p.timestamp_utc.max(),p.market_id.nunique(),p.yes_price.min(),p.yes_price.max(),p.yes_price.isna().sum())
    g=p.groupby('market_id').ts
    dt=p.ts.diff().where(p.market_id.eq(p.market_id.shift()))
    print(' dt quantiles',dt.quantile([.01,.5,.9,.99,.999,1]).to_dict(),'neg',(dt<0).sum(),'dups',p.duplicated(['market_id','ts']).sum())
    print(' markets in prices not active:',len(set(p.market_id)-set(a.market_id)),' active w/o prices:',len(set(a[a.family==f].market_id)-set(p.market_id)))
    mm=p.groupby('market_id').agg(first=('ts','min'),last=('ts','max'),n=('ts','size'),lastp=('yes_price','last')).join(m.set_index('market_id')[['open','close','won','last_yes_price','closed']])
    mm['first_minus_open_h']=(pd.to_datetime(mm['first'],unit='s')-mm.open).dt.total_seconds()/3600
    mm['close_minus_last_h']=(mm.close-pd.to_datetime(mm['last'],unit='s')).dt.total_seconds()/3600
    print(mm[['first_minus_open_h','close_minus_last_h','n']].describe().T)
    print(' lastp vs won', mm.groupby('won').lastp.describe())
    print(' frac unchanged ticks', (p.yes_price.diff().where(p.market_id.eq(p.market_id.shift()))==0).mean())
    print(' price tick grid', p.yes_price.mul(1000).round().mod(5).value_counts().head().to_dict())
