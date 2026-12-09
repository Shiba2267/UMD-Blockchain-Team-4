"""G12 (c, parse): Wayback captures of kworb global_daily / us_daily (and global_weekly / us_weekly) for the 2023-24 and 2024-25
holiday seasons -> data_ext/holiday/spotify_daily_prior_seasons.parquet , spotify_weekly_prior_seasons_captures.parquet
Each daily capture shows chart day D for 200 songs: Streams, Streams+ (change vs D-1), 7Day (rolling total), 7Day+ (change of the
rolling total vs D-1 = streams(D) - streams(D-7)). So besides the observed day D we derive
   D-1 : streams(D) - Streams+            (value_type derived_prev_day)
   D-7 : streams(D) - 7Day+               (value_type derived_d_minus_7; only when the song has Days >= 8, i.e. it was charting at D-7)
Derived rows have no rank. Observed rows win over derived rows for the same (region, stream_date, track_id).
No network. Run g12_c_wayback_prior_seasons.py first.
"""
import os, sys, re, glob
import pandas as pd
from bs4 import BeautifulSoup
sys.path.insert(0, os.path.dirname(__file__))
from g12_holiday_list import holiday_song

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ST, "data_ext", "holiday"); WB = os.path.join(OUT, "raw", "wb")


def decode(b):
    try: return b.decode("utf-8")
    except UnicodeDecodeError: return b.decode("cp1252", "replace")


def num(s):
    s = (s or "").replace(",", "").replace("+", "").strip()
    try: return float(s)
    except ValueError: return None


def parse(path):
    soup = BeautifulSoup(decode(open(path, "rb").read()), "html.parser")
    pt = soup.find("span", class_="pagetitle"); title = pt.get_text(" ", strip=True) if pt else ""
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", title)
    table = soup.find("table", id="spotifydaily") or soup.find("table", id="spotifyweekly") or soup.find("table", class_="sortable")
    if not m or table is None: return None, title, pd.DataFrame()
    heads = [th.get_text(" ", strip=True) for th in table.find("thead").find_all("th")]
    rows = []
    for tr in table.find("tbody").find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 5: continue
        rec = {h: td.get_text(" ", strip=True) for h, td in zip(heads, tds)}
        cell = tr.find("td", class_="text") or tds[2]
        txt = cell.get_text(" ", strip=True); tid = None; song = None; artist = None
        for a in cell.find_all("a"):
            mm = re.search(r"track/([A-Za-z0-9]{22})", a.get("href", ""))
            if mm: tid = mm.group(1); song = a.get_text(" ", strip=True)
        if " - " in txt:
            artist, rest = txt.split(" - ", 1); song = song or rest
        rec.update(artist=artist, title=song, track_id=tid)
        rows.append(rec)
    return "-".join(m.groups()), title, pd.DataFrame(rows)


def season_of(d):
    return (pd.Timestamp(d) - pd.Timedelta(days=200)).year


# ---------------- daily ----------------
obs = []; inv = []
for region, page in (("Global", "global_daily"), ("US", "us_daily")):
    for fp in sorted(glob.glob(os.path.join(WB, page, "*.html"))):
        ts = os.path.basename(fp)[:-5]
        cd, title, d = parse(fp)
        inv.append(dict(page=page, capture_ts=ts, page_title=title, chart_date=cd, rows=len(d)))
        if cd is None or d.empty: continue
        o = pd.DataFrame(dict(
            stream_date=pd.Timestamp(cd), region=region, rank=d["Pos"].map(num), artist=d.artist, title=d.title, track_id=d.track_id,
            streams=d["Streams"].map(num), streams_change_1d=d["Streams+"].map(num), streams_7day=d["7Day"].map(num),
            streams_7day_change=d["7Day+"].map(num), total_streams=d["Total"].map(num) if "Total" in d else None,
            days_on_chart=d["Days"].map(num) if "Days" in d else None, peak=d["Pk"].map(num) if "Pk" in d else None, capture_ts=ts))
        obs.append(o)
