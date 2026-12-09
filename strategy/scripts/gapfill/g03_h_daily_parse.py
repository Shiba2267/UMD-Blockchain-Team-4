"""G03 step h: weekly totals from kworb DAILY chart captures whose chart date is a Thursday.
On such a page the 7Day column = streams over the last 7 chart days = Fri..Thu = the chart week ending that Thursday (only
days on which the song was in the daily Top 200 are counted), and on a FRIDAY page 7Day minus 7Day+ (day-over-day change of
the rolling total) = Thursday's 7Day (only for songs on the chart both days). Ranks are ESTIMATED by sorting on the 7-day total.
Reads every daily capture on disk (own raw/wb, G12 holiday raw, probe, G02 wayback) - no network.
Output: interim/g03_daily7_captures.csv, interim/g03_daily7_rows.parquet. Prints validation against direct weekly charts."""
import os, glob, re
import numpy as np, pandas as pd
from bs4 import BeautifulSoup
from g03_common import RAW, OUT, STRAT, PROBE, _num, fix_mojibake

INT = os.path.join(OUT, "interim")
HOL = os.path.join(STRAT, "data_ext", "holiday", "raw", "wb")


def files(page):
    fs = {}
    for d in (os.path.join(HOL, page), os.path.join(PROBE, "wb", page), os.path.join(RAW, "wb", page)):
        for f in glob.glob(os.path.join(d, "*.html")):
            fs[os.path.basename(f)[:14]] = f
    for f in glob.glob(os.path.join(OUT, "raw_kworb", "wayback", page + "_*.html")):
        fs[re.search(r"_(\d{14})\.html", f).group(1)] = f
    return sorted(fs.items())


def parse_daily(path):
    raw = open(path, "rb").read().decode("utf-8", "replace")
    soup = BeautifulSoup(raw, "lxml")
    pt = soup.find("span", class_="pagetitle")
    ptitle = pt.get_text(" ", strip=True) if pt else ""
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", ptitle)
    date = "-".join(m.groups()) if m else None
    table = soup.find("table", id="spotifydaily") or soup.find("table", class_="sortable")
    if table is None or table.find("thead") is None or table.find("tbody") is None:
        return date, pd.DataFrame()
    heads = [th.get_text(" ", strip=True) for th in table.find("thead").find_all("th")]
    rows = []
    for tr in table.find("tbody").find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 8:
            continue
        rec = dict(zip(heads, [td.get_text(" ", strip=True) for td in tds]))
        tid = title = None
        artists = []
        for a in tr.find_all("a"):
            href = a.get("href", "")
            mm = re.search(r"track/([A-Za-z0-9]{22})", href)
            if mm:
                tid = mm.group(1); title = a.get_text(" ", strip=True)
            elif re.search(r"artist/([A-Za-z0-9]{22})", href):
                artists.append(a.get_text(" ", strip=True))
        full = rec.get("Artist and Title", "")
        if title is None and " - " in full:
            title = full.split(" - ", 1)[1]
        if not artists and " - " in full:
            artists = [full.split(" - ", 1)[0]]
        rows.append(dict(daily_rank=_num(rec.get("Pos")), track_id=tid, artist=fix_mojibake(artists[0] if artists else None),
                         title=fix_mojibake(title), artist_title_raw=fix_mojibake(full), days_on_daily_chart=_num(rec.get("Days")),
                         day_streams=_num(rec.get("Streams")), d7=_num(rec.get("7Day")), d7chg=_num(rec.get("7Day+"))))
    return date, pd.DataFrame(rows)


caps, out = [], []
for page, reg in (("global_daily", "global"), ("us_daily", "us")):
    for ts, f in files(page):
        date, df = parse_daily(f)
        cts = pd.Timestamp(ts[:8] + "T" + ts[8:], tz="UTC")
        d = pd.Timestamp(date) if date else pd.NaT
        caps.append(dict(region=reg, file=os.path.relpath(f, os.path.join(STRAT, "data_ext")).replace("\\", "/"), capture_ts=cts,
                         chart_date=date, weekday=(d.day_name() if date else None), n_rows=len(df),
                         n_7day=int(df.d7.notna().sum()) if len(df) else 0))
        if not len(df) or date is None or d.day_of_week not in (3, 4) or df.d7.notna().sum() < 50:
            continue
        if d.day_of_week == 3:
            x = df[df.d7.notna()].copy()
            x["streams"] = x.d7; x["week_end_thursday"] = d; x["quality"] = "daily7_thursday_page"
            x["source"] = "derived_kworb_daily_page_7day_wayback"
        else:
            # Friday page: 7Day+ is the day-over-day change of the rolling total, so 7Day - 7Day+ = Thursday's 7Day
            x = df[df.d7.notna() & df.d7chg.notna()].copy()
            x["streams"] = x.d7 - x.d7chg
            x = x[x.streams > 0]
            x["week_end_thursday"] = d - pd.Timedelta(days=1); x["quality"] = "daily7_friday_page"
            x["source"] = "derived_kworb_daily_page_7day_minus_change_wayback"
        x["region"] = reg; x["capture_ts"] = cts
        x["rank_est"] = x.streams.rank(method="first", ascending=False).astype(int)
        out.append(x.drop(columns=["d7", "d7chg", "day_streams", "daily_rank"]))
