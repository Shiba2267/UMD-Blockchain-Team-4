"""G13 (Hot 100 part), step c: supplement hot100_weekly.parquet with chart weeks that billboard.com already shows but the GitHub
mirror has not committed yet (the mirror lags the Tuesday chart refresh by up to a day, report 08).
Run AFTER G13_hot100_fetch.py (which rebuilds the parquet from the mirror only). For every Saturday after the mirror's latest
chart date, up to today + 6 days:
   GET https://www.billboard.com/charts/hot-100/<date>/   (cached in data_ext/billboard/raw/bbcom/hot100_<date>.html)
   accept only when the page's own 'Week of' date equals the requested date and 100 rows parse
   rows are appended with source='billboard.com chart page' and quality='bbcom_supplement_mirror_missing'.
The row parser (rank, title, artist, last_week, peak, weeks_on_chart) is validated on every run against the mirror for the
cached billboard.com pages of dates the mirror does hold. Once the mirror publishes the date, the mirror rows are used and the
supplement is dropped automatically (re-run fetch, then this).
"""
import os, re, sys, time, glob, datetime as dt
import requests, pandas as pd
from bs4 import BeautifulSoup

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ST, "data_ext", "billboard"); RAW = os.path.join(OUT, "raw", "bbcom"); os.makedirs(RAW, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 research-script"}
SRC = "billboard.com chart page"; Q = "bbcom_supplement_mirror_missing"


def fetch(date):
    fp = os.path.join(RAW, f"hot100_{date}.html")
    if os.path.exists(fp) and os.path.getsize(fp) > 50000:
        return fp
    w = 5
    for i in range(4):
        try:
            r = requests.get(f"https://www.billboard.com/charts/hot-100/{date}/", headers=H, timeout=60)
            if r.status_code == 200 and len(r.content) > 50000:
                open(fp, "wb").write(r.content); time.sleep(4); return fp
            print("status", r.status_code, len(r.content), flush=True)
            if r.status_code in (401, 403, 404): return None
        except Exception as e:
            print("err", repr(e)[:100], flush=True)
        time.sleep(w); w *= 2
    return None


def toint(x):
    return int(x) if re.fullmatch(r"\d+", x or "") else None


def parse(fp):
    s = BeautifulSoup(open(fp, "rb").read().decode("utf-8", "replace"), "html.parser")
    m = re.search(r"Week of ([A-Z][a-z]+ \d+, \d{4})", s.get_text(" ", strip=True))
    rows = []
    for i, c in enumerate(s.select("div.o-chart-results-list-row-container"), 1):
        t = c.select_one("h3#title-of-a-story")
        lab = [x.get_text(strip=True) for x in c.select("span.c-label")]
        # labels: [rank or badge.., artist, LW, PEAK, (weeks at no.1 when peak == 1), WEEKS, ...repeats]
        art = t.find_next("span").get_text(" ", strip=True)
        k = lab.index(t.find_next("span").get_text(strip=True))
        lw, pk = toint(lab[k + 1]), toint(lab[k + 2])
        # the detail block repeats LW, PEAK, WEEKS right after the first group; use it to locate weeks without guessing
        rest = lab[k + 3:]
        wk = None
        for j in range(1, 3):                       # first group has 1 (weeks) or 2 (weeks at 1, weeks) more labels
            if rest[j:j + 2] == lab[k + 1:k + 3]:   # repeat of LW, PEAK starts here
                wk = toint(rest[j + 2]); break
        rows.append(dict(rank=i, title=t.get_text(" ", strip=True), artist=art, last_week=lw, peak=pk, weeks_on_chart=wk))
    return (pd.to_datetime(m.group(1)) if m else None), pd.DataFrame(rows)


fp_out = os.path.join(OUT, "hot100_weekly.parquet")
df = pd.read_parquet(fp_out)
df = df[df.source != SRC]                                   # idempotent
mirror_last = df.chart_date.max()
print("mirror latest chart date:", mirror_last.date())

# parser validation on cached pages of dates the mirror holds
nk = lambda x: re.sub(r"[^a-z0-9]", "", str(x).lower())
for fp in sorted(glob.glob(os.path.join(RAW, "hot100_*.html"))):
    d = pd.Timestamp(os.path.basename(fp)[7:17])
    if d > mirror_last: continue
    wo, bb = parse(fp)
    mine = df[df.chart_date == d].merge(bb, on="rank", suffixes=("", "_bb"))
    eq = lambda a, b: int((mine[a].astype("Int64").fillna(-1) == mine[b].astype("Int64").fillna(-1)).sum())
    print(f"parser check {d.date()} (page week {wo.date()}): rows {len(bb)} title {int((mine.title.map(nk) == mine.title_bb.map(nk)).sum())}/100 "
          f"last_week {eq('last_week', 'last_week_bb')}/100 peak {eq('peak', 'peak_bb')}/100 weeks_on_chart {eq('weeks_on_chart', 'weeks_on_chart_bb')}/100")

today = dt.date.today(); add = []
d = mirror_last + pd.Timedelta(days=7)
while d.date() <= today + dt.timedelta(days=6):
    ds = d.strftime("%Y-%m-%d"); fp = fetch(ds)
    if fp is None:
        print(ds, "not available on billboard.com"); break
    wo, bb = parse(fp)
    if wo != d or len(bb) != 100:
        print(ds, "page shows week", wo, "rows", len(bb), "-> not published yet, cache file removed"); os.remove(fp); break
    bb["chart_date"] = d; bb["tracking_week_fri"] = d - pd.Timedelta(days=15); bb["tracking_week_thu"] = d - pd.Timedelta(days=9)
    bb["source"] = SRC; bb["quality"] = Q
    # consistency with previous week in our table
    prev = pd.concat([df] + add)[lambda x: x.chart_date == d - pd.Timedelta(days=7)][["title", "artist", "rank"]].assign(k=lambda x: x.title.map(nk) + "|" + x.artist.map(nk))
    j = bb.assign(k=bb.title.map(nk) + "|" + bb.artist.map(nk)).merge(prev[["k", "rank"]].rename(columns={"rank": "prev_rank"}), on="k", how="left")
    c = j[j.prev_rank.notna()]
    print(f"{ds}: appended 100 rows from billboard.com; last_week == previous week's rank in {int((c.last_week == c.prev_rank).sum())} of {len(c)} carried songs; "
          f"missing last_week {int(bb.last_week.isna().sum())}, missing weeks_on_chart {int(bb.weeks_on_chart.isna().sum())}")
    add.append(bb[df.columns.tolist()]); d += pd.Timedelta(days=7)
if add:
    A = pd.concat(add)
    for c in ("rank", "last_week", "peak", "weeks_on_chart"): A[c] = A[c].astype("Int64")
    df = pd.concat([df, A], ignore_index=True)
df = df.sort_values(["chart_date", "rank"]).reset_index(drop=True)
df.to_parquet(fp_out, index=False)
print("rows", len(df), "weeks", df.chart_date.nunique(), df.chart_date.min().date(), df.chart_date.max().date(), "| by source:", df.groupby("source").chart_date.nunique().to_dict())
print(df[df.chart_date == df.chart_date.max()].head(10)[["chart_date", "rank", "title", "artist", "last_week", "peak", "weeks_on_chart", "quality"]].to_string())
