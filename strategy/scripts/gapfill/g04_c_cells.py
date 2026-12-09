"""G04 step c: merge all sources into one best value per (stream_date, track_id) BEFORE any constraint solving.
Inputs: YoutubeSpotify-data/spotify_daily.csv (read-only), spotify/daily_recent_global_us.parquet (G02), and the parsed
observation tables of step b. No network.
Tiers (lower wins):
  1 observed       official Spotify JSON > kworb daily chart page (day D row) > kworb track page > G02 rows > team rows
                   whose streams_source is chart_snapshot / archived_track_page / track_page
  2 derived_exact  chart page D: D-1 = Streams - Streams+ ; D-7 = Streams - 7Day+ ; team rows derived_prev_day /
                   derived_prev_week / derived_7day_total
Every value of every tier is compared; cells whose sources disagree are written to g04_tables/source_conflicts.csv.
Outputs: interim/g04_cells_stage1.parquet (one row per cell), interim/g04_candidates.parquet (all candidates),
         interim/g04_offchart.parquet (cells KNOWN to be outside the daily Top 200), interim/g04_track_meta.parquet"""
import os, re, glob
import pandas as pd, numpy as np
from g04_common import DX, OUT, INT, REPO, START, VARIANT, INT_V, TAB_V as TAB

ch = pd.read_parquet(os.path.join(INT, "g04_obs_chart.parquet"))
T = pd.read_parquet(os.path.join(INT, "g04_obs_track.parquet"))
O = pd.read_parquet(os.path.join(INT, "g04_obs_official.parquet"))
if VARIANT == "noofficial":
    O = O.iloc[0:0]
team = pd.read_csv(os.path.join(REPO, "YoutubeSpotify-data", "spotify_daily.csv"))
g02 = pd.read_parquet(os.path.join(OUT, "daily_recent_global_us.parquet"))
g02 = g02[g02.region == "Global"].copy()
g02["stream_date"] = g02.stream_date.astype(str).str[:10]

c = []
# official
if len(O):
    c.append(O.assign(tier=1, pri=10, source="official_spotify_charts", method="observed")[
        ["date", "track_id", "streams", "rank", "tier", "pri", "source", "method", "capture_ts"]])