inv = pd.DataFrame(inv)
inv.to_csv(os.path.join(OUT, "wayback_capture_inventory.csv"), index=False)
O = pd.concat(obs, ignore_index=True)
O = O.sort_values("capture_ts").drop_duplicates(["region", "stream_date", "rank"], keep="last")
O["value_type"] = "observed"; O["quality"] = "ok"
# derived D-1
d1 = O[O.streams_change_1d.notna()].copy()
d1["streams"] = d1.streams - d1.streams_change_1d; d1["stream_date"] = d1.stream_date - pd.Timedelta(days=1)
d1["value_type"] = "derived_prev_day"; d1["quality"] = "derived_streams_minus_change"
# derived D-7
d7 = O[O.streams_7day_change.notna() & (O.days_on_chart >= 8)].copy()
d7["streams"] = d7.streams - d7.streams_7day_change; d7["stream_date"] = d7.stream_date - pd.Timedelta(days=7)
d7["value_type"] = "derived_d_minus_7"; d7["quality"] = "derived_streams_minus_7day_change"
for x in (d1, d7):
    for c in ("rank", "streams_change_1d", "streams_7day", "streams_7day_change", "total_streams", "days_on_chart", "peak"):
        x[c] = None
# archived track pages (g12_e): daily cells carry rank and streams for one track -> value_type observed_track_page
tp = os.path.join(OUT, "spotify_prior_seasons_trackpages_raw.parquet"); TPG = None
if os.path.exists(tp):
    T = pd.read_parquet(tp); T = T[(T.table == "daily") & T.streams.notna()]
    T = T[((T.date >= "2023-11-01") & (T.date <= "2024-01-15")) | ((T.date >= "2024-11-01") & (T.date <= "2025-01-15"))]
    TPG = pd.DataFrame(dict(stream_date=T.date.values, region=T.region.values, rank=T["rank"].astype(float).values, artist=T.artist.values, title=T.title.values,
                            track_id=T.track_id.values, streams=T.streams.astype(float).values, capture_ts=T.capture_ts.values))
    TPG["value_type"] = "observed_track_page"; TPG["quality"] = "ok"
    x = TPG.merge(O[["region", "stream_date", "track_id", "streams", "rank"]], on=["region", "stream_date", "track_id"], suffixes=("", "_chart"))
    print("track-page daily cells:", len(TPG), "| overlap with chart captures:", len(x), "same streams:", int((x.streams == x.streams_chart).sum()),
          "same rank:", int((x["rank"] == x.rank_chart).sum()))
A = pd.concat([O, d1, d7] + ([TPG] if TPG is not None else []), ignore_index=True)
# consistency check: derived vs observed where both exist
chk = A[A.value_type != "observed"].merge(O[["region", "stream_date", "track_id", "streams"]], on=["region", "stream_date", "track_id"], suffixes=("", "_obs"))
if len(chk):
    chk["rel"] = (chk.streams - chk.streams_obs).abs() / chk.streams_obs
    print("derived-vs-observed overlap check:")
    print(chk.groupby(["region", "value_type"]).agg(n=("rel", "size"), exact=("rel", lambda s: int((s == 0).sum())),
                                                   within_0p1pct=("rel", lambda s: int((s < 0.001).sum())), max_rel=("rel", "max")).to_string())
    bad = chk[chk.rel >= 0.001]
    A = A.merge(bad[["region", "stream_date", "track_id", "value_type"]].assign(_bad=1), on=["region", "stream_date", "track_id", "value_type"], how="left")
