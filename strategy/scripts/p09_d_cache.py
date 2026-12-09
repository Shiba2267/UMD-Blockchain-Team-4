from p09_common import *
import json, sys, glob, os, collections
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
C=ROOT/"polymarket-history/cache"
fs=sorted(glob.glob(str(C/"trades/*.json")))
print("trade files",len(fs))
t0=json.load(open(fs[0],encoding="utf-8")); print(len(t0)); print(json.dumps(t0[0])[:1500])
rows=[]
for f in fs:
    eid=os.path.basename(f)[:-5]
    for t in json.load(open(f,encoding="utf-8")):
        t["event_id_file"]=eid; rows.append(t)
df=pd.DataFrame(rows); print(df.shape); print(df.dtypes.to_string())
df.to_parquet(ROOT/"strategy/data_ext/probe_polymarket/_cache_trades_all.parquet")
mk=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype={"event_id":str,"market_id":str})
print("events in markets.csv",mk.event_id.nunique(),"with trade cache",len(set(mk.event_id)&set(df.event_id_file)))
missing=sorted(set(mk.event_id)-set(df.event_id_file)); print("no trade cache:",mk[mk.event_id.isin(missing)].drop_duplicates("event_id")[["event_id","event_title","closed"]].to_string())
print("cond in markets:",df.condition_id.isin(mk.condition_id).mean())
for c in df.columns:
    if df[c].map(lambda x: isinstance(x,(dict,list))).any(): continue
    if df[c].nunique()<12: print(c, df[c].value_counts(dropna=False).to_dict())
print("ts range",pd.to_datetime(df.timestamp.min(),unit="s"),pd.to_datetime(df.timestamp.max(),unit="s"))
print("unique wallets",df.proxy_wallet.nunique(),"unique tx",df.transaction_hash.nunique())
df["usd"]=df["size"]*df.price
print("sum usd all rows",df.usd.sum())
top=pd.read_csv(ROOT/"polymarket-history/data/top10_trades.csv"); print("top10 rows",len(top),"usd",top.usd.sum(), "share of rows",len(top)/len(df))
