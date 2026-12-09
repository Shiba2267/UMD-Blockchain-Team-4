"""G07 step a: build source catalogs from everything already on disk (no requests).

Outputs (data_ext/xwalk/work/):
  spotify_track_catalog.csv  one row per Spotify track id seen anywhere on disk
  billboard_catalog.csv      one row per Hot 100 (title, artist) string
  radio_catalog.csv          one row per kworb radio "Artist - Title" string
  apple_catalog.csv          one row per Apple/iTunes track id seen on disk
Re-runnable; picks up new files other gap-fill jobs have written since the last run.
"""
import glob, gzip, html, os, re, json
import pandas as pd
from g07_common import REPO, DX, WORK, tbase, akey

rows = []  # track_id, title, artist, featured, src, n, first, last, max_streams, best_rank


def add_df(df, src, tid="track_id", title="title", artist="artist", feat=None, date=None, streams=None, rank=None):
    df = df[df[tid].notna()].copy()
    df["_f"] = df[feat] if feat else ""
    g = df.groupby([tid, title, artist, "_f"], dropna=False)
    agg = g.size().rename("n").to_frame()
    if date:
        agg["first"] = g[date].min().astype(str).str[:10]
        agg["last"] = g[date].max().astype(str).str[:10]
    if streams:
        agg["max_streams"] = g[streams].max()
    if rank:
        agg["best_rank"] = g[rank].min()
    agg = agg.reset_index()
    for r in agg.to_dict("records"):
        rows.append(dict(track_id=r[tid], title=r[title], artist=r[artist], featured=r["_f"] if isinstance(r["_f"], str) else "",
                         src=src, n=r["n"], first=r.get("first", ""), last=r.get("last", ""),
                         max_streams=r.get("max_streams"), best_rank=r.get("best_rank")))


# --- A. team daily file
s = pd.read_csv(REPO / "YoutubeSpotify-data" / "spotify_daily.csv", encoding="utf-8-sig")
add_df(s, "team_spotify_daily_csv", feat="featured", date="date", streams="streams", rank="rank")
print("A team spotify_daily.csv ids:", s.track_id.nunique())

# --- B. every parquet under data_ext/spotify (and interim) that has track_id/title/artist
for f in sorted(glob.glob(str(DX / "spotify" / "**" / "*.parquet"), recursive=True)):
    try:
        d = pd.read_parquet(f)
    except Exception as e:
        print("  skip", f, e)
        continue
    if not {"track_id", "title", "artist"} <= set(d.columns):
        continue
    date = next((c for c in ("stream_date", "week_end_thursday", "chart_date", "date") if c in d.columns), None)
    add_df(d, "g:" + os.path.relpath(f, DX).replace("\\", "/"), date=date, streams="streams" if "streams" in d.columns else None,
           rank="rank" if "rank" in d.columns else None)
    print("B", os.path.relpath(f, DX), d.track_id.nunique())

# --- C. live collector parquets
for f in sorted(glob.glob(str(DX / "live" / "charts" / "*spotify*" / "*.parquet"))):
    d = pd.read_parquet(f)
    if {"track_id", "title", "artist"} <= set(d.columns):
        add_df(d, "g:" + os.path.relpath(f, DX).replace("\\", "/").rsplit("/", 1)[0])
        print("C", os.path.relpath(f, DX), d.track_id.nunique())

# --- D. holiday list
f = DX / "holiday" / "holiday_track_ids.csv"
if f.exists():
    d = pd.read_csv(f)
    add_df(d, "g:holiday/holiday_track_ids.csv")
    print("D holiday ids", d.track_id.nunique())

