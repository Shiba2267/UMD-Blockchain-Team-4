"""G03 step g: download Wayback captures of kworb global_daily.html / us_daily.html that probably show a THURSDAY chart
date (captured Fri >=12:00 UTC or Sat; priority 1) or a FRIDAY chart date (captured Sun before 21:00 UTC; priority 2, only
for weeks still uncovered after priority 1), for backward weeks (< 2025-10-02) that step c left without a full direct chart.
Needs g03_f (CDX) and a first run of g03_c/g03_e (coverage csv). Reuses captures already on disk in
data_ext/holiday/raw/wb/ (read-only). Raw: data_ext/spotify/raw/wb/<page>/<timestamp>.html. Re-runnable.
Usage: python g03_g_daily_fetch.py [count]"""
import os, sys, glob, re
import pandas as pd
from g03_common import RAW, OUT, STRAT, polite_get, HostRefusing

C = pd.read_csv(os.path.join(OUT, "weekly_top200_coverage.csv"), parse_dates=["week_end_thursday"])
COUNT = len(sys.argv) > 1 and sys.argv[1] == "count"


def page_date(fp):
    m = re.search(r'class="pagetitle">[^<]*?(\d{4})/(\d{2})/(\d{2})', open(fp, "rb").read(6000).decode("utf-8", "replace"))
    return pd.Timestamp("-".join(m.groups())) if m else None


for page, reg in (("global_daily", "global"), ("us_daily", "us")):
    x = pd.read_csv(os.path.join(RAW, "cdx", f"cdx_{page}_back.csv"), dtype=str).drop_duplicates("digest").sort_values("timestamp")
    t = pd.to_datetime(x.timestamp, format="%Y%m%d%H%M%S")
    thu, pr = [], []
    for ts in t:
        d = ts.normalize()
        if ts.day_of_week == 4 and ts.hour >= 12:      # Friday afternoon: Thursday chart probably up
            thu.append(d - pd.Timedelta(days=1)); pr.append(1)
        elif ts.day_of_week == 5:                      # Saturday: Thursday chart, or Friday chart late in the day
            thu.append(d - pd.Timedelta(days=2)); pr.append(1)
        elif ts.day_of_week == 6 and ts.hour < 21:     # Sunday before the refresh: Friday chart (7Day - 7Day+ = Thursday's 7Day)
            thu.append(d - pd.Timedelta(days=3)); pr.append(2)
        else:
            thu.append(pd.NaT); pr.append(9)
    x["thu"] = thu; x["pr"] = pr
    x = x.dropna(subset=["thu"])
    need = C[(C.region == reg) & (C.week_end_thursday < "2025-10-02") & (C.week_end_thursday >= "2022-12-22")]
    lt = set(need[need.n_direct < 200].week_end_thursday)      # weeks without a full direct weekly-page capture
    x = x[x.thu.isin(lt)]
    out = os.path.join(RAW, "wb", page); os.makedirs(out, exist_ok=True)
    other = os.path.join(STRAT, "data_ext", "holiday", "raw", "wb", page)

    def path(ts):
        for d in (out, other):
            fp = os.path.join(d, ts + ".html")
            if os.path.exists(fp) and os.path.getsize(fp) > 5000:
                return fp
        return None

    def covered():
        c = set()
        for d in (out, other):
            for fp in glob.glob(os.path.join(d, "*.html")):
                pdte = page_date(fp)
                if pdte is not None and pdte.day_of_week in (3, 4):
                    c.add(pdte - pd.Timedelta(days=pdte.day_of_week - 3))
        return c

    bad = 0
    for prio in (1, 2):
        cov = covered() if prio == 2 else set()
        xs = x[(x.pr == prio) & ~x.thu.isin(cov)]
        todo = [ts for ts in xs.timestamp if path(ts) is None]
        print(page, "priority", prio, "candidate captures", len(xs), "weeks", xs.thu.nunique(), "todo", len(todo), flush=True)
        if COUNT:
            continue
        for i, ts in enumerate(todo):
            if prio == 2 and x.loc[x.timestamp == ts, "thu"].iloc[0] in covered():
                continue
            url = f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/country/{page}.html"
            try:
                r = polite_get(url, ok_min_len=5000)
            except HostRefusing as e:
                print("GIVE UP on", ts, e, flush=True); bad += 1
                if bad >= 4:
                    raise
                continue
            if r.status_code != 200:
                print(ts, "status", r.status_code, flush=True); continue
            open(os.path.join(out, ts + ".html"), "wb").write(r.content)
            if i % 10 == 0:
                print(f"  {page} p{prio} {i+1}/{len(todo)} {ts} {len(r.content)}", flush=True)
print("done", flush=True)
