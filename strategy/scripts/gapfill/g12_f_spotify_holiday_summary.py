"""G12: Spotify weekly #1/#2/#3 in holiday seasons, Global and US, with margins.
Inputs : spotify_weekly_holiday_tracks.csv (g12_b), spotify_daily_prior_seasons.parquet + spotify_weekly_prior_seasons_captures.parquet (g12_d),
         data_ext/probe_spotify/weekly_truth_probe.csv (report 07: weekly #1/#2 with streams for 2025-11 .. 2026-11)
Step 1 : non-holiday contenders = tracks ranked <= 3 on any captured daily or weekly chart of the 2023-24 / 2024-25 seasons; their live kworb
         track pages (weekly tables) are fetched (cached in raw/kworb_track/) -> spotify_weekly_contender_tracks.csv
Step 2 : per region and chart week (week-ending Thursday, 1 Nov .. 15 Jan, seasons 2019-2025) take ranks 1..3 from the union of all sources
         -> spotify_weekly_top3_holiday_seasons.csv ; season summary -> spotify_holiday_season_summary.csv
A rank that none of our sources holds is left empty with quality 'rank_unknown' (in 2019-2022 we hold holiday tracks only, so an empty
rank there is a non-holiday song or a hole in a kworb track-page weekly table).
Usage: python g12_f_spotify_holiday_summary.py [--no-fetch]
"""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import g12_b_kworb_holiday_tracks as B
from g12_holiday_list import holiday_song

OUT = B.OUT; ST = B.ST
H = pd.read_csv(os.path.join(OUT, "spotify_weekly_holiday_tracks.csv"), parse_dates=["chart_date"])
D = pd.read_parquet(os.path.join(OUT, "spotify_daily_prior_seasons.parquet"))
WC = pd.read_parquet(os.path.join(OUT, "spotify_weekly_prior_seasons_captures.parquet"))

# ---- step 1: contenders
c = pd.concat([D[(D["rank"] <= 3) & ~D.holiday_flag][["track_id", "artist", "title"]],
               WC[(WC["rank"] <= 3) & ~WC.holiday_flag][["track_id", "artist", "title"]]]).dropna(subset=["track_id"]).drop_duplicates("track_id")
# plus every track whose all-time weekly peak is <= 3 on either chart (kworb weekly totals pages; one fetch per day, cached)
import re, datetime as dt
from bs4 import BeautifulSoup
tot = []
for page in ("global_weekly_totals", "us_weekly_totals"):
    fp = os.path.join(B.LIVE, f"{page}_{dt.date.today():%Y%m%d}.html")
    old_ = sorted(__import__("glob").glob(os.path.join(B.LIVE, page + "_*.html")))
    if not os.path.exists(fp):
        if "--no-fetch" in sys.argv and old_: fp = old_[-1]
        else: open(fp, "wb").write(B.kget(f"https://kworb.net/spotify/country/{page}.html").content)
    soup = BeautifulSoup(B.decode(open(fp, "rb").read()), "html.parser")
    for tr in soup.find("table").find("tbody").find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 4: continue
        pk = tds[3].get_text(strip=True)
        if not pk.isdigit() or int(pk) > 3: continue
        txt = tds[0].get_text(" ", strip=True); tid = None; song = None
        for a in tds[0].find_all("a"):
            mm = re.search(r"track/([A-Za-z0-9]{22})", a.get("href", ""))
            if mm: tid = mm.group(1); song = a.get_text(" ", strip=True)
        if tid: tot.append(dict(track_id=tid, artist=txt.split(" - ", 1)[0], title=song))
tot = pd.DataFrame(tot).drop_duplicates("track_id")
print("tracks with all-time weekly peak <= 3 (Global or US totals pages):", len(tot))
tot = tot[~tot.track_id.isin(set(H.track_id))]
c = pd.concat([c, tot]).drop_duplicates("track_id")
print("non-holiday contender ids:", len(c))
rows = []
for r in c.itertuples():
    fp = os.path.join(B.TR, r.track_id + ".html")
    if not os.path.exists(fp):
        if "--no-fetch" in sys.argv: continue
        resp = B.kget(f"https://kworb.net/spotify/track/{r.track_id}.html")
        if resp is None: print("404", r.track_id); continue
        open(fp, "wb").write(resp.content); nf = globals().get("nf", 0) + 1
        if nf % 50 == 0: print("fetched", nf, flush=True)
    w = B.track_tables(fp)["weekly"]
    if len(w): rows.append(w.assign(track_id=r.track_id, artist=r.artist, title=r.title))
