import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',200)
D='polymarket-history/data/'
tr=pd.read_csv(D+'top10_traders.csv'); t=pd.read_csv(D+'top10_trades.csv'); m=pd.read_csv(D+'markets.csv')
print(tr.drop(columns=['wallet','profile_url']).T)
print(t.shape, t.dtypes)
print(t.isna().sum())
print(t.groupby(['volume_rank','username']).agg(n=('usd','size'),usd=('usd','sum'),first=('timestamp_utc','min'),last=('timestamp_utc','max')))
print(t.groupby(['username','side','outcome']).agg(n=('usd','size'),usd=('usd','sum'),px=('price','median')).round(2))
print('dup rows',t.duplicated().sum(),'dup tx+market+wallet',t.duplicated(['transaction_hash','market_id','wallet','side','outcome','price','size_shares']).sum())
print('usd check',(t.usd-(t.price*t.size_shares)).abs().max())
print('markets not in markets.csv',(~t.market_id.isin(m.market_id)).sum())
print(m.closed.value_counts(), m.won.value_counts(dropna=False))
mm=m[m.volume_shares>0]
print(mm.groupby(['family','rank']).agg(n=('market_id','size'),ev=('event_id','nunique'),vol=('volume_shares','sum'),won=('won','sum')))
ev=mm.groupby('event_id').agg(w=('won','sum'),closed=('closed','min'),n=('won','size'))
print(ev.w.value_counts(dropna=False))
# outlier wallets
print(t[t.volume_rank.isin([2,4])].sort_values('ts')[['timestamp_utc','username','family','week_end_date','label','side','outcome','price','size_shares','usd','transaction_hash']].to_string())
# tx hash shared among wallets
g=t.groupby('transaction_hash').username.nunique(); print('tx with >1 top10 wallet',(g>1).sum())
x=t[t.transaction_hash.isin(g[g>1].index)]
print(x.groupby('transaction_hash').username.apply(lambda s:tuple(sorted(set(s)))).value_counts().head(20))
