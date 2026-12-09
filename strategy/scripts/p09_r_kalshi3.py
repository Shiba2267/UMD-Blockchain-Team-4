from p09_common import *
import sys, json
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
K="https://api.elections.kalshi.com/trade-api/v2"
def f(x):
    try: return float(x)
    except: return 0.0
rows=[]
for tk in ["KXTOPSONG","KXBILLBOARDRUNNERUPSONG","KXTOPALBUM","KXSPOTIFYW","KXSPOTIFYD","KXSPOTIFY2D","KXSPOTIFYGLOBALD","KXHOT100","KXGLOBAL200","KXYOUTUBEW","KXSPOTIFYARTISTW","KXRANKLISTSONGTOP10","KXBBSINGLE","KXSPOTIFYALBUMW"]:
    evs=[];cur=None;n=0
    while True:
        p={"series_ticker":tk,"limit":200,"with_nested_markets":"true"}
        if cur: p["cursor"]=cur
        sc,j,dt,r=get(f"{K}/events",p); n+=1
        if sc!=200: print(tk,"err",sc,r.text[:100]); break
        evs+=j["events"]; cur=j.get("cursor")
        if not cur or n>10: break
    ms=[m for e in evs for m in (e.get("markets") or [])]
    cl=sorted([m.get("close_time") or "" for m in ms])
    st=pd.Series([m.get("status") for m in ms]).value_counts().to_dict() if ms else {}
    vols=pd.Series([sum(f(m.get("volume_fp",m.get("volume"))) for m in (e.get("markets") or [])) for e in evs])
    rows.append(dict(series=tk,events=len(evs),markets=len(ms),first_close=cl[0][:10] if cl else "",last_close=cl[-1][:10] if cl else "",status=st,vol_total=round(vols.sum()),vol_median_event=round(vols.median()) if len(vols) else 0,vol_last5=[round(v) for v in vols.tail(5)] ))
    if tk=="KXTOPSONG" and evs:
        e=sorted([e for e in evs if e.get("markets")],key=lambda e:max((m.get("close_time") or "") for m in e["markets"]))[-1]; save("kalshi_sample_event_KXTOPSONG_latest.json",e); m=e["markets"][0]
        print("KXTOPSONG rules:",(m.get("rules_primary") or "")[:600],"|",(m.get("rules_secondary") or "")[:300])
        sc,j,dt,r=get(f"{K}/series/{tk}"); s=(j or {}).get("series",{}); print(" series fee:",s.get("fee_type"),s.get("fee_multiplier"),"sources:",s.get("settlement_sources"))
        # candlesticks availability for an old settled market
        old=sorted(ms,key=lambda m:m.get("close_time") or "")[0]
        import time; ot=int(pd.to_datetime(old["open_time"]).timestamp()); ct=int(pd.to_datetime(old["close_time"]).timestamp())
        sc,j,dt,r=get(f"{K}/series/{tk}/markets/{old['ticker']}/candlesticks",{"start_ts":ot,"end_ts":min(ct,ot+4*86400),"period_interval":1}); c=(j or {}).get("candlesticks",[])
        print(" old market",old["ticker"],old["close_time"],"1-min candlesticks:",sc,len(c),(json.dumps(c[0])[:400] if c else r.text[:200]))
        sc,j,dt,r=get(f"{K}/historical/markets/{old['ticker']}/candlesticks",{"start_ts":ot,"end_ts":min(ct,ot+4*86400),"period_interval":60}); print(" historical candlesticks:",sc,r.text[:300])
d=pd.DataFrame(rows); d.to_csv(OUT/"kalshi_chart_series_summary.csv",index=False); print(d.to_string())
