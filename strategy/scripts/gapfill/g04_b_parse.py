"""G04 step b: parse every raw Spotify GLOBAL daily source on disk into long tables of cell observations.
No network. Per-file results are cached in interim/g04_parse_cache/ (keyed by path + size), so re-runs only parse new files.
Sources:
  chart pages  : Wayback captures of kworb global_daily.html (spotify/raw/wb/global_daily, spotify/raw_kworb/wayback,
                 holiday/raw/wb/global_daily) and live copies (spotify/raw_kworb/charts/*/global_daily.html,
                 probe_spotify/kworb_global_daily.html)  -> day D rows with Streams+, 7Day, 7Day+, Total columns
  track pages  : archived (spotify/raw/wb_track, holiday/raw/wb_track, spotify/raw/g04_wb_track, spotify/raw/g08/wb_track) and live
                 (spotify/raw/kworb_track, spotify/raw_kworb/tracks/*, probe_spotify/tracks, holiday/raw/kworb_track,
                 spotify/raw/g04_kworb_track) -> 31 daily rows each (Global column)
  official     : spotify/official/raw/regional-global-daily_<date>.json.gz (charts.spotify.com; only if a G20 pull exists)
Outputs: interim/g04_obs_chart.parquet, g04_obs_track.parquet, g04_obs_official.parquet, g04_chart_captures.csv,
         g04_track_weekly_pages.parquet"""
import os, re, glob, gzip, json, hashlib, pickle, datetime as dt
import pandas as pd, numpy as np
from g04_common import DX, OUT, RAW, INT, START, parse_daily_chart, parse_track_page, parse_track_page_dash, parse_track_page_listed

CACHE = os.path.join(INT, "g04_parse_cache"); os.makedirs(CACHE, exist_ok=True)


def cached(path, fn):
    st = os.stat(path)
    k = hashlib.md5(f"{os.path.abspath(path)}|{st.st_size}{ {'parse_track_page_dash': '|dash2', 'parse_track_page_listed': '|listed1'}.get(fn.__name__, '') }".encode()).hexdigest()
    fp = os.path.join(CACHE, k + ".pkl")
    if os.path.exists(fp):
        try:
            return pickle.load(open(fp, "rb"))
        except Exception:
            pass
    res = fn(path)
    pickle.dump(res, open(fp, "wb"))
    return res


def mtime_utc(f):
    return dt.datetime.fromtimestamp(os.path.getmtime(f), dt.timezone.utc).strftime("%Y%m%d%H%M%S")


# ---------------- chart pages
files = []
for pat, kind in ((os.path.join(RAW, "wb", "global_daily", "*.html"), "wayback"),
                  (os.path.join(OUT, "raw_kworb", "wayback", "global_daily_*.html"), "wayback"),
                  (os.path.join(DX, "holiday", "raw", "wb", "global_daily", "*.html"), "wayback"),
                  (os.path.join(OUT, "raw_kworb", "charts", "*", "global_daily.html"), "live"),
                  (os.path.join(RAW, "g04_kworb_live", "global_daily_*.html"), "live_g04"),
                  (os.path.join(DX, "probe_spotify", "kworb_global_daily.html"), "live")):
    for f in glob.glob(pat):
        m = re.search(r"(\d{14})\.html$", f)
        ts = m.group(1) if (m and kind in ("wayback", "live_g04")) else mtime_utc(f)
        files.append((f, "live" if kind == "live_g04" else kind, ts))
caps, parts = [], []
for f, kind, ts in sorted(files, key=lambda x: x[2]):
    if os.path.getsize(f) < 5000:
        continue
    cdate, df = cached(f, parse_daily_chart)
    caps.append(dict(file=os.path.relpath(f, DX), kind=kind, capture_ts=ts, chart_date=cdate, n_rows=len(df)))
    if cdate is None or df.empty or cdate < START:
        continue
    parts.append(df.assign(chart_date=cdate, capture_ts=ts, page_kind=kind))
