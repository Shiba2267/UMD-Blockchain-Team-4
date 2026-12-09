from p09_common import *
import sys, json
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
T=pd.read_parquet(OUT/"_cache_trades_all.parquet")
mk=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype={"event_id":str,"market_id":str})
T=T.merge(mk[["condition_id","market_id","family","rank","event_id","week_end_date","label","won","volume_shares","close_time_utc","open_time_utc"]],on="condition_id")
T["usd"]=T["size"]*T.price
T["yes_px"]=np.where(T.outcome=="Yes",T.price,1-T.price)
# identify taker row: per tx, the row whose size ~ sum of others? heuristic: taker = wallet whose row count==1 and size is max in tx
g=T.groupby("transaction_hash")
T["n_tx"]=g["size"].transform("size"); T["max_sz"]=g["size"].transform("max")
print("rows",len(T),"tx",T.transaction_hash.nunique(),"rows/tx dist",T.drop_duplicates("transaction_hash").n_tx.clip(upper=6).value_counts().sort_index().to_dict())
# gamma volume units check
v=T.groupby("market_id").agg(sum_sz=("size","sum"),sum_usd=("usd","sum"),n=("size","size")).join(mk.set_index("market_id").volume_shares)
v=v[v.volume_shares>0]
print("median ratio all-rows shares / gamma volume:",(v.sum_sz/v.volume_shares).median().round(3)," all-rows usd/gamma volume:",(v.sum_usd/v.volume_shares).median().round(3))
print("totals: gamma volume",mk[mk.closed==1].volume_shares.sum().round(0),"tape shares(all rows)",T["size"].sum().round(0),"tape usd(all rows)",T.usd.sum().round(0))
# approximate taker rows: 2-row tx -> can't tell from tape alone. Use live sample to learn
A=pd.read_parquet(OUT/"sample_trades_event_1434538_all_rows.parquet");B=pd.read_parquet(OUT/"sample_trades_event_1434538_taker_only.parquet")
A["k"]=A.transaction_hash+A.proxy_wallet+A.token_id; B["k"]=B.transaction_hash+B.proxy_wallet+B.token_id
A["is_taker"]=A.k.isin(B.k)
A["mx"]=A.groupby("transaction_hash")["size"].transform("max"); A["first"]=A.groupby("transaction_hash").cumcount()==0
print("sample: taker row is first row in tx:",A[A.is_taker]["first"].mean().round(3)," taker row has max size:",(A[A.is_taker]["size"]>=A[A.is_taker].mx-1e-6).mean().round(3)," n taker rows",A.is_taker.sum(),"of tx",A.transaction_hash.nunique())
A["usd"]=A["size"]*A.price
print("sample event: taker shares",B["size"].sum().round(1)," all-rows shares",A["size"].sum().round(1)," gamma event volume 64612.95; taker usd",(B["size"]*B.price).sum().round(1))
print("sample taker side/outcome:",B.groupby(["side","outcome"]).size().to_dict())
# apply heuristic to cache: taker = max size row in tx (ties -> first)
T["ord"]=np.arange(len(T))
tk=T.sort_values(["transaction_hash","size","ord"],ascending=[True,False,True]).drop_duplicates("transaction_hash")
print("heuristic taker rows",len(tk),"usd",tk.usd.sum().round(0),"shares",tk["size"].sum().round(0), "ratio shares/gamma vol",(tk["size"].sum()/mk[mk.closed==1].volume_shares.sum()).round(3))
tk.to_parquet(OUT/"_cache_trades_taker_heuristic.parquet")
ev=tk.groupby(["family","rank","event_id"]).agg(usd=("usd","sum"),n=("usd","size"),wallets=("proxy_wallet","nunique")).reset_index()
print(ev.groupby(["family","rank"]).agg(events=("usd","size"),usd_total=("usd","sum"),usd_med=("usd","median"),usd_p10=("usd",lambda s:s.quantile(.1)),usd_max=("usd","max"),fills_med=("n","median"),takers_med=("wallets","median")).round(0).to_string())
print("taker fill usd quantiles:",tk.usd.quantile([.1,.25,.5,.75,.9,.99]).round(2).to_dict())
print("taker side/outcome:",(tk.groupby(["side","outcome"]).usd.sum()/tk.usd.sum()).round(3).to_dict())
# price bucket distribution of taker USD
tk["pb"]=pd.cut(tk.yes_px,[0,.02,.05,.2,.8,.95,.98,1.0001],include_lowest=True)
print("taker usd share by yes-price bucket:",(tk.groupby("pb",observed=True).usd.sum()/tk.usd.sum()).round(3).to_dict())
# timing relative to close
tk["close_ts"]=pd.to_datetime(tk.close_time_utc).astype("int64")//10**9
tk["h_to_close"]=(tk.close_ts-tk.timestamp)/3600
tk["hb"]=pd.cut(tk.h_to_close,[-1e9,0,6,24,48,96,168,1e9])
print("taker usd share by hours-before-market-close:",(tk.groupby("hb",observed=True).usd.sum()/tk.usd.sum()).round(3).to_dict())
# ---- price series semantics
import glob,os
res=[]
P=ROOT/"polymarket-history/cache/prices"
big=tk.groupby("market_id").size().sort_values(ascending=False).head(60).index
first_pts=[]
for mid in big:
    h=json.load(open(P/f"{mid}.json")); 
    if not h: continue
    hp=pd.DataFrame(h,columns=["t","p"]).sort_values("t")
    tr=T[T.market_id==mid].sort_values("timestamp")[["timestamp","yes_px"]].rename(columns={"timestamp":"t"})
    m=pd.merge_asof(hp,tr,on="t",direction="backward")
    m=m.dropna()
    res.append(dict(mid=mid,n=len(m),eq_last_trade=(abs(m.p-m.yes_px)<1e-9).mean(),mad=abs(m.p-m.yes_px).mean(),half_tick_frac=((m.p*1000)%1!=0).mean()))
