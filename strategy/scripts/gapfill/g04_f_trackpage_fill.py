"""G04 step f: archived kworb TRACK pages for the contender song-days that are still approximate or unknown.
Reads spotify/global_contender_completeness.csv (day_flags 'A' = derived_approx, '?' = missing_unknown) from the last build,
asks the Wayback CDX index for every capture of each track id of those songs (one query per id, cached in
raw/cdx/g04_track/<id>.csv, re-queried after 7 days), picks the fewest captures whose 31-row daily table can contain the
needed dates (capture 2..29 days after the date; for '?' cells of sparsely charting songs also the first later capture)
and downloads them to raw/g04_wb_track/<id>_<timestamp>.html (parsed by g04_b_parse.py). Also asks kworb once for the
live track page of contender ids that have no page on disk (a 404 is cached as raw/g04_kworb_track/<id>.404).
web.archive.org spacing 6.5 s, kworb 2.6 s, exponential back-off (g03_common.polite_get). Re-runnable.
Usage: python g04_f_trackpage_fill.py [--all-nonexact-top50]"""
import os, sys, glob, re, time, datetime as dt
import pandas as pd, numpy as np
from g03_common import RAW, OUT, polite_get, HostRefusing

CDXD = os.path.join(RAW, "cdx", "g04_track"); os.makedirs(CDXD, exist_ok=True)
WBT = os.path.join(RAW, "g04_wb_track"); os.makedirs(WBT, exist_ok=True)
KT = os.path.join(RAW, "g04_kworb_track"); os.makedirs(KT, exist_ok=True)
DX = os.path.dirname(OUT)


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S")


C = pd.read_csv(os.path.join(OUT, "global_contender_completeness.csv"))
C = C[~C.is_void_event]
P = pd.read_parquet(os.path.join(OUT, "global_daily_patched.parquet"), columns=["track_id", "song_key"]).drop_duplicates()
ids_of = P.groupby("song_key").track_id.apply(list).to_dict()
need = {}      # track_id -> {date: flag}
for r in C.itertuples():
    fl = str(r.day_flags).split("|")
    if "A" not in fl and "?" not in fl:
        continue
    fri = pd.Timestamp(r.tracking_week_fri)
    ids = [x for x in str(r.spotify_track_ids).split("|") if len(x) == 22]
    ids = list(dict.fromkeys(ids + ids_of.get(r.song_key, [])))
    for j, f in enumerate(fl):
        if f in ("A", "?"):
            d = (fri + pd.Timedelta(days=j)).strftime("%Y-%m-%d")
            for t in ids:
                need.setdefault(t, {})[d] = f
print(now(), "track ids with approximate / unknown contender days:", len(need), "| id-days", sum(len(v) for v in need.values()), flush=True)

# ---- kworb live page for ids without any page on disk (proves "never charted anywhere" when kworb answers 404)
have_page = set()
for pat in (os.path.join(RAW, "kworb_track", "*.html"), os.path.join(OUT, "raw_kworb", "tracks", "*", "*.html"),
            os.path.join(KT, "*.html"), os.path.join(KT, "*.404")):
    for f in glob.glob(pat):
        have_page.add(os.path.basename(f)[:22])
for t in sorted(need):
    if t in have_page:
        continue
    try:
        r = polite_get(f"https://kworb.net/spotify/track/{t}.html", max_tries=4)
    except HostRefusing as e:
        print("kworb refused", t, e, flush=True); continue
    if r.status_code == 404:
        open(os.path.join(KT, t + ".404"), "w").write(dt.datetime.now(dt.timezone.utc).isoformat())
        print(now(), "kworb 404 (no page: id never on any kworb Spotify chart)", t, flush=True)
    else:
        open(os.path.join(KT, t + ".html"), "wb").write(r.content)
        print(now(), "kworb live page saved", t, len(r.content), flush=True)

# ---- CDX: listings already on disk first (G08 prefix listings 2025-11-25..2026-06-30, G03 monthly-collapsed listing to
# 2026-03), then one per-id query (from 2026-06-01) only for ids that still need a day after 2026-05-25
known = []
for f in glob.glob(os.path.join(RAW, "g08", "cdx", "cdx_trackpages_*.csv")) + [os.path.join(RAW, "cdx", "cdx_trackpages_back.csv")]:
    if os.path.exists(f):
        try:
            x = pd.read_csv(f, dtype=str)
            known.append(x[x.track_id.isin(set(need))][["track_id", "timestamp", "digest", "length"]])
        except Exception as e:
            print("cannot read", f, e)
