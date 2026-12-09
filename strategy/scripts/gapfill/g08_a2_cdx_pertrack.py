"""G08 step a2 (fallback for g08_a): per-track Wayback CDX listing of archived kworb track pages, for the date ranges whose
big prefix listing (g08_a, cdx_trackpages_<from>_<to>.csv) could not be obtained. One small CDX request per target track id.
Targets = same rule as g08_c: every track id of a spotify_us Polymarket contender + every id in the US weekly top TOPN.
Cache: raw/g08/cdx/pertrack/<track_id>_<from>_<to>.txt ; combined: raw/g08/cdx/cdx_trackpages_pertrack_<from>_<to>.csv
(same columns as the prefix listing, so g08_c picks it up).  6.5 s spacing, back-off, re-runnable.
Usage: python g08_a2_cdx_pertrack.py FROM TO [TOPN]     e.g. 20260701 20261201 10"""
import os, sys
import pandas as pd
from g03_common import RAW, OUT, STRAT, polite_get, HostRefusing

LO, HI = sys.argv[1], sys.argv[2]
TOPN = int(sys.argv[3]) if len(sys.argv) > 3 else 10
DX = os.path.join(STRAT, "data_ext")
CD = os.path.join(RAW, "g08", "cdx"); PT = os.path.join(CD, "pertrack"); os.makedirs(PT, exist_ok=True)

W = pd.read_parquet(os.path.join(OUT, "weekly_top200_us.parquet"))
W = W[(pd.to_datetime(W.week_end_thursday) >= "2025-11-27") & W["rank"].notna()]
best = W.groupby("track_id")["rank"].min()
ids = {t: float(r) for t, r in best.items() if r <= TOPN}
for r in W[W.alias_track_ids.notna() & (W["rank"] <= TOPN)].itertuples():
    for b in str(r.alias_track_ids).replace("|", ",").split(","):
        if b:
            ids.setdefault(b, float(r.rank))
XT = pd.read_csv(os.path.join(DX, "xwalk", "song_track_ids.csv"))
M = pd.read_csv(os.path.join(DX, "xwalk", "market_to_song.csv"), low_memory=False)
for t in set(XT[XT.song_key.isin(M[M.family == "spotify_us"].song_key)].track_id):
    ids[t] = 0.5
order = sorted(ids, key=lambda t: (ids[t], t))
print(f"target ids {len(order)} | range {LO}..{HI}", flush=True)
rows, bad = [], 0
for i, t in enumerate(order):
    fp = os.path.join(PT, f"{t}_{LO}_{HI}.txt")
    if not os.path.exists(fp):
        url = (f"https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/track/{t}.html&from={LO}&to={HI}"
               "&filter=statuscode:200&fl=timestamp,original,digest,length&collapse=digest")
        try:
            r = polite_get(url, timeout=120, ok_min_len=0)
        except HostRefusing as e:
            print("GIVE UP on", t, e, flush=True); bad += 1
            if bad >= 6:
                raise
            continue
        if r.status_code != 200:
            print(t, "status", r.status_code, flush=True); continue
        open(fp, "w", encoding="utf-8").write(r.text)
        if i % 20 == 0:
            print(f"  {i+1}/{len(order)} {t} lines {len(r.text.strip().splitlines())}", flush=True)
    for l in open(fp, encoding="utf-8").read().strip().splitlines():
        x = l.split(" ")
        if len(x) == 4:
            rows.append(x + [t])
df = pd.DataFrame(rows, columns=["timestamp", "original", "digest", "length", "track_id"])
df.to_csv(os.path.join(CD, f"cdx_trackpages_pertrack_{LO}_{HI}.csv"), index=False)
print(f"done: ids queried {sum(os.path.exists(os.path.join(PT, f'{t}_{LO}_{HI}.txt')) for t in order)} of {len(order)} | captures {len(df)} | ids with a capture {df.track_id.nunique()}", flush=True)