C = pd.concat(rows, ignore_index=True)
C["chart_date"] = pd.to_datetime(C.date); C["week_start"] = C.chart_date - pd.Timedelta(days=6)
C["season"] = (C.chart_date - pd.Timedelta(days=200)).dt.year
C["holiday_song"] = [holiday_song(t, a or "") for t, a in zip(C.title, C.artist)]; C["source"] = "kworb.net/spotify/track/<track_id>.html weekly table"
C["quality"] = C.streams.map(lambda x: "ok" if pd.notna(x) else "rank_only_no_streams"); C["streams"] = C.streams.astype("Int64")
C = C[["chart_date", "week_start", "season", "region", "holiday_song", "artist", "title", "track_id", "rank", "streams", "source", "quality"]].sort_values(["region", "chart_date", "rank"])
C.to_csv(os.path.join(OUT, "spotify_weekly_contender_tracks.csv"), index=False, date_format="%Y-%m-%d")
print("contender weekly rows", len(C), "tracks", C.track_id.nunique())

# ---- step 2: union of sources, ranks 1..3
P = pd.read_csv(os.path.join(ST, "data_ext", "probe_spotify", "weekly_truth_probe.csv"), parse_dates=["week"])
P = P.rename(columns={"week": "chart_date", "pos": "rank"})
P["artist"] = P.name.str.split(" - ", n=1).str[0]; P["title"] = P.name.str.split(" - ", n=1).str[1]
P["src"] = "probe07 weekly_truth_probe.csv (" + P.src.astype(str) + ")"
U = pd.concat([
    H.assign(src="kworb track page weekly table", prio=0)[["region", "chart_date", "rank", "artist", "title", "track_id", "streams", "src", "prio"]],
    C.assign(src="kworb track page weekly table", prio=0)[["region", "chart_date", "rank", "artist", "title", "track_id", "streams", "src", "prio"]],
    WC[WC.value_type == "observed"].assign(src="wayback weekly chart capture", prio=1)[["region", "chart_date", "rank", "artist", "title", "track_id", "streams", "src", "prio"]],
    P.assign(prio=2)[["region", "chart_date", "rank", "artist", "title", "track_id", "streams", "src", "prio"]]], ignore_index=True)
# optional 4th source: teammate table G03 (data_ext/spotify/weekly_top200_{global,us}.parquet, weeks 2022-12 .. today), read-only, lowest priority
g03 = [os.path.join(ST, "data_ext", "spotify", f"weekly_top200_{r}.parquet") for r in ("global", "us")]
if all(os.path.exists(x) for x in g03):
    G3 = pd.concat([pd.read_parquet(x) for x in g03], ignore_index=True)
    G3 = G3[(G3["rank"] <= 3) & G3.streams.notna()]
    G3 = pd.DataFrame(dict(region=G3.region.map({"global": "Global", "us": "US"}).values, chart_date=pd.to_datetime(G3.week_end_thursday).values,
                           rank=G3["rank"].astype(int).values, artist=G3.artist.values, title=G3.title.values, track_id=G3.track_id.values,
                           streams=G3.streams.astype("int64").values, src=("G03 weekly_top200 (" + G3.quality.astype(str) + ")").values, prio=3))
    print("G03 weekly_top200 rank<=3 rows added as 4th source:", len(G3))
    U = pd.concat([U, G3], ignore_index=True)
U = U[U["rank"].notna() & (U["rank"] <= 3) & U.streams.notna()]
# cross-source agreement on (region, week, rank)
g = U.groupby(["region", "chart_date", "rank"]).agg(n_src=("src", "nunique"), n_streams=("streams", "nunique"), n_tracks=("track_id", "nunique")).reset_index()
multi = g[g.n_src > 1]
print("rank<=3 cells seen in >1 source:", len(multi), "| same streams:", int((multi.n_streams == 1).sum()), "| conflicting:", int((multi.n_streams > 1).sum()))
if (multi.n_streams > 1).any():
    print("conflicting cells (all sources shown; the lowest prio number is used):")
    print(U.merge(multi[multi.n_streams > 1][["region", "chart_date", "rank"]])[["region", "chart_date", "rank", "title", "streams", "src", "prio"]].sort_values(["region", "chart_date", "rank", "prio"]).to_string())
dupe = U[U.prio == 0].groupby(["region", "chart_date", "rank"]).track_id.nunique()
print("track-page cells where two different track ids claim the same rank:", int((dupe > 1).sum()))
U = U.sort_values("prio").drop_duplicates(["region", "chart_date", "rank"])
U["holiday_song"] = [holiday_song(t, a or "") for t, a in zip(U.title, U.artist)]

# holiday counts in top 10 / top 50 (from holiday track pages)
hc = H[~H.quality.astype(str).str.contains("duplicate_chart_row")].groupby(["region", "chart_date"]).agg(n_holiday_top10=("rank", lambda s: int((s <= 10).sum())), n_holiday_top50=("rank", lambda s: int((s <= 50).sum())),
                                           n_holiday_top200=("rank", "size"), best_holiday_rank=("rank", "min")).reset_index()
