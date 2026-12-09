from p09_common import *
import sys, json, time
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
T=pd.read_parquet(OUT/"_cache_trades_all.parquet")
mk=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype={"event_id":str,"market_id":str})
T=T.merge(mk[["condition_id","market_id","family","rank","event_id","week_end_date","won","volume_shares","close_time_utc"]],on="condition_id")
T["usd"]=T["size"]*T.price; T["yes_px"]=np.where(T.outcome=="Yes",T.price,1-T.price)
v=T.groupby("market_id").agg(sum_sz=("size","sum"),sum_usd=("usd","sum")).join(mk.set_index("market_id")[["volume_shares","week_end_date","family"]])
v["r"]=v.sum_sz/2/v.volume_shares; v["mon"]=v.week_end_date.str[:7]
print("taker shares(=allrows/2) / gamma volume by month: median, and aggregate")
print(v.groupby("mon").agg(med=("r","median"),agg_sh=("sum_sz",lambda s:s.sum()/2),gamma=("volume_shares","sum")).assign(ratio=lambda d:d.agg_sh/d.gamma).round(3).to_string())
print("markets with ratio>1.05:",(v.r>1.05).sum(),"of",len(v)); print(v[v.r>1.05].sort_values("sum_sz",ascending=False).head(6).round(2).to_string())
# taker = first row per tx in file order vs max-size
T["ord"]=np.arange(len(T)); first=T.drop_duplicates("transaction_hash")
mx=T.sort_values(["transaction_hash","size","ord"],ascending=[True,False,True]).drop_duplicates("transaction_hash")
print("first-row==max-size row:",(first.set_index("transaction_hash").ord.sort_index()==mx.set_index("transaction_hash").ord.sort_index()).mean().round(4))
T["rest"]=T.groupby("transaction_hash")["size"].transform("sum")-T["size"]
mx2=mx.merge(T[["ord","rest"]],on="ord"); print("max row size == sum of other rows (within 1%):",(abs(mx2["size"]-mx2.rest)<=0.01*mx2["size"]+0.01).mean().round(4))
tk=mx.copy()
close=pd.to_datetime(tk.close_time_utc,utc=True); tk["h_to_close"]=(close-pd.to_datetime(tk.timestamp,unit="s",utc=True)).dt.total_seconds()/3600
tk["hb"]=pd.cut(tk.h_to_close,[-1e9,0,6,24,48,96,168,1e9])
print("taker usd share by hours before market closedTime:",(tk.groupby("hb",observed=True).usd.sum()/tk.usd.sum()).round(3).to_dict())
# usd per event by month (liquidity trend), rank1 only
e=tk.groupby(["family","rank","event_id","week_end_date"]).usd.sum().reset_index(); e["q"]=pd.PeriodIndex(pd.to_datetime(e.week_end_date),freq="Q").astype(str)
print(e[e["rank"]==1].pivot_table(index="q",columns="family",values="usd",aggfunc="median").round(0).to_string())
# effective half-spread proxy: for taker BUY Yes vs taker SELL Yes (or BUY No) within 10 minutes in same market
tk["dir"]=np.where(((tk.side=="BUY")&(tk.outcome=="Yes"))|((tk.side=="SELL")&(tk.outcome=="No")),1,-1)
tk=tk.sort_values(["market_id","timestamp"])
prev=tk.groupby("market_id")[["yes_px","dir","timestamp"]].shift(1)
x=tk.assign(ppx=prev.yes_px,pdir=prev.dir,pts=prev.timestamp)
x=x[(x.dir!=x.pdir)&((x.timestamp-x.pts)<=600)&x.ppx.notna()]
x["bounce"]=(x.yes_px-x.ppx)*x.dir
x["mid"]=(x.yes_px+x.ppx)/2; x["mb"]=pd.cut(x.mid,[0,.02,.05,.2,.8,.95,.98,1])
print("buy/sell bounce within 10min (proxy for quoted spread crossed), by mid bucket: n, median, mean, p75")
print(x.groupby("mb",observed=True).bounce.agg(["size","median","mean",lambda s:s.quantile(.75)]).round(4).to_string())
# live check: what is prices-history 'p'?
import pickle
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb")); E={e["id"]:e for e in ev}
now=int(time.time()); out=[]
for eid in ("1469995","1469999"):
    for m in sorted(E[eid]["markets"],key=lambda m:-float(m.get("volume") or 0))[:5]:
        y=json.loads(m["clobTokenIds"])[0]
        _,h,_,_=get(f"{CLOB}/prices-history",{"market":y,"startTs":now-1800,"endTs":now,"fidelity":1})
        _,b,_,_=get(f"{CLOB}/book",{"token_id":y})
        bb=max([float(o["price"]) for o in b["bids"]],default=np.nan); ba=min([float(o["price"]) for o in b["asks"]],default=np.nan)
        hp=h["history"][-1] if h.get("history") else {}
        out.append(dict(label=m["groupItemTitle"][:28],hist_last=hp.get("p"),age_s=int(b["timestamp"])//1000-hp.get("t",0),bid=bb,ask=ba,mid=(bb+ba)/2,last_trade=b.get("last_trade_price")))
print(pd.DataFrame(out).to_string())
