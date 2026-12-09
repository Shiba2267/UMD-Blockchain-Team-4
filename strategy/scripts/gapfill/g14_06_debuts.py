"""G14 step 6: per-song debut features from YoutubeSpotify-data/spotify_daily.csv (Spotify Global daily, 2025-10-01..).
Output: data_ext/calendar/debuts.csv (one row per song key) and debuts_daily_first14.csv (long form, days 1-14).
No network. Song-days missing from the file are left missing (never zero)."""
import pandas as pd, numpy as np
from g14_common import *

sp = pd.read_csv(REPO / "YoutubeSpotify-data/spotify_daily.csv", encoding="utf-8-sig", parse_dates=["date"])
sp["key"] = sp.title.map(tkey) + "|" + sp.artist.map(akey)
FILE_START, FILE_END = sp.date.min(), sp.date.max()
rows_per_day = sp.groupby("date").size()
full_day = sp.groupby("date").full_chart_day.first()

# one row per song-day: the track id with the most streams that day (audit convention: max over track ids)
sp = sp.sort_values(["key", "date", "streams"], ascending=[True, True, False])
d = sp.groupby(["key", "date"], as_index=False).agg(streams=("streams", "first"), rank=("rank", "min"), official_rank=("official_rank", "min"),
                                                      us_streams=("us_streams", "max"), us_rank=("us_rank", "min"),
                                                      streams_source=("streams_source", "first"), track_id=("track_id", "first"),
                                                      n_track_ids=("track_id", "nunique"))
meta = sp.groupby("key").agg(title=("title", "first"), artist=("artist", "first"), featured=("featured", "first"),
                             track_ids=("track_id", lambda x: ",".join(sorted(set(x)))), polymarket_contender=("polymarket_contender", "max"))

rel = None
if (CAL / "releases.csv").exists():
    rel = pd.read_csv(CAL / "releases.csv").set_index("key")

out, long = [], []
for key, g in d.groupby("key"):
    g = g.set_index("date").sort_index()
    f0 = g.index[0]
    r = dict(key=key, title=meta.title[key], artist=meta.artist[key], featured=meta.featured[key], track_ids=meta.track_ids[key],
             polymarket_contender=bool(meta.polymarket_contender[key]),
             first_chart_date=f0.date().isoformat(), first_chart_dow=f0.day_name()[:3],
             left_censored=bool(f0 == FILE_START),
             prev_day_rows_in_file=int(rows_per_day.get(f0 - pd.Timedelta(days=1), 0)),
             debut_day_full_chart=bool(full_day[f0]),
             debut_rank=int(g["rank"].iloc[0]), debut_official_rank=g.official_rank.iloc[0],
             debut_streams=float(g.streams.iloc[0]), debut_streams_source=g.streams_source.iloc[0],
             debut_us_streams=g.us_streams.iloc[0])
    r["debut_us_share"] = r["debut_us_streams"] / r["debut_streams"] if pd.notna(r["debut_us_streams"]) else np.nan
    win = pd.date_range(f0, periods=14)
    s14 = g.streams.reindex(win)
    src14 = g.streams_source.reindex(win)
    for k in range(2, 8):
        r[f"d{k}_streams"] = s14.iloc[k - 1]
        r[f"d{k}_ratio"] = round(s14.iloc[k - 1] / s14.iloc[0], 4) if pd.notna(s14.iloc[k - 1]) else np.nan
    f7 = s14.iloc[:7]
    r["n_days_present_d1_d7"] = int(f7.notna().sum())
    r["complete_7d"] = bool(f7.notna().all())
    r["sum_d1_d7"] = float(f7.sum()) if r["complete_7d"] else np.nan
    r["sum7_over_d1"] = round(r["sum_d1_d7"] / r["debut_streams"], 4) if r["complete_7d"] else np.nan
    r["n_derived_cells_d1_d7"] = int(src14.iloc[:7].astype(str).str.startswith("derived").sum())
    w2 = s14.iloc[7:14]
    r["n_days_present_d8_d14"] = int(w2.notna().sum())
    r["sum_d8_d14"] = float(w2.sum()) if w2.notna().all() else np.nan
    r["week2_over_week1"] = round(r["sum_d8_d14"] / r["sum_d1_d7"], 4) if (r["complete_7d"] and w2.notna().all()) else np.nan
    # first Spotify tracking week (Fri..Thu) containing the debut
    thu = f0 + pd.Timedelta(days=(3 - f0.day_of_week) % 7)
    r["first_tracking_week_end_thu"] = thu.date().isoformat()
    r["days_in_first_tracking_week"] = int((thu - f0).days + 1)
    fw = g.streams.reindex(pd.date_range(f0, thu))
    r["first_tracking_week_streams"] = float(fw.sum()) if fw.notna().all() else np.nan
    r["first_tracking_week_complete"] = bool(fw.notna().all()) and thu <= FILE_END
    # peak
    pk = g.streams.idxmax()
    r["peak_streams"] = float(g.streams.max())
    r["peak_date"] = pk.date().isoformat()
    r["days_to_peak"] = int((pk - f0).days)
    r["best_rank"] = int(g["rank"].min())
    r["last_chart_date"] = g.index[-1].date().isoformat()
    r["n_chart_days"] = int(len(g))
    r["right_censored_7d"] = bool(f0 + pd.Timedelta(days=6) > FILE_END)
    # release info
    rd = None
    if rel is not None and key in rel.index:
        rr = rel.loc[key]
        r["release_date"] = rr.get("release_date")
        r["release_confidence"] = rr.get("confidence")
        rd = pd.to_datetime(rr.get("release_date"), errors="coerce")
    else:
        r["release_date"] = np.nan
        r["release_confidence"] = np.nan
    r["days_release_to_first_chart"] = (f0 - rd).days if rd is not None and pd.notna(rd) else np.nan
    if r["left_censored"]:
        t = "left_censored"
    elif pd.isna(r["days_release_to_first_chart"]):
        t = "unknown_release_date"
    elif -2 <= r["days_release_to_first_chart"] <= 7:
        t = "new_release"
    elif r["days_release_to_first_chart"] <= 60:
        t = "recent_release_late_entry"
    else:
        t = "catalog_entry"
    r["debut_type"] = t
    flags = []
    if r["left_censored"]:
        flags.append("left_censored_file_start")
    if not r["complete_7d"]:
        flags.append("right_censored" if r["right_censored_7d"] else "missing_days_in_d1_d7")
    if r["prev_day_rows_in_file"] < 195 and not r["left_censored"]:
        flags.append("prev_day_chart_partial")
    if r["n_derived_cells_d1_d7"] > 0:
        flags.append("has_derived_cells")
    if str(r["debut_streams_source"]).startswith("derived"):
        flags.append("debut_day_derived")
    r["quality_flag"] = "ok" if not flags else ";".join(flags)
    r["source"] = "YoutubeSpotify-data/spotify_daily.csv (kworb mirror of Spotify Global daily)"
    out.append(r)
    for i, (dt_, v) in enumerate(s14.items(), 1):
        if pd.notna(v):
            long.append(dict(key=key, stream_date=dt_.date().isoformat(), day_n=i, streams=float(v), ratio_to_d1=round(v / s14.iloc[0], 4),
                             rank=int(g["rank"].get(dt_)), streams_source=src14.get(dt_), dow=dt_.day_name()[:3]))

