import json, time, requests, pathlib
ROOT = pathlib.Path(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4")
OUT = ROOT / "strategy" / "data_ext" / "probe_polymarket"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (compatible; research-probe/1.0)", "Accept": "application/json"})
GAMMA="https://gamma-api.polymarket.com"; CLOB="https://clob.polymarket.com"; DATA="https://data-api.polymarket.com"
NREQ=[0]
def get(url, params=None, raw=False, sleep=0.25):
    time.sleep(sleep); NREQ[0]+=1
    t=time.time(); r=S.get(url, params=params, timeout=60); dt=time.time()-t
    if raw: return r, dt
    try: j=r.json()
    except Exception: j=None
    return r.status_code, j, dt, r
def save(name, obj):
    (OUT/name).write_text(json.dumps(obj, indent=1), encoding="utf-8")
