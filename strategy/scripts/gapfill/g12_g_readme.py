"""G12 (g): write data_ext/holiday/README.md (dataset documentation + factual note on the historical holiday pattern).
No network. Every number in the note is computed here from the output files of g12_a .. g12_f / G13, so the README is
regenerated, not hand-edited:   python g12_g_readme.py
Alignment used in the pattern tables: k = tracking-week offset from the Fri..Thu week that contains 25 December (k=0).
Spotify chart week = Fri..Thu (kworb row date = the Thursday); Hot 100 chart dated Saturday S tracks Fri S-15 .. Thu S-9.
Cell codes: first letter = #1, second letter = #2;  H = curated holiday song, n = not holiday, ? = not held by any of our sources.
"""
import os, sys, glob
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from g12_holiday_list import CURATED, N_CURATED_SONGS, holiday_song

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ST, "data_ext", "holiday"); BB = os.path.join(ST, "data_ext", "billboard")
REPO = os.path.abspath(os.path.join(ST, ".."))
rd = lambda f, **k: pd.read_csv(os.path.join(OUT, f), **k)

H100 = pd.read_parquet(os.path.join(BB, "hot100_weekly.parquet"))
top20 = rd("hot100_dec_2019_2025.csv", parse_dates=["chart_date"])
hw = rd("hot100_holiday_weekly_summary.csv", parse_dates=["chart_date", "tracking_week_fri", "tracking_week_thu"])
hs = rd("hot100_holiday_season_summary.csv")
W = rd("spotify_weekly_holiday_tracks.csv", parse_dates=["chart_date"])
ids = rd("holiday_track_ids.csv")
D31 = rd("spotify_daily31_holiday_tracks.csv", parse_dates=["stream_date"])
T3 = rd("spotify_weekly_top3_holiday_seasons.csv", parse_dates=["chart_date", "week_start_fri"])
SS = rd("spotify_holiday_season_summary.csv")
C = rd("spotify_weekly_contender_tracks.csv")
DP = pd.read_parquet(os.path.join(OUT, "spotify_daily_prior_seasons.parquet"))
cov = rd("spotify_daily_prior_seasons_coverage.csv")
dtop = rd("spotify_daily_prior_seasons_top3.csv", parse_dates=["stream_date"])
inv = rd("wayback_capture_inventory.csv", dtype=str)
WC = pd.read_parquet(os.path.join(OUT, "spotify_weekly_prior_seasons_captures.parquet"))
TPR = pd.read_parquet(os.path.join(OUT, "spotify_prior_seasons_trackpages_raw.parquet"))


