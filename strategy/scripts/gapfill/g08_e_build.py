"""G08 step e: build the Spotify US daily reconstruction (no network).

Inputs (all on disk):
  interim/g08_chart_rows.parquet   kworb us_daily.html captures (Wayback + live): day D for 200 songs, Streams+, 7Day, 7Day+
  interim/g08_track_rows.parquet   kworb track pages (Wayback + live), US column of the 31-day daily table
  daily_recent_global_us.parquet   G02 (US rows)
  YoutubeSpotify-data/spotify_daily.csv   us_streams / us_rank (read-only team file)
  official/raw/regional-us-daily_*.json.gz  official Spotify charts API files left by the G20 pull (re-scanned on every
                                            run, so newly arrived files are picked up). GROUND TRUTH: used by default,
                                            highest priority, cells flagged 'official'. --no-official builds the
                                            free-source-only reconstruction (outputs get suffix _free); g08_f compares
                                            that build with the official values.
  weekly_top200_us.parquet         G03 exact weekly totals
  xwalk/song_track_ids.csv, xwalk/market_to_song.csv   G07 song keys and Polymarket contenders

Cell flags
  official        value from the official Spotify charts API file for that day (ground truth)
  observed        value printed by a free source (kworb page, Wayback copy, team csv) for that song and day
  derived_exact   arithmetic identity on printed values:
                    chart_prev_day_change : S(D-1) = Streams(D) - Streams+(D)
                    chart_7day_change     : S(D-7) = Streams(D) - 7Day+(D)
                    roll7_minus_6         : S = 7Day(D) - sum of the 6 other days of D-6..D
                    weekly_minus_6        : S = weekly chart total - sum of the 6 other days of the Fri..Thu week
                    weekly_residual_zero  : weekly total == sum of the known days, so the other days are 0
                    linear_system_roll7_weekly : unique solution of several 7Day / weekly equations taken together
  derived_approx  weekly total minus known days, split over >= 2 unknown days (weekly_residual_interp / _equal),
                  or a weekly_minus_6 value that fails a plausibility check (weekly_minus_6_suspect)
  missing         no value (method says why when known: off_daily_top200 = the song was not in the daily Top 200 that day)
  not_yet_published  day after the latest chart date on disk

Outputs: data_ext/spotify/us_daily_reconstructed.parquet, us_contender_completeness.csv, us_event_completeness.csv,
         us_daily_day_coverage.csv, g08_tables/*.csv (validation)
Usage: python g08_e_build.py [--no-official] [--tag X]   (--tag writes outputs with a suffix, for comparisons)"""
import os, sys, glob, gzip, json, re
import numpy as np, pandas as pd
from g08_common import *

USE_OFFICIAL = "--no-official" not in sys.argv
TAG = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else ("" if USE_OFFICIAL else "_free")
TAB = os.path.join(OUT, "g08_tables"); os.makedirs(TAB, exist_ok=True)
D0 = pd.Timestamp("2025-11-21")          # working window start (context for D-7)
OUT0 = pd.Timestamp("2025-11-28")        # first Friday written out (chart week that contains 2025-12-01)
HOLDOUT_AFTER = pd.Timestamp("2026-11-13")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)

# ------------------------------------------------------------------ 1. observed cells from every source
C = pd.read_parquet(os.path.join(INT, "g08_chart_rows.parquet"))
T = pd.read_parquet(os.path.join(INT, "g08_track_rows.parquet"))
obs = [C.assign(source=C.src)[["track_id", "title", "artist", "chart_date", "rank", "streams", "source", "capture_ts"]],
       T.assign(source=T.src)[["track_id", "title", "artist", "chart_date", "rank", "streams", "source", "capture_ts"]]]
G = pd.read_parquet(os.path.join(OUT, "daily_recent_global_us.parquet"))
G = G[G.region == "US"]
obs.append(pd.DataFrame(dict(track_id=G.track_id, title=G.title, artist=G.artist, chart_date=pd.to_datetime(G.stream_date), rank=G["rank"].astype(float),
                             streams=G.streams.astype(float), source="g02_" + G.source, capture_ts=pd.to_datetime(G.fetched_at, utc=True))))
g02_alias = G[G.alias_track_ids.fillna("") != ""][["track_id", "alias_track_ids"]].drop_duplicates()
S = pd.read_csv(os.path.join(REPO, "YoutubeSpotify-data", "spotify_daily.csv"), low_memory=False)
S = S[S.us_streams.notna() & S.track_id.notna()]
obs.append(pd.DataFrame(dict(track_id=S.track_id, title=S.title, artist=S.artist, chart_date=pd.to_datetime(S.date), rank=S.us_rank, streams=S.us_streams,
                             source="team_spotify_daily_csv", capture_ts=pd.NaT)))
n_off = 0
if USE_OFFICIAL:
    rows = []
    for f in sorted(glob.glob(os.path.join(OUT, "official", "raw", "regional-us-daily_*.json.gz"))):
        d = re.search(r"_(\d{4}-\d{2}-\d{2})\.json", f).group(1)
        try:
            js = json.loads(gzip.open(f).read())
        except Exception as ex:
            print("  official file unreadable (skipped, maybe still being written):", os.path.basename(f), repr(ex)[:60]); continue
        fd = (js.get("displayChart", {}).get("date") or d)[:10]
        if fd != d:
            print("  official file date mismatch (skipped):", os.path.basename(f), fd); continue
        ts = pd.Timestamp(os.path.getmtime(f), unit="s", tz="UTC").floor("s")
        for e in js.get("entries", []):
            ce, tm = e.get("chartEntryData", {}), e.get("trackMetadata", {})
            rm = ce.get("rankingMetric", {})
            if rm.get("type") != "STREAMS" or not tm.get("trackUri"):
                continue
            rows.append((tm["trackUri"].split(":")[-1], tm.get("trackName"), (tm.get("artists") or [{}])[0].get("name"), pd.Timestamp(d),
                         float(ce.get("currentRank")), float(rm["value"]), "spotify_official_api", ts))
        n_off += 1
    if rows:
        obs.append(pd.DataFrame(rows, columns=["track_id", "title", "artist", "chart_date", "rank", "streams", "source", "capture_ts"]))
O = pd.concat(obs, ignore_index=True)
O["capture_ts"] = pd.to_datetime(O.capture_ts, utc=True)
O = O[O.chart_date >= D0].dropna(subset=["track_id", "streams"])
LAST = O.chart_date.max()
print(f"observed source rows {len(O)} | official US daily files used {n_off} | window {D0.date()} .. {LAST.date()}")
print(O.groupby("source").agg(rows=("streams", "size"), dates=("chart_date", "nunique"), tracks=("track_id", "nunique"),
                              d0=("chart_date", "min"), d1=("chart_date", "max")).to_string())

