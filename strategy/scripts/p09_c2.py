import json,sys,pathlib
sys.stdout.reconfigure(encoding="utf-8")
p=pathlib.Path(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\data_ext\probe_polymarket\event_description_templates.json")
t=json.loads(p.read_text(encoding="utf-8"))
import collections
by=collections.defaultdict(list)
for x in t: by[(x["family"],x["rank"])].append(x)
for k,l in by.items():
    print("\n#####",k,"n templates",len(l),[(x["n_events"],x["first"][:10],x["last"][:10]) for x in l])
    l.sort(key=lambda x:x["last"]); print("FIRST:",l[0]["description"] if k[1]==1 and k[0]!="billboard_hot100" else "(skipped)"); print("LATEST:",l[-1]["description"])
