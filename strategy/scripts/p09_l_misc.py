from p09_common import *
import sys, json, pickle, time, importlib.util
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb")); E={e["id"]:e for e in ev}
# Other market tradability
for eid in ("1469995",):
    for m in E[eid]["markets"]:
        if m.get("negRiskOther") or (m.get("groupItemTitle") or "").startswith("Song"):
            y=json.loads(m["clobTokenIds"])[0]; sc,j,dt,r=get(f"{CLOB}/book",{"token_id":y})
            print("slot",m.get("groupItemTitle"),"| active",m.get("active"),"accepting",m.get("acceptingOrders"),"enableOrderBook",m.get("enableOrderBook"),"| /book",sc,r.text[:70]); 
            if m.get("negRiskOther"): break
    print("labels:",[ (m.get("groupItemTitle"),m.get("active")) for m in E[eid]["markets"]])
# long window fid=1
bb=E["1434476"]; m=max(bb["markets"],key=lambda m: float(m.get("volume") or 0)); y=json.loads(m["clobTokenIds"])[0]
st=int(pd.to_datetime(m["startDate"]).timestamp()); en=int(pd.to_datetime(m["closedTime"].split(".")[0].replace(" ","T").replace("+00","")+"+00:00").timestamp())
print("BB market life days",(en-st)/86400)
for days in (14,30):
    sc,j,dt,r=get(f"{CLOB}/prices-history",{"market":y,"startTs":st,"endTs":st+days*86400,"fidelity":1}); print(f"fid=1 window {days}d:",sc,len((j or {}).get('history',[])) if sc==200 else r.text[:150],f"{dt:.2f}s",len(r.content),"bytes")
sc,j,dt,r=get(f"{CLOB}/prices-history",{"market":y,"startTs":st,"endTs":en,"fidelity":1}); n=len(j["history"]); print("exact life window:",sc,n,f"{dt:.2f}s")
# batch prices history
r=S.post(f"{CLOB}/batch-prices-history",json={"markets":[y],"start_ts":st,"end_ts":st+86400,"fidelity":1},timeout=60); print("batch-prices-history POST:",r.status_code,r.text[:200])
# gamma public search
for q in ["Apple Music","Billboard 200","Spotify","Hot 100","album sales","YouTube","monthly listeners","Shazam","TikTok song","UK Singles","Hot Country","K-pop chart"]:
    sc,j,dt,r=get(f"{GAMMA}/public-search",{"q":q,"limit_per_type":20,"events_status":"active"})
    evs=(j or {}).get("events") or []
    print(f"search '{q}': {sc} n={len(evs)} ->",[ (e['title'][:48],round(float(e.get('volume') or 0))) for e in evs][:12])
# series listing for music
cl=pd.read_csv(OUT/"music_events_classified.csv",dtype={"id":str})
ser={}
for e in ev:
    for s in (e.get("series") or []): ser.setdefault(s.get("slug"),[s.get("title"),s.get("recurrence"),0,0.0,""]); ser[s.get("slug")][2]+=1; ser[s.get("slug")][3]+=float(e.get("volume") or 0); ser[s.get("slug")][4]=max(ser[s.get("slug")][4],e.get("endDate") or "")
sd=pd.DataFrame([(k,*v) for k,v in ser.items()],columns=["series_slug","title","recurrence","n_events","volume","last_end"]).sort_values("n_events",ascending=False)
sd.to_csv(OUT/"music_series_index.csv",index=False); print(sd.head(25).to_string())
noser=[e["title"] for e in ev if e["id"] in set(cl[cl.fam.notna()].id) and not e.get("series")]; print("classified events without series:",len(noser),noser[:5])
# does series endpoint find events tag=100 missed?
allids={e["id"] for e in ev}; miss=[]
for slug in sd[sd.title.str.contains("Spotify|Billboard|Song",case=False,na=False)].series_slug.head(12):
    sc,j,dt,r=get(f"{GAMMA}/series",{"slug":slug}); 
    if sc==200 and j:
        ids=[x["id"] for x in j[0].get("events",[])]; mm=[i for i in ids if i not in allids]; print("series",slug,"events",len(ids),"not in tag-100 pull:",len(mm)); miss+=[(slug,i) for i in mm]
save("series_events_missing_from_tag100.json",miss)
print("websockets installed:",importlib.util.find_spec("websockets") is not None,"websocket-client:",importlib.util.find_spec("websocket") is not None)
print("requests",NREQ[0])
