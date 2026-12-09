"""G03 step b: download (1) the live kworb weekly pages, (2) every distinct-digest Wayback capture of
global_weekly.html / us_weekly.html listed by g03_a_cdx.py that is not already on disk
(probe captures in data_ext/probe_spotify/wb/ are reused, not re-downloaded).
Raw: data_ext/spotify/raw/kworb_live/<page>_<fetchUTC>.html, data_ext/spotify/raw/wb/<page>/<timestamp>.html
Re-runnable; cached files are skipped."""
import os, glob, datetime as dt
import pandas as pd
from g03_common import RAW, PROBE, REGIONS, polite_get, HostRefusing

now = dt.datetime.now(dt.timezone.utc)
LIVE = os.path.join(RAW, "kworb_live"); os.makedirs(LIVE, exist_ok=True)
for reg, page in REGIONS.items():
    # one live fetch per UTC day
    have = glob.glob(os.path.join(LIVE, f"{page}_{now:%Y%m%d}*.html"))
    if have:
        print("live cached", have[-1]); continue
    r = polite_get(f"https://kworb.net/spotify/country/{page}.html")
    fp = os.path.join(LIVE, f"{page}_{now:%Y%m%d%H%M%S}.html")
    open(fp, "wb").write(r.content)
    print("live", page, len(r.content), "Last-Modified:", r.headers.get("Last-Modified"), flush=True)

for reg, page in REGIONS.items():
    cdxs = sorted(glob.glob(os.path.join(RAW, "cdx", f"cdx_{page}_*.csv")))
    cdx = pd.concat([pd.read_csv(f, dtype=str) for f in cdxs]).drop_duplicates("timestamp").sort_values("timestamp")
    out = os.path.join(RAW, "wb", page); os.makedirs(out, exist_ok=True)
    def on_disk(ts):
        for d in (out, os.path.join(PROBE, "wb", page)):
            p = os.path.join(d, ts + ".html")
            if os.path.exists(p) and os.path.getsize(p) > 5000:
                return True
        return False
    done_digest = set(cdx[cdx.timestamp.map(on_disk)].digest)
    todo = cdx[~cdx.digest.isin(done_digest)].drop_duplicates("digest")
    print(page, "cdx", len(cdx), "digests", cdx.digest.nunique(), "have", len(done_digest), "todo", len(todo), flush=True)
    bad = 0
    for i, ts in enumerate(todo.timestamp):
        url = f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/country/{page}.html"
        try:
            r = polite_get(url, ok_min_len=5000)
        except HostRefusing as e:
            print("GIVE UP on", ts, e, flush=True); bad += 1
            if bad >= 4:
                raise
            continue
        if r.status_code != 200:
            print(ts, "status", r.status_code, flush=True); continue
        open(os.path.join(out, ts + ".html"), "wb").write(r.content)
        if i % 10 == 0:
            print(f"  {page} {i+1}/{len(todo)} {ts} {len(r.content)}", flush=True)
print("done", flush=True)
