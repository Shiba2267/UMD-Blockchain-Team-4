"""Recipe + working gap-fill puller (read-only public endpoints).
Usage: python p09_pull_gap.py [--all] [--fidelity 10]
  default: only events NOT already final in polymarket-history/data/markets.csv (i.e. new since 2026-11-13 + the 6 that were open)
  --all  : every weekly song event (full re-pull at chosen fidelity)
Outputs parquet into strategy/data_ext/probe_polymarket/gap_fill/ : markets, prices, trades (all rows + taker flag)."""
from p09_common import *
import sys, json, re, time, argparse
import pandas as pd, numpy as np
ap=argparse.ArgumentParser(); ap.add_argument("--all",action="store_true"); ap.add_argument("--fidelity",type=int,default=10); a=ap.parse_args()
G=OUT/"gap_fill"; G.mkdir(exist_ok=True)
def classify(e):
    t=e["title"]; m=re.match(r"Billboard Hot 100 #([12]) Song Week of",t)
    if m: return "billboard_hot100",int(m.group(1))
    m=re.match(r"#([12]) .*song.*this week\?",t)
    if m and "Spotify" in (t+(e.get("description") or "")): return ("spotify_us" if re.search(r"\bUS\b",t) else "spotify_global"),int(m.group(1))
def ts(s):
    return int(pd.to_datetime(s,utc=True,format="ISO8601").timestamp()) if s else None
t0=time.time(); events=[]
for closed in ("true","false"):
    off=0
    while True:
        sc,j,dt,r=get(f"{GAMMA}/events",{"tag_id":100,"closed":closed,"limit":50,"offset":off,"order":"id","ascending":"true"},sleep=0.1)
        if not j: break
        events+=j; off+=50
old=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype=str); final_old=set(old[old.closed=="1"].event_id)
rows=[]
for e in events:
    c=classify(e)
    if not c or (not a.all and e["id"] in final_old): continue
    for m in e["markets"]:
        y,n=json.loads(m["clobTokenIds"]); op=json.loads(m.get("outcomePrices") or "[]"); closed=bool(m.get("closed"))
        ct=m.get("closedTime"); ct=re.sub(r"\+00$","+00:00",ct.replace(" ","T")) if ct else None
        rows.append(dict(family=c[0],rank=c[1],event_id=e["id"],event_title=e["title"],event_slug=e["slug"],event_start=e.get("startDate"),event_end=e.get("endDate"),
            market_id=m["id"],condition_id=m["conditionId"],yes_token_id=y,no_token_id=n,label=m.get("groupItemTitle"),is_other=bool(m.get("negRiskOther")),
            is_placeholder=bool(re.match(r"^Song [A-Z0-9]+$",m.get("groupItemTitle") or "")),active=m.get("active"),closed=closed,
            won=(float(op[0])>0.5) if closed and op else None,start_ts=ts(m.get("startDate")),close_ts=ts(ct) if closed else None,
            volume_shares=float(m["volume"]) if m.get("volume") is not None else np.nan,fees_enabled=bool(m.get("feesEnabled")),fee_rate=(m.get("feeSchedule") or {}).get("rate"),
            tick=m.get("orderPriceMinTickSize"),min_size=m.get("orderMinSize"),description=e.get("description")))
M=pd.DataFrame(rows); M.to_parquet(G/"markets.parquet"); n_disc=NREQ[0]
print("events",M.event_id.nunique(),"markets",len(M),"tradable (non-placeholder, non-Other)",(~M.is_placeholder&~M.is_other).sum(),"discover requests",n_disc,f"{time.time()-t0:.0f}s")
# prices: every market that was ever activated (active or closed with a named label); 14-day max window per request
now=int(time.time()); P=[]; t1=time.time(); n0=NREQ[0]
for r_ in M[~M.is_placeholder&~M.is_other].itertuples():
    s=r_.start_ts; e_=int(r_.close_ts) if r_.close_ts and not np.isnan(r_.close_ts) else now
    while s and s<e_:
        e2=min(s+14*86400,e_); sc,j,dt,r=get(f"{CLOB}/prices-history",{"market":r_.yes_token_id,"startTs":s,"endTs":e2,"fidelity":a.fidelity},sleep=0.05)
        if sc==200: P+=[(r_.market_id,p["t"],p["p"]) for p in j["history"]]
        else: print("price err",r_.market_id,sc,r.text[:80])
        s=e2
Pd=pd.DataFrame(P,columns=["market_id","ts","yes_mid"]).drop_duplicates(["market_id","ts"]); Pd.to_parquet(G/f"prices_fid{a.fidelity}.parquet")
print("price rows",len(Pd),"markets",Pd.market_id.nunique(),"requests",NREQ[0]-n0,f"{time.time()-t1:.0f}s")
# trades: both shapes; taker_only=true rows identify the aggressor row
t2=time.time(); n0=NREQ[0]; TR=[]
for eid in M.event_id.unique():
    for tko in ("true","false"):
        cur=None
        while True:
            p={"event_id":eid,"limit":1000,"taker_only":tko}
            if cur: p["cursor"]=cur
            sc,j,dt,r=get(f"{DATA}/v2/trades",p,sleep=0.05)
            if sc!=200: print("trade err",eid,sc,r.text[:100]); break
            for t in j["data"]: t["taker_only_query"]=tko; t["event_id"]=eid
            TR+=j["data"]
            if not j["pagination"].get("has_more"): break
            cur=j["pagination"]["next_cursor"]
T=pd.DataFrame(TR).drop(columns=["icon","bio","profile_image","profile_image_optimized","title","slug"],errors="ignore")
k=["transaction_hash","proxy_wallet","token_id","side","size","price"]
tk=T[T.taker_only_query=="true"][k].drop_duplicates().assign(is_taker=True)
A=T[T.taker_only_query=="false"].merge(tk,on=k,how="left"); A["is_taker"]=A.is_taker.fillna(False).astype(bool); A=A.drop(columns=["taker_only_query"])
A.to_parquet(G/"trades_all_rows.parquet")
print("trade rows (maker+taker)",len(A),"taker rows",int(A.is_taker.sum()),"tx",A.transaction_hash.nunique(),"requests",NREQ[0]-n0,f"{time.time()-t2:.0f}s")
print("ts range",pd.to_datetime(A.timestamp.min(),unit="s"),pd.to_datetime(A.timestamp.max(),unit="s"),"| total requests",NREQ[0],f"total {time.time()-t0:.0f}s")