C = pd.DataFrame(caps)
C.to_csv(os.path.join(INT, "g04_chart_captures.csv"), index=False)
ch = pd.concat(parts, ignore_index=True)
ch = ch.dropna(subset=["track_id", "streams"])
ch.to_parquet(os.path.join(INT, "g04_obs_chart.parquet"), index=False)
ok = C[C.chart_date.notna() & (C.chart_date >= START)]
print("chart captures parsed", len(C), "| in window", len(ok), "| distinct chart dates", ok.chart_date.nunique(),
      "| rows", len(ch), flush=True)

# ---------------- track pages
tf = []
for pat, kind in ((os.path.join(RAW, "wb_track", "*.html"), "wayback"),
                  (os.path.join(DX, "holiday", "raw", "wb_track", "*.html"), "wayback"),
                  (os.path.join(RAW, "g04_wb_track", "*.html"), "wayback"),
                  (os.path.join(RAW, "g08", "wb_track", "*.html"), "wayback"),
                  (os.path.join(RAW, "kworb_track", "*.html"), "live"),
                  (os.path.join(OUT, "raw_kworb", "tracks", "*", "*.html"), "live"),
                  (os.path.join(DX, "probe_spotify", "tracks", "*.html"), "live"),
                  (os.path.join(DX, "probe_spotify", "kworb_track_*.html"), "live"),
                  (os.path.join(DX, "holiday", "raw", "kworb_track", "*.html"), "live"),
                  (os.path.join(RAW, "g04_kworb_track", "*.html"), "live")):
    for f in glob.glob(pat):
        b = os.path.basename(f)
        m = re.search(r"([A-Za-z0-9]{22})(?:_(\d{14}))?\.html$", b)
        if not m or os.path.getsize(f) < 3000:
            continue
        ts = m.group(2) if (kind == "wayback" and m.group(2)) else mtime_utc(f)
        tf.append((f, kind, ts, m.group(1)))
dparts, wparts, n_empty = [], [], 0
dash = []
listed = []
for i, (f, kind, ts, tid) in enumerate(tf):
    ptitle, d, w = cached(f, parse_track_page)
    L_ = cached(f, parse_track_page_listed)
    listed.append((tid, ts, kind, L_))
    # parse_track_page_dash skips the newest row (it may be half loaded); on a page whose newest row is older than
    # 3 days at capture time that row is final: no Global value there = '--'
    if L_ and L_[-1] >= START and L_[-1] <= (pd.Timestamp(ts[:8]) - pd.Timedelta(days=3)).strftime("%Y-%m-%d")             and L_[-1] not in set(d.date):
        dash.append((L_[-1], tid, ts, kind))
    for dd in cached(f, parse_track_page_dash):
        if dd >= START:
            dash.append((dd, tid, ts, kind))
    if len(d):
        d = d[d.date >= START]
        dparts.append(d.assign(track_id=tid, capture_ts=ts, page_kind=kind, page_title=ptitle, file=os.path.relpath(f, DX)))
    else:
        n_empty += 1
    if len(w):
        w = w[w.date >= START]
        wparts.append(w.assign(track_id=tid, capture_ts=ts, page_kind=kind, page_title=ptitle))
    if i % 500 == 0:
        print("  track pages", i, "/", len(tf), flush=True)
T = pd.concat(dparts, ignore_index=True)
T.to_parquet(os.path.join(INT, "g04_obs_track.parquet"), index=False)
DSH = pd.DataFrame(dash, columns=["date", "track_id", "capture_ts", "page_kind"]).drop_duplicates(["date", "track_id"])
# a '--' is only trusted when no page of the same track shows a Global value for that day
DSH = DSH[~DSH.set_index(["date", "track_id"]).index.isin(T.dropna(subset=["streams"]).set_index(["date", "track_id"]).index)]
DSH["basis"] = "track_page_global_dash"
# days WITHOUT a row in the daily table = the id was on no chart at all that day (see parse_track_page_listed):
#   interior : between two listed days            trailing : after the last listed day, up to 3 days before the capture
#   leading  : before the first listed day when the table has fewer than 31 rows (then it is the id's whole history)
# only for days that kworb has at all (listed on >= 20 pages); 404 = kworb has no page for the id (never on any chart)
from collections import Counter
dcount = Counter(d for _, _, _, L in listed for d in set(L))
kdays = sorted(d for d, n in dcount.items() if n >= 20 and d >= START)
kset = set(kdays)
absent = []
for tid, ts, kind, L in listed:
    if not L:
        continue
    Ls = set(L)
    cap_lim = (pd.Timestamp(ts[:8]) - pd.Timedelta(days=3)).strftime("%Y-%m-%d")
    for d in kdays:
        if d in Ls:
            continue
        if L[0] < d < L[-1]:
            absent.append((d, tid, ts, kind, "track_page_no_row_interior"))
        elif d > L[-1] and d <= cap_lim:
            absent.append((d, tid, ts, kind, "track_page_no_row_after_last"))
        elif d < L[0] and len(L) < 31:
            absent.append((d, tid, ts, kind, "track_page_no_row_before_first_full_history"))