# ------------------------------------------------------------------ 2. song entities (track ids -> song)
W = pd.read_parquet(os.path.join(OUT, "weekly_top200_us.parquet"))
W["week_end_thursday"] = pd.to_datetime(W.week_end_thursday)
W = W[(W.week_end_thursday >= D0) & W.quality.isin(["direct", "derived_next_week", "track_page", "track_page_archived"]) & W.streams.notna() & W["rank"].notna()]
XT = pd.read_csv(os.path.join(DX, "xwalk", "song_track_ids.csv"))
M = pd.read_csv(os.path.join(DX, "xwalk", "market_to_song.csv"), low_memory=False)
M = M[(M.family == "spotify_us") & M.has_price_history]

names = pd.concat([O[["track_id", "title", "artist", "chart_date"]],
                   W.assign(chart_date=W.week_end_thursday)[["track_id", "title", "artist", "chart_date"]]]).dropna(subset=["title"])
names = names.sort_values("chart_date").drop_duplicates("track_id", keep="last").set_index("track_id")
ids = set(O.track_id) | set(W.track_id) | set(XT.track_id)
for a in W.alias_track_ids.dropna():
    ids |= set(str(a).replace("|", ",").split(","))
ids.discard("")
parent = {i: i for i in ids}


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x


def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb:
        parent[rb] = ra


named = XT[XT.role == "named_version"]
other_ids = set(XT[XT.role != "named_version"].track_id)
for k, g in named.groupby("song_key"):
    l = list(g.track_id)
    for b in l[1:]:
        union(l[0], b)
for r in W[W.alias_track_ids.notna()].itertuples():
    for b in str(r.alias_track_ids).replace("|", ",").split(","):
        if b and b not in other_ids and r.track_id not in other_ids:
            union(r.track_id, b)
for r in g02_alias.itertuples():
    for b in str(r.alias_track_ids).replace("|", ",").split(","):
        if b in parent and b not in other_ids and r.track_id not in other_ids:
            union(r.track_id, b)
# an official chart entry and a free-source row with the same date, rank and stream count are the same chart entry: kworb
# files a re-issued / featured version under its own canonical track id (e.g. official 26m4l5G7... = kworb 3XmwAZpI...)
_of = O[(O.source == "spotify_official_api") & O["rank"].notna()][["chart_date", "rank", "streams", "track_id"]]
_fr = O[(O.source != "spotify_official_api") & O["rank"].notna()][["chart_date", "rank", "streams", "track_id"]].drop_duplicates()
_pr = _of.merge(_fr, on=["chart_date", "rank", "streams"], suffixes=("_off", "_free"))
_pr = _pr[_pr.track_id_off != _pr.track_id_free].groupby(["track_id_off", "track_id_free"]).size().reset_index(name="n_days")
for r in _pr.itertuples():
    union(r.track_id_free, r.track_id_off)
print(f"official track ids unified with a different kworb track id through identical (date, rank, streams) rows: {len(_pr)} id pairs")
if len(_pr):
    _pr.assign(source="spotify_official_api vs kworb rows").to_csv(os.path.join(TAB, f"official_id_aliases{TAG}.csv"), index=False)
# same normalised title + lead artist -> same song, unless the two id clusters show different values on a shared date
ov = O.groupby(["track_id", "chart_date"]).streams.max()
nk = {i: nkey(names.title.get(i), names.artist.get(i)) for i in ids if i in names.index}
xkey = dict(zip(named.track_id, named.song_key))
for i, k in xkey.items():
    nk[i] = k
bykey = {}
for i, k in nk.items():
    if i not in other_ids and k.strip("|"):
        bykey.setdefault(k, []).append(i)
series = {i: g.droplevel(0) for i, g in ov.groupby(level=0)}
n_split = 0
for k, l in bykey.items():
    if len(l) < 2:
        continue
    l = sorted(l, key=lambda i: (i not in xkey, -len(series.get(i, []))))
    for b in l[1:]:
        merged = False
        for a in l:
            if a == b:
                break
            if find(a) == find(b):
                merged = True; break
            ca = pd.concat([series[i] for i in ids if find(i) == find(a) and i in series]) if any(find(i) == find(a) and i in series for i in l) else pd.Series(dtype=float)
            sb = series.get(b, pd.Series(dtype=float))
            ca = ca.groupby(level=0).max()
            j = pd.concat([ca.rename("a"), sb.rename("b")], axis=1, sort=True).dropna()
            if len(j) == 0 or (j.a == j.b).all():
                union(a, b); merged = True; break
        if not merged:
            n_split += 1
ent_of = {i: find(i) for i in ids}
members = {}
for i, e in ent_of.items():
    members.setdefault(e, []).append(i)
ent_key, used = {}, {}
for e, l in sorted(members.items(), key=lambda kv: -sum(len(series.get(i, [])) for i in kv[1])):
    xk = [xkey[i] for i in l if i in xkey]
    if xk:
        k = xk[0]
    else:
        ks = [nk.get(i, "") for i in l]
        k = max(set(ks), key=ks.count) if ks else ""
        if l[0] in other_ids or not k.strip("|"):
            k = (k or "unknown") + "#" + l[0]
    if k in used:
        k = k + "#" + sorted(l)[0]
    used[k] = e; ent_key[e] = k
O["song_key"] = O.track_id.map(lambda i: ent_key[ent_of[i]])
print(f"track ids {len(ids)} -> songs {len(members)} | songs with >1 id {sum(len(l) > 1 for l in members.values())} | same-name ids kept apart (conflicting values) {n_split}")

# ------------------------------------------------------------------ 3. one observed value per (song, day)
PRI = {"spotify_official_api": 0, "wayback_kworb_us_daily": 1, "kworb_live_us_daily": 1, "wayback_kworb_track_page": 2, "kworb_live_track_page": 2,
       "team_spotify_daily_csv": 4}
