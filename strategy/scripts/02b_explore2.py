import pandas as pd, numpy as np, os
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',300); pd.set_option('display.max_colwidth',60)
D=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\polymarket-history\data"
m=pd.read_csv(os.path.join(D,'markets.csv'))
m['open']=pd.to_datetime(m.open_time_utc); m['close']=pd.to_datetime(m.close_time_utc)
P=pd.concat([pd.read_csv(os.path.join(D,f'prices_{f}.csv')).assign(family=f) for f in ['spotify_global','spotify_us','billboard_hot100']])
pm=set(P.market_id)
m['has_px']=m.market_id.isin(pm)
print(m.groupby(['has_px',m.volume_shares>0]).size())
print(m[m.has_px&(m.volume_shares==0)].groupby(['family','label']).size().sort_values(ascending=False).head(15))
print('winners without prices:', m[(m.won==1)&~m.has_px][['family','rank','week_end_date','label']])
ev=m.groupby(['family','rank','event_id','event_title','week_end_date']).agg(npx=('has_px','sum'),win_px=('won',lambda s:0),open_min=('open','min'),open_max=('open','max')).reset_index()
w=m[m.won==1].set_index('event_id')
ev['wclose']=ev.event_id.map(w.close); ev['wlabel']=ev.event_id.map(w.label); ev['w_has_px']=ev.event_id.map(w.has_px)
ev=ev.sort_values(['family','rank','week_end_date'])
for f in ['spotify_global','billboard_hot100']:
    print(ev[(ev.family==f)&(ev['rank']==1)][['event_title','week_end_date','npx','open_min','open_max','wclose','wlabel','w_has_px']].to_string())
print(ev[ev['rank']==2][['family','event_title','week_end_date','open_min','wclose','wlabel']].head(8).to_string())
# markets opened late within event
m['open_lag_h']=(m.open-m.groupby('event_id').open.transform('min')).dt.total_seconds()/3600
print(m[m.has_px].open_lag_h.describe(), (m[m.has_px].open_lag_h>1).mean())
print(m[m.has_px&(m.open_lag_h>1)].groupby('family').agg(n=('market_id','size'),won=('won','sum')))
