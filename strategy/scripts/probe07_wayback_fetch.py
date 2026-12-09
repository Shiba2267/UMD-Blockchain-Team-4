"""Download Wayback captures (raw, id_ modifier) of a kworb chart page, one per distinct digest. Cached.
Usage: python probe07_wayback_fetch.py <page> [max_n] [from_yyyymmdd] [to_yyyymmdd]
   e.g. python probe07_wayback_fetch.py us_weekly
Files: data_ext/probe_spotify/wb/<page>/<timestamp>.html
"""
import os, sys, time, requests
import pandas as pd

page = sys.argv[1]
max_n = int(sys.argv[2]) if len(sys.argv) > 2 else 10**6
lo = sys.argv[3] if len(sys.argv) > 3 else "0"
hi = sys.argv[4] if len(sys.argv) > 4 else "9"
PD = os.path.join(os.path.dirname(__file__), "..", "data_ext", "probe_spotify")
OUT = os.path.join(PD, "wb", page); os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-probe/1.0)"}
cdx = pd.read_csv(os.path.join(PD, f"cdx_{page}.csv"), dtype=str)
cdx = cdx[(cdx.statuscode == "200") & (cdx.timestamp >= lo) & (cdx.timestamp <= hi)].drop_duplicates("digest")
n = ok = 0
for ts in cdx.timestamp:
    if n >= max_n:
        break
    fp = os.path.join(OUT, ts + ".html")
    if os.path.exists(fp) and os.path.getsize(fp) > 5000:
        ok += 1; continue
    n += 1
    url = f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/country/{page}.html"
    for attempt in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200 and len(r.content) > 5000:
                open(fp, "wb").write(r.content); ok += 1
                break
            print(ts, "status", r.status_code, len(r.content), flush=True)
        except Exception as e:
            print(ts, "err", repr(e)[:80], flush=True)
        time.sleep(15)
    time.sleep(3)
print(page, "captures wanted", len(cdx), "have", ok, flush=True)
