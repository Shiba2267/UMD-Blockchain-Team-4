from p09_common import *
import sys
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
mk=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype={"event_id":str,"market_id":str})
pr=pd.concat([pd.read_csv(ROOT/f"polymarket-history/data/prices_{f}.csv",usecols=["ts","market_id","yes_price"],dtype={"market_id":str}) for f in ["spotify_global","spotify_us","billboard_hot100"]])
w=mk[(mk.won==1)].copy(); w["close_ts"]=pd.to_datetime(w.close_time_utc,utc=True).map(lambda x:x.timestamp())
p=pr.merge(w[["market_id","family","rank","close_ts","event_id"]],on="market_id").sort_values(["market_id","ts"])
def lock(g,thr):
    below=g[g.yes_price<thr]
    t=below.ts.max() if len(below) else g.ts.min()
    return (g.close_ts.iloc[0]-t)/3600
for thr in (0.9,0.98):
    L=p.groupby(["family","market_id"]).apply(lambda g:lock(g,thr),include_groups=False).rename("h").reset_index()
    print(f"winner: hours between LAST time mid<{thr} and market closedTime:"); print(L.groupby("family").h.describe(percentiles=[.1,.25,.5,.75,.9]).round(1).to_string())
# last price point vs close: do series run up to close?
last=p.groupby("market_id").agg(lt=("ts","max"),cc=("close_ts","first")); print("close - last price point (min) median:",((last["cc"]-last["lt"])/60).median().round(1))
# winner mid at fixed horizons before close
for h in (168,96,48,24,6,1):
    x=p[p.ts<=p.close_ts-h*3600].groupby("market_id").tail(1).merge(w[["market_id"]],on="market_id")
    print(f"winner mid {h}h before close: n={len(x)} median={x.yes_price.median():.3f} share<0.5={(x.yes_price<0.5).mean():.3f} share<0.9={(x.yes_price<0.9).mean():.3f}")
# gap-fill summary
G=OUT/"gap_fill"; M=pd.read_parquet(G/"markets.parquet"); T=pd.read_parquet(G/"trades_all_rows.parquet")
T["usd"]=T["size"]*T.price
s=M[M.closed&(M.won==True)][["family","rank","event_title","label","is_other"]]
u=T[T.is_taker].groupby("event_id").usd.sum().rename("taker_usd").round(0)
ev=M.drop_duplicates("event_id")[["event_id","family","rank","event_title","event_end","closed"]].merge(u,on="event_id",how="left").merge(s[["event_title","label"]].rename(columns={"label":"winner"}),on="event_title",how="left")
print(ev.sort_values(["event_end","family","rank"]).to_string())