O["pri"] = O.source.map(lambda s: PRI.get(s, 3))
g = O.groupby(["song_key", "chart_date"])
cell = g.agg(streams=("streams", "max"), n_vals=("streams", "nunique"), n_sources=("source", "nunique"), min_streams=("streams", "min")).reset_index()
# best-priority source wins; if a song has two track ids on the chart that day, the larger entry is the song's value
best = O.sort_values(["pri", "streams", "capture_ts"], ascending=[True, False, True]).drop_duplicates(["song_key", "chart_date"])[["song_key", "chart_date", "track_id", "rank", "source", "capture_ts", "streams"]]
cell = cell.merge(best.rename(columns={"streams": "best_streams"}), on=["song_key", "chart_date"])
conf = cell[cell.n_vals > 1]
print(f"observed (song, day) cells {len(cell)} | cells seen in >=2 source types {int((cell.n_sources > 1).sum())} | cells with conflicting values {len(conf)}")
if len(conf):
    conf.assign(rel=(conf.streams - conf.min_streams) / conf.streams).to_csv(os.path.join(TAB, f"observed_conflicts{TAG}.csv"), index=False)
    print("  conflicts: max relative spread %.5f ; the value of the best-priority source is kept (file g08_tables/observed_conflicts.csv)" % ((conf.streams - conf.min_streams) / conf.streams).max())
cell["streams"] = cell.best_streams

dates = pd.date_range(D0, LAST + pd.Timedelta(days=(3 - LAST.day_of_week) % 7))      # up to the Thursday closing the last week
di = {d: i for i, d in enumerate(dates)}
songs = sorted(set(ent_key.values()))
si = {s: i for i, s in enumerate(songs)}
nS, nD = len(songs), len(dates)
V = np.full((nS, nD), np.nan)
F = np.zeros((nS, nD), dtype=np.int8)          # 0 none, 1 observed, 2 derived_exact, 3 derived_approx
METH = np.full((nS, nD), "", dtype=object)
SRC = np.full((nS, nD), "", dtype=object)
OFF = np.zeros((nS, nD), dtype=bool)           # known NOT in the daily Top 200
ii = cell.song_key.map(si).values; jj = cell.chart_date.map(di).values
V[ii, jj] = cell.streams.values; F[ii, jj] = 1; SRC[ii, jj] = cell.source.values; METH[ii, jj] = "printed"
published = np.array([d <= LAST for d in dates])

# days with a full Top 200 on disk -> everything else is off the chart that day; floor = rank-200 streams
C["song_key"] = C.track_id.map(lambda i: ent_key[ent_of[i]])
full_days = {}
for d, gdf in O[O["rank"].notna()].groupby("chart_date"):
    if gdf["rank"].nunique() >= 200:
        full_days[d] = gdf.streams.min()
for d, fl in full_days.items():
    j = di[d]
    OFF[:, j] = F[:, j] == 0
floor = pd.Series(full_days).reindex(dates)
floor_near = floor.copy()
for k in (1, 2, 3):
    floor_near = floor_near.fillna(floor.shift(k)).fillna(floor.shift(-k))
print(f"days with all 200 ranks observed: {len(full_days)} of {int(published.sum())} published days in the working window")

# chart status from track pages: inside a page's daily-table window, a day without a US cell = outside the US Top 200
ON = F > 0                                     # known to be in the daily Top 200
WN = pd.read_parquet(os.path.join(INT, "g08_track_windows.parquet"))
n_off_tp = n_contra = 0
for r in WN.itertuples():
    if r.track_id not in ent_of:
        continue
    e = ent_of[r.track_id]
    s_ = si[ent_key[e]]
    j0, j1 = di.get(max(r.win_start, D0)), di.get(min(r.win_end, dates[-1]))
    if j0 is None or j1 is None or j1 < j0:
        continue
    seg = slice(j0, j1 + 1)
    if len(members[e]) > 1:                    # several ids: another id may hold the chart row on those days
        continue
    n_off_tp += int(((F[s_, seg] == 0) & ~OFF[s_, seg]).sum())
    OFF[s_, seg] |= F[s_, seg] == 0
# chart status from the Days column of two successive chart captures of the same track id
n_on_days = n_off_days = 0
for tid, gdf in C.dropna(subset=["days_on_chart"]).sort_values("chart_date").drop_duplicates(["track_id", "chart_date"]).groupby("track_id"):
    if len(gdf) < 2:
        continue
    s_ = si[ent_key[ent_of[tid]]]
    dd = gdf.chart_date.values; nn = gdf.days_on_chart.values
    for a_, b_, na, nb in zip(dd[:-1], dd[1:], nn[:-1], nn[1:]):
        gap = int((b_ - a_) / np.timedelta64(1, "D")); k = int(nb - na)
        if gap <= 1:
            continue
        seg = slice(di[pd.Timestamp(a_)] + 1, di[pd.Timestamp(b_)])
        if k == gap:
            n_on_days += int((~ON[s_, seg]).sum()); ON[s_, seg] = True
        elif k == 1 and len(members[ent_of[tid]]) == 1:
            n_off_days += int(((F[s_, seg] == 0) & ~OFF[s_, seg]).sum()); OFF[s_, seg] |= F[s_, seg] == 0
n_contra = int((OFF & (F > 0)).sum())
OFF &= ~ON
print(f"chart status without a value: off-chart days from track-page windows {n_off_tp}, from the Days column {n_off_days}; "
      f"on-chart days (value unknown) from the Days column {n_on_days}; contradictions with observed values {n_contra}")

# ------------------------------------------------------------------ 4. exact derivations from chart-page change columns
val = []          # leave-one-out style validation records


def put(s, j, v, flag, meth, src):
    V[s, j] = v; F[s, j] = flag; METH[s, j] = meth; SRC[s, j] = src


n_prev = n_d7 = 0
chk = {"chart_prev_day_change": [0, 0], "chart_7day_change": [0, 0]}
for r in C.itertuples():
    s = si[r.song_key]
    for lag, chg, meth in ((1, r.streams_chg, "chart_prev_day_change"), (7, r.roll7_chg, "chart_7day_change")):
        d = r.chart_date - pd.Timedelta(days=lag)
        if d not in di:
            continue
        j = di[d]
        if chg is None or pd.isna(chg):
            if lag == 1 and r.pos_chg_txt in ("RE", "NEW"):
                OFF[s, j] = F[s, j] == 0
            continue
        v = r.streams - chg
        if v <= 0:
            if lag == 7 and F[s, j] == 0:
                OFF[s, j] = True
            continue
        if F[s, j] == 1:
            chk[meth][0] += 1; chk[meth][1] += int(V[s, j] == v)
        elif F[s, j] == 0:
            put(s, j, v, 2, meth, f"{r.src}:{r.chart_date.date()}")
            n_prev += lag == 1; n_d7 += lag == 7
        elif F[s, j] == 2 and V[s, j] != v:
            print("  WARN two exact derivations disagree", r.song_key, d.date(), V[s, j], v)
