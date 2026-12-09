from p09_common import *
import sys, json, pickle
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
T=pd.read_parquet(OUT/"_cache_trades_all.parquet")
mk=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype={"event_id":str,"market_id":str})
t=T.groupby("condition_id").agg(rows=("size","size"),sh=("size","sum")).reset_index()
j=mk.merge(t,on="condition_id",how="left")
z=j[(j.volume_shares==0)&(j.rows>0)]
print("markets with volume_shares==0 but trades in tape:",len(z),"events:",z.event_title.unique())
print(z[["event_title","label","won","volume_shares","rows","sh","open_time_utc","close_time_utc"]].head(20).to_string())
pr=pd.concat([pd.read_csv(ROOT/f"polymarket-history/data/prices_{f}.csv",usecols=["market_id"],dtype={"market_id":str}) for f in ["spotify_global","spotify_us","billboard_hot100"]]).market_id.value_counts()
print("price rows for those:",z.market_id.map(pr).describe().to_dict())
print("vol>0 but no trades:",((j.volume_shares>0)&j.rows.isna()&(j.closed==1)).sum())
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb"))
for e in ev:
    if e["id"]==z.event_id.iloc[0]:
        print("event vol",e.get("volume"),"closed",e.get("closed"))
        for m in e["markets"][:3]: print({k:m.get(k) for k in ("id","groupItemTitle","volume","volumeNum","volumeClob","volume1yr","closed","closedTime","umaResolutionStatus","negRiskOther")})
# how many placeholder rows per README claim
print("volume_shares==0 rows:",(mk.volume_shares==0).sum(),"| price-history-less rows:",(~mk.market_id.isin(pr.index)).sum(),"| vol==0 but has prices:",((mk.volume_shares==0)&mk.market_id.isin(pr.index)).sum())