D = pd.DataFrame(out).sort_values(["first_chart_date", "debut_rank"]).reset_index(drop=True)
D.to_csv(CAL / "debuts.csv", index=False, encoding="utf-8")
L = pd.DataFrame(long)
L.to_csv(CAL / "debuts_daily_first14.csv", index=False, encoding="utf-8")

print("songs", len(D), "| file", FILE_START.date(), FILE_END.date())
print("left_censored", int(D.left_censored.sum()), "| debuts after file start", int((~D.left_censored).sum()))
nd = D[~D.left_censored]
print("complete_7d among debuts", int(nd.complete_7d.sum()), "| quality ok", int((nd.quality_flag == "ok").sum()))
print(nd.debut_type.value_counts().to_string())
print("debut rank<=50:", int((nd.debut_rank <= 50).sum()), "complete_7d", int(((nd.debut_rank <= 50) & nd.complete_7d).sum()),
      "| rank<=10:", int((nd.debut_rank <= 10).sum()), "complete_7d", int(((nd.debut_rank <= 10) & nd.complete_7d).sum()))
pd.set_option("display.width", 220)
cols = [f"d{k}_ratio" for k in range(2, 8)] + ["sum7_over_d1", "week2_over_week1"]
for nm, sel in [("new_release, Friday debut, rank<=50", (nd.debut_type == "new_release") & (nd.first_chart_dow == "Fri") & (nd.debut_rank <= 50)),
                ("new_release, Friday debut, rank<=10", (nd.debut_type == "new_release") & (nd.first_chart_dow == "Fri") & (nd.debut_rank <= 10)),
                ("catalog_entry, any day", nd.debut_type == "catalog_entry"),
                ("all debuts rank<=50 (any type)", nd.debut_rank <= 50)]:
    x = nd[sel]
    print(f"\n{nm}: n={len(x)}")
    print(pd.DataFrame({"count": x[cols].count(), "q25": x[cols].quantile(.25), "median": x[cols].median(), "q75": x[cols].quantile(.75)}).T.round(3).to_string())