print(f"derived from Streams+: {n_prev} cells (identity checked on {chk['chart_prev_day_change'][0]} observed cells, equal in {chk['chart_prev_day_change'][1]})")
print(f"derived from 7Day+   : {n_d7} cells (identity checked on {chk['chart_7day_change'][0]} observed cells, equal in {chk['chart_7day_change'][1]})")

# ------------------------------------------------------------------ 5. rolling 7Day and weekly-total solves
R7 = [(si[r.song_key], di[r.chart_date], r.roll7, r.src, r.chart_date) for r in C.itertuples() if r.roll7 == r.roll7 and di[r.chart_date] >= 6]
# validation of the 7Day identity on fully observed windows
a = b = 0
for s, j, R, _, _ in R7:
    w = slice(j - 6, j + 1)
    if (F[s, w] == 1).all():
        a += 1; b += int(V[s, w].sum() == R)
print(f"7Day identity: {a} windows with 7 observed days, 7Day == sum in {b}")

Wk = W.copy()
Wk["song_key"] = Wk.track_id.map(lambda i: ent_key[ent_of[i]])
wk = Wk.groupby(["song_key", "week_end_thursday"]).agg(weekly_streams=("streams", "max"), weekly_rank=("rank", "min"), n_weekly_rows=("streams", "size"),
                                                         weekly_track_id=("track_id", "first"), weekly_quality=("quality", "first")).reset_index()
wk = wk[wk.week_end_thursday.isin(dates)]
print(f"weekly totals: {len(wk)} song-weeks, {wk.week_end_thursday.nunique()} weeks {wk.week_end_thursday.min().date()} .. {wk.week_end_thursday.max().date()} | song-weeks with 2 weekly rows (id split) {int((wk.n_weekly_rows > 1).sum())}")
WK = [(si[r.song_key], di[r.week_end_thursday], float(r.weekly_streams), r.n_weekly_rows) for r in wk.itertuples() if di[r.week_end_thursday] >= 6]
# validation of the weekly identity on song-weeks with 7 observed days
rows = []
for s, j, tot, nr in WK:
    w = slice(j - 6, j + 1)
    if (F[s, w] == 1).all():
        rows.append((songs[s], dates[j], tot, V[s, w].sum(), nr))
wv = pd.DataFrame(rows, columns=["song_key", "week_end_thursday", "weekly_streams", "sum7_observed", "n_weekly_rows"])
wv["rel_diff"] = (wv.sum7_observed - wv.weekly_streams) / wv.weekly_streams
wv.to_csv(os.path.join(TAB, f"weekly_identity_check{TAG}.csv"), index=False)
print(f"weekly identity: {len(wv)} song-weeks with 7 observed days | exactly equal {int((wv.rel_diff == 0).sum())} | within 0.1% {int((wv.rel_diff.abs() <= 1e-3).sum())} | "
      f"within 1% {int((wv.rel_diff.abs() <= 1e-2).sum())} | worst {wv.rel_diff.abs().max():.4f}")
print("  off by more than 0.1%:"); print(wv[wv.rel_diff.abs() > 1e-3].sort_values("rel_diff").to_string(index=False))
bad_weekly = {(si[r.song_key], di[r.week_end_thursday]) for r in wv[wv.rel_diff.abs() > 1e-3].itertuples()}


def roll_pass(stage):
    n = 0
    for s, j, R, src, cd in R7:
        w = np.arange(j - 6, j + 1)
        f = F[s, w]
        unk = w[(f == 0) | (f == 3)]
        miss = [x for x in unk if not OFF[s, x]]          # off-chart days are not part of a 7Day total
        if len(miss) != 1:
            continue
        m = miss[0]
        tot = 0.0; ok = True
        for x in w:
            if x == m or (x in unk):
                continue
            if METH[s, x].startswith(("weekly_minus_6", "weekly_residual_zero")):
                # a weekly solve may sit on a day the song was off the daily chart (not counted in 7Day)
                if OFF[s, x]:
                    continue
                fl = floor_near.iloc[x]
                if not (fl == fl and V[s, x] >= 1.05 * fl):
                    ok = False; break
            tot += V[s, x]
        if not ok:
            continue
        v = R - tot
        if v <= 0:
            if v == 0 and not ON[s, m]:
                OFF[s, m] = True
            continue
        fl = floor_near.iloc[m]
        if fl == fl and v < 0.9 * fl:      # below the Top-200 floor: an input was probably an off-chart day; do not trust
            continue
        put(s, m, v, 2, "roll7_minus_6", f"{src}:{cd.date()}"); ON[s, m] = True; n += 1
    return n


def zero_pass():
    """7Day total fully explained by the known days -> every other day of the window was outside the Top 200."""
    n = 0
    for s, j, R, src, cd in R7:
        w = np.arange(j - 6, j + 1)
        unk = [x for x in w if F[s, x] in (0, 3) and not OFF[s, x]]
        if len(unk) < 2 or any(METH[s, x].startswith("weekly") or METH[s, x].startswith("linear") for x in w):
            continue
        if R - V[s, [x for x in w if F[s, x] in (1, 2)]].sum() == 0 and not ON[s, unk].any():
            OFF[s, unk] = True; n += len(unk)
    return n


def week_pass():
    n = 0
    for s, j, tot, nr in WK:
        w = np.arange(j - 6, j + 1)
        if not published[w].all() or (s, j) in bad_weekly:
            continue
        f = F[s, w]
        miss = w[(f == 0) | (f == 3)]
        if len(miss) >= 1 and nr == 1 and tot - V[s, w[(f == 1) | (f == 2)]].sum() == 0 and not ON[s, miss].any():
            for m in miss:                  # weekly total fully explained: the other days had no streams (not yet released / id not active)
                put(s, m, 0.0, 2, "weekly_residual_zero", "weekly_top200_us"); n += 1
            continue
        if len(miss) != 1:
            continue
        m = miss[0]
        v = tot - V[s, [x for x in w if x != m]].sum()
        if v <= 0:
            continue
        others = V[s, [x for x in w if x != m]]
        suspect = nr > 1 or v > 2.5 * others.max() or v < 0.4 * others.min()
        if OFF[s, m]:                       # known off the daily chart: value must be below the floor
            fl = floor_near.iloc[m]
            suspect = nr > 1 or (fl == fl and v > 1.02 * fl)
        if suspect:
            put(s, m, v, 3, "weekly_minus_6_suspect", "weekly_top200_us"); continue
        put(s, m, v, 2, "weekly_minus_6", "weekly_top200_us"); n += 1
    return n