# --- E. raw kworb HTML on disk: chart pages (artist link - track link) and track pages (<title>)
ROW = re.compile(r'artist/[A-Za-z0-9]{22}\.html">([^<]*)</a>\s*-\s*<a href="[^"]*track/([A-Za-z0-9]{22})\.html">([^<]*)</a>(.*?)</div>', re.S)
TITLE = re.compile(r"<title>(.*?) - Spotify Chart History</title>", re.S)
html_files = []
for pat in ("spotify/raw*/**/*.html", "spotify/raw*/**/*.html.gz", "holiday/raw/**/*.html", "probe_spotify/**/*.html",
            "live/raw/kworb_spotify/*.html.gz", "live/raw/charts/kworb_spotify*/*.html.gz", "live/raw_probe/*.html"):
    html_files += glob.glob(str(DX / pat), recursive=True)
html_files = sorted(set(html_files))
nchart = ntrack = 0
for f in html_files:
    try:
        raw = gzip.open(f, "rb").read() if f.endswith(".gz") else open(f, "rb").read()
    except Exception as e:
        print("  unreadable", f, e)
        continue
    t = raw.decode("utf-8", "replace")
    rel = os.path.relpath(f, DX).replace("\\", "/")
    bucket = "html:" + "/".join(rel.split("/")[:3] if rel.startswith(("spotify", "holiday")) else rel.split("/")[:2])
    base = os.path.basename(f).split(".")[0]
    m = TITLE.search(t)
    if m and re.fullmatch(r"[A-Za-z0-9]{22}", base):
        at = html.unescape(m.group(1))
        # "Artist - Title": kworb joins with " - "; artist names with " - " are rare, split on the first
        a, _, ti = at.partition(" - ")
        rows.append(dict(track_id=base, title=ti, artist=a, featured="", src=bucket + "(track page)", n=1, first="", last="",
                         max_streams=None, best_rank=None))
        ntrack += 1
        continue
    got = 0
    for a, tid, ti, rest in ROW.findall(t):
        feat = html.unescape(re.sub(r"<[^>]+>", "", rest)).strip()
        feat = re.sub(r"\s+", " ", feat)
        feat = re.sub(r"^\(w/\s*|\)$", "", feat).strip()
        rows.append(dict(track_id=tid, title=html.unescape(ti), artist=html.unescape(a), featured=feat, src=bucket, n=1, first="", last="",
                         max_streams=None, best_rank=None))
        got += 1
    nchart += got > 0
print(f"E html files scanned {len(html_files)}: chart pages with rows {nchart}, track pages {ntrack}")

cat = pd.DataFrame(rows)
cat["title"] = cat.title.astype(str).str.strip()
cat["artist"] = cat.artist.astype(str).str.strip()


def first_mode(x):
    x = x[x.astype(str) != ""]
    return x.mode().iloc[0] if len(x) else ""


def join_feat(x):
    out = []
    for v in x:
        for p in re.split(r"\s*,\s*", v or ""):
            if p and p not in out:
                out.append(p)
    return ", ".join(out)


g = cat.groupby("track_id")
out = pd.DataFrame({
    "title": g.title.agg(first_mode),
    "artist": g.artist.agg(first_mode),
    "featured": g.featured.agg(join_feat),
    "title_variants": g.title.agg(lambda x: " || ".join(sorted(set(x)))),
    "n_sources": g.src.nunique(),
    "sources": g.src.agg(lambda x: " | ".join(sorted(set(x)))),
    "n_rows": g.n.sum(),
    "first_date_seen": g["first"].agg(lambda x: min([v for v in x if v] or [""])),
    "last_date_seen": g["last"].agg(lambda x: max([v for v in x if v] or [""])),
    "max_streams_seen": g.max_streams.max(),
    "best_rank_seen": g.best_rank.min(),
}).reset_index()
out["in_team_daily_csv"] = out.sources.str.contains("team_spotify_daily_csv")
out["tbase"] = out.title.map(tbase)
out["akey"] = out.artist.map(akey)
out.to_csv(WORK / "spotify_track_catalog.csv", index=False, encoding="utf-8-sig")
print("spotify_track_catalog.csv:", len(out), "track ids;", int(out.in_team_daily_csv.sum()), "in team daily csv")

