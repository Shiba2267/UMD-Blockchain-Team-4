"""Offline cross-checks of liveFetcher snapshots against repo datasets + code behaviour checks."""
import json, sys, io, re, unicodedata, tempfile, csv
from pathlib import Path
import pandas as pd
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
REPO = Path(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4")
OLD = REPO / "liveFetcher/charts/output"; NEW = REPO / "strategy/data_ext/livefetch_test/charts/output"
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
def L(root, rel):
    d = json.loads((root / f"{rel}_latest.json").read_text(encoding="utf-8")); return pd.DataFrame(d["rows"])
def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s); s = re.split(r"\s+(feat\.?|ft\.?|with|w/)\s+", s)[0]
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

print("== 1. duplicate-chart checks (same rows in different charts of one platform)")
for tag, root in (("old", OLD), ("new", NEW)):
    for plat, charts in {"tencent": ["hot_songs","new_songs","rising"], "melon": ["top100_realtime","daily","weekly"],
                         "jiosaavn": ["hindi__india_superhits_top_50","india_superhits_top_50","most_searched_songs___hindi"],
                         "deezer": ["top_worldwide","top_tracks"]}.items():
        dfs = {c: L(root, f"{plat}/{c}") for c in charts}
        for i, a in enumerate(charts):
            for b in charts[i+1:]:
                A, B = dfs[a], dfs[b]
                same_order = A.url.tolist() == B.url.tolist()
                print(f"  [{tag}] {plat}: {a} vs {b}: identical_order={same_order} shared={len(set(A.url)&set(B.url))}/{len(A)},{len(B)} top10_shared={len(set(A.url[:10])&set(B.url[:10]))}")

print("\n== 2. kworb track-id join to YoutubeSpotify-data/spotify_daily.csv")
sd = pd.read_csv(REPO / "YoutubeSpotify-data/spotify_daily.csv")
ids_all = set(sd.track_id.dropna()); last = sd[sd.date == sd.date.max()]
for tag, root in (("old", OLD), ("new", NEW)):
    d = L(root, "spotify/global_daily"); d["tid"] = d.url.str.extract(r"/track/([A-Za-z0-9]{22})")
    print(f"  [{tag}] track id extracted: {d.tid.notna().sum()}/200; in spotify_daily.csv (any date): {d.tid.isin(ids_all).sum()}; in last csv day {sd.date.max()}: {d.tid.isin(set(last.track_id)).sum()} (csv last day has {len(last)} rows)")
    m = d.merge(last[["track_id","artist","title","streams","rank"]], left_on="tid", right_on="track_id", suffixes=("","_csv"))
    exact_t = (m.title == m.title_csv).mean(); exact_a = (m.artists == m.artist).mean()
    print(f"       of id-matched rows: raw title equal {exact_t:.2%}, raw artist equal {exact_a:.2%}, normalised title equal {(m.title.map(norm)==m.title_csv.map(norm)).mean():.2%}")
    if tag == "old": print(m.loc[m.title != m.title_csv, ["title","title_csv"]].head(4).to_string())
od = L(OLD, "spotify/global_daily"); od["tid"] = od.url.str.extract(r"/track/([A-Za-z0-9]{22})")
m = od.merge(last, left_on="tid", right_on="track_id")
print("  old snapshot (fetched 11-15) streams vs csv last day (11-07) for top5:"); print(m.head(5)[["title_x","metric","streams","rank_x","rank_y"]].to_string())
print("  csv tail dates rows:", sd.groupby("date").size().tail(4).to_dict())

print("\n== 3. YouTube daily videos snapshot vs youtube_daily.csv: which chart date did the 11-15 fetch return?")
yd = pd.read_csv(REPO / "YoutubeSpotify-data/youtube_daily.csv")
yv = L(OLD, "youtubeMusic/global_videos_daily")
for dt in sorted(yd.date.unique())[-4:]:
    day = yd[yd.date == dt]
    print(f"  {dt}: rows={len(day)} estimated={day.estimated.iloc[0]} exact view-count matches with snapshot={len(set(day.views_24h.dropna().astype(int)) & set(yv.metric))} top1_views={day.views_24h.iloc[0]:.0f}")