def system_pass():
    """Joint solve per song: all 7Day windows and weekly totals that still contain unknown days form a linear system; an
    unknown is accepted when the system determines it uniquely (zero null-space component), the equations are met to
    within 1 stream and the value is plausible next to the song's known days."""
    n = 0
    eq_by_song = {}
    for s, j, R, src, cd in R7:
        w = np.arange(j - 6, j + 1)
        if ((F[s, w] == 0) | (F[s, w] == 3)).sum() >= 2:
            eq_by_song.setdefault(s, []).append(("r", w, R))
    for s, j, tot, nr in WK:
        w = np.arange(j - 6, j + 1)
        if nr == 1 and published[w].all() and (s, j) not in bad_weekly and ((F[s, w] == 0) | (F[s, w] == 3)).sum() >= 2:
            eq_by_song.setdefault(s, []).append(("w", w, tot))
    for s, eqs in eq_by_song.items():
        if len(eqs) < 2:
            continue
        unk = sorted({x for _, w, _ in eqs for x in w if F[s, x] in (0, 3)})
        col = {x: i for i, x in enumerate(unk)}
        A = np.zeros((len(eqs), len(unk))); b = np.zeros(len(eqs)); ok_rows = []
        for i, (kind, w, tot) in enumerate(eqs):
            rhs = tot; good = True
            for x in w:
                if x in col:
                    if kind == "r" and OFF[s, x]:
                        continue                      # off the daily chart: not part of a 7Day total
                    if kind == "r" and not ON[s, x]:
                        good = False; break           # chart status unknown: the 7Day equation is not usable
                    A[i, col[x]] = 1.0
                else:
                    if kind == "r" and METH[s, x].startswith(("weekly_minus_6", "weekly_residual_zero")):
                        if OFF[s, x]:
                            continue
                        fl = floor_near.iloc[x]
                        if not (fl == fl and V[s, x] >= 1.05 * fl):
                            good = False; break
                    rhs -= V[s, x]
            if good:
                b[i] = rhs; ok_rows.append(i)
        if len(ok_rows) < 2:
            continue
        A = A[ok_rows]; b = b[ok_rows]
        U_, sv, Vt = np.linalg.svd(A, full_matrices=True)
        rank = int((sv > 1e-9).sum())
        null = Vt[rank:]
        x0 = np.linalg.lstsq(A, b, rcond=None)[0]
        if np.abs(A @ x0 - b).max() > 1.0:
            continue                                  # inconsistent equations (an off-chart day somewhere): trust nothing
        det = np.abs(null).max(axis=0) < 1e-9 if len(null) else np.ones(len(unk), dtype=bool)
        det &= np.abs(A).sum(axis=0) > 0
        for x, i in col.items():
            if not det[i]:
                continue
            v = float(np.round(x0[i]))
            near = [V[s, y] for y in range(max(0, x - 7), min(nD, x + 8)) if F[s, y] in (1, 2)]
            if v <= 0 or not near or v > 2.5 * max(near) or v < 0.4 * min(near):
                continue
            fl = floor_near.iloc[x]
            if fl == fl and not OFF[s, x] and v < 0.9 * fl:
                continue
            put(s, x, v, 2, "linear_system_roll7_weekly", "kworb_us_daily_7day+weekly_top200_us"); n += 1
    return n


n_r1 = n_zero = 0
while True:
    k = roll_pass(1); z = zero_pass(); n_r1 += k; n_zero += z
    if not (k or z):
        break
print(f"off-chart days inferred from fully explained 7Day totals: {n_zero}")
n_w = n_r2 = n_sys = 0
while True:
    a_ = week_pass(); b_ = roll_pass(2)
    c_ = system_pass() if not (a_ or b_) else 0
    n_w += a_; n_r2 += b_; n_sys += c_
    if not (a_ or b_ or c_):
        break
print(f"solved jointly from several 7Day/weekly equations: {n_sys} cells")
print(f"solved from 7Day totals: {n_r1} cells (before weekly solves) + {n_r2} (after) | solved from weekly totals: {n_w} cells | suspect weekly solves kept as approx: {int((METH == 'weekly_minus_6_suspect').sum())}")

# leave-one-out validation of the two solves on observed cells
rng = np.random.default_rng(7)
lo = {"roll7_minus_6": [0, 0, 0.0], "weekly_minus_6": [0, 0, 0.0]}
for s, j, R, _, _ in R7:
    w = np.arange(j - 6, j + 1)
    if (F[s, w] == 1).all():
        m = rng.choice(w); v = R - V[s, [x for x in w if x != m]].sum()
        lo["roll7_minus_6"][0] += 1; lo["roll7_minus_6"][1] += int(v == V[s, m]); lo["roll7_minus_6"][2] = max(lo["roll7_minus_6"][2], abs(v - V[s, m]) / V[s, m])
loo_rows = []
for s, j, tot, nr in WK:
    w = np.arange(j - 6, j + 1)
    if (F[s, w] == 1).all() and nr == 1:
        m = rng.choice(w); v = tot - V[s, [x for x in w if x != m]].sum()
        loo_rows.append((songs[s], dates[m], V[s, m], v))
lw = pd.DataFrame(loo_rows, columns=["song_key", "stream_date", "observed", "solved"])
lw["rel_err"] = (lw.solved - lw.observed) / lw.observed
lw.to_csv(os.path.join(TAB, f"weekly_solve_leave_one_out{TAG}.csv"), index=False)
print(f"leave-one-out, 7Day solve: {lo['roll7_minus_6'][0]} cells, exact {lo['roll7_minus_6'][1]}, worst rel err {lo['roll7_minus_6'][2]:.5f}")
print(f"leave-one-out, weekly solve: {len(lw)} cells | exact {int((lw.rel_err == 0).sum())} | within 0.5% {int((lw.rel_err.abs() <= 5e-3).sum())} | within 2% {int((lw.rel_err.abs() <= 2e-2).sum())} | "
      f"median abs err {lw.rel_err.abs().median():.5f} | p99 {lw.rel_err.abs().quantile(.99):.4f} | worst {lw.rel_err.abs().max():.4f}")