# chart page day D
x = ch.rename(columns={"chart_date": "date"})
x = x.assign(tier=1, pri=20, source=np.where(x.page_kind == "wayback", "kworb_daily_chart_wayback", "kworb_daily_chart_live"), method="observed")
c.append(x[["date", "track_id", "streams", "rank", "tier", "pri", "source", "method", "capture_ts"]])
# track pages
x = T.dropna(subset=["streams"]).assign(tier=1, pri=30, method="observed")
x["source"] = np.where(x.page_kind == "wayback", "kworb_track_page_wayback", "kworb_track_page_live")
c.append(x[["date", "track_id", "streams", "rank", "tier", "pri", "source", "method", "capture_ts"]])
# G02
x = g02.rename(columns={"stream_date": "date"}).assign(tier=1, pri=35, method="observed")
x["source"] = "g02:" + x.source.astype(str)
x["capture_ts"] = pd.to_datetime(x.fetched_at, utc=True).dt.strftime("%Y%m%d%H%M%S")
c.append(x[["date", "track_id", "streams", "rank", "tier", "pri", "source", "method", "capture_ts"]])
# team file
x = team.rename(columns={"official_rank": "rank_off"}).copy()
der = x.streams_source.str.startswith("derived")
x["tier"] = np.where(der, 2, 1); x["pri"] = np.where(der, 60, 40)
x["source"] = "team_csv:" + x.streams_source
x["method"] = np.where(der, x.streams_source, "observed")
x["rank"] = x.rank_off; x["capture_ts"] = ""
c.append(x[["date", "track_id", "streams", "rank", "tier", "pri", "source", "method", "capture_ts"]])
# chart page D-1 and D-7
x = ch.dropna(subset=["streams_chg"]).copy()
x["date"] = (pd.to_datetime(x.chart_date) - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
x["streams"] = x.streams - x.streams_chg
x = x.assign(rank=np.nan, tier=2, pri=50, source="kworb_daily_chart_" + x.page_kind + "_next_day", method="next_day_page_minus_change")
c.append(x[["date", "track_id", "streams", "rank", "tier", "pri", "source", "method", "capture_ts"]])
x = ch.dropna(subset=["d7_chg"]).copy()
x["date"] = (pd.to_datetime(x.chart_date) - pd.Timedelta(days=7)).dt.strftime("%Y-%m-%d")
x["streams"] = x.streams - x.d7_chg
off7 = x[x.streams == 0][["date", "track_id"]].assign(basis="page_D+7_7Day+_equals_streams")
x = x[x.streams > 0].assign(rank=np.nan, tier=2, pri=55, source="kworb_daily_chart_" + x.page_kind + "_next_week", method="next_week_page_minus_7day_change")
c.append(x[["date", "track_id", "streams", "rank", "tier", "pri", "source", "method", "capture_ts"]])

cand = pd.concat(c, ignore_index=True)
cand["streams"] = cand.streams.astype("int64")
cand = cand[(cand.date >= START)]
cand.to_parquet(os.path.join(INT_V, "g04_candidates.parquet"), index=False)

# conflicts
g = cand.groupby(["date", "track_id"]).streams
nun = g.nunique()
bad = nun[nun > 1].reset_index()[["date", "track_id"]]
conf = cand.merge(bad, on=["date", "track_id"]).sort_values(["track_id", "date", "pri"])
conf.to_csv(os.path.join(TAB, "source_conflicts.csv"), index=False)

cand = cand.sort_values(["date", "track_id", "pri", "capture_ts"])
best = cand.drop_duplicates(["date", "track_id"]).copy()
agg = cand.groupby(["date", "track_id"]).agg(n_sources=("source", "nunique"), n_values=("streams", "nunique"),
                                              all_sources=("source", lambda s: "|".join(sorted(set(s)))))
best = best.merge(agg, left_on=["date", "track_id"], right_index=True)
rk = cand.dropna(subset=["rank"]).drop_duplicates(["date", "track_id"]).set_index(["date", "track_id"])["rank"]
best["rank"] = pd.Series(list(zip(best.date, best.track_id))).map(rk).values
best["flag"] = np.where(best.source == "official_spotify_charts", "official", np.where(best.tier == 1, "observed", "derived_exact"))
best.to_parquet(os.path.join(INT_V, "g04_cells_stage1.parquet"), index=False)

# known off-chart cells: (a) a full 200-row chart page / official chart exists for the day and the id is not on it,
# stored implicitly as the list of full days; (b) D-7 derivation gives exactly 0
full_days = sorted(set(ch.groupby("chart_date").track_id.nunique().loc[lambda s: s >= 200].index) |
                   set(O.groupby("date").track_id.nunique().loc[lambda s: s >= 200].index if len(O) else []) |
                   set(team[team.full_chart_day].date.unique()))
pd.DataFrame({"date": full_days}).to_csv(os.path.join(INT_V, "g04_full_chart_days.csv"), index=False)
dsh = pd.read_parquet(os.path.join(INT, "g04_obs_track_dash.parquet"))[["date", "track_id"]].assign(basis="track_page_global_dash")
have_val = set(zip(best.date, best.track_id))
dsh = dsh[[(d, t) not in have_val for d, t in zip(dsh.date, dsh.track_id)]]
nrw = pd.read_parquet(os.path.join(INT, "g04_obs_track_norow.parquet"))
print("no-row cells:", len(nrw), "| with a value from ANY source incl. official (contradiction):",
      int(sum((d, t) in have_val for d, t in zip(nrw.date, nrw.track_id))))
nrw = nrw[~nrw.contradicted][["date", "track_id", "basis"]]
nrw = nrw[[(d, t) not in have_val for d, t in zip(nrw.date, nrw.track_id)]]
off7 = pd.concat([off7, dsh, nrw], ignore_index=True)
off7.drop_duplicates(["date", "track_id"]).to_parquet(os.path.join(INT_V, "g04_offchart.parquet"), index=False)
print("off-chart cells from track-page '--':", len(dsh))

# track metadata
m = []
m.append(team.assign(src=1, ts=team.date)[["track_id", "title", "artist", "featured", "src", "ts"]])
x = ch.assign(src=2, ts=ch.chart_date, featured=np.nan)
x["featured"] = x.artist_title_raw.str.extract(r"\(w/ (.*?)\s*\)\s*$")[0]
m.append(x[["track_id", "title", "artist", "featured", "src", "ts"]])
if len(O):
    oo = O.assign(src=3, ts=O.date)
    oo["featured"] = oo.artist.str.split(", ", n=1).str[1]
    oo["artist"] = oo.artist.str.split(", ", n=1).str[0]
    m.append(oo[["track_id", "title", "artist", "featured", "src", "ts"]])
gg = g02.assign(src=4, ts=g02.stream_date)
gg["featured"] = gg.artist.str.split(", ", n=1).str[1]
gg["artist"] = gg.artist.str.split(", ", n=1).str[0]
m.append(gg[["track_id", "title", "artist", "featured", "src", "ts"]])
tp = T.drop_duplicates("track_id").copy()
sp = tp.page_title.str.split(" - ", n=1, expand=True)
tp["artist"] = sp[0]; tp["title"] = sp[1] if sp.shape[1] > 1 else None
m.append(tp.assign(src=5, ts="", featured=np.nan)[["track_id", "title", "artist", "featured", "src", "ts"]])
M = pd.concat(m, ignore_index=True).dropna(subset=["title"])
M = M.sort_values(["track_id", "src", "ts"], ascending=[True, True, False]).drop_duplicates("track_id")
M[["track_id", "title", "artist", "featured"]].to_parquet(os.path.join(INT_V, "g04_track_meta.parquet"), index=False)

print("candidates", len(cand), "| cells", len(best), "| ids", best.track_id.nunique(), "| dates", best.date.min(), best.date.max())
print("cells by flag:", best.flag.value_counts().to_dict())
print("cells with conflicting values:", len(bad), "-> g04_tables/source_conflicts.csv")
print("best source mix:", best.source.value_counts().to_dict())
print("full-chart days:", len(full_days), "| off-chart cells from D+7 pages:", len(off7))
# cross-tier validation
t1 = cand[cand.tier == 1].drop_duplicates(["date", "track_id"]).set_index(["date", "track_id"]).streams
v = cand[cand.tier == 2].join(t1.rename("obs"), on=["date", "track_id"]).dropna(subset=["obs"])
v = v.drop_duplicates(["date", "track_id", "source"])
print("derived values that also have an observed value, by source (n, exact):")
print(v.groupby("source").apply(lambda g: pd.Series(dict(n=len(g), exact=int((g.streams == g.obs).sum())))).to_string())