R=pd.DataFrame(res); print("price point vs last trade before it (60 most-traded markets): share exactly equal median",R.eq_last_trade.median().round(3)," mean abs diff",R.mad.mean().round(4)," share of points with sub-0.001 precision (mid-like) median",R.half_tick_frac.median().round(3))
# first price point of each market & 0.5 artefact
pr=pd.concat([pd.read_csv(ROOT/f"polymarket-history/data/prices_{f}.csv",usecols=["ts","market_id","yes_price"],dtype={"market_id":str}).assign(family=f) for f in ["spotify_global","spotify_us","billboard_hot100"]])
print("price rows",len(pr),"markets",pr.market_id.nunique(), "ts range",pd.to_datetime(pr.ts.min(),unit="s"),pd.to_datetime(pr.ts.max(),unit="s"))
pr=pr.sort_values(["market_id","ts"]); f=pr.groupby("market_id").head(1)
print("first price point ==0.5:",(f.yes_price==0.5).mean().round(3)," all points ==0.5:",(pr.yes_price==0.5).mean().round(4))
pr["i"]=pr.groupby("market_id").cumcount()
print("share ==0.5 by point index 0,1,2,5,20,100:",{i:round((pr[pr.i==i].yes_price==0.5).mean(),3) for i in (0,1,2,5,20,100)})
# sum of yes prices per event over time
pm=pr.merge(mk[["market_id","event_id","family","rank"]],on="market_id")
pm["tb"]=pm.ts//600*600
s=pm.groupby(["event_id","tb"]).yes_price.agg(["sum","size"]).reset_index()
print("sum of Yes price across songs per event-10min: quantiles",s["sum"].quantile([.01,.05,.25,.5,.75,.95,.99]).round(3).to_dict())
# first trade time vs first price time; staleness
ft=T.groupby("market_id").timestamp.min(); fp=pr.groupby("market_id").ts.min()
d=((ft-fp)/3600).dropna(); print("first trade minus first price point (h): quantiles",d.quantile([.1,.5,.9]).round(1).to_dict())
tm=T.groupby("market_id").timestamp.agg(lambda s: np.median(np.diff(np.sort(s.unique()))) if s.nunique()>2 else np.nan)
print("median inter-trade gap per market (min): quantiles",(tm/60).quantile([.1,.5,.9]).round(1).to_dict())
# no-price markets with volume
print("markets vol>0 without price rows:",(~mk[mk.volume_shares>0].market_id.isin(pr.market_id)).sum(),"of",(mk.volume_shares>0).sum())
