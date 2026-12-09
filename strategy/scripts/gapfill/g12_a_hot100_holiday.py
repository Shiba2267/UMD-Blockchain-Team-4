"""G12 (a): Hot 100 holiday seasons from data_ext/billboard/hot100_weekly.parquet (no network).
Outputs (data_ext/holiday/):
  hot100_dec_2019_2025.csv            top-20 of every chart dated 1 Nov .. 31 Jan, seasons 2019-20 .. 2025-26, with holiday flags
  hot100_holiday_weekly_summary.csv   one row per chart week, seasons 2018-19 .. 2025-26: #1/#2, holiday flags, counts in top 5/10/20
  hot100_holiday_season_summary.csv   one row per season: first/last chart week with a holiday #1, #2, both, top-10 entry
Season = year of the November (season 2025 = Nov 2025 .. Jan 2026). The 2026 season (in progress) is excluded from the top-20 file;
it appears in the two summary files with season_complete=False (charts dated after 2026-11-13 belong to Polymarket holdout events:
chart facts only, no price analysis).
"""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from g12_holiday_list import holiday_song, keyword_hit, N_CURATED_SONGS

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ST, "data_ext", "holiday"); os.makedirs(OUT, exist_ok=True)
df = pd.read_parquet(os.path.join(ST, "data_ext", "billboard", "hot100_weekly.parquet"))
df = df[df.chart_date.dt.month.isin([11, 12, 1])].copy()
df["season"] = (df.chart_date - pd.Timedelta(days=45)).dt.year          # Nov/Dec -> same year, Jan -> previous year
df = df[(df.season >= 2018) & (df.season <= 2026)]
LAST_COMPLETE = 2025   # season 2026 is in progress: kept in the weekly/season summaries with season_complete=False, not in the top-20 file
df["holiday_song"] = [holiday_song(t, a) for t, a in zip(df.title, df.artist)]
df["holiday_flag"] = df.holiday_song.notna()
df["holiday_keyword_only"] = [(not h) and keyword_hit(t) for h, t in zip(df.holiday_flag, df.title)]
df["holiday_flag_method"] = df.holiday_flag.map({True: "curated_list", False: ""})
df.loc[df.holiday_keyword_only, "holiday_flag_method"] = "keyword_only_not_counted"
print("curated songs in list:", N_CURATED_SONGS)
print("distinct curated holiday songs seen in Hot 100 Nov-Jan 2018-2025:", df[df.holiday_flag].holiday_song.nunique())
kw = df[df.holiday_keyword_only & (df["rank"] <= 50)].groupby(["title", "artist"]).agg(n=("rank", "size"), best=("rank", "min")).reset_index().sort_values("best")
print("keyword-only (not curated) titles in top 50, for review:\n", kw.head(40).to_string())

cols = ["season", "chart_date", "tracking_week_fri", "tracking_week_thu", "rank", "title", "artist", "last_week", "peak",
        "weeks_on_chart", "holiday_flag", "holiday_song", "holiday_flag_method", "source", "quality"]
top20 = df[(df["rank"] <= 20) & (df.season >= 2019) & (df.season <= LAST_COMPLETE)][cols].sort_values(["chart_date", "rank"])
top20.to_csv(os.path.join(OUT, "hot100_dec_2019_2025.csv"), index=False, date_format="%Y-%m-%d")
print("top20 file rows", len(top20), "weeks", top20.chart_date.nunique(), "per season:", top20.groupby("season").chart_date.nunique().to_dict(),
      "holiday rows", int(top20.holiday_flag.sum()), "keyword-only rows", int((top20.holiday_flag_method == "keyword_only_not_counted").sum()))

