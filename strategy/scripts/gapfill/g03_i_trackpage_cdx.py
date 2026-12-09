"""G03 step i: one Wayback CDX prefix query for archived kworb TRACK pages (kworb.net/spotify/track/), 2023-06 .. 2026-03,
collapsed to one capture per track per month. Archived track pages carry the full weekly table (Global and US columns)
up to their capture date, without the holes that today's live track pages have before 2026-03.
Output: data_ext/spotify/raw/cdx/cdx_trackpages_back.csv. Cached."""
import os
import pandas as pd
from g03_common import RAW, polite_get

fp = os.path.join(RAW, "cdx", "cdx_trackpages_back.csv")
if os.path.exists(fp) and os.path.getsize(fp) > 1000:
    df = pd.read_csv(fp, dtype=str)
else:
    parts = []
    for lo, hi in (("20230601", "20240630"), ("20240701", "20250630"), ("20250701", "20260331")):
        url = ("https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/track/&matchType=prefix&from=%s&to=%s"
               "&filter=statuscode:200&fl=timestamp,original,digest,length&collapse=timestamp:6" % (lo, hi))
        r = polite_get(url, timeout=600, ok_min_len=100)
        rows = [l.split(" ") for l in r.text.strip().splitlines() if l.strip()]
        d = pd.DataFrame(rows, columns=["timestamp", "original", "digest", "length"])
        print(lo, hi, "rows", len(d), flush=True)
        parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    df["track_id"] = df.original.str.extract(r"track/([A-Za-z0-9]{22})")[0]
    df = df.dropna(subset=["track_id"])
    df.to_csv(fp, index=False)
df["length"] = df.length.astype(int)
print("captures", len(df), "| tracks", df.track_id.nunique(), "| by half-year:")
print(df.groupby(df.timestamp.str[:4] + "H" + ((df.timestamp.str[4:6].astype(int) > 6) + 1).astype(str)).agg(captures=("track_id", "size"), tracks=("track_id", "nunique")).to_string())