# ------------------------------------------------------------------ 6. approximate fill: weekly residual over >= 2 unknown days
n_ap = n_apw = 0
neg = []
for s, j, tot, nr in WK:
    w = np.arange(j - 6, j + 1)
    if not published[w].all():
        continue
    f = F[s, w]
    miss = w[f == 0]
    if len(miss) < 2:
        continue
    known = V[s, w[f > 0]].sum() if (f > 0).any() else 0.0
    resid = tot - known
    if resid <= 0:
        neg.append((songs[s], dates[j], tot, known)); continue
    wts = []
    for m in miss:
        lo_, hi_ = None, None
        for k in range(1, 11):
            if lo_ is None and m - k >= 0 and F[s, m - k] in (1, 2):
                lo_ = (k, V[s, m - k])
            if hi_ is None and m + k < nD and F[s, m + k] in (1, 2):
                hi_ = (k, V[s, m + k])
        if lo_ and hi_:
            t = lo_[0] / (lo_[0] + hi_[0]); wts.append(np.exp((1 - t) * np.log(lo_[1]) + t * np.log(hi_[1])))
        elif lo_ or hi_:
            wts.append((lo_ or hi_)[1])
        else:
            wts.append(np.nan)
    wts = np.array(wts)
    for q, m in enumerate(miss):
        fl = floor_near.iloc[m]
        if OFF[s, m] and fl == fl and (np.isnan(wts[q]) or wts[q] > 0.95 * fl):
            wts[q] = 0.95 * fl                 # known outside the Top 200: at most the rank-200 level
    meth = "weekly_residual_interp"
    if np.isnan(wts).all():
        wts = np.ones(len(miss)); meth = "weekly_residual_equal"
    else:
        wts = np.where(np.isnan(wts), np.nanmean(wts), wts)
    alloc = resid * wts / wts.sum()
    for m, v in zip(miss, alloc):
        put(s, m, v, 3, f"{meth}_{len(miss)}unknown", "weekly_top200_us"); n_ap += 1
    n_apw += 1
print(f"approximate cells from weekly residuals: {n_ap} in {n_apw} song-weeks | song-weeks where known days already exceed the weekly total (left missing): {len(neg)}")
pd.DataFrame(neg, columns=["song_key", "week_end_thursday", "weekly_streams", "sum_known_days"]).to_csv(os.path.join(TAB, f"weekly_total_below_known_days{TAG}.csv"), index=False)

# ------------------------------------------------------------------ 7. long output
week_end = np.array([d + pd.Timedelta(days=(3 - d.day_of_week) % 7) for d in dates])
wk_idx = wk.set_index(["song_key", "week_end_thursday"])
cont = M[["song_key", "tracking_week_thu"]].drop_duplicates()
cont["tracking_week_thu"] = pd.to_datetime(cont.tracking_week_thu)
cont_set = set(zip(cont.song_key, cont.tracking_week_thu))
grid = np.zeros((nS, nD), dtype=bool)
grid |= F > 0
for s, j, tot, nr in WK:
    grid[s, j - 6:j + 1] = True
for k, t in cont_set:
    if k in si and t in di:
        grid[si[k], di[t] - 6:di[t] + 1] = True
grid[:, dates < OUT0] = False
cell_i = cell.set_index(["song_key", "chart_date"])
ss, jj = np.nonzero(grid)
FL = np.array(["missing", "observed", "derived_exact", "derived_approx"])
out = pd.DataFrame(dict(stream_date=dates[jj], week_end_thursday=week_end[jj], day_of_week_idx=((dates[jj].day_of_week - 4) % 7) + 1,
                        song_key=np.array(songs, dtype=object)[ss], us_streams=np.round(V[ss, jj]), flag=FL[F[ss, jj]], method=METH[ss, jj], source=SRC[ss, jj]))
out.loc[(out.flag == "observed") & (out.source == "spotify_official_api"), "flag"] = "official"
out.loc[(out.flag == "missing") & ~published[jj], "flag"] = "not_yet_published"
out.loc[(out.flag == "missing") & OFF[ss, jj], "method"] = "off_daily_top200"
out.loc[(out.flag == "missing") & (out.method == ""), "method"] = "no_source"
out = out.merge(cell[["song_key", "chart_date", "track_id", "rank", "n_sources", "n_vals", "capture_ts"]].rename(
    columns={"chart_date": "stream_date", "rank": "us_rank", "n_sources": "n_obs_sources", "capture_ts": "source_capture_ts"}), on=["song_key", "stream_date"], how="left")
out["obs_conflict"] = out.n_vals.fillna(1) > 1
out = out.drop(columns="n_vals")
out = out.merge(wk[["song_key", "week_end_thursday", "weekly_streams", "weekly_rank", "n_weekly_rows", "weekly_track_id"]], on=["song_key", "week_end_thursday"], how="left")
prim = O.groupby("song_key").track_id.agg(lambda x: x.value_counts().index[0])
key_e = {v: k for k, v in ent_key.items()}
out["track_id"] = out.track_id.fillna(out.weekly_track_id).fillna(out.song_key.map(prim)).fillna(out.song_key.map(lambda k: sorted(members[key_e[k]])[0]))
out["all_track_ids"] = out.song_key.map(lambda k: "|".join(sorted(members[key_e[k]])))
nm = names.reindex(out.track_id.values)
out["title"] = nm.title.values; out["artist"] = nm.artist.values
xs = XT.drop_duplicates("track_id").set_index("track_id")
out["title"] = out.title.fillna(pd.Series(xs.spotify_title.reindex(out.track_id.values).values, index=out.index))
out["artist"] = out.artist.fillna(pd.Series(xs.spotify_artist.reindex(out.track_id.values).values, index=out.index))
out["is_pm_us_contender_week"] = [(k, w) in cont_set for k, w in zip(out.song_key, out.week_end_thursday)]
out["is_holdout_week"] = out.week_end_thursday > HOLDOUT_AFTER
fl = floor.rename("day_rank200_streams").rename_axis("stream_date").reset_index()
out = out.merge(fl, on="stream_date", how="left")
out["day_full_top200_observed"] = out.day_rank200_streams.notna()
out["quality"] = out.flag.map({"official": "official_spotify_charts_api", "observed": "printed_by_source", "derived_exact": "exact_identity_on_printed_values", "derived_approx": "approximate_weekly_constrained",
                               "missing": "no_value", "not_yet_published": "no_value"})
