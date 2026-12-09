"""G12 (c, extension): archived kworb TRACK pages (each carries a ~31-day daily table with Global and US columns) to fill days that the
global_daily / us_daily captures miss in the 2023-24 and 2024-25 holiday seasons.
 1. one CDX prefix query per season for kworb.net/spotify/track/ (captures 20 Nov .. 10 Feb) -> raw/cdx/cdx_trackpages_<season>.json
 2. keep captures whose track id is a holiday track (holiday_track_ids.csv) or was ranked <= 5 on any captured daily chart of that season
 3. per track and season download captures chosen closest to 12 Dec, 28 Dec, 8 Jan and 25 Jan: up to 4 for the major tracks (best chart
    position seen <= 30, and the non-holiday contenders), 1 (closest to 8 Jan) for the rest; major tracks are downloaded first
    -> raw/wb_track/<track_id>_<timestamp>.html   (cached, >= 6.5 s spacing, back-off)
 4. parse daily tables -> data_ext/holiday/spotify_daily_prior_seasons_trackpages.parquet
Usage: python g12_e_wayback_trackpages.py [--cdx-only] [--no-fetch]
"""
import os, sys, json, re, glob
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from g12_c_wayback_prior_seasons import wb_get, RAW, CDXD
from g12_b_kworb_holiday_tracks import track_tables
from g12_holiday_list import holiday_song

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ST, "data_ext", "holiday"); WT = os.path.join(RAW, "wb_track"); os.makedirs(WT, exist_ok=True)
SEASONS = {"2023-24": ("20231120", "20240210", 2023), "2024-25": ("20241120", "20250210", 2024)}
MAXPER = 4

ids = pd.read_csv(os.path.join(OUT, "holiday_track_ids.csv"))
meta = {r.track_id: (r.artist, r.title) for r in ids.itertuples()}
want = {s: set(ids.track_id) for s in SEASONS}
prio = {r.track_id: (r.best_pos_seen if r.best_pos_seen <= 30 else 1000 + r.best_pos_seen) for r in ids.itertuples()}
dp = os.path.join(OUT, "spotify_daily_prior_seasons.parquet")
if os.path.exists(dp):
    D = pd.read_parquet(dp)
    for s, (_, _, yr) in SEASONS.items():
        top = D[(D.season == yr) & (D["rank"] <= 5) & D.track_id.notna()]
        want[s] |= set(top.track_id)
        for r in top.drop_duplicates("track_id").itertuples(): meta.setdefault(r.track_id, (r.artist, r.title))

todo = []
for s, (lo, hi, yr) in SEASONS.items():
    fp = os.path.join(CDXD, f"cdx_trackpages_{s}.json")
    if not os.path.exists(fp):
        r = wb_get("https://web.archive.org/cdx/search/cdx", params={"url": "kworb.net/spotify/track/", "matchType": "prefix", "from": lo, "to": hi,
                   "output": "json", "filter": "statuscode:200", "fl": "timestamp,original,digest,length"}, timeout=240)
        if r is None: print("CDX FAILED", s, flush=True); continue
        json.loads(r.text.strip() or "[]"); open(fp, "w", encoding="utf-8").write(r.text.strip() or "[]")
    js = json.load(open(fp, encoding="utf-8"))
    c = pd.DataFrame(js[1:], columns=js[0]) if len(js) > 1 else pd.DataFrame(columns=["timestamp", "original", "digest", "length"])
    c["track_id"] = c.original.str.extract(r"track/([A-Za-z0-9]{22})")
    c["ts"] = pd.to_datetime(c.timestamp, format="%Y%m%d%H%M%S")
    k = c[c.track_id.isin(want[s])].drop_duplicates(["track_id", "digest"])
    print(f"CDX track pages {s}: captures {len(c)} distinct tracks {c.track_id.nunique()} | wanted tracks {len(want[s])} with captures {k.track_id.nunique()} captures {len(k)}", flush=True)
    targets = [pd.Timestamp(f"{yr}-12-12"), pd.Timestamp(f"{yr}-12-28"), pd.Timestamp(f"{yr + 1}-01-08"), pd.Timestamp(f"{yr + 1}-01-25")]
    for tid, g in k.groupby("track_id"):
        pick = set(); pr = prio.get(tid, 25)          # contenders (not in holiday list) rank after the top holiday tracks
        for t in (targets if pr < 1000 else targets[2:3]):
            pick.add(g.iloc[(g.ts - t).abs().argsort().iloc[0]].timestamp)
        todo += [(pr, s, tid, ts) for ts in sorted(pick)]
todo = [x[1:] for x in sorted(todo)]
print("track-page captures wanted:", len(todo), flush=True)
if "--cdx-only" in sys.argv: sys.exit()
have = fail = 0
for i, (s, tid, ts) in enumerate(todo):
    fp = os.path.join(WT, f"{tid}_{ts}.html")
    if os.path.exists(fp) and os.path.getsize(fp) > 2000: have += 1; continue
    if "--no-fetch" in sys.argv: continue
    r = wb_get(f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/track/{tid}.html", timeout=60)
    if r is not None and len(r.content) > 2000: open(fp, "wb").write(r.content); have += 1
    else: fail += 1; print("  FAILED", tid, ts, flush=True)
    if i % 20 == 0: print(f"progress {i}/{len(todo)} have {have} fail {fail}", flush=True)
print(f"DONE wanted {len(todo)} have {have} failed {fail}", flush=True)

rows = []
for fp in glob.glob(os.path.join(WT, "*.html")):
    tid, ts = os.path.basename(fp)[:-5].split("_")
    t = track_tables(fp)
    for key in ("daily", "weekly"):
        d = t[key]
        if d.empty: continue
        a, ti = meta.get(tid, (None, None))
        rows.append(d.assign(table=key, track_id=tid, artist=a, title=ti, capture_ts=ts))
if rows:
    T = pd.concat(rows, ignore_index=True)
    T["date"] = pd.to_datetime(T.date)
    T["holiday_song"] = [holiday_song(t, a or "") if isinstance(t, str) else None for t, a in zip(T.title, T.artist)]
    T["source"] = "web.archive.org capture of kworb.net/spotify/track/<track_id>.html"
    T["quality"] = T.streams.map(lambda x: "ok" if pd.notna(x) else "rank_only_no_streams")
    T["streams"] = T.streams.astype("Int64")
    T = T.sort_values("capture_ts").drop_duplicates(["table", "region", "date", "track_id"], keep="last")
    T.to_parquet(os.path.join(OUT, "spotify_prior_seasons_trackpages_raw.parquet"), index=False)
    dd = T[T.table == "daily"]
    print("parsed track-page captures:", len(glob.glob(os.path.join(WT, '*.html'))), "daily rows", len(dd), "tracks", dd.track_id.nunique(),
          dd.date.min().date() if len(dd) else None, dd.date.max().date() if len(dd) else None)
