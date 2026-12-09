from p09_common import *
import pickle, sys, json, re, collections
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width",250); pd.set_option("display.max_columns",30)
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb"))
cl=pd.read_csv(OUT/"music_events_classified.csv",dtype={"id":str}); fam={r.id:(r.fam,int(r["rank"])) for _,r in cl[cl.fam.notna()].iterrows()}
rows=[]
for e in ev:
    if e["id"] not in fam: continue
    for m in e["markets"]:
        op=json.loads(m.get("outcomePrices") or "[]"); oc=json.loads(m.get("outcomes") or "[]")
        rows.append(dict(family=fam[e["id"]][0],rank=fam[e["id"]][1],event_id=e["id"],title=e["title"],ev_end=e.get("endDate"),ev_start=e.get("startDate"),ev_closed=e.get("closed"),
          market_id=m["id"],label=m.get("groupItemTitle"),question=m.get("question"),closed=m.get("closed"),active=m.get("active"),has_tok=bool(m.get("clobTokenIds")),
          out0=oc[0] if oc else None,p0=float(op[0]) if op else np.nan,vol=float(m.get("volume") or 0),other=m.get("negRiskOther"),start=m.get("startDate"),created=m.get("createdAt"),
          closedTime=m.get("closedTime"),umaEnd=m.get("umaEndDate"),fees=m.get("feesEnabled"),feeType=m.get("feeType"),feeSched=json.dumps(m.get("feeSchedule")),tick=m.get("orderPriceMinTickSize"),
          minsize=m.get("orderMinSize"),uma=m.get("umaResolutionStatus"),rewMin=m.get("rewardsMinSize"),rewSpr=m.get("rewardsMaxSpread"),thr=m.get("groupItemThreshold")))
G=pd.DataFrame(rows); G.to_csv(OUT/"gamma_song_markets_full_fields.csv",index=False)
print("gamma markets",len(G),"events",G.event_id.nunique(),"| no clobTokenIds:",(~G.has_tok).sum(),"| out0 values",G.out0.value_counts(dropna=False).to_dict())
mk=pd.read_csv(ROOT/"polymarket-history/data/markets.csv",dtype={"event_id":str,"market_id":str})
# 1. placeholder census
ph=G.label.fillna("").str.match(r"^(Song|Artist|Option|Placeholder|Other )\s*[A-Z0-9]+$")
print("placeholder-labelled:",ph.sum()," vol>0 among them:",(ph&(G.vol>0)).sum(),"| labels sample",G[ph].label.unique()[:8])
print("named, vol==0:",(~ph&(G.vol==0)).sum(), "| named no token",(~ph&~G.has_tok).sum())
print("Other markets:",(G.other==True).sum(),"labels",G[G.other==True].label.value_counts().to_dict(),"| events w/o Other:",G.event_id.nunique()-G[G.other==True].event_id.nunique())
print("Other vol>0:",((G.other==True)&(G.vol>0)).sum(),"Other won:",((G.other==True)&(G.p0>0.5)&(G.closed==True)).sum())
print(G[(G.other==True)&(G.p0>0.5)&(G.closed==True)][["family","rank","title","vol"]].to_string())
# 2. won audit
c=G[G.closed==True]
print("closed p0 value counts:",c.p0.round(4).value_counts().head(8).to_dict())
w=c.assign(won=(c.p0>0.5)).groupby(["family","rank","event_id","title"]).agg(nwin=("won","sum"),n=("won","size"),allclosed=("closed","all")).reset_index()
print("winners per event (events with any closed mkt):",w.nwin.value_counts().to_dict())
print(w[w.nwin!=1].to_string())
evclosed=G.groupby("event_id").agg(evc=("ev_closed","first"),allm=("closed","all"),anym=("closed","any"))
print("event closed vs all markets closed:",pd.crosstab(evclosed.evc.fillna(False),evclosed.allm).to_dict())
# markets.csv consistency for old ones
j=mk.merge(G[["market_id","p0","closed","label","vol"]],on="market_id",how="left",suffixes=("","_now"))
print("markets.csv rows missing in gamma now:",j.p0.isna().sum(),"| label changed:",(j.label!=j.label_now).sum(),"| won changed (closed then):",((j.closed==1)&((j.p0>0.5).astype(int)!=j.won)).sum())
print(j[(j.label!=j.label_now)][["event_title","label","label_now","volume_shares","vol"]].head(12).to_string())
# 3. timestamps
G["ev_end_t"]=pd.to_datetime(G.ev_end,utc=True); G["start_t"]=pd.to_datetime(G.start,utc=True,format="ISO8601"); G["ev_start_t"]=pd.to_datetime(G.ev_start,utc=True,format="ISO8601")
G["closed_t"]=pd.to_datetime(G.closedTime.str.replace(" ","T").str.replace(r"\+00$","+00:00",regex=True),utc=True,format="ISO8601",errors="coerce")
e1=G.drop_duplicates("event_id").copy()
e1["end_hm"]=e1.ev_end_t.dt.strftime("%a %H:%M"); print(e1.groupby(["family","end_hm"]).size().to_string())
def tdate(r):
    m=re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d+)",r.title)
    if not m: return pd.NaT
    y=r.ev_end_t.year
    d=pd.Timestamp(f"{m.group(1)} {m.group(2)} {y}",tz="UTC")
    if (d-r.ev_end_t).days>180: d=pd.Timestamp(f"{m.group(1)} {m.group(2)} {y-1}",tz="UTC")
    if (r.ev_end_t-d).days>180: d=pd.Timestamp(f"{m.group(1)} {m.group(2)} {y+1}",tz="UTC")
    return d
