import warnings; warnings.filterwarnings('ignore')
from a01_common import *
import json,glob
m=load_markets(); cid=m.set_index('condition_id')[['market_id','event_id']]
fr=[]
for f in glob.glob(ROOT+r"\polymarket-history\cache\trades\*.json"):
    t=json.load(open(f,encoding='utf-8'))
    if not t: print("empty",f); continue
    d=pd.DataFrame(t)[['proxy_wallet','side','condition_id','size','price','timestamp','outcome','transaction_hash']]
    d['file_event']=int(os.path.basename(f)[:-5]); fr.append(d)
t=pd.concat(fr,ignore_index=True)
print("rows",len(t),"files",len(fr)); print("unmatched condition ids:",(~t.condition_id.isin(cid.index)).sum())
t=t[t.condition_id.isin(cid.index)].copy(); t['market_id']=cid.loc[t.condition_id,'market_id'].values; t['event_id']=cid.loc[t.condition_id,'event_id'].values
t['usd']=t['size']*t.price; t['yes_px']=np.where(t.outcome=='Yes',t.price,1-t.price)
print(t.outcome.value_counts().to_dict(), t.side.value_counts().to_dict())
t.drop(columns=['condition_id']).to_parquet(DER+r"\trades_all.parquet")
g=t.groupby('market_id').agg(rows=('size','size'),shares2=('size','sum'),usd2=('usd','sum'),tx=('transaction_hash','nunique'),wallets=('proxy_wallet','nunique'))
x=m.merge(g,on='market_id',how='left')
c=x[(x.closed==1)&(x.volume_shares>0)&x.rows.notna()]
print("markets w/ volume>0 and trades:",len(c),"; volume>0 but no trades:",((x.closed==1)&(x.volume_shares>0)&x.rows.isna()).sum(),"; trades but volume==0:",((x.volume_shares==0)&x.rows.notna()).sum())
for nm,col in [('shares_rows/2',c.shares2/2),('usd_rows/2',c.usd2/2)]:
    r=(col/c.volume_shares); print(nm,"ratio to volume_shares quantiles:",r.quantile([.05,.25,.5,.75,.95]).round(3).to_dict(), " total ratio",round(col.sum()/c.volume_shares.sum(),4))
x['shares_tr']=x.shares2/2; x['usd_tr']=x.usd2/2
x[['market_id','event_id','family','rank','label','volume_shares','rows','shares_tr','usd_tr','tx','wallets']].to_csv(T+r"\market_trade_volume.csv",index=False)
z=x[x.volume_shares==0].groupby('event_id').agg(fam=('family','first'),title=('event_title','first'),shares=('shares_tr','sum'),usd=('usd_tr','sum'),tx=('tx','sum'))
print("recovered volume for 'zero-volume' markets by event:\n",z[z.shares>0].round(0).to_string())