out.loc[out.obs_conflict, "quality"] += "|free_sources_printed_a_different_value"
bw = {(songs[s], dates[j]) for s, j in bad_weekly}
out.loc[[(k, w) in bw for k, w in zip(out.song_key, out.week_end_thursday)], "quality"] += "|weekly_total_differs_from_sum_of_days"
out["us_streams"] = out.us_streams.astype("Int64"); out["us_rank"] = out.us_rank.astype("Int64")
out["weekly_streams"] = out.weekly_streams.astype("Int64"); out["weekly_rank"] = out.weekly_rank.astype("Int64"); out["n_obs_sources"] = out.n_obs_sources.astype("Int64")
out["day_rank200_streams"] = out.day_rank200_streams.astype("Int64")
cols = ["stream_date", "week_end_thursday", "day_of_week_idx", "song_key", "track_id", "title", "artist", "us_rank", "us_streams", "flag", "method", "source",
        "source_capture_ts", "n_obs_sources", "obs_conflict", "quality", "weekly_streams", "weekly_rank", "is_pm_us_contender_week", "is_holdout_week",
        "day_full_top200_observed", "day_rank200_streams", "all_track_ids"]
out = out[cols].sort_values(["stream_date", "us_streams", "song_key"], ascending=[True, False, True]).reset_index(drop=True)
assert not out.duplicated(["stream_date", "song_key"]).any()
out.to_parquet(os.path.join(OUT, f"us_daily_reconstructed{TAG}.parquet"), index=False)
print(f"\nus_daily_reconstructed{TAG}.parquet rows {len(out)} | songs {out.song_key.nunique()} | {out.stream_date.min().date()} .. {out.stream_date.max().date()}")
print(out.flag.value_counts().to_string())
print(out.groupby(["flag", "method"]).size().to_string())

# per-day coverage
tgt = out[(out.stream_date >= START) & (out.stream_date <= LAST)]
dc = tgt.groupby("stream_date").agg(n_official=("flag", lambda x: (x == "official").sum()), n_observed=("flag", lambda x: (x == "observed").sum()), n_derived_exact=("flag", lambda x: (x == "derived_exact").sum()),
                                    n_derived_approx=("flag", lambda x: (x == "derived_approx").sum()), n_missing=("flag", lambda x: (x == "missing").sum()),
                                    full_top200_observed=("day_full_top200_observed", "first")).reset_index()
r10 = tgt[tgt.us_rank.notna() & (tgt.us_rank <= 10)].groupby("stream_date").us_rank.nunique().rename("n_top10_ranks_observed")
dc = dc.merge(r10, on="stream_date", how="left").fillna({"n_top10_ranks_observed": 0})
# weekly top-10 songs of the day's chart week: how many have an exact value that day
t10 = tgt[tgt.weekly_rank.notna() & (tgt.weekly_rank <= 10)]
x10 = t10.groupby("stream_date").agg(weekly_top10_songs=("song_key", "nunique"), weekly_top10_exact=("flag", lambda x: x.isin(["official", "observed", "derived_exact"]).sum())).reset_index()
dc = dc.merge(x10, on="stream_date", how="left")
dc["source"] = "g08_e_build"; dc.to_csv(os.path.join(OUT, f"us_daily_day_coverage{TAG}.csv"), index=False)
nd = len(dc)
print(f"\ntarget window {START.date()} .. {LAST.date()}: {nd} days | full Top 200 observed {int(dc.full_top200_observed.sum())} | "
      f"days with ranks 1-10 all observed {int((dc.n_top10_ranks_observed == 10).sum())} | "
      f"days where every weekly-top-10 song has an exact value {int((dc.weekly_top10_exact == dc.weekly_top10_songs).sum())} (of {int(dc.weekly_top10_songs.notna().sum())} days with a weekly chart)")
dc["month"] = dc.stream_date.dt.strftime("%Y-%m")
print(dc.groupby("month").agg(days=("stream_date", "size"), full200=("full_top200_observed", "sum"), top10_ranks_all_obs=("n_top10_ranks_observed", lambda x: (x == 10).sum()),
                              wk_top10_all_exact=("weekly_top10_exact", lambda x: 0)).drop(columns="wk_top10_all_exact").to_string())

# ------------------------------------------------------------------ 8. contender completeness per Polymarket spotify_us event
E = M[["event_id", "rank", "event_title", "title_date", "tracking_week_fri", "tracking_week_thu", "is_holdout", "market_id", "label", "song_key", "spotify_track_ids"]].copy()
E = E.rename(columns={"rank": "event_rank"})
E["tracking_week_thu"] = pd.to_datetime(E.tracking_week_thu)
code = {"official": "S", "observed": "O", "derived_exact": "E", "derived_approx": "A", "missing": "M", "not_yet_published": "N"}
piv_f = out.pivot(index=["song_key", "week_end_thursday"], columns="day_of_week_idx", values="flag")
piv_v = out.pivot(index=["song_key", "week_end_thursday"], columns="day_of_week_idx", values="us_streams")
piv_m = out.pivot(index=["song_key", "week_end_thursday"], columns="day_of_week_idx", values="method")
rows = []
for r in E.itertuples():
    k = (r.song_key, r.tracking_week_thu)
    if k in piv_f.index:
        fl_ = [piv_f.loc[k].get(d) for d in range(1, 8)]; vv = [piv_v.loc[k].get(d) for d in range(1, 8)]; mm = [piv_m.loc[k].get(d) for d in range(1, 8)]
    else:
        pub = [(r.tracking_week_thu - pd.Timedelta(days=6 - d)) <= LAST for d in range(7)]
        fl_ = ["missing" if p else "not_yet_published" for p in pub]; vv = [pd.NA] * 7; mm = ["no_source"] * 7
    fl_ = [x if isinstance(x, str) else "missing" for x in fl_]
    s = "".join(code[x] for x in fl_)
    ct = 0
    for ch in s:
        if ch in "SOE":
            ct += 1
        else:
            break
    cta = 0
    for ch in s:
        if ch in "SOEA":
            cta += 1
        else:
            break
    wrow = wk_idx.loc[k] if k in wk_idx.index else None
    known = [float(v) for v, ch in zip(vv, s) if ch in "SOEA" and not pd.isna(v)]
    rows.append(dict(event_id=r.event_id, event_rank=r.event_rank, event_title=r.event_title, title_date=r.title_date, tracking_week_fri=r.tracking_week_fri,
                     tracking_week_thu=r.tracking_week_thu.date(), is_holdout=r.is_holdout, market_id=r.market_id, label=r.label, song_key=r.song_key,
                     spotify_track_ids=r.spotify_track_ids,
                     weekly_rank=(int(wrow.weekly_rank) if wrow is not None else pd.NA), weekly_streams=(int(wrow.weekly_streams) if wrow is not None else pd.NA),
                     flags_fri_to_thu=s, n_official=s.count("S"), n_observed=s.count("O"), n_derived_exact=s.count("E"), n_derived_approx=s.count("A"), n_missing=s.count("M"),
                     n_not_yet_published=s.count("N"), n_days_exact=s.count("S") + s.count("O") + s.count("E"),
                     n_missing_off_daily_top200=sum(1 for f_, m_ in zip(fl_, mm) if f_ == "missing" and m_ == "off_daily_top200"),
                     complete_through_day_exact=ct, complete_through_day_incl_approx=cta,
                     complete_7_exact=s.count("S") + s.count("O") + s.count("E") == 7, complete_7_incl_approx=s.count("S") + s.count("O") + s.count("E") + s.count("A") == 7,
                     sum_known_days=int(sum(known)) if known else pd.NA))
