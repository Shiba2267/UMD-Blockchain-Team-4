"""G08 step a: Wayback CDX listings needed for the Spotify US daily reconstruction. Cached (delete the csv to refresh).
  1. kworb us_daily.html captures 2025-11-25 .. today            -> raw/g08/cdx/cdx_us_daily.csv
  2. prefix listing of archived kworb TRACK pages, 2025-11-25 .. today, adjacent identical digests collapsed
                                                                  -> raw/g08/cdx/cdx_trackpages_<from>_<to>.csv
Polite: one request per 6.5 s (g03_common.polite_get), generic UA, back-off."""
import os, sys
import pandas as pd
from g03_common import RAW, polite_get

CD = os.path.join(RAW, "g08", "cdx"); os.makedirs(CD, exist_ok=True)
TODAY = "20261201"

fp = os.path.join(CD, "cdx_us_daily.csv")
if not (os.path.exists(fp) and os.path.getsize(fp) > 500):
    url = ("https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/country/us_daily.html&from=20251125&to=%s"
           "&filter=statuscode:200&fl=timestamp,original,digest,length" % TODAY)
    r = polite_get(url, timeout=300, ok_min_len=100)
    rows = [l.split(" ") for l in r.text.strip().splitlines() if l.strip()]
    pd.DataFrame(rows, columns=["timestamp", "original", "digest", "length"]).to_csv(fp, index=False)
d = pd.read_csv(fp, dtype=str)
print("us_daily captures", len(d), "distinct digests", d.digest.nunique(), d.timestamp.min(), d.timestamp.max(), flush=True)

for lo, hi in (("20251125", "20260228"), ("20260301", "20260630"), ("20260701", "20260930"), ("20261001", TODAY)):
    fp = os.path.join(CD, f"cdx_trackpages_{lo}_{hi}.csv")
    if os.path.exists(fp) and os.path.getsize(fp) > 500:
        df = pd.read_csv(fp, dtype=str)
    else:
        url = ("https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/track/&matchType=prefix&from=%s&to=%s"
               "&filter=statuscode:200&fl=timestamp,original,digest,length&collapse=digest" % (lo, hi))
        r = polite_get(url, timeout=900, ok_min_len=100)
        rows = [l.split(" ") for l in r.text.strip().splitlines() if l.strip()]
        df = pd.DataFrame([x for x in rows if len(x) == 4], columns=["timestamp", "original", "digest", "length"])
        df["track_id"] = df.original.str.extract(r"track/([A-Za-z0-9]{22})")[0]
        df = df.dropna(subset=["track_id"])
        df.to_csv(fp, index=False)
    print(lo, hi, "track-page captures", len(df), "tracks", df.track_id.nunique(), flush=True)