print("  snapshot top1 views:", yv.metric.iloc[0], "| snapshot rows w/ url:", yv.url.notna().sum())
yt = L(OLD, "youtubeMusic/global_tracks_weekly"); print("  tracks_weekly url non-null:", yt.url.notna().sum(), "| top3:", yt.head(3)[["title","artists","metric"]].values.tolist())

print("\n== 4. cross-platform name matching (normalised title + first artist token)")
def key(df): return set(df.title.map(norm) + "|" + df.artists.map(lambda a: norm(re.split(r",| & ", a)[0])))
for tag, root in (("old", OLD), ("new", NEW)):
    sp, spw = L(root, "spotify/global_daily"), L(root, "spotify/global_weekly"); ap = L(root, "appleMusic/us_top_songs"); dz = L(root, "deezer/top_worldwide")
    ks = key(sp)
    print(f"  [{tag}] Apple US top100 found in Spotify global daily 200: {len(key(ap)&ks)}; Apple top10 in Spotify daily top10: {len(key(ap.head(10))&key(sp.head(10)))}; top10 in Spotify top200: {len(key(ap.head(10))&ks)}; Deezer worldwide100 in Spotify200: {len(key(dz)&ks)}")
    print(f"       Apple US #1..5: {ap.head(5).title.tolist()}")
    print(f"       Spotify daily rank of Apple US top5: {[ (sp.title.map(norm)==norm(t)).idxmax()+1 if (sp.title.map(norm)==norm(t)).any() else None for t in ap.head(5).title]}")
    if root == OLD:
        ytk = L(root, "youtubeMusic/global_tracks_weekly"); print(f"       YT global tracks weekly100 in Spotify weekly200: {len(key(ytk)&key(spw))}; YT top10 in Spotify weekly top10: {len(key(ytk.head(10))&key(spw.head(10)))}")

print("\n== 5. artists column lossy? names containing commas / ampersands")
for rel in ["appleMusic/us_top_songs", "spotify/global_daily", "youtubeMusic/global_tracks_weekly"]:
    d = L(OLD, rel); print(f"  {rel}: rows with ',' {d.artists.str.contains(',').sum()}, with '&' {d.artists.str.contains('&').sum()}, e.g. {d.artists[d.artists.str.contains(',|&')].head(3).tolist()}")
sp = L(OLD, "spotify/global_daily"); print("  kworb titles carrying featured artists '(w/ ...)':", sp.title.str.contains(r"\(w/").sum(), "/200")

print("\n== 6. save() behaviour checks (in temp dir)")
sys.path.insert(0, str(REPO / "strategy/data_ext/livefetch_test/charts")); import common
with tempfile.TemporaryDirectory() as td:
    common.OUTPUT_DIR = Path(td)
    r1 = [common.make_row(1, "A", "X", 10, "streams", "u1"), common.make_row(2, "B", "Tyler, The Creator", 9, "streams", "u2")]
    print("  first save ->", common.save("p", "c", r1), "| identical resave ->", common.save("p", "c", r1))
    r2 = [dict(r1[0], metric=11), r1[1]]; print("  metric-only change ->", common.save("p", "c", r2))
    raw = (Path(td) / "p/c_history.csv").read_bytes(); print("  BOM count in history after 2 appends:", raw.count(b"\xef\xbb\xbf"), "| rows:", len(raw.splitlines()) - 1)
    print("  to_int('1.2M')=", common.to_int("1.2M"), " to_int('3.9')=", common.to_int("3.9"), " to_int('-5')=", common.to_int("-5"), " to_int('1 234')=", common.to_int("1 234"))
    print("  artists joined:", r1[1]["artists"], "-> split(', ') gives", r1[1]["artists"].split(", "))
print("  charts.log timestamps: local time, no tz. log '2026-11-15 13:28:01' vs fetched_at '2026-11-15T18:28:01+00:00' => author machine UTC-5")
