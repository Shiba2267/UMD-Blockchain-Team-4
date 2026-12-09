import pandas as pd, numpy as np
a=pd.read_parquet('strategy/data_ext/tape_enriched_roles.parquet'); a=a[(~a.wash)&a.taker&(a.mclosed==1)&(~a.post_decided.fillna(False).astype(bool))]
for lo,hi in [(.05,.5),(.5,.8),(.8,.95)]:
    z=a[(a.pe>lo)&(a.pe<=hi)]; z=z.assign(yp=(z.won-z.pe)*z['size'])   # pnl of holding YES bought at the traded price
    e=z.groupby('event_id').agg(yp=('yp','sum'),sh=('size','sum')); t=e.yp.mean()/(e.yp.std()/np.sqrt(len(e)))
    top=e.yp.abs().nlargest(2).index; e2=e.drop(top)
    print(f'yes-eq ({lo},{hi}]: events {len(e)} shares {e.sh.sum():.0f} avg px {np.average(z.pe,weights=z["size"]):.3f} realised win {np.average(z.won,weights=z["size"]):.3f} YES-holder cents/share {100*e.yp.sum()/e.sh.sum():.2f} t_evclust {t:.2f} | ex top-2 |pnl| events: {100*e2.yp.sum()/e2.sh.sum():.2f} c/sh t {e2.yp.mean()/(e2.yp.std()/np.sqrt(len(e2))):.2f} | equal-weight-per-event mean c/sh {100*(e.yp/e.sh).mean():.2f}')
t=pd.read_csv('polymarket-history/data/top10_trades.csv'); print('exact dup rows in top10_trades.csv',t.duplicated().sum()); print(t[t.duplicated(keep=False)][['timestamp_utc','username','label','side','outcome','price','size_shares']].to_string())
