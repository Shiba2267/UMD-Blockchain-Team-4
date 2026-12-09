from p09_common import *
import sys, json, pickle
sys.stdout.reconfigure(encoding="utf-8")
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb")); allids={e["id"] for e in ev}
found={}
for q in ["Spotify song this week October 23","song on Spotify this week June 5","Spotify song this week July 10","Billboard Hot 100 #1 Song Week of March 14","Billboard Hot 100 #1 Song Week of October 31","Billboard Hot 100 #2 Song Week of October 24","song on Spotify this week November 28","Spotify song in the US this week October 23"]:
    for status in ("resolved","all"):
        sc,j,dt,r=get(f"{GAMMA}/public-search",{"q":q,"limit_per_type":10,"events_status":status})
        evs=(j or {}).get("events") or []
        hit=[(e["id"],e["title"],(e.get("endDate") or "")[:10],round(float(e.get("volume") or 0)),e["id"] in allids) for e in evs if ("week" in e["title"].lower())]
        print(q,"|",status,sc,len(evs),hit[:6])
        for h in hit: found[h[0]]=h
print("weekly-like events found by search but NOT in tag-100 pull:",[h for h in found.values() if not h[4]])
# pagination stability check of tag pull: re-pull closed with order param and compare count
ids=set();off=0
while True:
    sc,j,dt,r=get(f"{GAMMA}/events",{"tag_id":100,"closed":"true","limit":50,"offset":off,"order":"id","ascending":"true"})
    if not j: break
    ids|={e["id"] for e in j}; off+=50
closed_first={e["id"] for e in ev if e["_closedq"]=="true"}
print("ordered re-pull closed:",len(ids),"first pull closed:",len(closed_first),"in ordered not first:",len(ids-closed_first),"in first not ordered:",len(closed_first-ids))
extra=ids-allids
for i in list(extra)[:20]:
    sc,j,dt,r=get(f"{GAMMA}/events/{i}"); print(" extra:",i,j.get("title"),j.get("endDate"),j.get("volume"))
# tag slug approach
sc,j,dt,r=get(f"{GAMMA}/events",{"tag_slug":"music","closed":"true","limit":5,"offset":0}); print("tag_slug=music:",sc,len(j or []))
sc,j,dt,r=get(f"{GAMMA}/events",{"series_id":"10770","limit":100,"closed":"true"}); print("series_id filter:",sc,len(j or []),"all top-us?",sum(1 for e in (j or []) if "US" in e["title"]))
