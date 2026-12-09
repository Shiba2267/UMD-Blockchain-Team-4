"""G08 step b: download every distinct Wayback capture of kworb us_daily.html listed by g08_a (2025-11-25 .. today).
One file per distinct digest. Captures already on disk from other steps are reused (read-only):
  probe_spotify/wb/us_daily/, spotify/raw/wb/us_daily/, spotify/raw_kworb/wayback/us_daily_<ts>.html, holiday/raw/wb/us_daily/
New files: data_ext/spotify/raw/g08/wb_us_daily/<timestamp>.html.  Re-runnable; 6.5 s spacing; back-off.
Usage: python g08_b_fetch_us_daily.py [count]"""
import os, sys
import pandas as pd
from g03_common import RAW, OUT, STRAT, polite_get, HostRefusing

DST = os.path.join(RAW, "g08", "wb_us_daily"); os.makedirs(DST, exist_ok=True)
DX = os.path.join(STRAT, "data_ext")


def existing(ts):
    for fp in (os.path.join(DST, ts + ".html"),
               os.path.join(DX, "probe_spotify", "wb", "us_daily", ts + ".html"),
               os.path.join(RAW, "wb", "us_daily", ts + ".html"),
               os.path.join(OUT, "raw_kworb", "wayback", f"us_daily_{ts}.html"),
               os.path.join(DX, "holiday", "raw", "wb", "us_daily", ts + ".html")):
        if os.path.exists(fp) and os.path.getsize(fp) > 5000:
            return fp
    return None


if __name__ == "__main__":
    cdx = pd.read_csv(os.path.join(RAW, "g08", "cdx", "cdx_us_daily.csv"), dtype=str).sort_values("timestamp")
    # one capture per digest, but prefer a timestamp that is already on disk
    cdx["have"] = [existing(t) is not None for t in cdx.timestamp]
    pick = cdx.sort_values(["have", "timestamp"], ascending=[False, True]).drop_duplicates("digest").sort_values("timestamp")
    todo = [t for t in pick.timestamp if existing(t) is None]
    print("captures", len(cdx), "distinct digests", len(pick), "on disk", len(pick) - len(todo), "to fetch", len(todo), flush=True)
    if len(sys.argv) > 1 and sys.argv[1] == "count":
        sys.exit()
    bad = 0
    for i, ts in enumerate(todo):
        url = f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/country/us_daily.html"
        try:
            r = polite_get(url, ok_min_len=5000)
        except HostRefusing as e:
            print("GIVE UP on", ts, e, flush=True); bad += 1
            if bad >= 5:
                raise
            continue
        if r.status_code != 200:
            print(ts, "status", r.status_code, flush=True); continue
        open(os.path.join(DST, ts + ".html"), "wb").write(r.content)
        if i % 10 == 0:
            print(f"  {i+1}/{len(todo)} {ts} {len(r.content)}", flush=True)
    left = [t for t in pick.timestamp if existing(t) is None]
    print("done; still missing", len(left), left, flush=True)