known = pd.concat(known, ignore_index=True) if known else pd.DataFrame(columns=["track_id", "timestamp", "digest", "length"])
print(now(), "captures of the needed ids in listings on disk:", len(known.drop_duplicates(["track_id", "timestamp"])), flush=True)
refused = 0
cdx = {}
late_ids = sorted(t for t, dd in need.items() if max(dd) > "2026-05-25")
if "--no-cdx" in sys.argv:
    late_ids = []
for i, t in enumerate(late_ids):
    fp = os.path.join(CDXD, t + ".csv")
    if not (os.path.exists(fp) and time.time() - os.path.getmtime(fp) < 7 * 86400):
        url = (f"https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/track/{t}.html&from=20260601"
               "&filter=statuscode:200&fl=timestamp,digest,length")
        try:
            r = polite_get(url, timeout=120, ok_min_len=0, max_tries=5)
        except HostRefusing as e:
            refused += 1
            print("CDX REFUSED", t, e, flush=True)
            if refused >= 4:
                print("stopping CDX: host keeps refusing", flush=True); break
            continue
        rows = [l.split(" ") for l in r.text.strip().splitlines() if l.strip()] if r.status_code == 200 else []
        rows = [x for x in rows if len(x) == 3]
        pd.DataFrame(rows, columns=["timestamp", "digest", "length"]).to_csv(fp, index=False)
        print(now(), "cdx", i + 1, "/", len(late_ids), t, len(rows), flush=True)
for t in need:
    parts = [known[known.track_id == t][["timestamp", "digest", "length"]]]
    fp = os.path.join(CDXD, t + ".csv")
    if os.path.exists(fp):
        parts.append(pd.read_csv(fp, dtype=str))
    cdx[t] = pd.concat(parts, ignore_index=True).drop_duplicates("timestamp")

# ---- choose captures
have = set()
for pat in (os.path.join(WBT, "*.html"), os.path.join(RAW, "wb_track", "*.html"), os.path.join(RAW, "g08", "wb_track", "*.html"),
            os.path.join(DX, "holiday", "raw", "wb_track", "*.html")):
    for f in glob.glob(pat):
        m = re.search(r"([A-Za-z0-9]{22})_(\d{14})\.html$", f)
        if m and os.path.getsize(f) > 3000:
            have.add((m.group(1), m.group(2)))
todo, plan = [], []
for t, dd in need.items():
    c = cdx.get(t)
    if c is None or c.empty:
        plan.append(dict(track_id=t, n_need=len(dd), n_captures=0, n_coverable=0)); continue
    c = c.drop_duplicates("digest").sort_values("timestamp")
    cd = pd.to_datetime(c.timestamp.str[:8])
    cover = {}
    for ts, cday in zip(c.timestamp, cd):
        s = {d for d in dd if 2 <= (cday - pd.Timestamp(d)).days <= 29}
        if s:
            cover[ts] = s
    left = set(dd); picked = []
    while left and cover:
        ts = max(cover, key=lambda k: (len(cover[k] & left), k))
        if not cover[ts] & left:
            break
        picked.append(ts); left -= cover[ts]; cover.pop(ts)
    # '?' cells not coverable inside 29 days: the first later capture (a sparse table reaches further back)
    for d in sorted(left):
        if dd[d] == "?":
            later = c[cd > pd.Timestamp(d) + pd.Timedelta(days=29)]
            if len(later) and later.timestamp.iloc[0] not in picked:
                picked.append(later.timestamp.iloc[0])
    plan.append(dict(track_id=t, n_need=len(dd), n_captures=len(c), n_coverable=len(dd) - len(left), picked="|".join(picked)))
    todo += [(t, ts) for ts in picked if (t, ts) not in have]
pd.DataFrame(plan).to_csv(os.path.join(OUT, "g04_tables", "trackpage_fill_plan.csv"), index=False)
print(now(), "captures to fetch", len(todo), "| ids with no usable capture",
      sum(1 for p in plan if p["n_coverable"] == 0), "of", len(plan), flush=True)
bad = 0
for i, (t, ts) in enumerate(todo):
    url = f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/track/{t}.html"
    try:
        r = polite_get(url)
    except HostRefusing as e:
        bad += 1
        print("REFUSED", t, ts, e, flush=True)
        if bad >= 4:
            print("stopping: host keeps refusing", flush=True); break
        continue
    if r.status_code != 200:
        print("skip", t, ts, r.status_code, flush=True); continue
    open(os.path.join(WBT, f"{t}_{ts}.html"), "wb").write(r.content)
    print(now(), i + 1, "/", len(todo), t, ts, len(r.content), flush=True)
print("DONE; refused", bad, "cdx refused", refused, flush=True)