CC = pd.DataFrame(rows)
# rank among the listed contenders of the event: weekly streams where the weekly chart exists, else sum of known days
CC["_rk"] = CC.weekly_streams.astype("Float64").fillna(-1)
openwk = CC.tracking_week_thu.map(pd.Timestamp) > LAST
CC.loc[openwk, "_rk"] = CC.loc[openwk, "sum_known_days"].astype("Float64").fillna(-1)
CC["rank_among_listed"] = CC.groupby("event_id")._rk.rank(ascending=False, method="first").astype(int)
CC["rank_among_listed_basis"] = np.where(openwk, "sum_of_known_days_week_open", np.where(CC.weekly_streams.notna(), "weekly_chart_streams", "not_in_weekly_top200"))
CC["in_weekly_top200"] = CC.weekly_streams.notna()
CC = CC.drop(columns="_rk").sort_values(["title_date", "event_rank", "rank_among_listed"])
CC["source"] = "us_daily_reconstructed.parquet + xwalk/market_to_song.csv + weekly_top200_us.parquet"
CC["quality"] = np.where(CC.spotify_track_ids.isna(), "no_spotify_track_id_for_label", "ok")
CC.to_csv(os.path.join(OUT, f"us_contender_completeness{TAG}.csv"), index=False)
print(f"\nus_contender_completeness{TAG}.csv rows {len(CC)} | events {CC.event_id.nunique()} | listed contenders in the weekly Top 200: {int(CC.in_weekly_top200.sum())}")

ev = []
for (eid), g in CC.groupby("event_id"):
    g = g.sort_values("rank_among_listed")
    rel = g[(g.in_weekly_top200) | (g.rank_among_listed_basis == "sum_of_known_days_week_open")]
    npub = 7 - int(g.n_not_yet_published.max())
    d = dict(event_id=eid, event_rank=g.event_rank.iloc[0], title_date=g.title_date.iloc[0], tracking_week_thu=g.tracking_week_thu.iloc[0], is_holdout=bool(g.is_holdout.iloc[0]),
             n_listed=len(g), n_listed_in_weekly_top200=int(g.in_weekly_top200.sum()), n_days_published=npub)
    for N in (1, 2, 3, 5):
        t = rel.head(N)
        d[f"top{N}_n"] = len(t)
        d[f"top{N}_min_complete_through_day_exact"] = int(t.complete_through_day_exact.min()) if len(t) else 0
        d[f"top{N}_min_complete_through_day_incl_approx"] = int(t.complete_through_day_incl_approx.min()) if len(t) else 0
        d[f"top{N}_all_7_exact"] = bool(t.complete_7_exact.all()) if len(t) else False
        d[f"top{N}_min_days_exact"] = int(t.n_days_exact.min()) if len(t) else 0
    d["all_listed_in_top200_all_7_exact"] = bool(rel.complete_7_exact.all()) if len(rel) else False
    d["all_listed_min_complete_through_day_exact"] = int(rel.complete_through_day_exact.min()) if len(rel) else 0
    d["top3_flags"] = " ".join(rel.head(3).flags_fri_to_thu)
    ev.append(d)
EV = pd.DataFrame(ev).sort_values(["title_date", "event_rank"])
EV["source"] = "us_contender_completeness.csv"
EV.to_csv(os.path.join(OUT, f"us_event_completeness{TAG}.csv"), index=False)


def summ(x, name):
    n = len(x)
    if not n:
        return
    print(f"\n{name}: {n} events")
    for N in (1, 2, 3, 5):
        line = f"  top-{N} listed contenders: all 7 days exact {int(x[f'top{N}_all_7_exact'].sum())}"
        line += " | complete through day k (exact), k=1..6: " + " ".join(str(int((x[f'top{N}_min_complete_through_day_exact'] >= k).sum())) for k in range(1, 7))
        line += " | incl. approx, k=1..7: " + " ".join(str(int((x[f'top{N}_min_complete_through_day_incl_approx'] >= k).sum())) for k in range(1, 8))
        print(line)
    print(f"  every listed contender that made the weekly Top 200: all 7 exact {int(x.all_listed_in_top200_all_7_exact.sum())} | through day k=1..6: "
          + " ".join(str(int((x.all_listed_min_complete_through_day_exact >= k).sum())) for k in range(1, 7)))


closed = EV[EV.n_days_published == 7]
summ(closed[~closed.is_holdout], "NON-HOLDOUT spotify_us events (title date <= 2026-11-13)")
summ(closed[~closed.is_holdout & (closed.event_rank == 1)], "  of which #1 markets")
summ(closed[~closed.is_holdout & (closed.event_rank == 2)], "  of which #2 markets")
summ(closed[closed.is_holdout], "HOLDOUT events with a finished week (coverage only)")
op = EV[EV.n_days_published < 7]
print(f"\nopen-week events: {len(op)} (days published {sorted(op.n_days_published.unique())}); top-3 complete through every published day: "
      f"{int((op.top3_min_complete_through_day_exact >= op.n_days_published).sum())}")
nh = closed[~closed.is_holdout].copy()
nh["q"] = pd.PeriodIndex(pd.to_datetime(nh.title_date), freq="Q").astype(str)
print("\nnon-holdout events by quarter: n, top-3 all-7-exact, top-3 complete through day 3 (exact), top-2 all-7-exact")
print(nh.groupby("q").agg(n=("event_id", "size"), top3_all7=("top3_all_7_exact", "sum"), top3_thru3=("top3_min_complete_through_day_exact", lambda v: (v >= 3).sum()),
                          top2_all7=("top2_all_7_exact", "sum"), top1_all7=("top1_all_7_exact", "sum")).to_string())
print("\nweeks (distinct tracking weeks, non-holdout):", nh.tracking_week_thu.nunique(),
      "| weeks where the #1-market top-3 are all 7 exact:", int(nh[nh.event_rank == 1].top3_all_7_exact.sum()), "of", int((nh.event_rank == 1).sum()))
