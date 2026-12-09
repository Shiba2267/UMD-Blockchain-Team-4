from p09_common import *
import pickle, sys, json, time
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb"))
cl=pd.read_csv(OUT/"music_events_classified.csv",dtype={"id":str})
openids=set(cl[(cl.fam.notna())&(cl.closed!=True)].id)
E=[e for e in ev if e["id"] in openids]
m0=[m for m in E[1]["markets"] if float(m.get("volume") or 0)>0][0]
yes,no=json.loads(m0["clobTokenIds"]); cid=m0["conditionId"]
print("probe market",m0["question"],cid)
tests={
 "book":(f"{CLOB}/book",{"token_id":yes}),
 "midpoint":(f"{CLOB}/midpoint",{"token_id":yes}),
 "spread":(f"{CLOB}/spread",{"token_id":yes}),
 "price_buy":(f"{CLOB}/price",{"token_id":yes,"side":"buy"}),
 "price_sell":(f"{CLOB}/price",{"token_id":yes,"side":"sell"}),
 "tick_size":(f"{CLOB}/tick-size",{"token_id":yes}),
 "neg_risk":(f"{CLOB}/neg-risk",{"token_id":yes}),
 "fee_rate":(f"{CLOB}/fee-rate",{"token_id":yes}),
 "last_trade_price":(f"{CLOB}/last-trade-price",{"token_id":yes}),
 "clob_market":(f"{CLOB}/markets/{cid}",None),
 "clob_time":(f"{CLOB}/time",None),
 "live_activity":(f"{CLOB}/live-activity/events/{cid}",None),
 "book_history_guess1":(f"{CLOB}/book-history",{"token_id":yes}),
 "book_history_guess2":(f"{CLOB}/orderbook-history",{"market":yes}),
 "spreads_history_guess":(f"{CLOB}/spreads-history",{"market":yes}),
 "clob_trades_noauth":(f"{CLOB}/trades",{"market":cid}),
 "data_trades_market":(f"{DATA}/trades",{"market":cid,"limit":5}),
 "data_trades_market_takeronly_false":(f"{DATA}/trades",{"market":cid,"limit":5,"takerOnly":"false"}),
 "data_v2_trades_market":(f"{DATA}/v2/trades",{"condition_id":cid,"limit":5}),
 "data_holders":(f"{DATA}/holders",{"market":cid,"limit":5}),
 "data_oi":(f"{DATA}/oi",{"market":cid}),
 "data_live_volume":(f"{DATA}/live-volume",{"id":E[1]["id"]}),
 "gamma_market":(f"{GAMMA}/markets/{m0['id']}",None),
}
res={}
for k,(u,p) in tests.items():
    sc,j,dt,r=get(u,p)
    txt=json.dumps(j)[:700] if j is not None else r.text[:200]
    hdr={h:v for h,v in r.headers.items() if "rate" in h.lower() or h.lower() in ("cf-cache-status","cache-control")}
    print(f"\n[{k}] {sc} {dt:.2f}s {hdr}\n {txt}")
    res[k]={"url":r.url,"status":sc,"sample":j if (j is None or len(json.dumps(j))<20000) else txt}
save("endpoint_probe_results.json",res)
# full book snapshot of all open song markets (POST /books in batches)
rows=[];raw=[]
toks=[]
for e in E:
    for m in e["markets"]:
        if not m.get("clobTokenIds"): continue
        y,n=json.loads(m["clobTokenIds"]); toks.append((e["id"],e["title"],m["id"],m.get("groupItemTitle"),y,n,m.get("bestBid"),m.get("bestAsk"),float(m.get("volume") or 0),m.get("negRiskOther"),m.get("active"),m.get("acceptingOrders")))
print("\nopen events",len(E),"markets",len(toks))
t=time.time()
for i in range(0,len(toks),50):
    body=[{"token_id":x[4]} for x in toks[i:i+50]]
    time.sleep(0.3); r=S.post(f"{CLOB}/books",json=body,timeout=60); NREQ[0]+=1
    print("POST /books",r.status_code,len(r.text))
    raw+=r.json() if r.status_code==200 else []
print("books fetched",len(raw),"in",round(time.time()-t,1),"s")
bk={b["asset_id"]:b for b in raw}
for x in toks:
    b=bk.get(x[4])
    if not b: rows.append(dict(event=x[1],label=x[3],vol=x[8],has_book=False,active=x[10],accepting=x[11])); continue
    bids=sorted([(float(o["price"]),float(o["size"])) for o in b["bids"]],reverse=True); asks=sorted([(float(o["price"]),float(o["size"])) for o in b["asks"]])
    bb=bids[0][0] if bids else np.nan; ba=asks[0][0] if asks else np.nan
    def cost(side,usd):  # avg px to spend usd
        rem=usd; sh=0
        for p,s in side:
            take=min(s,rem/p) if p>0 else 0; sh+=take; rem-=take*p
            if rem<=1e-9: break
        return (usd-rem)/sh if sh>0 and rem<=1e-6 else np.nan
    rows.append(dict(event_id=x[0],event=x[1],label=x[3],vol=x[8],other=x[9],has_book=True,bid=bb,ask=ba,spread=ba-bb,mid=(ba+bb)/2,
        bid_sz=bids[0][1] if bids else 0,ask_sz=asks[0][1] if asks else 0,
        bid_depth_usd=sum(p*s for p,s in bids),ask_depth_sh=sum(s for p,s in asks),n_bid=len(bids),n_ask=len(asks),
        buy100=cost(asks,100),buy1000=cost(asks,1000),tick=b.get("tick_size"),min_order=b.get("min_order_size"),neg_risk=b.get("neg_risk"),book_ts=b.get("timestamp"),last_trade=b.get("last_trade_price")))
bd=pd.DataFrame(rows); bd.to_csv(OUT/"open_markets_book_snapshot.csv",index=False)
save("sample_books_raw_first5.json",raw[:5])
pd.set_option("display.width",250)
print(bd[bd.has_book&(bd.vol>0)].drop(columns=["event_id","has_book","book_ts","neg_risk"]).round(4).to_string())
print(bd.groupby("event").agg(n=("label","size"),n_book=("has_book","sum"),sum_mid=("mid","sum"),sum_ask=("ask","sum"),sum_bid=("bid","sum")).round(3).to_string())
print("requests",NREQ[0])
