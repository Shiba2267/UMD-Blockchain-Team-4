"""G03 step f: Wayback CDX listing for kworb global_daily.html / us_daily.html, 2022-12-20 .. 2025-10-10 (backward window).
A daily page whose chart date is a Thursday carries the Fri..Thu 7-day total ('7Day') = that chart week's streams, and
7Day - 7Day+ = the previous week's. Output: data_ext/spotify/raw/cdx/cdx_<page>_back.csv. Cached."""
import os
import pandas as pd
from g03_common import RAW, polite_get

D = os.path.join(RAW, "cdx"); os.makedirs(D, exist_ok=True)
for page in ("global_daily", "us_daily"):
    fp = os.path.join(D, f"cdx_{page}_back.csv")
    if os.path.exists(fp) and os.path.getsize(fp) > 500:
        df = pd.read_csv(fp, dtype=str)
    else:
        url = ("https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/country/%s.html"
               "&from=20221220&to=20251010&filter=statuscode:200&fl=timestamp,original,statuscode,digest,length" % page)
        r = polite_get(url, timeout=180, ok_min_len=100)
        rows = [l.split(" ") for l in r.text.strip().splitlines() if l.strip()]
        df = pd.DataFrame(rows, columns=["timestamp", "original", "statuscode", "digest", "length"])
        df.to_csv(fp, index=False)
    print(page, "captures", len(df), "distinct digests", df.digest.nunique(), df.timestamp.min(), df.timestamp.max())
    print("  by year:", df.timestamp.str[:4].value_counts().sort_index().to_dict(), flush=True)
