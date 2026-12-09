"""G03 step a: Wayback CDX listing for kworb global_weekly.html / us_weekly.html, 2022-12 .. today. Cached per day.
Output: data_ext/spotify/raw/cdx/cdx_<page>_<YYYYMMDD>.csv (all status-200 captures)."""
import os, sys, io, datetime as dt
import pandas as pd
from g03_common import RAW, REGIONS, polite_get

D = os.path.join(RAW, "cdx"); os.makedirs(D, exist_ok=True)
today = dt.datetime.utcnow().strftime("%Y%m%d")
for reg, page in REGIONS.items():
    fp = os.path.join(D, f"cdx_{page}_{today}.csv")
    if os.path.exists(fp) and os.path.getsize(fp) > 500:
        print("cached", fp); continue
    url = ("https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/country/%s.html"
           "&from=20221220&to=%s&filter=statuscode:200&fl=timestamp,original,statuscode,digest,length" % (page, today))
    r = polite_get(url, timeout=180, ok_min_len=100)
    rows = [l.split(" ") for l in r.text.strip().splitlines() if l.strip()]
    df = pd.DataFrame(rows, columns=["timestamp", "original", "statuscode", "digest", "length"])
    df.to_csv(fp, index=False)
    print(page, "captures", len(df), "distinct digests", df.digest.nunique(), df.timestamp.min(), df.timestamp.max(), flush=True)
    print(df.timestamp.str[:4].value_counts().sort_index().to_dict())
