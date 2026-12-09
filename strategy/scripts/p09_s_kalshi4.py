from p09_common import *
import sys, json, re
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
K="https://api.elections.kalshi.com/trade-api/v2"
MON={m:i+1 for i,m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
def d(t):
    m=re.search(r"-(\d\d)([A-Z]{3})(\d\d)",t); return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{m.group(3)}" if m and m.group(2) in MON else t
out={}
for tk in ["KXSPOTIFYW","KXSPOTIFYD","KXSPOTIFYGLOBALD","KXTOPSONG","KXBILLBOARDRUNNERUPSONG","KXTOPALBUM","KXHOT100","KXSPOTIFY2D"]:
    evs=[];cur=None;n=0
    while True:
        p={"series_ticker":tk,"limit":200}
        if cur: p["cursor"]=cur
        sc,j,dt,r=get(f"{K}/events",p); n+=1; evs+=j["events"]; cur=j.get("cursor")
        if not cur or n>10: break
    ds=sorted(d(e["event_ticker"]) for e in evs)
    print(tk,len(evs),"first",ds[:1],"last",ds[-2:],"| title ex:",evs[-1]["title"][:70])
    out[tk]={"n":len(evs),"first":ds[0],"last":ds[-1]}
    # historical markets for one old event
    old=sorted(evs,key=lambda e:d(e["event_ticker"]))[len(evs)//2]
    sc,j,dt,r=get(f"{K}/historical/markets",{"event_ticker":old["event_ticker"],"limit":100}); ms=(j or {}).get("markets",[])
    def f(x):
        try: return float(x)
        except: return 0.0
    print("   historical/markets for",old["event_ticker"],sc,len(ms),"vol",round(sum(f(m.get("volume_fp",m.get("volume"))) for m in ms)),"result ex",[(m.get("yes_sub_title"),m.get("result")) for m in ms[:3]], r.text[:120] if sc!=200 else "")
    if ms and tk=="KXSPOTIFYW":
        save("kalshi_sample_historical_market_KXSPOTIFYW.json",ms[0]); print("   rules:",(ms[0].get("rules_primary") or "")[:400])
        sc,j,dt,r=get(f"{K}/historical/trades",{"ticker":ms[0]["ticker"],"limit":3}); print("   historical/trades",sc,r.text[:300])
sc,j,dt,r=get(f"{K}/historical/cutoff"); print("historical cutoff:",sc,r.text[:300])
save("kalshi_chart_series_date_ranges.json",out)
