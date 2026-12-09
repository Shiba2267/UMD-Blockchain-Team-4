from p09_common import *
import pickle, re, sys, collections
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb"))
print("n events",len(ev), "unique ids",len({e['id'] for e in ev}))
def classify(event):
    title = event["title"]
    m = re.match(r"Billboard Hot 100 #([12]) Song Week of", title)
    if m: return "billboard_hot100", int(m.group(1))
    m = re.match(r"#([12]) .*song.*this week\?", title)
    if m and "Spotify" in (title + (event.get("description") or "")):
        us = re.search(r"\bUS\b", title) is not None
        return ("spotify_us" if us else "spotify_global"), int(m.group(1))
    return None
mk=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype=str)
old=set(mk.event_id)
rows=[]
for e in ev:
    c=classify(e)
    rows.append(dict(id=e["id"],title=e["title"],slug=e["slug"],start=e.get("startDate"),end=e.get("endDate"),closed=e.get("closed"),
        fam=c[0] if c else None, rank=c[1] if c else None, inold=e["id"] in old, vol=float(e.get("volume") or 0), nm=len(e.get("markets",[])),
        negRisk=e.get("negRisk"), created=e.get("createdAt")))
df=pd.DataFrame(rows).drop_duplicates("id")
df.to_csv(OUT/"music_events_classified.csv",index=False)
c=df[df.fam.notna()]
print("classified",len(c),"in old",c.inold.sum(),"new",(~c.inold).sum(), "old ids missing now", len(old-set(c.id)))
print(c[~c.inold].sort_values("end")[["id","title","end","closed","nm","vol"]].to_string())
print(c[c.closed!=True][["id","title","end","vol"]].to_string())
# unclassified titles normalised to patterns
u=df[df.fam.isna()].copy()
def norm(t):
    t=re.sub(r"\d+","N",t); t=re.sub(r"(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b","MON",t); return t
u["pat"]=u.title.map(norm)
g=u.groupby("pat").agg(n=("id","size"),vol=("vol","sum"),first=("end","min"),last=("end","max"),ex=("title","first")).sort_values("n",ascending=False)
print(g[g.n>=3].to_string())
kw=u[u.title.str.contains(r"Billboard|Spotify|Apple|chart|Hot 100|album|streams|monthly listeners|YouTube|#1|number one|debut",case=False)]
g2=kw.groupby("pat").agg(n=("id","size"),vol=("vol","sum"),first=("end","min"),last=("end","max"),ex=("title","first")).sort_values("last",ascending=False)
g2.to_csv(OUT/"other_chart_like_event_patterns.csv")
print(g2.to_string())
