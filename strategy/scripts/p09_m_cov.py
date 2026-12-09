from p09_common import *
import sys, json, pickle, re
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250)
miss=json.load(open(OUT/"series_events_missing_from_tag100.json"))
for slug,i in miss:
    sc,j,dt,r=get(f"{GAMMA}/events/{i}")
    print(slug,i,sc,(j or {}).get("title"),(j or {}).get("endDate"),"closed",(j or {}).get("closed"),"vol",(j or {}).get("volume"),"tags",[t.get("label") for t in (j or {}).get("tags",[])],"n_mk",len((j or {}).get("markets",[])))
    if j: save(f"sample_event_missing_from_tag100_{i}.json",{k:v for k,v in j.items() if k!="markets"}|{"markets":[{kk:m.get(kk) for kk in("id","groupItemTitle","volume","closed","outcomePrices","conditionId","clobTokenIds","startDate","closedTime")} for m in j.get("markets",[])]})
cl=pd.read_csv(OUT/"music_events_classified.csv",dtype={"id":str}); c=cl[cl.fam.notna()].copy()
c["end_t"]=pd.to_datetime(c.end,utc=True)
# use title date for week key
def td(r):
    m=re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d+)",r.title); y=r.end_t.year
    d=pd.Timestamp(f"{m.group(1)} {m.group(2)} {y}")
    if (d-r.end_t.tz_localize(None)).days>180: d=pd.Timestamp(f"{m.group(1)} {m.group(2)} {y-1}")
    if (r.end_t.tz_localize(None)-d).days>180: d=pd.Timestamp(f"{m.group(1)} {m.group(2)} {y+1}")
    return d
c["wk"]=c.apply(td,axis=1)
for (f,rk),g in c.groupby(["fam","rank"]):
    g=g.sort_values("wk"); d=g.wk.diff().dt.days.dropna()
    gaps=[(str(a.date()),str(b.date())) for a,b,dd in zip(g.wk[:-1],g.wk[1:],d) if dd>8]
    dup=g[g.wk.duplicated(keep=False)][["id","title","vol"]].values.tolist()
    print(f,int(rk),"events",len(g),str(g.wk.min().date()),"->",str(g.wk.max().date()),"| gaps>8d:",gaps,"| dup weeks:",dup,"| irregular:",d[(d!=7)].tolist())
