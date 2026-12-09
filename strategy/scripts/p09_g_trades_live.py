from p09_common import *
import pickle, sys, json, time
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
def get_all(url,params):
    rows=[];cur=None;n=0;t=time.time()
    while True:
        p=dict(params); 
        if cur: p["cursor"]=cur
        sc,j,dt,r=get(url,p); n+=1
        if sc!=200: print("ERR",sc,r.text[:200]); break
        rows+=j["data"]
        if not j["pagination"].get("has_more"): break
        cur=j["pagination"]["next_cursor"]
    return rows,n,time.time()-t
eid="1434538"
a,n1,t1=get_all(f"{DATA}/v2/trades",{"event_id":eid,"limit":1000,"taker_only":"false"})
b,n2,t2=get_all(f"{DATA}/v2/trades",{"event_id":eid,"limit":1000,"taker_only":"true"})
print("taker_only=false rows",len(a),"pages",n1,f"{t1:.1f}s | taker_only=true rows",len(b),"pages",n2,f"{t2:.1f}s")
A=pd.DataFrame(a);B=pd.DataFrame(b)
print("keys",list(A.columns))
A["usd"]=A["size"]*A.price;B["usd"]=B["size"]*B.price
print("usd all rows",A.usd.sum(),"usd taker rows",B.usd.sum(),"gamma event volume 64612.95")
print("tx: all",A.transaction_hash.nunique(),"taker",B.transaction_hash.nunique())
print("rows per tx (all):",A.groupby("transaction_hash").size().describe().round(2).to_dict())
print("taker rows per tx:",B.groupby("transaction_hash").size().value_counts().head(5).to_dict())
A.drop(columns=["icon","bio","profile_image","profile_image_optimized"],errors="ignore").to_parquet(OUT/f"sample_trades_event_{eid}_all_rows.parquet")
B.drop(columns=["icon","bio","profile_image","profile_image_optimized"],errors="ignore").to_parquet(OUT/f"sample_trades_event_{eid}_taker_only.parquet")
# an example multi-row tx
tx=A.groupby("transaction_hash").size().sort_values().index[-1]
print(A[A.transaction_hash==tx][["proxy_wallet","side","outcome","size","price","timestamp","title"]].assign(title=lambda d:d.title.str[6:30],proxy_wallet=lambda d:d.proxy_wallet.str[:8]).to_string())
print("is taker row in B for that tx:",B[B.transaction_hash==tx][["proxy_wallet","side","outcome","size","price"]].assign(proxy_wallet=lambda d:d.proxy_wallet.str[:8]).to_string())
# other endpoints
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb")); E={e["id"]:e for e in ev}
m=max(E[eid]["markets"],key=lambda m: float(m.get("volume") or 0)); cid=m["conditionId"]; y=json.loads(m["clobTokenIds"])[0]
res={}
for k,(u,p) in {"resolutions_event":(f"{DATA}/v2/resolutions",{"event_id":eid}),"oi":(f"{DATA}/v2/oi",{"condition":cid}),"live_volume":(f"{DATA}/v2/live-volume",{"event_id":"1469995"}),
   "holders":(f"{DATA}/v2/holders",{"condition":cid,"limit":3}),"tokens":(f"{DATA}/v2/tokens",{"condition":cid}),"status":(f"{DATA}/v2/status",None),
   "book_closed_market":(f"{CLOB}/book",{"token_id":y}),"clob_market_closed":(f"{CLOB}/markets/{cid}",None),
   "gamma_event_by_slug":(f"{GAMMA}/events",{"slug":E[eid]["slug"]}),"gamma_series":(f"{GAMMA}/series",{"slug":"top-us-spotify-song"}),
   "activity_event_conversions":(f"{DATA}/v2/activity",{"event_id":eid,"type":"CONVERSION","limit":3}),
   }.items():
    sc,j,dt,r=get(u,p); s=json.dumps(j) if j is not None else r.text
    print(f"\n[{k}] {sc} len={len(s)}\n {s[:900]}")
    res[k]={"url":r.url,"status":sc,"sample":s[:4000]}
save("endpoint_probe_results_2.json",res)
print("requests",NREQ[0])
