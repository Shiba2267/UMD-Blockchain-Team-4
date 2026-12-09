from p09_common import *
import sys, json, re
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250); pd.set_option("display.max_colwidth",70)
K="https://api.elections.kalshi.com/trade-api/v2"
sc,j,dt,r=get(f"{K}/series",{"include_volume":"true"}); print("series list",sc,len(r.content),"bytes",f"{dt:.1f}s")
if sc!=200: print(r.text[:300]); sys.exit()
s=pd.DataFrame(j["series"]); print("n series",len(s),"cols",list(s.columns)[:14]); print(s.category.value_counts().head(12).to_dict())
kw=r"spotify|billboard|hot 100|song|album|apple music|music|streams|grammy|listeners|youtube"
m=s[s.title.str.contains(kw,case=False,na=False)|s.ticker.str.contains("SPOTIFY|BILLBOARD|SONG|ALBUM|MUSIC",na=False)].copy()
print("music-like series:",len(m)); 
cols=[c for c in ["ticker","title","frequency","category","volume"] if c in m.columns]
m[cols].to_csv(OUT/"kalshi_music_series.csv",index=False)
core=m[m.title.str.contains(r"spotify|billboard|hot 100|apple music|song|album|streams",case=False,na=False)]
print(core[cols].sort_values(cols[-1],ascending=False).head(60).to_string())
# open events / markets for the top weekly song series
out={}
for tk in core[core.title.str.contains(r"song|hot 100",case=False)].sort_values(cols[-1],ascending=False).ticker.head(8):
    sc,j,dt,r=get(f"{K}/events",{"series_ticker":tk,"limit":200,"status":"open"}); eo=(j or {}).get("events",[])
    sc2,j2,dt,r2=get(f"{K}/events",{"series_ticker":tk,"limit":200,"status":"settled"}); es=(j2 or {}).get("events",[])
    print(tk,"open events",len(eo),[e["title"][:50] for e in eo[:3]],"| settled events(first page)",len(es),"cursor",bool((j2 or {}).get("cursor")), "earliest strike/date:",sorted([e.get("strike_date") or e.get("event_ticker") for e in es])[:1])
    out[tk]={"open":eo[:3],"settled_n_first_page":len(es)}
    if eo:
        et=eo[0]["event_ticker"]; sc,j,dt,r=get(f"{K}/markets",{"event_ticker":et,"limit":100}); ms=(j or {}).get("markets",[])
        print("   markets",len(ms),[(x.get("yes_sub_title") or x.get("subtitle") or x["ticker"],x.get("yes_bid_dollars",x.get("yes_bid")),x.get("yes_ask_dollars",x.get("yes_ask")),x.get("volume_fp",x.get("volume"))) for x in ms[:6]])
        if ms:
            out[tk]["sample_market"]=ms[0]
            sc,j,dt,r=get(f"{K}/markets/{ms[0]['ticker']}/orderbook"); print("   orderbook",sc,r.text[:200])
            sc,j,dt,r=get(f"{K}/markets/trades",{"ticker":ms[0]['ticker'],"limit":5}); print("   trades",sc,r.text[:300])
save("kalshi_probe.json",out)
print("requests",NREQ[0])