caps = pd.DataFrame(caps); caps.to_csv(os.path.join(INT, "g03_daily7_captures.csv"), index=False)
print("daily captures parsed", len(caps), "| chart-date weekday:")
print(caps.groupby("region").weekday.value_counts().unstack(0).fillna(0).astype(int).to_string())
print("unparseable (0 rows):", int((caps.n_rows == 0).sum()), "| Thursday pages without 7Day:", int(((caps.weekday == "Thursday") & (caps.n_7day < 50)).sum()))
R = pd.concat(out, ignore_index=True)
# one capture per (region, week, quality): most rows, then latest
best = (R.groupby(["region", "week_end_thursday", "quality", "capture_ts"]).size().rename("n").reset_index()
        .sort_values(["region", "week_end_thursday", "quality", "n", "capture_ts"]).groupby(["region", "week_end_thursday", "quality"]).tail(1))
R = R.merge(best.drop(columns="n"), on=["region", "week_end_thursday", "quality", "capture_ts"])
R.to_parquet(os.path.join(INT, "g03_daily7_rows.parquet"), index=False)
print("weeks with a Thursday page:", R[R.quality == "daily7_thursday_page"].groupby("region").week_end_thursday.nunique().to_dict(),
      "| with a Friday page:", R[R.quality == "daily7_friday_page"].groupby("region").week_end_thursday.nunique().to_dict())

# ---- validation against weekly chart pages
A = pd.read_parquet(os.path.join(INT, "g03_chart_rows.parquet"))
A = A[A.quality.isin(["direct", "derived_next_week"])]
k = ["region", "week_end_thursday", "track_id"]
v = R.merge(A[k + ["rank", "streams"]].rename(columns={"rank": "rank_true", "streams": "streams_true"}), on=k)
v["exact"] = v.streams == v.streams_true
v["rel"] = v.streams / v.streams_true - 1
v["rank_eq"] = v.rank_est == v.rank_true
v["rb"] = pd.cut(v.rank_true, [0, 2, 5, 10, 20, 50, 100, 200])
print("\nVALIDATION vs weekly chart pages (same region/week/track id): weeks",
      v.groupby(["region", "quality"]).week_end_thursday.nunique().to_dict())
print(v.groupby(["quality", "rb"], observed=True).agg(
    cells=("exact", "size"), exact=("exact", "sum"), within_0p1pct=("rel", lambda s: int((s.abs() < 0.001).sum())),
    within_2pct=("rel", lambda s: int((s.abs() < 0.02).sum())), min_rel=("rel", "min"), max_rel=("rel", "max"),
    rank_equal=("rank_eq", "sum")).round(4).to_string())
res = []
for (reg, W, q), g in R.groupby(["region", "week_end_thursday", "quality"]):
    t = A[(A.region == reg) & (A.week_end_thursday == W)]
    if t["rank"].notna().sum() < 150:
        continue
    for N in (1, 2, 5, 10):
        tt = t[t["rank"] <= N].sort_values("rank").track_id.tolist()
        ee = g[g.rank_est <= N].sort_values("rank_est").track_id.tolist()
        res.append(dict(quality=q, N=N, present=len(set(tt) & set(g.track_id)) == len(tt), same_order=tt == ee))
res = pd.DataFrame(res)
if len(res):
    print("\nPer week with a weekly chart page: true top-N all present on the daily-derived list / estimated top-N identical incl. order")
    print(res.groupby(["quality", "N"]).agg(weeks=("present", "size"), all_present=("present", "sum"), same_order=("same_order", "sum")).to_string())
