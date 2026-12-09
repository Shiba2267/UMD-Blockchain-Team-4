from p09_common import *
import pickle, re, sys, collections, json
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
ev=pickle.load(open(OUT/"_all_music_events.pkl","rb"))
cl=pd.read_csv(OUT/"music_events_classified.csv",dtype={"id":str})
fam={r.id:(r.fam,int(r["rank"])) for _,r in cl[cl.fam.notna()].iterrows()}
E={e["id"]:e for e in ev if e["id"] in fam}
e=E["1469995"]
print("EVENT KEYS", sorted(k for k in e if k!="markets"))
print({k:e[k] for k in e if k not in("markets","description","tags","series")})
m=e["markets"][0]
print("MARKET KEYS", sorted(m))
print({k:v for k,v in m.items() if k not in ("description",)})
save("sample_open_event_1469995.json", e)
# description templates
def norm(d):
    d=re.sub(r"\d+","N",d or ""); d=re.sub(r"(January|February|March|April|May|June|July|August|September|October|November|December)","MON",d); return d
tpl=collections.defaultdict(list)
for i,x in E.items(): tpl[(fam[i], norm(x.get("description")))].append((x.get("endDate"),i))
out=[]
for (f,t),l in sorted(tpl.items(), key=lambda kv:(kv[0][0],min(kv[1]))):
    l.sort(); ex=E[l[0][1]]["description"]
    out.append(dict(family=f[0],rank=f[1],n_events=len(l),first=l[0][0],last=l[-1][0],example_event=l[0][1],description=ex))
    print("\n=====",f,len(l),l[0][0],"->",l[-1][0]); print(ex)
save("event_description_templates.json", out)
# market-level description templates (may differ: Other / placeholder)
mt=collections.Counter()
for i,x in E.items():
    for m in x["markets"]:
        mt[(fam[i][0], norm(m.get("description"))==norm(x.get("description")))]+=1
print(mt)
# field census at market level
keys=["negRisk","negRiskOther","enableOrderBook","orderPriceMinTickSize","orderMinSize","feesEnabled","makerBaseFee","takerBaseFee","rewardsMinSize","rewardsMaxSpread","umaResolutionStatus","resolutionSource","acceptingOrders","active","archived","automaticallyResolved","feeType","holdingRewardsEnabled"]
for k in keys:
    c=collections.Counter(json.dumps(m.get(k)) for x in E.values() for m in x["markets"])
    print(k, c.most_common(6))
for k in ["negRisk","enableNegRisk","negRiskAugmented","negRiskMarketID","resolutionSource","cyom","showAllOutcomes"]:
    c=collections.Counter(json.dumps(x.get(k))[:40] for x in E.values()); print("EV",k,c.most_common(4))
