from p09_common import *
import sys, json, pickle, re, collections
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb"))
cl=pd.read_csv(OUT/"music_events_classified.csv",dtype={"id":str}); fam=dict(zip(cl.id,cl.fam))
pat=collections.Counter(); sus=[]
for e in ev:
    f=fam.get(e["id"])
    if not isinstance(f,str) or not f.startswith("spotify"): continue
    d=e.get("description") or ""
    us_desc=bool(re.search(r"in the U\.S\.|USA",d)); 
    t=re.sub(r"\(.*\)","(D)",e["title"]); pat[(t,f,us_desc)]+=1
    if (f=="spotify_us")!=us_desc: sus.append((e["id"],e["title"],f,e.get("seriesSlug"),round(float(e.get("volume") or 0))))
for k,v in sorted(pat.items(),key=lambda x:-x[1]): print(v,k)
print("family vs description US-mismatch:",len(sus)); [print("  ",s) for s in sus]
# unclassified weekly-looking titles
for e in ev:
    if not isinstance(fam.get(e["id"]),str) and re.search(r"this week|Week of",e["title"]) : pass
u=collections.Counter(re.sub(r"\(.*\)|(January|February|March|April|May|June|July|August|September|October|November|December) \d+","D",e["title"]) for e in ev if not isinstance(fam.get(e["id"]),str) and re.search(r"this week|Week of|week",e["title"],re.I))
print("unclassified weekly-like:",u.most_common(12))
