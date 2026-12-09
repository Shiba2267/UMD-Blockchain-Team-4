"""G04 step a: download every distinct Wayback capture of kworb global_daily.html, 2025-09-24 .. today.
One CDX query (cached per day), one download per distinct digest (earliest capture), web.archive.org spacing 6.5 s
with exponential back-off (g03_common.polite_get). Raw: data_ext/spotify/raw/wb/global_daily/<timestamp>.html
(same folder and naming as G03; captures already on disk anywhere under strategy/ are not downloaded again).
Usage: python g04_a_fetch_global_daily.py [--refresh-cdx]"""
import os, sys, glob, re, datetime as dt
import pandas as pd
from g03_common import RAW, OUT, polite_get, HostRefusing

WB = os.path.join(RAW, "wb", "global_daily"); os.makedirs(WB, exist_ok=True)
CDXD = os.path.join(RAW, "cdx"); os.makedirs(CDXD, exist_ok=True)
fp = os.path.join(CDXD, "cdx_global_daily_g04.csv")
if "--refresh-cdx" in sys.argv or not os.path.exists(fp):
    url = ("https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/country/global_daily.html&from=20250924"
           "&filter=statuscode:200&fl=timestamp,original,statuscode,digest,length")
    r = polite_get(url, timeout=300, ok_min_len=100)
    rows = [l.split(" ") for l in r.text.strip().splitlines() if l.strip()]
    pd.DataFrame(rows, columns=["timestamp", "original", "statuscode", "digest", "length"]).to_csv(fp, index=False)
cdx = pd.read_csv(fp, dtype=str)
print("cdx captures", len(cdx), "distinct digests", cdx.digest.nunique(), cdx.timestamp.min(), cdx.timestamp.max(), flush=True)
pick = cdx.sort_values("timestamp").drop_duplicates("digest")
have = set()
for pat in (os.path.join(WB, "*.html"), os.path.join(OUT, "raw_kworb", "wayback", "global_daily_*.html")):
    for f in glob.glob(pat):
        m = re.search(r"(\d{14})\.html$", f)
        if m and os.path.getsize(f) > 5000:
            have.add(m.group(1))
todo = [t for t in pick.timestamp if t not in have]
print("to fetch", len(todo), "already on disk", len(pick) - len(todo), flush=True)
bad = 0
for i, ts in enumerate(todo):
    url = f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/country/global_daily.html"
    try:
        r = polite_get(url)
    except HostRefusing as e:
        bad += 1
        print("REFUSED", ts, e, flush=True)
        if bad >= 4:
            print("stopping: host keeps refusing", flush=True); break
        continue
    if r.status_code != 200:
        print("skip", ts, r.status_code, flush=True); continue
    open(os.path.join(WB, ts + ".html"), "wb").write(r.content)
    if i % 10 == 0:
        print(dt.datetime.utcnow().strftime("%H:%M:%S"), i, "/", len(todo), ts, len(r.content), flush=True)
print("DONE fetched loop; refused", bad, flush=True)
