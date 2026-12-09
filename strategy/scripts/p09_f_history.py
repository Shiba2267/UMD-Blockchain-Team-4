from p09_common import *
import pickle, sys, json, time
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb"))
E={e["id"]:e for e in ev}
def topm(eid):
    ms=[m for m in E[eid]["markets"] if m.get("clobTokenIds")]
    m=max(ms,key=lambda m: float(m.get("volume") or 0)); return m
mk=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype=str)
old_eid=mk[(mk.family=="spotify_global")].sort_values("week_end_date").event_id.iloc[0]
mid_eid=mk[(mk.family=="spotify_us")&(mk.week_end_date>="2026-09-01")].sort_values("week_end_date").event_id.iloc[0]
cases={"old_2025-11":old_eid,"mid_2026-09":mid_eid,"closed_2026-11-20":"1380703","closed_2026-11-27":"1434538","open_2026-12-04":"1469995"}
now=int(time.time()); res=[]
def iso(s): return pd.to_datetime(s).timestamp()
for name,eid in cases.items():
    m=topm(eid); y=json.loads(m["clobTokenIds"])[0]
    st=int(iso(m["startDate"])); en=int(iso(m["closedTime"].replace(" ","T").replace("+00","+00:00"))) if m.get("closedTime") else now
    print(f"\n== {name} ev {eid} {m['question'][:60]} start {m['startDate']} closedTime {m.get('closedTime')} endDate {m.get('endDate')} umaEnd {m.get('umaEndDate')}")
    for fid in (1,10,60):
        sc,j,dt,r=get(f"{CLOB}/prices-history",{"market":y,"startTs":st,"endTs":min(st+7*86400,en),"fidelity":fid})
        h=(j or {}).get("history",[]) if sc==200 else []
        d=np.diff([p["t"] for p in h]) if len(h)>1 else [0]
        print(f" CLOB fid={fid}: {sc} n={len(h)} median_dt={np.median(d):.0f}s err={'' if sc==200 else r.text[:120]}")
        res.append(dict(case=name,api="clob",param=f"fidelity={fid}",status=sc,n=len(h),median_dt=float(np.median(d))))
        if fid==1 and h: save(f"sample_clob_prices_fid1_{name}.json",h[:300])
    sc,j,dt,r=get(f"{CLOB}/prices-history",{"market":y,"interval":"max","fidelity":1})
    h=(j or {}).get("history",[]) if sc==200 else []; print(f" CLOB interval=max fid=1: {sc} n={len(h)}", r.text[:100] if sc!=200 else "")
    for bs in (60,300,1800,10800):
        sc,j,dt,r=get(f"{DATA}/v2/prices-history",{"token_id":y,"start":st,"end":min(st+7*86400,en),"bucket_seconds":bs})
        d_=(j or {}).get("data") if j else None
        pts=d_ if isinstance(d_,list) else (d_ or {}).get("history") or (d_ or {}).get("points") if d_ else []
        print(f" DATAv2 start/end bucket={bs}: {sc} n={len(pts) if pts else 0} {'' if sc==200 and pts else r.text[:260]}")
        if pts and bs==60: print("   first pt:",pts[0]," keys of data:", list(d_.keys()) if isinstance(d_,dict) else "list", j.get("pagination")); save(f"sample_datav2_prices_60s_{name}.json",pts[:300])
        res.append(dict(case=name,api="data_v2",param=f"start/end bucket={bs}",status=sc,n=len(pts) if pts else 0))
    for bs in (60,300,1800):
        sc,j,dt,r=get(f"{DATA}/v2/prices-history",{"token_id":y,"interval":"max","bucket_seconds":bs})
        d_=(j or {}).get("data") if j else None
        pts=d_ if isinstance(d_,list) else ((d_ or {}).get("history") or (d_ or {}).get("points") or []) if d_ else []
        rng=(pd.to_datetime(pts[0].get("t"),unit="s"),pd.to_datetime(pts[-1].get("t"),unit="s")) if pts and "t" in pts[0] else ""
        print(f" DATAv2 interval=max bucket={bs}: {sc} n={len(pts)} {rng} {'' if sc==200 and pts else r.text[:200]}")
        res.append(dict(case=name,api="data_v2",param=f"interval=max bucket={bs}",status=sc,n=len(pts)))
    sc,j,dt,r=get(f"{DATA}/v2/prices-history",{"token_id":y,"as_of":st+3*86400}); print(" as_of:",sc,r.text[:300])
pd.DataFrame(res).to_csv(OUT/"prices_history_availability_matrix.csv",index=False)
print("requests",NREQ[0])