A["prio"] = A.value_type.map({"observed": 0, "observed_track_page": 1, "derived_prev_day": 2, "derived_d_minus_7": 3})
A = A[A.streams > 0].sort_values(["region", "stream_date", "track_id", "prio", "capture_ts"]).drop_duplicates(["region", "stream_date", "track_id"], keep="first")
A["season"] = A.stream_date.map(season_of)
A["holiday_song"] = [holiday_song(t, a or "") for t, a in zip(A.title, A.artist)]
A["holiday_flag"] = A.holiday_song.notna()
A["source"] = "web.archive.org capture of kworb.net/spotify/country/" + A.region.map({"Global": "global_daily", "US": "us_daily"}) + ".html"
A.loc[A.value_type == "observed_track_page", "source"] = "web.archive.org capture of kworb.net/spotify/track/<track_id>.html (daily table)"
# fill rank of derived rows where it is unambiguous is NOT attempted; rank stays empty for derived rows
for c in ("rank", "streams", "streams_change_1d", "streams_7day", "streams_7day_change", "total_streams", "days_on_chart", "peak"):
    A[c] = pd.to_numeric(A[c], errors="coerce").round().astype("Int64")
A = A[["stream_date", "season", "region", "rank", "artist", "title", "track_id", "streams", "value_type", "streams_change_1d", "streams_7day",
       "streams_7day_change", "total_streams", "days_on_chart", "peak", "holiday_flag", "holiday_song", "capture_ts", "source", "quality"]]
A = A.sort_values(["region", "stream_date", "value_type", "rank", "streams"], ascending=[True, True, False, True, False]).reset_index(drop=True)
A.to_parquet(os.path.join(OUT, "spotify_daily_prior_seasons.parquet"), index=False)
A[(A["rank"] <= 50) & (A.value_type == "observed")].to_csv(os.path.join(OUT, "spotify_daily_prior_seasons_top50_observed.csv"), index=False, date_format="%Y-%m-%d")

print("daily captures parsed:", inv[inv.page.str.contains("daily")].groupby("page").agg(captures=("capture_ts", "size"), parsed=("rows", lambda s: int((s > 0).sum()))).to_dict("index"))
print("rows", len(A), A.value_type.value_counts().to_dict())
win = {2023: ("2023-11-15", "2024-01-05"), 2024: ("2024-11-15", "2025-01-05")}
cov = []
for (reg, season), g in A.groupby(["region", "season"]):
    lo, hi = win[season]; days = pd.date_range(lo, hi)
    go = g[g.value_type == "observed"]
    full = set(go.groupby("stream_date").size()[lambda s: s >= 50].index)
    anyd = set(g.stream_date.unique())
    # days on which the top songs are known: at least 20 songs with a value
    n20 = set(g.groupby("stream_date").size()[lambda s: s >= 20].index)
    rk = g[g["rank"].notna() & (g["rank"] <= 5)].groupby("stream_date")["rank"].nunique()
    top2 = g[g["rank"].notna() & (g["rank"] <= 2)].groupby("stream_date")["rank"].nunique()
    cov.append(dict(region=reg, season=season, window_days=len(days), days_observed_top50=len(full & set(days)),
                    days_observed_or_derived=len(n20 & set(days)), days_rank1_and_2_known=len(set(top2[top2 == 2].index) & set(days)),
                    days_rank1to5_known=len(set(rk[rk == 5].index) & set(days)), first=min(anyd).date(), last=max(anyd).date(),
                    missing_days=" ".join(d.strftime("%m-%d") for d in days if d not in n20)))
cov = pd.DataFrame(cov); pd.set_option("display.width", 300, "display.max_colwidth", 400)
print(cov.to_string())
cov.to_csv(os.path.join(OUT, "spotify_daily_prior_seasons_coverage.csv"), index=False)

# daily #1 / #2 on the days where both ranks are known
R = A[A["rank"].notna() & (A["rank"] <= 3)]
piv = {}
for k in (1, 2, 3):
    x = R[R["rank"] == k].drop_duplicates(["region", "stream_date"]).set_index(["region", "stream_date"])
    piv[k] = x[["title", "artist", "streams", "holiday_flag", "value_type"]].add_prefix(f"no{k}_")