# ---------------- Billboard
bb = pd.read_parquet(DX / "billboard" / "hot100_weekly.parquet")
bb["chart_date"] = pd.to_datetime(bb.chart_date)
g = bb.groupby(["title", "artist"])
bc = g.agg(first_chart_date=("chart_date", "min"), last_chart_date=("chart_date", "max"), weeks=("chart_date", "nunique"),
           peak=("rank", "min"), source=("source", "first")).reset_index()
bc["tbase"] = bc.title.map(tbase)
bc.to_csv(WORK / "billboard_catalog.csv", index=False, encoding="utf-8-sig")
print("billboard_catalog.csv:", len(bc), "title/artist strings;", bb.chart_date.min().date(), "..", bb.chart_date.max().date())

# ---------------- kworb radio
rd = pd.read_parquet(DX / "billboard" / "radio_daily.parquet")
g = rd.groupby(["artist_title_raw", "artist", "title"])
rc = g.agg(first_date=("date", "min"), last_date=("date", "max"), days=("date", "nunique"), peak_pos=("pos", "min"),
           peak_audience_m=("audience_m", "max")).reset_index()
rc["tbase"] = rc.title.map(tbase)
rc.to_csv(WORK / "radio_catalog.csv", index=False, encoding="utf-8-sig")
print("radio_catalog.csv:", len(rc), "strings;", rd.date.min().date(), "..", rd.date.max().date())

# ---------------- Apple / iTunes ids
ar = []
for f, src in ((DX / "apple" / "top100_daily.parquet", "apple_music_top100_wayback"), (DX / "apple" / "itunes_us_daily.parquet", "itunes_us_wayback")):
    if f.exists():
        d = pd.read_parquet(f)
        d = d[d.apple_id.notna()]
        g = d.groupby(["apple_id", "title"], dropna=False)
        x = g.agg(artist=("artist", lambda v: first_mode(v.dropna().astype(str))), n=("rank", "size"), best_rank=("rank", "min"),
                  first=("chart_date", "min"), last=("chart_date", "max")).reset_index()
        x["src"] = src
        ar.append(x)
for f in sorted(glob.glob(str(DX / "live" / "charts" / "*" / "*.parquet"))):
    name = f.replace("\\", "/").split("/")[-2]
    if not re.search(r"apple|itunes", name):
        continue
    d = pd.read_parquet(f)
    idc = next((c for c in ("apple_id", "itunes_id", "track_id", "id") if c in d.columns), None)
    if idc is None or "title" not in d.columns:
        print("  apple live source without id column:", name, list(d.columns)[:12])
        continue
    x = d[d[idc].notna()].rename(columns={idc: "apple_id"})
    x = x.groupby(["apple_id", "title"], dropna=False).agg(artist=("artist", "first"), n=("title", "size")).reset_index()
    x["src"] = "live:" + name
    ar.append(x)
f = DX / "calendar" / "releases.csv"
if f.exists():
    d = pd.read_csv(f)
    d = d[d.itunes_track_id.notna()]
    x = pd.DataFrame({"apple_id": d.itunes_track_id.astype("int64").astype(str), "title": d.itunes_track_name, "artist": d.itunes_artist_name,
                      "n": 1, "src": "itunes_search(g14 releases.csv)"})
    ar.append(x)
ac = pd.concat(ar, ignore_index=True)
ac["apple_id"] = ac.apple_id.astype(str).str.replace(r"\.0$", "", regex=True)
g = ac.groupby("apple_id")
ao = pd.DataFrame({"title": g.title.agg(first_mode), "artist": g.artist.agg(lambda v: first_mode(v.dropna().astype(str))),
                   "sources": g.src.agg(lambda x: " | ".join(sorted(set(x)))), "n_rows": g.n.sum()}).reset_index()
ao["tbase"] = ao.title.map(tbase)
ao.to_csv(WORK / "apple_catalog.csv", index=False, encoding="utf-8-sig")
print("apple_catalog.csv:", len(ao), "apple ids;", int((ao.artist == "").sum()), "without artist")
