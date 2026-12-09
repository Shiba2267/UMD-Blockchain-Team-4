"""G13 (Hot 100 part): Billboard Hot 100 weekly charts 2018-01 .. latest from the GitHub JSON mirror
mhollingshead/billboard-hot-100 -> data_ext/billboard/hot100_weekly.parquet (+ csv.gz copy).
Re-runnable: raw JSON cached in data_ext/billboard/raw/gh/<date>.json ; valid_dates.json is re-fetched each run
(saved with the run date) so new weeks are picked up. The newest 3 date files are re-downloaded on every run because the
mirror sometimes revises a file after first publication (report 08).
"""
import json, os, sys, time, datetime as dt
import requests, pandas as pd

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ST, "data_ext", "billboard"); RAW = os.path.join(OUT, "raw", "gh")
os.makedirs(RAW, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 research-script"}
BASE = "https://raw.githubusercontent.com/mhollingshead/billboard-hot-100/main/"
START = "2018-01-01"

def get(url, tries=5):
    w = 2
    for i in range(tries):
        try:
            r = requests.get(url, headers=H, timeout=40)
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return None
            print("status", r.status_code, url, flush=True)
        except Exception as e:
            print("err", repr(e)[:100], flush=True)
        time.sleep(w); w *= 2
    raise SystemExit("host keeps refusing: " + url)

today = dt.date.today().isoformat()
r = get(BASE + "valid_dates.json")
open(os.path.join(OUT, "raw", f"valid_dates_{today}.json"), "w", encoding="utf-8").write(r.text)
dates = [d for d in r.json() if d >= START]
print("valid dates >= 2018:", len(dates), dates[0], dates[-1], flush=True)
refresh = set(dates[-3:])
rows = []; nfetch = 0
for d in dates:
    p = os.path.join(RAW, d + ".json")
    if not os.path.exists(p) or (d in refresh and "--no-refresh" not in sys.argv):
        rr = get(BASE + f"date/{d}.json")
        if rr is None:
            print("404", d); continue
        open(p, "w", encoding="utf-8").write(rr.text); nfetch += 1; time.sleep(0.4)
    j = json.load(open(p, encoding="utf-8"))
    for x in j["data"]:
        rows.append(dict(chart_date=j["date"], rank=x["this_week"], title=x["song"], artist=x["artist"],
                         last_week=x["last_week"], peak=x["peak_position"], weeks_on_chart=x["weeks_on_chart"], file_date=d))
print("fetched", nfetch, flush=True)
df = pd.DataFrame(rows)
df["chart_date"] = pd.to_datetime(df.chart_date)
assert (df.chart_date.dt.strftime("%Y-%m-%d") == df.file_date).all()
df = df.drop(columns="file_date")
df["tracking_week_fri"] = df.chart_date - pd.Timedelta(days=15)
df["tracking_week_thu"] = df.chart_date - pd.Timedelta(days=9)
for c in ("rank", "last_week", "peak", "weeks_on_chart"):
    df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
df["source"] = "github:mhollingshead/billboard-hot-100"
# quality flag
g = df.groupby("chart_date")
n = g["rank"].transform("size"); contiguous = g["rank"].transform(lambda s: sorted(s) == list(range(1, len(s) + 1)))
df["quality"] = "ok"
df.loc[(n != 100) | ~contiguous, "quality"] = "week_incomplete"
df.loc[df.chart_date.dt.weekday != 5, "quality"] = "chart_date_not_saturday"
df = df[["chart_date", "tracking_week_fri", "tracking_week_thu", "rank", "title", "artist", "last_week", "peak",
         "weeks_on_chart", "source", "quality"]].sort_values(["chart_date", "rank"]).reset_index(drop=True)
df.to_parquet(os.path.join(OUT, "hot100_weekly.parquet"), index=False)
# checks
cd = pd.Series(sorted(df.chart_date.unique()))
print("rows", len(df), "weeks", len(cd), cd.min().date(), cd.max().date())
print("rows per week:", df.groupby("chart_date").size().value_counts().to_dict())
print("weekday counts:", pd.Series(cd).dt.day_name().value_counts().to_dict())
gaps = cd.diff().dt.days.value_counts().to_dict(); print("gaps between chart dates (days):", gaps)
exp = pd.date_range(cd.min(), cd.max(), freq="7D"); miss = sorted(set(exp) - set(cd)); print("missing Saturdays:", [m.date().isoformat() for m in miss])
print("quality:", df.quality.value_counts().to_dict())
# internal consistency: last_week vs previous file
prev = df[["chart_date", "title", "artist", "rank"]].copy(); prev["chart_date"] = prev.chart_date + pd.Timedelta(days=7)
m = df.merge(prev.rename(columns={"rank": "prev_rank"}), on=["chart_date", "title", "artist"], how="left")
chk = m[m.prev_rank.notna() & (m.chart_date > cd.min())]
print("last_week == prev file rank:", int((chk.last_week == chk.prev_rank).sum()), "of", len(chk))
dup = df.groupby("chart_date").apply(lambda x: tuple(x.title)).reset_index(name="t"); print("identical consecutive weeks:", int((dup.t == dup.t.shift()).sum()))
print(df[df.chart_date == cd.max()].head(5).to_string())