for f in glob.glob(os.path.join(RAW, "g04_kworb_track", "*.404")):
    tid = os.path.basename(f)[:22]; ts = mtime_utc(f)
    cap_lim = (pd.Timestamp(ts[:8]) - pd.Timedelta(days=3)).strftime("%Y-%m-%d")
    absent += [(d, tid, ts, "live", "kworb_has_no_track_page_404") for d in kdays if d <= cap_lim]
ABS = pd.DataFrame(absent, columns=["date", "track_id", "capture_ts", "page_kind", "basis"])
ABS = ABS.sort_values(["date", "track_id", "basis"]).drop_duplicates(["date", "track_id"])
# validation of the rule: an inferred no-chart day must never have a Global value on any track page or chart page
tv = set(zip(T.dropna(subset=["streams"]).date, T.dropna(subset=["streams"]).track_id)) | set(zip(ch.chart_date, ch.track_id))
ABS["contradicted"] = [(d, t) in tv for d, t in zip(ABS.date, ABS.track_id)]
print("track-page days without a row (id on no chart):", len(ABS), "| ids", ABS.track_id.nunique(), "| by basis:", ABS.basis.value_counts().to_dict())
print("  of these, cells that DO have a Global value on some chart / track page (rule contradicted):", int(ABS.contradicted.sum()),
      ABS[ABS.contradicted].basis.value_counts().to_dict())
ABS.to_parquet(os.path.join(INT, "g04_obs_track_norow.parquet"), index=False)
DSH.to_parquet(os.path.join(INT, "g04_obs_track_dash.parquet"), index=False)
print("track-page days with Global '--' (charted in a country, not on the Global Top 200):", len(DSH), "| ids", DSH.track_id.nunique(), flush=True)
W = pd.concat(wparts, ignore_index=True)
W.to_parquet(os.path.join(INT, "g04_track_weekly_pages.parquet"), index=False)
print("track pages", len(tf), "| without Global daily rows", n_empty, "| daily rows in window", len(T),
      "| ids", T.track_id.nunique(), "| dates", T.date.min(), T.date.max(), flush=True)

# ---------------- official charts.spotify.com JSON (optional)
rows = []
for f in sorted(glob.glob(os.path.join(OUT, "official", "raw", "regional-global-daily_*.json.gz"))):
    d = re.search(r"_(\d{4}-\d{2}-\d{2})\.json", f).group(1)
    try:
        j = json.load(gzip.open(f))
    except Exception as e:
        print("  bad official file", f, e); continue
    for e in j.get("entries", []):
        ce, tm = e.get("chartEntryData", {}), e.get("trackMetadata", {})
        try:
            rows.append(dict(date=d, track_id=tm["trackUri"].split(":")[-1], rank=ce["currentRank"],
                             streams=int(ce["rankingMetric"]["value"]), title=tm.get("trackName"),
                             artist=", ".join(a["name"] for a in tm.get("artists", [])),
                             release_date=tm.get("releaseDate"), capture_ts=mtime_utc(f)))
        except Exception:
            pass
O = pd.DataFrame(rows, columns=["date", "track_id", "rank", "streams", "title", "artist", "release_date", "capture_ts"])
O.to_parquet(os.path.join(INT, "g04_obs_official.parquet"), index=False)
print("official daily files", O.date.nunique(), "rows", len(O), "| dates", O.date.min() if len(O) else None,
      O.date.max() if len(O) else None)