def koff(week_fri):
    """offset (in weeks) of a Fri..Thu week from the one containing 25 Dec of its season"""
    y = week_fri.year if week_fri.month >= 7 else week_fri.year - 1
    x = pd.Timestamp(f"{y}-12-25"); k0 = x - pd.Timedelta(days=(x.weekday() - 4) % 7)     # Friday on/before 25 Dec
    return int((week_fri - k0).days // 7)


def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        out.append("| " + " | ".join("" if (x is None or (isinstance(x, float) and pd.isna(x)) or x is pd.NA) else str(x) for x in r) + " |")
    return "\n".join(out)


code = lambda v: "?" if pd.isna(v) else ("H" if bool(v) and str(v) != "False" else "n")
KS = list(range(-5, 3))
klabel = {k: f"k={k:+d}" for k in KS}

# ---------- Hot 100 matrix
hw["k"] = hw.tracking_week_fri.map(koff)
hw["cell"] = [f"{code(a)}{code(b)} ({int(n)})" for a, b, n in zip(hw.no1_holiday, hw.no2_holiday, hw.n_holiday_top10)]
m = hw[hw.k.isin(KS)].pivot(index="season", columns="k", values="cell").reindex(columns=KS)
m.columns = [klabel[k] for k in KS]; hot_matrix = m.reset_index().fillna("")
# tracking-week dates per k (they differ by year); show for reference season by season
hot_dates = hw[hw.k.isin(KS)].assign(v=lambda x: x.chart_date.dt.strftime("%m-%d")).pivot(index="season", columns="k", values="v").reindex(columns=KS)
hot_dates.columns = [klabel[k] for k in KS]; hot_dates = hot_dates.reset_index().fillna("")
hs_show = hs[["season", "first_chart_holiday_in_top10", "first_chart_holiday_no2", "first_chart_holiday_no1", "last_chart_holiday_no1", "weeks_holiday_no1",
              "weeks_holiday_no2", "weeks_holiday_no1_and_no2", "max_holiday_in_top10", "holiday_no1_songs", "first_chart_after_holiday_run",
              "no1_first_chart_after_holiday_run", "n_holiday_top10_first_chart_after", "season_complete"]].copy()
hs_show["n_holiday_top10_first_chart_after"] = hs_show.n_holiday_top10_first_chart_after.astype("Int64")
hs_show.columns = ["season", "first chart w/ holiday in top 10", "first holiday #2", "first holiday #1", "last holiday #1", "wks hol #1", "wks hol #2",
                   "wks hol #1 and #2", "max hol in top 10", "holiday #1 songs", "first chart after run", "#1 on that chart", "hol in top 10 on that chart", "season complete"]
# holiday #2 while #1 is not holiday, and vice versa
hx = hw[hw.season_complete]
n_h1 = int(hx.no1_holiday.sum()); n_h2 = int(hx.no2_holiday.sum())
n_h2_only = int((hx.no2_holiday & ~hx.no1_holiday).sum()); n_h1_only = int((hx.no1_holiday & ~hx.no2_holiday).sum())
k_h1 = hx[hx.no1_holiday].groupby("k").size().to_dict(); k_h2 = hx[hx.no2_holiday].groupby("k").size().to_dict()
nseas = hx.season.nunique()
h1songs = hx[hx.no1_holiday].no1_title.value_counts().to_dict(); h2songs = hx[hx.no2_holiday].no2_title.value_counts().to_dict()
cur26 = hw[hw.season == 2026][["chart_date", "tracking_week_fri", "tracking_week_thu", "k", "no1_title", "no1_holiday", "no2_title", "no2_holiday",
                               "n_holiday_top5", "n_holiday_top10", "n_holiday_top20", "best_holiday_rank", "source"]].copy()
for c in ("chart_date", "tracking_week_fri", "tracking_week_thu"): cur26[c] = cur26[c].dt.strftime("%Y-%m-%d")
cur26["best_holiday_rank"] = cur26.best_holiday_rank.astype("Int64")
cur26["source"] = cur26.source.str.replace("github:mhollingshead/billboard-hot-100", "mirror")
# same-k comparison for the latest 2026 chart
lastk = int(hw[hw.season == 2026].k.max())
samek = hw[hw.k == lastk][["season", "chart_date", "no1_holiday", "no2_holiday", "n_holiday_top10", "best_holiday_rank"]].copy()
samek["chart_date"] = samek.chart_date.dt.strftime("%Y-%m-%d"); samek["best_holiday_rank"] = samek.best_holiday_rank.astype("Int64")

# ---------- Spotify weekly matrices
T3["k"] = T3.week_start_fri.map(koff)
def cell(r):
    s = code(r.no1_holiday) + code(r.no2_holiday)
    if pd.notna(r.margin_1_2_pct): s += f" {r.margin_1_2_pct:.1f}%"
    return s
T3["cell"] = T3.apply(cell, axis=1)
sp_matrix = {}
for reg in ("Global", "US"):
    x = T3[(T3.region == reg) & T3.k.isin(KS)].pivot(index="season", columns="k", values="cell").reindex(columns=KS)
    x.columns = [klabel[k] for k in KS]; sp_matrix[reg] = x.reset_index().fillna("")
sp_dates = T3[(T3.region == "Global") & T3.k.isin(KS)].assign(v=lambda x: x.chart_date.dt.strftime("%m-%d")).pivot(index="season", columns="k", values="v").reindex(columns=KS)
sp_dates.columns = [klabel[k] for k in KS]; sp_dates = sp_dates.reset_index().fillna("")
# weeks where a holiday song was #1 or #2, with margins
short = lambda s: "" if pd.isna(s) else str(s)[:34]
hol_weeks = T3[(T3.no1_holiday == True) | (T3.no2_holiday == True)].copy()
hol_list = pd.DataFrame(dict(region=hol_weeks.region, season=hol_weeks.season, week=hol_weeks.week_start_fri.dt.strftime("%Y-%m-%d") + " .. " + hol_weeks.chart_date.dt.strftime("%m-%d"),
                             k=hol_weeks.k, no1=hol_weeks.no1_title.map(short), no1_streams=hol_weeks.no1_streams.astype("Int64"), no2=hol_weeks.no2_title.map(short),
                             no2_streams=hol_weeks.no2_streams.astype("Int64"), margin_1_2_pct=hol_weeks.margin_1_2_pct, no3=hol_weeks.no3_title.map(short),
                             margin_2_3_pct=hol_weeks.margin_2_3_pct, hol_top10=hol_weeks.n_holiday_top10.astype("Int64"), cell=hol_weeks.cell.str[:2]))
hol_list.columns = ["region", "season", "tracking week (Fri .. Thu)", "k", "#1", "#1 streams", "#2", "#2 streams", "#1 over #2 %", "#3", "#2 over #3 %", "holiday in top 10", "code"]
SS_show = SS[["region", "season", "first_week_holiday_in_top10", "first_week_holiday_in_top3", "first_week_holiday_no2", "first_week_holiday_no1", "last_week_holiday_no1",
              "weeks_holiday_no1", "weeks_holiday_no2", "holiday_no1_songs", "min_margin_1_2_pct_when_holiday_no1", "weeks_with_unknown_no1_or_no2"]].copy()
SS_show.columns = ["region", "season", "first wk hol in top 10", "first wk hol in top 3", "first wk hol #2", "first wk hol #1", "last wk hol #1", "wks hol #1",
                   "wks hol #2", "holiday #1 songs", "smallest #1-over-#2 % in a holiday-#1 week", "Dec weeks with #1 or #2 unknown"]
# margin stats on weeks with a holiday #1 and both streams known
hm = T3[(T3.no1_holiday == True) & T3.margin_1_2_pct.notna()]
mstat = hm.groupby("region").margin_1_2_pct.agg(n="size", min="min", median="median", max="max").round(2).reset_index()
mstat_k0 = hm[hm.k == 0].groupby("region").margin_1_2_pct.agg(n="size", min="min", median="median", max="max").round(2).reset_index()
under5 = hm[hm.margin_1_2_pct < 5][["region", "chart_date", "no1_title", "no2_title", "margin_1_2_pct"]].assign(chart_date=lambda x: x.chart_date.dt.strftime("%Y-%m-%d"))
# after Christmas: k=+1 weeks
k1 = T3[T3.k == 1]
k1_tab = pd.DataFrame(dict(region=k1.region, season=k1.season, week_end_thu=k1.chart_date.dt.strftime("%Y-%m-%d"), no1=k1.no1_title.map(short), no1_holiday=k1.no1_holiday,
                           no2=k1.no2_title.map(short), no2_holiday=k1.no2_holiday, best_holiday_rank=k1.best_holiday_rank.astype("Int64"),
                           hol_top10=k1.n_holiday_top10.astype("Int64"), quality=k1.quality))
# Christmas-week stream multiple vs the k=-3 week for the main songs
Wn = W[~W.quality.astype(str).str.contains("duplicate_chart_row") & W.streams.notna()].copy()
Wn["k"] = (Wn.chart_date - pd.Timedelta(days=6)).map(koff)
Wn = Wn[Wn.chart_date.dt.dayofweek == 3]
main = ["All I Want for Christmas Is You", "Last Christmas", "Rockin' Around the Christmas Tree", "Jingle Bell Rock"]
best = Wn[Wn.holiday_song.isin(main)].sort_values("streams", ascending=False).drop_duplicates(["region", "season", "k", "holiday_song"])
ramp = []
for (reg, song), g in best[best.season.between(2019, 2025)].groupby(["region", "holiday_song"]):
    p = g.pivot(index="season", columns="k", values="streams")
    for k in (-4, -3, -2, -1, 0, 1):
        if k not in p.columns: p[k] = pd.NA
    r = pd.DataFrame(dict(region=reg, song=song, season=p.index,
                          **{f"k={k:+d}/k=-1": (p[k] / p[-1]).astype(float).round(2) for k in (-4, -3, -2, 0, 1)}))
    ramp.append(r)
ramp = pd.concat(ramp, ignore_index=True)
ramp_med = ramp.groupby(["region", "song"])[[c for c in ramp.columns if c.startswith("k=")]].median().round(2).reset_index()
ramp_n = ramp.groupby(["region", "song"])["k=+0/k=-1"].count().rename("seasons with k=0 and k=-1").reset_index()
ramp_med = ramp_med.merge(ramp_n, on=["region", "song"])

# ---------- daily: first holiday #1 per season
drows = []
for (reg, season), g in dtop.groupby(["region", "season"]):
    g = g.sort_values("stream_date"); h = g[g.no1_holiday_flag == True]; dec = g[g.stream_date.dt.month == 12]
    nh = g[(g.no1_holiday_flag == False)]
    first = h.stream_date.min() if len(h) else None
    prev_known = nh[nh.stream_date < first].stream_date.max() if first is not None else None
    last = h.stream_date.max() if len(h) else None
    nxt = nh[nh.stream_date > last].stream_date.min() if last is not None else None
    h2 = g[g.no2_holiday_flag == True]
    drows.append(dict(region=reg, season=season, days_with_no1_no2_known=len(g), first_known_day_holiday_no2=h2.stream_date.min().date() if len(h2) else None,
                      first_known_day_holiday_no1=first.date() if first is not None else None,
                      latest_earlier_known_day_nonholiday_no1=prev_known.date() if prev_known is not None and pd.notna(prev_known) else None,
                      last_known_day_holiday_no1=last.date() if last is not None else None,
                      next_known_day_nonholiday_no1=nxt.date() if nxt is not None and pd.notna(nxt) else None,
                      known_days_holiday_no1=len(h), known_Dec1_25_days_nonholiday_no1=int(((dec.stream_date.dt.day <= 25) & (dec.no1_holiday_flag == False)).sum()),
                      source="wayback kworb daily + track pages"))
# season 2025 Global from the team's daily panel (read-only), official_rank 1 and 2
try:
    S = pd.read_csv(os.path.join(REPO, "YoutubeSpotify-data", "spotify_daily.csv"), parse_dates=["date"], encoding="utf-8-sig")
    S = S[(S.date >= "2025-11-15") & (S.date <= "2026-01-05")]
    S["hol"] = [holiday_song(str(t), str(a)) is not None for t, a in zip(S.title, S.artist)]
    r1 = S[S.official_rank == 1].drop_duplicates("date").set_index("date"); r2 = S[S.official_rank == 2].drop_duplicates("date").set_index("date")
    g = r1[["hol"]].rename(columns={"hol": "h1"}).join(r2[["hol"]].rename(columns={"hol": "h2"}), how="inner").sort_index()
    h = g[g.h1]; first = h.index.min() if len(h) else None; last = h.index.max() if len(h) else None
    drows.append(dict(region="Global", season=2025, days_with_no1_no2_known=len(g), first_known_day_holiday_no2=g[g.h2].index.min().date() if g.h2.any() else None,
                      first_known_day_holiday_no1=first.date() if first is not None else None,
                      latest_earlier_known_day_nonholiday_no1=g[(~g.h1) & (g.index < first)].index.max().date() if first is not None else None,
                      last_known_day_holiday_no1=last.date() if last is not None else None,
                      next_known_day_nonholiday_no1=(g[(~g.h1) & (g.index > last)].index.min().date() if last is not None and len(g[(~g.h1) & (g.index > last)]) else None),
                      known_days_holiday_no1=len(h), known_Dec1_25_days_nonholiday_no1=int(((g.index.month == 12) & (g.index.day <= 25) & ~g.h1).sum()),
                      source="repo YoutubeSpotify-data/spotify_daily.csv (official_rank; panel has known holes, audit 04)"))
except Exception as e:
    print("team daily file not used:", repr(e)[:100])
daily_tab = pd.DataFrame(drows).sort_values(["region", "season"])

# ---------- 2026 so far (Spotify)
w26 = Wn[(Wn.season == 2026)].sort_values("rank").groupby(["region", "chart_date"]).agg(
    best_holiday_rank=("rank", "min"), best_holiday_song=("holiday_song", "first"), best_holiday_streams=("streams", "first"),
    n_holiday_top10=("rank", lambda s: int((s <= 10).sum())), n_holiday_top50=("rank", lambda s: int((s <= 50).sum())), n_holiday_top200=("rank", "size")).reset_index()
w26["k"] = (w26.chart_date - pd.Timedelta(days=6)).map(koff); w26["chart_date"] = w26.chart_date.dt.strftime("%Y-%m-%d")
# same k in earlier seasons: best holiday rank
wk_best = Wn.groupby(["region", "season", "k"])["rank"].min().reset_index()
cmp_rows = []
for reg in ("Global", "US"):
    ks = sorted(w26[w26.region == reg].k.unique())
    x = wk_best[(wk_best.region == reg) & wk_best.k.isin(ks) & (wk_best.season >= 2019)].pivot(index="season", columns="k", values="rank")
    x.columns = [f"best holiday rank k={k:+d}" for k in x.columns]; x = x.astype("Int64").reset_index(); x.insert(0, "region", reg); cmp_rows.append(x)
cmp26 = pd.concat(cmp_rows, ignore_index=True)
d26 = D31[(D31.stream_date >= "2026-11-01") & ~D31.quality.astype(str).str.contains("duplicate_chart_row") & D31["rank"].notna()]
d26 = d26.sort_values("rank").groupby(["region", "stream_date"]).agg(best_holiday_rank=("rank", "min"), best_holiday_song=("holiday_song", "first"),
                                                                      best_holiday_streams=("streams", "first"), n_holiday_top10=("rank", lambda s: int((s <= 10).sum())),
                                                                      n_holiday_top50=("rank", lambda s: int((s <= 50).sum()))).reset_index()
d26["best_holiday_rank"] = d26.best_holiday_rank.astype(int)
d26_last = d26[d26.stream_date >= d26.stream_date.max() - pd.Timedelta(days=9)].assign(stream_date=lambda x: x.stream_date.dt.strftime("%Y-%m-%d (%a)"))

# ---------- coverage numbers for the schema part
n_songs_seen = int(ids.holiday_song.nunique()); n_ids = len(ids)
wcov = W.groupby("region").agg(rows=("rank", "size"), track_ids=("track_id", "nunique"), songs=("holiday_song", "nunique"), first=("chart_date", "min"), last=("chart_date", "max"),
                               duplicate_rows=("quality", lambda s: int(s.astype(str).str.contains("duplicate_chart_row").sum()))).reset_index()
wcov["first"] = wcov["first"].dt.strftime("%Y-%m-%d"); wcov["last"] = wcov["last"].dt.strftime("%Y-%m-%d")
req = ["All I Want for Christmas Is You", "Last Christmas", "Rockin' Around the Christmas Tree", "Jingle Bell Rock", "Santa Tell Me", "Underneath the Tree",
       "It's Beginning to Look a Lot Like Christmas", "Snowman", "It's the Most Wonderful Time of the Year", "Let It Snow! Let It Snow! Let It Snow!",
       "A Holly Jolly Christmas", "Feliz Navidad", "Sleigh Ride", "The Christmas Song", "Christmas (Baby Please Come Home)", "White Christmas", "Mistletoe",
       "Run Rudolph Run", "Happy Xmas (War Is Over)", "Blue Christmas", "Wonderful Christmastime", "Jingle Bells"]
Wd = W[W.chart_date.dt.dayofweek == 3]
rq = []
for s_ in req:
    g = Wd[Wd.holiday_song == s_]
    row = dict(song=s_, track_ids=g.track_id.nunique())
    for reg in ("Global", "US"):
        x = g[(g.region == reg) & ~g.quality.astype(str).str.contains("duplicate_chart_row")]
        row[f"{reg} weeks"] = x.chart_date.nunique(); row[f"{reg} first"] = x.chart_date.min().strftime("%Y-%m-%d") if len(x) else ""
        row[f"{reg} best rank"] = int(x["rank"].min()) if len(x) else ""
        # Dec weeks (Thursdays 1..31 Dec) 2019-2025 present for the song's best id
        decw = x[(x.chart_date.dt.month == 12) & x.season.between(2019, 2025)].chart_date.nunique()
        row[f"{reg} Dec weeks 2019-25 (of 30)"] = decw
    rq.append(row)
rq = pd.DataFrame(rq)
n_dec_thu = len([d for d in pd.date_range("2019-12-01", "2025-12-31", freq="W-THU") if d.month == 12])
rq.columns = [c.replace("(of 30)", f"(of {n_dec_thu})") for c in rq.columns]
dp_vt = DP.value_type.value_counts().to_dict()
dp_cov = cov.copy()
inv["page"] = inv.page.astype(str)
inv_tab = inv.assign(season=inv.capture_ts.str[:4].astype(int).where(inv.capture_ts.str[4:6].astype(int) >= 7, inv.capture_ts.str[:4].astype(int) - 1)) \
    .groupby(["page", "season"]).agg(captures_downloaded=("capture_ts", "size"), parsed=("rows", lambda s: int((pd.to_numeric(s, errors="coerce") > 0).sum())),
                                     distinct_chart_dates=("chart_date", "nunique")).reset_index()
cdx = {}
import json
for fp in sorted(glob.glob(os.path.join(OUT, "raw", "cdx", "cdx_*_daily_*.json")) + glob.glob(os.path.join(OUT, "raw", "cdx", "cdx_*_weekly_*.json"))):
    js = json.load(open(fp, encoding="utf-8")); rows = [dict(zip(js[0], x)) for x in js[1:]] if len(js) > 1 else []
    ok = [x for x in rows if x.get("statuscode") == "200"]
    cdx[os.path.basename(fp)[4:-5]] = (len(rows), len(ok), len({x["digest"] for x in ok}))
cdx_tab = pd.DataFrame([dict(page_season=k, cdx_rows=v[0], status_200=v[1], distinct_digests_downloaded=v[2]) for k, v in cdx.items()])
n_tp_files = len(glob.glob(os.path.join(OUT, "raw", "wb_track", "*.html")))
tp_daily = TPR[TPR.table == "daily"]
unk = T3[(T3.quality != "ok")].assign(chart_date=lambda x: x.chart_date.dt.strftime("%Y-%m-%d"))
unk12 = unk[unk.quality.str.contains(r"rank_unknown:(?:1|2|1\+2)", regex=True) & (pd.to_datetime(unk.chart_date).dt.month == 12)][["region", "chart_date", "quality"]]
seasons_h = sorted(top20.season.unique())
kw_only = top20[top20.holiday_flag_method == "keyword_only_not_counted"][["title", "artist"]].drop_duplicates()
bbsrc = H100.groupby("source").chart_date.nunique().to_dict()

L = []
A = L.append
A("# data_ext/holiday - holiday-season history (worklist G12; Hot 100 source table from G13)\n")
A(f"Generated by `scripts/gapfill/g12_g_readme.py` on {pd.Timestamp.now():%Y-%m-%d %H:%M} local time. Every number below is computed by that script from the files in this folder; do not hand-edit, re-run it.\n")
A("Conventions: Spotify chart week = Friday..Thursday, keyed by the Thursday (`chart_date`); Hot 100 chart dated Saturday S tracks Friday S-15 .. Thursday S-9 "
  "(`tracking_week_fri`, `tracking_week_thu`). `season` = year of the November (season 2025 = Nov 2025 .. Jan 2026). "
  "Charts dated after 2026-11-13 belong to Polymarket holdout events: this folder holds chart facts only, no market prices.\n")
A("## 1. Historical pattern (factual note)\n")
A("Alignment: **k = tracking-week offset from the Fri..Thu week that contains 25 December** (k=0 is Christmas week, k=-1 the week before, k=+1 the week of New Year). "
  "Cell code: first letter = #1, second = #2; `H` = song on the curated holiday list, `n` = other song, `?` = rank not held by any of our sources.\n")
cal = []
for y in range(2018, 2027):
    x = pd.Timestamp(f"{y}-12-25"); f = x - pd.Timedelta(days=(x.weekday() - 4) % 7)
    cal.append(dict(season=y, dec25_weekday=x.day_name(), k0_week_fri=f.strftime("%Y-%m-%d"), k0_week_thu=(f + pd.Timedelta(days=6)).strftime("%Y-%m-%d"),
                    days_of_k0_week_before_dec25=int((x - f).days), hot100_chart_date_for_k0=(f + pd.Timedelta(days=15)).strftime("%Y-%m-%d")))
cal = pd.DataFrame(cal)
A("Calendar: the position of 25 December inside the k=0 week changes by year. When 25 December is a Friday the k=0 week contains no pre-Christmas day "
  "and the week before (k=-1) ends on Christmas Eve. In this data that is season 2020; 2026 has the same calendar.\n")
A(md(cal)); A("")
A("### 1.1 Billboard Hot 100\n")
A(f"Cell = code, then (number of curated holiday songs in the top 10). Source: `hot100_holiday_weekly_summary.csv`. Billboard publishes ranks only, so there is **no margin** for the Hot 100 in this dataset.\n")
A(md(hot_matrix)); A("")
A("Chart date (Saturday, MM-DD) of each cell:\n"); A(md(hot_dates)); A("")
A(md(hs_show)); A("")
A(f"Counts over the {nseas} complete seasons 2018-2025: chart weeks with a holiday #1: {n_h1}; with a holiday #2: {n_h2}; holiday #2 under a non-holiday #1: {n_h2_only}; "
  f"holiday #1 over a non-holiday #2: {n_h1_only}. Holiday #1 by k: {k_h1}; holiday #2 by k: {k_h2}. "
  f"#1 songs: {h1songs}. #2 songs: {h2songs}.\n")
A("2026 season so far (in progress; chart facts only):\n"); A(md(cur26)); A("")
A(f"Same tracking-week offset (k={lastk:+d}) in every season, for comparison with the latest 2026 chart:\n"); A(md(samek)); A("")
A("### 1.2 Spotify weekly, Global\n")
A("Cell = code, then #1's lead over #2 in % of #1's streams (blank when either is unknown). Source: `spotify_weekly_top3_holiday_seasons.csv`.\n")
A(md(sp_matrix["Global"])); A("")
A("### 1.3 Spotify weekly, US\n"); A(md(sp_matrix["US"])); A("")
A("Week-ending Thursday (MM-DD) of each cell:\n"); A(md(sp_dates)); A("")
A(md(SS_show)); A("")
A("Every week in which a curated holiday song was #1 or #2 on a Spotify weekly chart (2019-2025), with streams and margins:\n"); A(md(hol_list)); A("")
A("Lead of #1 over #2 in weeks with a holiday #1 (both stream totals known), all such weeks:\n"); A(md(mstat)); A("")
A("Christmas week (k=0) only:\n"); A(md(mstat_k0)); A("")
A("Holiday-#1 weeks decided by less than 5%:\n"); A(md(under5) if len(under5) else "none"); A("")
A("The week after Christmas week (k=+1):\n"); A(md(k1_tab)); A("")
A("Weekly streams of the four main songs relative to their own k=-1 week (median over the seasons 2019-2025 in which the song has both weeks on the Top 200; best track id per song):\n")
A(md(ramp_med)); A("")
A("### 1.4 Spotify daily: when the daily #1 turns holiday\n")
A("Only days on which both #1 and #2 are held. 2023 and 2024 come from Wayback captures and archived track pages (coverage in section 3), so 'first known day' is an upper bound on the true first day "
  "when the previous known day is not the day before.\n")
A(md(daily_tab)); A("")
A("### 1.5 Spotify, 2026 season so far (chart facts only)\n")
A("Weekly (best-ranked curated holiday track per chart week):\n"); A(md(w26)); A("")
A("Best holiday rank at the same k in earlier seasons:\n"); A(md(cmp26)); A("")
A("Daily, last 10 stream dates on the kworb track pages fetched for this dataset:\n"); A(md(d26_last)); A("")

A("## 2. Files\n")
A("| file | rows | content |\n|---|---|---|")
def nrows(f):
    p = os.path.join(OUT, f)
    return len(pd.read_parquet(p)) if f.endswith(".parquet") else len(pd.read_csv(p, low_memory=False))
for f, desc in [
    ("hot100_dec_2019_2025.csv", "Hot 100 top 20 of every chart dated 1 Nov .. 31 Jan, seasons 2019-2025, with holiday flag"),
    ("hot100_holiday_weekly_summary.csv", "one row per Nov-Jan chart week, seasons 2018-2026 (2026 in progress): #1/#2, holiday flags, holiday counts in top 5/10/20/100"),
    ("hot100_holiday_season_summary.csv", "one row per season: first/last chart with a holiday #1, #2, both; first chart after the run"),
    ("holiday_track_ids.csv", "Spotify track ids of curated holiday songs found on kworb chart pages (live + Wayback), with best chart position seen"),
    ("spotify_weekly_holiday_tracks.csv", "kworb track-page weekly tables (Global and US) for every id in holiday_track_ids.csv"),
    ("spotify_daily31_holiday_tracks.csv", "the rolling ~31-row daily table of the same live track pages (Global and US)"),
    ("spotify_weekly_contender_tracks.csv", "kworb track-page weekly tables of non-holiday tracks with an all-time weekly peak <= 3 (to identify #1/#2/#3 around the holiday songs)"),
    ("spotify_weekly_top3_holiday_seasons.csv", "per region and chart week (1 Nov .. 15 Jan, seasons 2019-2025): #1/#2/#3 with streams, margins, holiday counts"),
    ("spotify_holiday_season_summary.csv", "per region and season: first/last week with a holiday #1 / #2, smallest margin"),
    ("spotify_daily_prior_seasons.parquet", "daily Global and US values for seasons 2023-24 and 2024-25 from Wayback captures (observed, derived, archived track pages)"),
    ("spotify_daily_prior_seasons_top50_observed.csv", "the observed top-50 rows of the above (CSV copy)"),
    ("spotify_daily_prior_seasons_top3.csv", "daily #1/#2/#3 with margin on days where #1 and #2 are held"),
    ("spotify_daily_prior_seasons_coverage.csv", "day coverage per region and season"),
    ("spotify_weekly_prior_seasons_captures.parquet", "weekly Top 200 from the Wayback weekly captures of the two seasons (observed week + derived previous week)"),
    ("spotify_prior_seasons_trackpages_raw.parquet", "all daily and weekly cells parsed from the archived track pages"),
    ("wayback_capture_inventory.csv", "one row per downloaded chart-page capture: timestamp, page title, chart date, rows parsed")]:
    A(f"| `{f}` | {nrows(f)} | {desc} |")
A("")
A("Raw cache: `raw/cdx/` (CDX JSON), `raw/wb/<page>/<timestamp>.html` (chart-page captures), `raw/wb_track/<track_id>_<timestamp>.html` (archived track pages), "
  "`raw/kworb_track/<track_id>.html` (live track pages), `raw/kworb_live/<page>_<YYYYMMDD>.html` (live chart pages). Logs in `logs/`.\n")
A("### Schemas\n")
A("- `hot100_dec_2019_2025.csv`: `season`, `chart_date` (Saturday), `tracking_week_fri`, `tracking_week_thu`, `rank` (1-20), `title`, `artist`, `last_week`, `peak`, `weeks_on_chart`, "
  "`holiday_flag`, `holiday_song` (canonical name), `holiday_flag_method` (`curated_list` / `keyword_only_not_counted` / empty), `source`, `quality`.")
A("- `hot100_holiday_weekly_summary.csv`: `season`, `chart_date`, `tracking_week_fri`, `tracking_week_thu`, `no1_title`, `no1_artist`, `no1_holiday`, `no2_*`, `n_holiday_top5/10/20/100`, "
  "`best_holiday_rank`, `best_holiday_title`, `best_nonholiday_rank`, `best_nonholiday_title`, `season_complete`, `holdout_week`, `source`, `quality`.")
A("- `spotify_weekly_holiday_tracks.csv`: `chart_date` (Thursday ending the week; 2013-2015 rows are weeks ending Sunday and are flagged), `week_start`, `season`, `region` (Global / US), "
  "`holiday_song`, `artist`, `title`, `track_id`, `rank` (Top 200 position), `streams`, `source`, `fetched_date`, `quality` (`ok`, `rank_only_no_streams`, "
  "`|old_chart_week_ending_sunday`, `|duplicate_chart_row_other_track_id`).")
A("- `spotify_daily31_holiday_tracks.csv`: `stream_date`, `region`, `holiday_song`, `artist`, `title`, `track_id`, `rank`, `streams`, `source`, `fetched_date`, `quality`.")
A("- `spotify_weekly_top3_holiday_seasons.csv`: `region`, `chart_date`, `week_start_fri`, `season`, `noN_title`, `noN_artist`, `noN_streams`, `noN_holiday`, `noN_source` (N=1..3), "
  "`n_holiday_top10/50/200`, `best_holiday_rank`, `margin_1_2_pct`, `margin_2_3_pct` (lead in % of the higher song's streams), `quality` (`ok` / `rank_unknown:<ranks>`), `source`.")
A("- `spotify_daily_prior_seasons.parquet`: `stream_date`, `season` (2023 / 2024), `region`, `rank` (empty for derived rows), `artist`, `title`, `track_id`, `streams`, "
  "`value_type` (`observed` = row of a captured chart for its own chart day; `observed_track_page` = cell of an archived track page; `derived_prev_day` = Streams minus the page's day-over-day change; "
  "`derived_d_minus_7` = Streams minus the change of the 7-day total), `streams_change_1d`, `streams_7day`, `streams_7day_change`, `total_streams`, `days_on_chart`, `peak`, "
  "`holiday_flag`, `holiday_song`, `capture_ts`, `source`, `quality`.")
A("- `spotify_weekly_prior_seasons_captures.parquet`: `chart_date`, `week_start_fri`, `region`, `rank`, `rank_by_streams_known`, `artist`, `title`, `track_id`, `streams`, `streams_change`, "
  "`value_type` (`observed` / `derived_prev_week`), `holiday_flag`, `holiday_song`, `capture_ts`, `source`, `quality`.\n")
A("### Holiday flag\n")
A(f"`scripts/gapfill/g12_holiday_list.py` holds a hand-curated list of {N_CURATED_SONGS} perennial holiday songs ({len(CURATED)} title keys). A row is flagged when its normalised title "
  "(lower case, accents and punctuation removed, Spotify ' - Remastered ...' suffix dropped) starts with a key; three ambiguous titles (Snowman, Mistletoe, Merry Christmas) also require the artist. "
  "Cover versions share the canonical `holiday_song`. Titles with a seasonal word that are not on the list are marked `keyword_only_not_counted` and are **not** counted as holiday "
  f"(in the Hot 100 top-20 file: {'; '.join(f'{t} ({a})' for t, a in kw_only.itertuples(index=False)) or 'none'}).\n")

A("## 3. Coverage\n")
A(f"**Hot 100** (`../billboard/hot100_weekly.parquet`): {H100.chart_date.nunique()} consecutive Saturdays {H100.chart_date.min().date()} .. {H100.chart_date.max().date()}, 100 rows each; "
  f"chart weeks by source: {bbsrc}. Top-20 file: {top20.chart_date.nunique()} chart weeks, {len(top20)} rows, {int(top20.holiday_flag.sum())} holiday rows, seasons {seasons_h[0]}-{seasons_h[-1]}.\n")
A(f"**Spotify weekly holiday tracks**: {n_ids} track ids for {n_songs_seen} of the {N_CURATED_SONGS} curated songs.\n"); A(md(wcov)); A("")
A("Requested and other major songs (weeks = distinct chart weeks on the Top 200, all ids of the song; Dec weeks = December Thursdays 2019-2025 on the Top 200):\n"); A(md(rq)); A("")
A("A track page lists only weeks in which the track was on the Top 200, so a missing week means 'below 200' or a hole in kworb's table; the two cannot be told apart from this source.\n")
A("**Wayback chart-page captures** (CDX window 15 Nov .. 5 Jan for daily pages, .. 20 Jan for weekly pages):\n"); A(md(cdx_tab)); A(""); A(md(inv_tab)); A("")
A(f"**Archived track pages**: {n_tp_files} captures downloaded; {len(tp_daily)} daily cells for {tp_daily.track_id.nunique()} tracks.\n")
A(f"**Daily prior seasons** (`spotify_daily_prior_seasons.parquet`, {len(DP)} rows; by value_type: {dp_vt}). Window 15 Nov .. 5 Jan = 52 days per season:\n"); A(md(dp_cov)); A("")
A("`days_observed_top50` = days with a captured chart for that chart day (full top 200 with streams); `days_observed_or_derived` = days with at least 20 songs valued; "
  "`days_rank1_and_2_known` = days on which the #1 and #2 rows are held (from a chart capture or an archived track page).\n")

A("## 4. Known holes\n")
A("- Hot 100: no points or component totals, ranks only. No margin can be computed from this source.")
A("- Spotify weekly #1/#2/#3 is assembled from track pages, so a rank is known only if the song is a curated holiday track, a track with an all-time weekly peak <= 3, "
  f"or in a captured weekly chart / the G03 table. Weeks with an unknown rank: {int((T3.quality != 'ok').sum())} of {len(T3)} region-weeks. December weeks with #1 or #2 unknown:\n")
A(md(unk12) if len(unk12) else "none"); A("")
A("  In those weeks no curated holiday track id holds the unknown rank on its own track page.")
A("- Spotify daily for 2023-24 and 2024-25 is incomplete: see the `missing_days` column above. Derived rows have no rank. The Wayback has no capture for the listed days.")
A("- Spotify daily for seasons before 2023 was not collected (not in the task); the 2025-26 daily data is the team's `YoutubeSpotify-data/spotify_daily.csv`, used read-only in table 1.4.")
A("- `spotify_daily31_holiday_tracks.csv` is a rolling window (about the last 31 chart days of each track); it is not a history.")
A("- Christmas week 2025, Global: weekly chart total for Last Christmas is 85,802,156 (used here); the team's daily file sums to 2.1% more (audit section 2, item 3). Not resolved here.")
A("- Several Spotify ids exist per song. Rows that repeat the same chart row under a second id are kept and flagged `duplicate_chart_row_other_track_id`; exclude them when counting.\n")

A("## 5. How to refresh\n")
A("```\ncd strategy/scripts/gapfill\npython G13_hot100_fetch.py            # mirror -> ../billboard/hot100_weekly.parquet (re-downloads the newest 3 weeks)\n"
  "python G13_c_hot100_latest_bbcom.py   # adds weeks billboard.com shows but the mirror lacks (flagged)\n"
  "python G13_b_hot100_verify.py         # vs billboard.com (2 latest mirror dates) and vs Polymarket winners (non-holdout)\n"
  "python g12_a_hot100_holiday.py        # Hot 100 holiday files (no network)\n"
  "python g12_b_kworb_holiday_tracks.py  # live kworb chart pages (1 fetch/day) + track pages of new ids; --no-fetch to rebuild only\n"
  "python g12_c_wayback_prior_seasons.py # CDX + chart-page captures (cached)\n"
  "python g12_d_parse_prior_seasons.py   # parse -> daily / weekly prior-season tables\n"
  "python g12_e_wayback_trackpages.py    # archived track pages (cached), then run g12_d again\n"
  "python g12_f_spotify_holiday_summary.py  # contender track pages + top-3 tables; --no-fetch to rebuild only\n"
  "python g12_g_readme.py                # this file\n```")
A("Cached track pages in `raw/kworb_track/` are not re-downloaded; delete a file (or the folder) to refresh the weekly tables after new chart weeks are published. "
  "Rates: kworb 2.6 s, web.archive.org 6.5 s, with back-off.\n")
open(os.path.join(OUT, "README.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("README written:", os.path.join(OUT, "README.md"), "lines", sum(x.count("\n") + 1 for x in L))