TOP = piv[1].join(piv[2], how="inner").join(piv[3], how="left").reset_index()
TOP["margin_1_2_pct"] = ((TOP.no1_streams - TOP.no2_streams).astype(float) / TOP.no1_streams.astype(float) * 100).round(2)
TOP["season"] = TOP.stream_date.map(season_of); TOP["weekday"] = TOP.stream_date.dt.day_name()
TOP["source"] = "spotify_daily_prior_seasons.parquet"; TOP["quality"] = "ok"
TOP.sort_values(["region", "stream_date"]).to_csv(os.path.join(OUT, "spotify_daily_prior_seasons_top3.csv"), index=False, date_format="%Y-%m-%d")
for (reg, season), g in TOP.groupby(["region", "season"]):
    h = g[g.no1_holiday_flag]; nh = g[~g.no1_holiday_flag & (g.stream_date.dt.month == 12)]
    print(f"daily #1 {reg} {season}: days with #1,#2 known {len(g)}; first known day with holiday #1 {h.stream_date.min().date() if len(h) else None}; "
          f"last {h.stream_date.max().date() if len(h) else None}; last known December day with a non-holiday #1 {nh.stream_date.max().date() if len(nh) else None}")

# ---------------- weekly captures ----------------
wk = []
for region, page in (("Global", "global_weekly"), ("US", "us_weekly")):
    for fp in sorted(glob.glob(os.path.join(WB, page, "*.html"))):
        ts = os.path.basename(fp)[:-5]
        cd, title, d = parse(fp)
        if cd is None or d.empty: print("weekly capture not parsed", page, ts, title); continue
        if "Streams" not in d: print("weekly capture without Streams col", page, ts, list(d.columns)); continue
        w = pd.DataFrame(dict(chart_date=pd.Timestamp(cd), region=region, rank=d["Pos"].map(num), artist=d.artist, title=d.title,
                              track_id=d.track_id, streams=d["Streams"].map(num),
                              streams_change=d["Streams+"].map(num) if "Streams+" in d else None, capture_ts=ts, value_type="observed", quality="ok"))
        wk.append(w)
        p = w[w.streams_change.notna()].copy()
        p["streams"] = p.streams - p.streams_change; p["chart_date"] = p.chart_date - pd.Timedelta(days=7); p["rank"] = None
        p["value_type"] = "derived_prev_week"; p["quality"] = "derived_streams_minus_change"; wk.append(p)
if wk:
    Wk = pd.concat(wk, ignore_index=True)
    Wk["prio"] = (Wk.value_type != "observed").astype(int)
    Wk = Wk[Wk.streams > 0].sort_values(["region", "chart_date", "track_id", "prio", "capture_ts"]).drop_duplicates(["region", "chart_date", "track_id"])
    # rank for derived weeks = order by streams among known songs (complete only for songs still charting a week later)
    Wk["rank_by_streams_known"] = Wk.groupby(["region", "chart_date"]).streams.rank(ascending=False, method="min")
    Wk["week_start_fri"] = Wk.chart_date - pd.Timedelta(days=6)
    Wk["holiday_song"] = [holiday_song(t, a or "") for t, a in zip(Wk.title, Wk.artist)]; Wk["holiday_flag"] = Wk.holiday_song.notna()
    Wk["source"] = "web.archive.org capture of kworb.net/spotify/country/" + Wk.region.map({"Global": "global_weekly", "US": "us_weekly"}) + ".html"
    for c in ("rank", "streams", "streams_change", "rank_by_streams_known"):
        Wk[c] = pd.to_numeric(Wk[c], errors="coerce").round().astype("Int64")
    Wk = Wk[["chart_date", "week_start_fri", "region", "rank", "rank_by_streams_known", "artist", "title", "track_id", "streams", "streams_change",
             "value_type", "holiday_flag", "holiday_song", "capture_ts", "source", "quality"]].sort_values(["region", "chart_date", "rank_by_streams_known"])
    Wk.to_parquet(os.path.join(OUT, "spotify_weekly_prior_seasons_captures.parquet"), index=False)
    print("weekly capture weeks:\n", Wk.groupby(["region", "chart_date", "value_type"]).size().to_string())
