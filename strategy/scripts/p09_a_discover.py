from p09_common import *
import re
ev=[]
for closed in ("false","true"):
    off=0
    while True:
        sc,j,dt,r=get(f"{GAMMA}/events", {"tag_id":100,"closed":closed,"limit":50,"offset":off})
        if sc!=200 or not j: print("stop",closed,off,sc); break
        for e in j: e["_closedq"]=closed
        ev+=j; off+=50
print("events total",len(ev),"requests",NREQ[0])
import pickle; pickle.dump(ev, open(OUT/"_all_music_events.pkl","wb"))
slim=[{k:e.get(k) for k in ("id","title","slug","startDate","endDate","closed","negRisk","volume","liquidity","_closedq")}|{"n_markets":len(e.get("markets",[]))} for e in ev]
save("gamma_music_events_index.json", slim)
for e in sorted(ev,key=lambda e:e.get("endDate") or ""):
    if e["_closedq"]=="false": print("OPEN",e["id"],e["title"],"|",e.get("endDate"),len(e.get("markets",[])),e.get("volume"))
