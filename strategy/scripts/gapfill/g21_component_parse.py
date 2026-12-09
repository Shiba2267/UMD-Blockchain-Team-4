"""G21 step 2: parse cached billboard.com component chart pages (Streaming Songs 50, Radio Songs 50, Digital Song Sales 25)
-> data_ext/billboard/component_ranks.parquet (+ .csv copy) and component_ranks_pages.csv (one row per page).
No network. Run after g16_g21_bb_fetch.py. Ranks only - Billboard does not publish the underlying values on these pages."""
import sys, os, re, glob, unicodedata
import pandas as pd, numpy as np
from bs4 import BeautifulSoup
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(S, "data_ext", "billboard"); RC = os.path.join(B, "raw", "component")
EXPECT = {"streaming-songs": 50, "radio-songs": 50, "digital-song-sales": 25}


def nk(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "", s)


def toi(x):
    x = x.strip()
    return int(x) if x.isdigit() else np.nan


rows = []; pages = []
for p in sorted(glob.glob(os.path.join(RC, "*.html"))):
    m = re.match(r"(.+)_(\d{4}-\d{2}-\d{2})\.html", os.path.basename(p)); ch, cd = m.group(1), m.group(2)
    h = open(p, encoding="utf-8", errors="replace").read(); s = BeautifulSoup(h, "lxml")
    wk = sorted(set(re.findall(r"Week of ([A-Z][a-z]+ \d{1,2}, \d{4})", h)))
    page_date = str(pd.to_datetime(wk[0]).date()) if len(wk) == 1 else ""
    cont = s.select("div.o-chart-results-list-row-container")
    pg = dict(chart_date=cd, chart=ch, bytes=len(h), page_week_text="|".join(wk), page_date_ok=page_date == cd, n_rows=len(cont), n_expected=EXPECT[ch])
    bad = 0
    for i, c in enumerate(cont, 1):
        ul = c.select_one("ul.o-chart-results-list-row"); t = ul.select_one("h3#title-of-a-story")
        title = re.sub(r"\s+", " ", t.get_text(" ", strip=True))
        a_el = t.find_next("span"); artist = re.sub(r"\s+", " ", a_el.get_text(" ", strip=True))
        lab = [re.sub(r"\s+", " ", x.get_text(" ", strip=True)) for x in ul.select("li.o-chart-results-list__item > span.c-label")]
        rank = toi(lab[0]) if lab else np.nan
        try: ia = next(j for j, x in enumerate(lab) if j > 0 and nk(x) == nk(artist))
        except StopIteration: ia = None
        badge = ""; lw = pk = wks = w1 = np.nan; q = "ok"
        if ia is None: q = "row_layout_unexpected"
        else:
            pre = [x for x in lab[1:ia] if x]
            badge = re.sub(r"[^A-Z]", "", pre[-1]) if pre else ""
            badge = {"NEW": "NEW", "REENTRY": "RE-ENTRY"}.get(badge, badge)
            tail = lab[ia + 1:]
            if len(tail) == 6 and tail[:3] == tail[3:]:
                lw, pk, wks = toi(tail[0]), toi(tail[1]), toi(tail[2])
            elif len(tail) == 8 and tail[0] == tail[4] and tail[1] == tail[5] and tail[2] == tail[7] and tail[3] == tail[6]:
                lw, pk, w1, wks = toi(tail[0]), toi(tail[1]), toi(tail[2]), toi(tail[3])  # desktop: LW, PEAK, WKS AT NO.1, WKS ON CHART
            else: q = "row_layout_unexpected"
        if rank != i: q = "rank_not_equal_to_row_order"
        if q != "ok": bad += 1
        rows.append(dict(chart_date=cd, chart=ch, rank=i, rank_label=rank, title=title, artist=artist, last_week=lw, peak=pk, weeks_on_chart=wks,
                         weeks_at_no1=w1, badge=badge, quality=q))
    pg["n_rows_flagged"] = bad
    pages.append(pg)

