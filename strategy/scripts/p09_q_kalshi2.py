from p09_common import *
import sys, json, re
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250); pd.set_option("display.max_colwidth",60)
K="https://api.elections.kalshi.com/trade-api/v2"
# open events across exchange, filter music by series ticker/title: paginate /events?status=open with_nested_markets
evs=[];cur=None;n=0
while True:
    p={"status":"open","limit":200,"with_nested_markets":"true"}
    if cur: p["cursor"]=cur
    sc,j,dt,r=get(f"{K}/events",p,sleep=0.15); n+=1
    if sc!=200: print("err",sc,r.text[:200]); break
    evs+=j["events"]; cur=j.get("cursor")
    if not cur or n>=120: break
print("open events pulled",len(evs),"pages",n,"more?",bool(cur))
kw=r"spotify|billboard|hot 100|\bsong\b|album|apple music|streams|top artist|music"
rows=[]
for e in evs:
    txt=e.get("title","")+" "+e.get("sub_title","")+" "+e.get("series_ticker","")
    if re.search(kw,txt,re.I) or e.get("category")=="Music":
        ms=e.get("markets") or []
        def f(x):
            try: return float(x)
            except: return 0.0
        rows.append(dict(series=e.get("series_ticker"),event=e.get("event_ticker"),title=e.get("title"),sub=e.get("sub_title"),cat=e.get("category"),n_mk=len(ms),
            volume=sum(f(m.get("volume_fp",m.get("volume"))) for m in ms),oi=sum(f(m.get("open_interest_fp",m.get("open_interest"))) for m in ms),close=min([m.get("close_time") or "" for m in ms],default="")))
d=pd.DataFrame(rows); print("music-like open events:",len(d))
if len(d):
    d.to_csv(OUT/"kalshi_open_music_events.csv",index=False)
    g=d.groupby("series").agg(n=("event","size"),vol=("volume","sum"),oi=("oi","sum"),title=("title","first"),next_close=("close","min")).sort_values("vol",ascending=False)
    print(g.head(45).to_string())
    top=d[d.title.str.contains(r"spotify|billboard|song",case=False)].sort_values("volume",ascending=False).head(3)
    for _,r_ in top.iterrows():
        e=[x for x in evs if x["event_ticker"]==r_.event][0]; save(f"kalshi_sample_event_{r_.event}.json",e)
        m=e["markets"][0]; print("\nSAMPLE",r_.event,r_.title,"| rules:",(m.get("rules_primary") or "")[:500]); print("  fee fields:",{k:m.get(k) for k in m if "fee" in k or "tick" in k or "price_level" in k}); print("  mkts:",[(x.get("yes_sub_title"),x.get("yes_bid_dollars"),x.get("yes_ask_dollars"),x.get("volume_fp")) for x in e["markets"][:8]])
print("requests",NREQ[0])