weeks = pd.date_range("2019-11-07", "2026-01-15", freq="W-THU")
weeks = [w for w in weeks if (w.month, w.day) >= (11, 1) or (w.month == 1 and w.day <= 15)]
out = []
for reg in ("Global", "US"):
    for w in weeks:
        rec = dict(region=reg, chart_date=w, week_start_fri=w - pd.Timedelta(days=6), season=(w - pd.Timedelta(days=200)).year)
        for k in (1, 2, 3):
            x = U[(U.region == reg) & (U.chart_date == w) & (U["rank"] == k)]
            if len(x):
                x = x.iloc[0]
                rec.update({f"no{k}_title": x.title, f"no{k}_artist": x.artist, f"no{k}_streams": int(x.streams), f"no{k}_holiday": isinstance(x.holiday_song, str), f"no{k}_source": x.src})
            else:
                rec.update({f"no{k}_title": None, f"no{k}_artist": None, f"no{k}_streams": None, f"no{k}_holiday": None, f"no{k}_source": None})
        out.append(rec)
T = pd.DataFrame(out).merge(hc, on=["region", "chart_date"], how="left")
for k in (1, 2, 3): T[f"no{k}_streams"] = T[f"no{k}_streams"].astype("Int64")
T["margin_1_2_pct"] = ((T.no1_streams - T.no2_streams) / T.no1_streams.astype(float) * 100).astype(float).round(2)
T["margin_2_3_pct"] = ((T.no2_streams - T.no3_streams) / T.no2_streams.astype(float) * 100).astype(float).round(2)
def q(r):
    miss = [str(k) for k in (1, 2, 3) if pd.isna(r[f"no{k}_streams"])]
    return "ok" if not miss else "rank_unknown:" + "+".join(miss)
T["quality"] = T.apply(q, axis=1)
T["source"] = "kworb track pages + wayback weekly captures + probe07 weekly truth + G03 weekly_top200 (see noN_source)"
T.to_csv(os.path.join(OUT, "spotify_weekly_top3_holiday_seasons.csv"), index=False, date_format="%Y-%m-%d")

pd.set_option("display.width", 320, "display.max_rows", 500, "display.max_columns", 40, "display.max_colwidth", 30)
v = T[(T.best_holiday_rank <= 5) | T.no1_holiday.fillna(False) | T.no2_holiday.fillna(False)]
sh = lambda s: s.fillna("?").astype(str).str[:24]
print(pd.DataFrame(dict(region=v.region, week_end=v.chart_date.dt.date, no1=sh(v.no1_title), h1=v.no1_holiday, s1=v.no1_streams, no2=sh(v.no2_title), h2=v.no2_holiday, s2=v.no2_streams,
                        no3=sh(v.no3_title), s3=v.no3_streams, m12=v.margin_1_2_pct, m23=v.margin_2_3_pct, hol_top10=v.n_holiday_top10, q=v.quality)).to_string())

srows = []
for (reg, season), g in T.groupby(["region", "season"]):
    h1 = g[g.no1_holiday == True]; h2 = g[g.no2_holiday == True]
    d = lambda s, f: (getattr(s, f)().date().isoformat() if len(s) else None)
    srows.append(dict(region=reg, season=season, first_week_holiday_no1=d(h1.chart_date, "min"), last_week_holiday_no1=d(h1.chart_date, "max"), weeks_holiday_no1=len(h1),
                      holiday_no1_songs="; ".join(f"{t} x{n}" for t, n in h1.no1_title.value_counts().items()),
                      first_week_holiday_no2=d(h2.chart_date, "min"), last_week_holiday_no2=d(h2.chart_date, "max"), weeks_holiday_no2=len(h2),
                      first_week_holiday_in_top3=d(g[g.best_holiday_rank <= 3].chart_date, "min"), first_week_holiday_in_top10=d(g[g.best_holiday_rank <= 10].chart_date, "min"),
                      last_week_holiday_in_top10=d(g[g.best_holiday_rank <= 10].chart_date, "max"),
                      weeks_with_unknown_no1_or_no2=int(g[(g.chart_date.dt.month == 12)][["no1_streams", "no2_streams"]].isna().any(axis=1).sum()),
                      min_margin_1_2_pct_when_holiday_no1=(h1.margin_1_2_pct.min() if len(h1) else None),
                      source="derived from spotify_weekly_top3_holiday_seasons.csv", quality="derived_from_curated_flag"))
S = pd.DataFrame(srows); S.to_csv(os.path.join(OUT, "spotify_holiday_season_summary.csv"), index=False)
print(S.drop(columns=["source", "quality"]).to_string())