d = pd.DataFrame(rows); pg = pd.DataFrame(pages)
bad_pages = set(zip(pg[~pg.page_date_ok].chart_date, pg[~pg.page_date_ok].chart))
d.loc[[(a, b) in bad_pages for a, b in zip(d.chart_date, d.chart)], "quality"] = "page_shows_other_week"
# Hot 100 position of the same song the same week (title + artist key, then unique title)
h = pd.read_parquet(os.path.join(B, "hot100_weekly.parquet")); h["cd"] = h.chart_date.dt.strftime("%Y-%m-%d")
h = h[h.cd.isin(d.chart_date.unique())]
h["k2"] = h.title.map(nk) + "|" + h.artist.map(nk); h["k1"] = h.title.map(nk)
m2 = {(r.cd, r.k2): int(r.rank) for r in h.itertuples()}
u = h[~h.duplicated(["cd", "k1"], keep=False)]; m1 = {(r.cd, r.k1): int(r.rank) for r in u.itertuples()}
hr = []; hm = []
for r in d.itertuples():
    v = m2.get((r.chart_date, nk(r.title) + "|" + nk(r.artist)))
    if v is not None: hr.append(v); hm.append("title+artist"); continue
    v = m1.get((r.chart_date, nk(r.title)))
    hr.append(v if v is not None else np.nan); hm.append("title_only" if v is not None else ("no_hot100_file" if r.chart_date not in set(h.cd) else "not_on_hot100"))
d["hot100_rank"] = hr; d["hot100_match"] = hm
S9 = pd.to_datetime(d.chart_date)
d["tracking_week_fri"] = (S9 - pd.Timedelta(days=15)).dt.strftime("%Y-%m-%d"); d["tracking_week_thu"] = (S9 - pd.Timedelta(days=9)).dt.strftime("%Y-%m-%d")
d["in_top25"] = d["rank"] <= 25; d["holdout"] = d.chart_date > "2026-11-13"
d["source"] = "https://www.billboard.com/charts/" + d.chart + "/" + d.chart_date + "/"
for c in ["rank", "rank_label", "last_week", "peak", "weeks_on_chart", "weeks_at_no1", "hot100_rank"]: d[c] = d[c].astype("Int64")
d["chart_date"] = pd.to_datetime(d.chart_date)
cols = ["chart_date", "tracking_week_fri", "tracking_week_thu", "chart", "rank", "title", "artist", "last_week", "peak", "weeks_on_chart", "weeks_at_no1", "badge",
        "in_top25", "hot100_rank", "hot100_match", "holdout", "source", "quality"]
d = d[cols].sort_values(["chart_date", "chart", "rank"]).reset_index(drop=True)
d.to_parquet(os.path.join(B, "component_ranks.parquet"), index=False)
d.to_csv(os.path.join(B, "component_ranks.csv"), index=False, encoding="utf-8-sig")
pg.to_csv(os.path.join(B, "component_ranks_pages.csv"), index=False)

sats = pd.date_range("2025-10-04", pd.Timestamp.now().normalize() + pd.Timedelta(days=6), freq="W-SAT").strftime("%Y-%m-%d")
print("pages parsed", len(pg), "| rows", len(d), "| chart weeks", d.chart_date.nunique(), d.chart_date.min().date(), "..", d.chart_date.max().date())
for ch in EXPECT:
    x = pg[pg.chart == ch]
    print(f"  {ch}: pages {len(x)} of {len(sats)} Saturdays | full row count {int((x.n_rows == x.n_expected).sum())} | page date ok {int(x.page_date_ok.sum())} | missing weeks:",
          [s_ for s_ in sats if s_ not in set(x.chart_date)])
print("row quality:", d.quality.value_counts().to_dict())
print("hot100 match:", d.hot100_match.value_counts().to_dict())
# internal check: last_week equals the rank on the previous week's page
prev = d[["chart_date", "chart", "title", "artist", "rank"]].copy(); prev["chart_date"] = prev.chart_date + pd.Timedelta(days=7)
x = d.merge(prev, on=["chart_date", "chart", "title", "artist"], how="left", suffixes=("", "_prev_page"))
x = x[x.chart_date > d.chart_date.min()]
both = x[x.last_week.notna() & x.rank_prev_page.notna()]
print("last_week vs previous page rank: comparable", len(both), "| equal", int((both.last_week == both.rank_prev_page).sum()))
t1 = d[d["rank"] == 1]
print("component #1 is also Hot 100 #1 (weeks with a Hot 100 file, non-holdout):",
      {ch: f"{int((g.hot100_rank == 1).sum())}/{len(g)}" for ch, g in t1[(t1.hot100_match != 'no_hot100_file') & ~t1.holdout].groupby('chart')})
