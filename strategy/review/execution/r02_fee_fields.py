import json, re
from common import *
p = D + "pm/raw/gamma/event_1325775.json"
j = json.load(open(p, encoding="utf-8"))
def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if re.search("fee|rebate", k, re.I): print(path + "/" + k, "=", json.dumps(v)[:300])
            walk(v, path + "/" + k)
    elif isinstance(o, list):
        for i, v in enumerate(o[:2]): walk(v, path + f"[{i}]")
walk(j)
