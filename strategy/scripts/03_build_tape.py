"""Build full trade tape (all wallets) from polymarket-history/cache/trades/*.json (read-only) -> strategy/data_ext/tape_all.parquet"""
import json, glob, os, pandas as pd, numpy as np
D='polymarket-history/'
m=pd.read_csv(D+'data/markets.csv')
cid=m.set_index('condition_id')
rows=[]
for f in glob.glob(D+'cache/trades/*.json'):
    eid=int(os.path.basename(f)[:-5])
    for t in json.load(open(f,encoding='utf-8')):
        rows.append((eid,t['proxy_wallet'],t.get('name') or t.get('pseudonym') or '',t['condition_id'],t['side'],t['outcome'],t.get('outcome_index'),t['price'],t['size'],t['timestamp'],t['transaction_hash']))
a=pd.DataFrame(rows,columns=['file_event','wallet','name','condition_id','side','outcome','outcome_index','price','size','ts','tx'])
print('raw rows',len(a),'files',a.file_event.nunique())
a=a[a.condition_id.isin(cid.index)]
a=a.merge(m[['condition_id','market_id','event_id','family','rank','week_end_date','label','won','closed','open_time_utc','close_time_utc']],on='condition_id')
print('rows in our markets',len(a),'events',a.event_id.nunique(),'wallets',a.wallet.nunique())
print('events in markets.csv with vol>0:',m[m.volume_shares>0].event_id.nunique(),' events missing from cache:',sorted(set(m[m.volume_shares>0].event_id)-set(a.event_id)))
a['usd']=a.price*a['size']
a.to_parquet('strategy/data_ext/tape_all.parquet',index=False)
print(a.outcome.value_counts(), a.side.value_counts())
print('ts range',pd.to_datetime(a.ts.min(),unit='s'),pd.to_datetime(a.ts.max(),unit='s'))
# tx structure
g=a.groupby('tx').agg(n=('wallet','size'),w=('wallet','nunique'),mk=('condition_id','nunique'))
print(g.n.value_counts().head(8)); print(g.w.value_counts().head(8)); print(g.mk.value_counts().head(5))
# sample tx with 3 wallets
for tx in g[(g.w==3)].index[:3]:
    print(a[a.tx==tx][['wallet','label','side','outcome','price','size']].to_string())
for tx in g[(g.w==2)&(g.n==2)].index[:4]:
    print(a[a.tx==tx][['wallet','label','side','outcome','price','size']].to_string())
# compare top10 file
t=pd.read_csv(D+'data/top10_trades.csv')
b=a[a.wallet.isin(t.wallet.unique())]
print('top10 rows in tape',len(b),'vs csv',len(t))
print(b.groupby('wallet').usd.sum().round(0).sort_values())