e1["title_date"]=e1.apply(tdate,axis=1); e1["off_days"]=(e1.ev_end_t.dt.normalize()-e1.title_date).dt.days
print("endDate(UTC date) minus title date, days:"); print(e1.groupby(["family","off_days"],dropna=False).size().to_string())
print("title-date weekday:",e1.groupby(["family",e1.title_date.dt.day_name()]).size().to_dict())
# resolution/close time per event (winner market closedTime)
win=G[(G.closed==True)&(G.p0>0.5)].copy(); win["close_local_ET"]=win.closed_t.dt.tz_convert("America/New_York")
win["dow_hr"]=win.close_local_ET.dt.strftime("%a"); win["lag_h"]=(win.closed_t-win.ev_end_t).dt.total_seconds()/3600
print("winner closedTime weekday (ET):",win.groupby(["family","dow_hr"]).size().to_dict())
print("winner closedTime - event endDate (hours):"); print(win.groupby("family").lag_h.describe().round(1).to_string())
# closedTime dispersion within event (losers closed at different times -> early elimination!)
d=G[G.closed==True].groupby("event_id").closed_t.agg(lambda s:(s.max()-s.min()).total_seconds()/3600)
print("within-event spread of market closedTime (h):",d.describe().round(1).to_dict())
lose_early=G[(G.closed==True)&(G.p0<0.5)&(G.vol>0)].merge(win[["event_id","closed_t"]].rename(columns={"closed_t":"win_t"}),on="event_id")
lose_early["dh"]=(lose_early.closed_t-lose_early.win_t).dt.total_seconds()/3600
print("loser closedTime minus winner closedTime (h) quantiles:",lose_early.dh.quantile([.01,.1,.5,.9,.99]).round(1).to_dict(), "share losers closed >24h after winner:",(lose_early.dh>24).mean().round(3), ">24h before:",(lose_early.dh<-24).mean().round(3))
# market start vs event start (late-added songs)
G["late_h"]=(G.start_t-G.ev_start_t).dt.total_seconds()/3600
nm=G[(G.vol>0)]
print("named traded markets: start - event start (h) quantiles:",nm.late_h.quantile([.5,.9,.95,.99,1]).round(1).to_dict(),"| share added >6h late:",(nm.late_h>6).mean().round(3))
print("event duration days (end-start):",((e1.ev_end_t-e1.ev_start_t).dt.total_seconds()/86400).groupby(e1.family).describe().round(1)[["min","50%","max"]].to_string())
# 4. fees/tick regime by date
G["created_t"]=pd.to_datetime(G.created,utc=True,format="ISO8601")
t=G[G.vol>0]
print("fees by event start month:"); print(pd.crosstab(t.ev_start_t.dt.strftime("%Y-%m"),[t.fees.fillna(False),t.feeType.fillna("none")]).to_string())
print("first fee-enabled event start:",t[t.fees==True].ev_start_t.min()," last fee-free:",t[t.fees!=True].ev_start_t.max())
print("feeSchedule variants:",t.feeSched.value_counts().to_dict())
print("tick by month:"); print(pd.crosstab(t.ev_start_t.dt.strftime("%Y-%m"),t.tick).to_string())
print("tick vs final price region (closed):",pd.crosstab(t.tick,t.p0.round(0)).to_dict())
print("minsize:",t.minsize.value_counts(dropna=False).to_dict()," rewards:",t.groupby(["rewMin","rewSpr"]).size().to_dict())