# weekly summary
rows = []
for (season, cd), g in df.groupby(["season", "chart_date"]):
    g = g.sort_values("rank"); r1, r2 = g.iloc[0], g.iloc[1]
    hol = g[g.holiday_flag]; non = g[~g.holiday_flag]
    rows.append(dict(season=season, chart_date=cd, tracking_week_fri=r1.tracking_week_fri, tracking_week_thu=r1.tracking_week_thu,
                     no1_title=r1.title, no1_artist=r1.artist, no1_holiday=bool(r1.holiday_flag),
                     no2_title=r2.title, no2_artist=r2.artist, no2_holiday=bool(r2.holiday_flag),
                     n_holiday_top5=int((hol["rank"] <= 5).sum()), n_holiday_top10=int((hol["rank"] <= 10).sum()),
                     n_holiday_top20=int((hol["rank"] <= 20).sum()), n_holiday_top100=len(hol),
                     best_holiday_rank=int(hol["rank"].min()) if len(hol) else None,
                     best_holiday_title=hol.iloc[0].title if len(hol) else None,
                     best_nonholiday_rank=int(non["rank"].min()), best_nonholiday_title=non.iloc[0].title,
                     season_complete=bool(season <= LAST_COMPLETE), holdout_week=bool(cd > pd.Timestamp("2026-11-13")),
                     source=r1.source, quality="derived_from_curated_flag" + ("" if r1.quality == "ok" else "|" + r1.quality)))
wk = pd.DataFrame(rows)
wk["best_holiday_rank"] = wk.best_holiday_rank.astype("Int64")
wk.to_csv(os.path.join(OUT, "hot100_holiday_weekly_summary.csv"), index=False, date_format="%Y-%m-%d")

# season summary
def fl(s):
    return (s.min().date().isoformat(), s.max().date().isoformat(), len(s)) if len(s) else (None, None, 0)
srows = []
for season, g in wk.groupby("season"):
    a = fl(g[g.no1_holiday].chart_date); b = fl(g[g.no2_holiday].chart_date); c = fl(g[g.no1_holiday & g.no2_holiday].chart_date)
    t10 = fl(g[g.n_holiday_top10 > 0].chart_date); t10all = g[g.n_holiday_top10 >= 5].chart_date
    h1 = g[g.no1_holiday]
    after = g[(g.chart_date > h1.chart_date.max())] if len(h1) else g.iloc[0:0]
    srows.append(dict(season=season, first_chart_holiday_no1=a[0], last_chart_holiday_no1=a[1], weeks_holiday_no1=a[2],
                      first_tracking_fri_holiday_no1=(h1.tracking_week_fri.min().date().isoformat() if len(h1) else None),
                      last_tracking_thu_holiday_no1=(h1.tracking_week_thu.max().date().isoformat() if len(h1) else None),
                      holiday_no1_songs="; ".join(f"{t} x{n}" for t, n in h1.no1_title.value_counts().items()),
                      first_chart_holiday_no2=b[0], last_chart_holiday_no2=b[1], weeks_holiday_no2=b[2],
                      first_chart_holiday_no1_and_no2=c[0], last_chart_holiday_no1_and_no2=c[1], weeks_holiday_no1_and_no2=c[2],
                      first_chart_holiday_in_top10=t10[0], last_chart_holiday_in_top10=t10[1],
                      first_chart_5plus_holiday_in_top10=(t10all.min().date().isoformat() if len(t10all) else None),
                      max_holiday_in_top10=int(g.n_holiday_top10.max()),
                      no1_first_chart_after_holiday_run=(after.iloc[0].no1_title if len(after) else None),
                      first_chart_after_holiday_run=(after.iloc[0].chart_date.date().isoformat() if len(after) else None),
                      n_holiday_top10_first_chart_after=(int(after.iloc[0].n_holiday_top10) if len(after) else None),
                      season_complete=bool(season <= LAST_COMPLETE), last_chart_in_data=g.chart_date.max().date().isoformat(),
                      source="hot100_weekly.parquet", quality="derived_from_curated_flag" + ("" if season <= LAST_COMPLETE else "|season_in_progress")))
ss = pd.DataFrame(srows)
ss.to_csv(os.path.join(OUT, "hot100_holiday_season_summary.csv"), index=False)
pd.set_option("display.width", 300, "display.max_columns", 40, "display.max_rows", 300, "display.max_colwidth", 45)
print(ss.T.to_string())
v = wk[(wk.chart_date.dt.month != 11) | (wk.n_holiday_top10 > 0) | (wk.chart_date.dt.day > 14)]
print(v[["season", "chart_date", "tracking_week_fri", "tracking_week_thu", "no1_title", "no1_holiday", "no2_title", "no2_holiday", "n_holiday_top5",
         "n_holiday_top10", "n_holiday_top20", "best_holiday_rank", "best_nonholiday_rank"]].to_string())
