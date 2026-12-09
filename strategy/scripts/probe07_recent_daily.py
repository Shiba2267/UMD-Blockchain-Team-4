"""Prove: live kworb track pages rebuild the last-31-day Global AND US daily top of chart.
Seeds = top-N tracks on the four live chart pages. Fetch track pages (cached), stack daily tables,
then check for each day whether official ranks 1..K are all present (contiguous) for Global and US.
Also checks Fri-Thu sum of daily == weekly chart streams.
"""
import os, sys, time, requests
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from probe07_kworb_parse import parse_kworb_chart
from probe07_kworb_track import parse_kworb_track

PD = os.path.join(os.path.dirname(__file__), "..", "data_ext", "probe_spotify")
TD = os.path.join(PD, "tracks"); os.makedirs(TD, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-probe/1.0)"}
N = int(sys.argv[1]) if len(sys.argv) > 1 else 30

seeds = []
for p in ["global_daily", "us_daily", "global_weekly", "us_weekly"]:
    _, df = parse_kworb_chart(os.path.join(PD, f"kworb_{p}.html"))
    seeds += df.track_id.head(N).tolist()
seeds = list(dict.fromkeys(seeds))
print("seed tracks", len(seeds))
daily, weekly = [], []
fetched = 0
for i in seeds:
    fp = os.path.join(TD, i + ".html")
    if not os.path.exists(fp):
        r = requests.get(f"https://kworb.net/spotify/track/{i}.html", headers=UA, timeout=60)
        if r.status_code != 200:
            print("fail", i, r.status_code); time.sleep(3); continue
        open(fp, "wb").write(r.content); fetched += 1
        time.sleep(2.5)
for f in os.listdir(TD):
    t = parse_kworb_track(os.path.join(TD, f))
    for k, acc in (("daily", daily), ("weekly", weekly)):
        d = t[k]
        if len(d):
            d = d[d.country.isin(["Global", "US"])].copy(); d["track_id"] = f[:-5]; d["name"] = t["title"].replace(" - Spotify Chart History", "")
            acc.append(d)
print("fetched new", fetched, "track pages on disk", len(os.listdir(TD)))
D = pd.concat(daily, ignore_index=True); W = pd.concat(weekly, ignore_index=True)
D.to_csv(os.path.join(PD, "parsed_tracks_daily_long.csv"), index=False)
W.to_csv(os.path.join(PD, "parsed_tracks_weekly_long.csv"), index=False)
D = D[D.date >= "2026-10-30"]
for c in ["Global", "US"]:
    x = D[D.country == c]
    def contig(g):
        s = set(g.pos); k = 0
        while (k + 1) in s: k += 1
        return k
    cg = x.groupby("date").apply(contig)
    print(c, "days", x.date.nunique(), x.date.min(), x.date.max(), "| contiguous-from-rank-1 depth: min", cg.min(), "median", cg.median(),
          "| days with top5 complete", (cg >= 5).sum(), "top10 complete", (cg >= 10).sum(), "dup (date,pos)", x.duplicated(["date", "pos"]).sum())
    # weekly check: sum Fri..Thu daily vs weekly streams
    for wk in ["2026-11-12", "2026-11-19", "2026-11-26"]:
        we = pd.Timestamp(wk); lo = (we - pd.Timedelta(days=6)).strftime("%Y-%m-%d")
        s = x[(x.date >= lo) & (x.date <= wk)].groupby("track_id").agg(sum7=("streams", "sum"), n=("date", "size"))
        w = W[(W.country == c) & (W.date == wk)].set_index("track_id")
        j = s[s.n == 7].join(w[["pos", "streams", "name"]], how="inner")
        j["diff"] = j.sum7 - j.streams
        top = j.sort_values("pos").head(3)
        print(f"   week {wk}: tracks with 7 daily + weekly = {len(j)}, exact sum matches = {(j['diff'] == 0).sum()}, max|diff| = {j['diff'].abs().max()}, max rel = {(j['diff'].abs() / j.streams).max():.5f}")
        print("     top:", [(int(p), n[:30], int(st), int(d)) for p, n, st, d in zip(top.pos, top.name, top.streams, top["diff"])])
