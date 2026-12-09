"""G08 step c: download archived kworb TRACK pages (each carries 31 days of US daily rank + streams for that song).
Targets: every track id of a spotify_us Polymarket contender (xwalk/song_track_ids.csv, named and other versions) plus every
track id that was in the US weekly top TOPN (default 10) in a chart week ending 2025-11-27 or later (weekly_top200_us.parquet).
Captures: all captures listed by g08_a (2025-11-25 .. today), thinned to >= 2 days apart per track id; captures already on
disk (spotify/raw/wb_track, holiday/raw/wb_track, raw/g08/wb_track) are skipped.
New files: data_ext/spotify/raw/g08/wb_track/<track_id>_<timestamp>.html.  6.5 s spacing, back-off, re-runnable.
Usage: python g08_c_fetch_trackpages.py [count] [TOPN]"""
import os, sys, glob, re
import pandas as pd
from g03_common import RAW, OUT, STRAT, polite_get, HostRefusing

DX = os.path.join(STRAT, "data_ext")
DST = os.path.join(RAW, "g08", "wb_track"); os.makedirs(DST, exist_ok=True)
TOPN = int([a for a in sys.argv[1:] if a.isdigit()][0]) if any(a.isdigit() for a in sys.argv[1:]) else 10

W = pd.read_parquet(os.path.join(OUT, "weekly_top200_us.parquet"))
W = W[(pd.to_datetime(W.week_end_thursday) >= "2025-11-27") & W["rank"].notna()]
best = W.groupby("track_id")["rank"].min()
ids = {}
for t, r in best.items():
    if r <= TOPN:
        ids[t] = float(r)
for r in W[W.alias_track_ids.notna() & (W["rank"] <= TOPN)].itertuples():
    for b in str(r.alias_track_ids).replace("|", ",").split(","):
        if b:
            ids.setdefault(b, float(r.rank))
XT = pd.read_csv(os.path.join(DX, "xwalk", "song_track_ids.csv"))
M = pd.read_csv(os.path.join(DX, "xwalk", "market_to_song.csv"), low_memory=False)
pm = set(XT[XT.song_key.isin(M[M.family == "spotify_us"].song_key)].track_id)
for t in pm:
    ids[t] = min(ids.get(t, 99.0), float(best.get(t, 99.0)), 0.5 if t in pm else 99.0)

cdx = pd.concat([pd.read_csv(f, dtype=str) for f in glob.glob(os.path.join(RAW, "g08", "cdx", "cdx_trackpages_*.csv"))], ignore_index=True)
cdx = cdx[cdx.track_id.isin(ids) & (cdx.length.astype(int) >= 3000) & (cdx.timestamp >= "20251201")].drop_duplicates(["track_id", "timestamp"]).sort_values(["track_id", "timestamp"])
keep = []
for t, g in cdx.groupby("track_id"):
    last = None
    for ts in g.timestamp:
        d = pd.Timestamp(ts[:8])
        if last is None or (d - last).days >= 2:
            keep.append((t, ts)); last = d
have = set()
for d in (DST, os.path.join(RAW, "wb_track"), os.path.join(DX, "holiday", "raw", "wb_track")):
    for f in glob.glob(os.path.join(d, "*.html")):
        if os.path.getsize(f) > 3000:
            have.add(os.path.basename(f)[:-5])
todo = [(t, ts) for t, ts in keep if f"{t}_{ts}" not in have]
todo.sort(key=lambda x: (ids[x[0]], x[0], x[1]))
print(f"target ids {len(ids)} (PM contender ids {len(pm)}, weekly top-{TOPN}) | ids with a capture {cdx.track_id.nunique()} | captures {len(cdx)} | after thinning {len(keep)} | on disk {len(keep) - len(todo)} | to fetch {len(todo)}", flush=True)
print("captures by month:", pd.Series([ts[:6] for _, ts in keep]).value_counts().sort_index().to_dict(), flush=True)
if "count" in sys.argv:
    sys.exit()
bad = 0
for i, (t, ts) in enumerate(todo):
    url = f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/track/{t}.html"
    try:
        r = polite_get(url, ok_min_len=1000)
    except HostRefusing as e:
        print("GIVE UP on", t, ts, e, flush=True); bad += 1
        if bad >= 6:
            raise
        continue
    if r.status_code != 200:
        print(t, ts, "status", r.status_code, flush=True); continue
    open(os.path.join(DST, f"{t}_{ts}.html"), "wb").write(r.content)
    if i % 20 == 0:
        print(f"  {i+1}/{len(todo)} {t} {ts} {len(r.content)}", flush=True)
print("done", flush=True)
