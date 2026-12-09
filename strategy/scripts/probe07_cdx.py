"""Wayback CDX inventory for kworb Spotify chart pages. Saves raw CDX rows to data_ext/probe_spotify/cdx_<page>.csv"""
import requests, time, sys, os
import pandas as pd

OUT = os.path.join(os.path.dirname(__file__), "..", "data_ext", "probe_spotify")
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-probe/1.0)"}
PAGES = sys.argv[1:] or ["global_daily", "us_daily", "global_weekly", "us_weekly", "global_daily_totals", "us_daily_totals"]

for p in PAGES:
    url = f"kworb.net/spotify/country/{p}.html"
    params = {"url": url, "output": "json", "from": "20251001", "to": "20261130",
              "fl": "timestamp,original,statuscode,digest,length,mimetype"}
    for attempt in range(4):
        try:
            r = requests.get("https://web.archive.org/cdx/search/cdx", params=params, headers=UA, timeout=90)
            if r.status_code == 200:
                break
            print(p, "status", r.status_code)
        except Exception as e:
            print(p, "err", repr(e)[:150])
        time.sleep(10)
    else:
        continue
    js = r.json() if r.text.strip() else []
    if len(js) < 2:
        print(p, "no rows")
        continue
    df = pd.DataFrame(js[1:], columns=js[0])
    df.to_csv(os.path.join(OUT, f"cdx_{p}.csv"), index=False)
    df["ts"] = pd.to_datetime(df.timestamp, format="%Y%m%d%H%M%S")
    ok = df[df.statuscode == "200"].copy()
    ok["day"] = ok.ts.dt.date
    ok["month"] = ok.ts.dt.strftime("%Y-%m")
    g = ok.groupby("month").agg(captures=("ts", "size"), distinct_days=("day", "nunique"), distinct_digests=("digest", "nunique"))
    print("=====", p, "rows", len(df), "status200", len(ok), "first", ok.ts.min(), "last", ok.ts.max())
    print(g.to_string())
    time.sleep(4)
