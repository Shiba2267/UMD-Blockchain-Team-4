"""Build weekly #1/#2 ground truth (Global + US) from
  (A) Wayback captures of kworb weekly chart pages (wb/<page>/<ts>.html) -> direct week + derived previous week (Streams - Streams+)
  (B) live kworb weekly pages
  (C) kworb track-page weekly tables (parsed_tracks_weekly_long.csv), only counted if a pos-1 / pos-2 row exists
Then compare to Polymarket resolutions. Output: data_ext/probe_spotify/weekly_truth_probe.csv
"""
import os, sys, glob
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from probe07_kworb_parse import parse_kworb_chart, _num

ROOT = os.path.join(os.path.dirname(__file__), "..")
PD = os.path.join(ROOT, "data_ext", "probe_spotify")
rows, caps = [], []
for region, page in (("Global", "global_weekly"), ("US", "us_weekly")):
    files = sorted(glob.glob(os.path.join(PD, "wb", page, "*.html"))) + [os.path.join(PD, f"kworb_{page}.html")]
    for f in files:
        try:
            meta, df = parse_kworb_chart(f)
        except Exception as e:
            print("parse fail", f, repr(e)[:80]); continue
        ts = os.path.basename(f)[:14] if "wb" in f else "live"
        wk = meta["chart_date"]
        caps.append({"region": region, "capture": ts, "chart_week": wk, "n": len(df)})
        df["pos"] = df["Pos"].astype(int); df["streams"] = df["Streams"].map(_num); df["delta"] = df["Streams+"].map(_num)
        for _, r in df[df.pos <= 2].iterrows():
            rows.append({"region": region, "week": wk, "pos": r.pos, "name": r["Artist and Title"], "track_id": r.track_id,
                         "streams": r.streams, "src": "weekly_page"})
        # derived previous week: streams - delta for songs with a delta; rank among those (only valid for songs still on chart)
        prev = df[df.delta.notna()].copy(); prev["pstreams"] = prev.streams - prev.delta
        prev = prev.sort_values("pstreams", ascending=False).head(2)
        pw = (pd.Timestamp(wk) - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
        for k, (_, r) in enumerate(prev.iterrows(), 1):
            rows.append({"region": region, "week": pw, "pos": k, "name": r["Artist and Title"], "track_id": r.track_id,
                         "streams": r.pstreams, "src": "derived_prev_week"})
caps = pd.DataFrame(caps)
caps["cap_dt"] = pd.to_datetime(caps.capture, format="%Y%m%d%H%M%S", errors="coerce")
caps["lag_days"] = (caps.cap_dt - pd.to_datetime(caps.chart_week)).dt.total_seconds() / 86400
print("captures parsed:", caps.groupby("region").size().to_dict())
print("capture lag after chart-week Thursday (days): min/median/max", caps.lag_days.min().round(2), caps.lag_days.median().round(2), caps.lag_days.max().round(2))
print("smallest lags:\n", caps.sort_values("lag_days").head(6)[["region", "capture", "chart_week", "lag_days"]].to_string())

tw = pd.read_csv(os.path.join(PD, "parsed_tracks_weekly_long.csv"))
tw = tw[tw.pos <= 2]
for _, r in tw.iterrows():
    rows.append({"region": r.country, "week": r.date, "pos": r.pos, "name": r["name"], "track_id": r.track_id, "streams": r.streams, "src": "track_page"})
T = pd.DataFrame(rows)
T = T[T.week >= "2025-11-01"]
# consistency between sources
g = T.groupby(["region", "week", "pos"]).agg(n_src=("src", "nunique"), n_tracks=("track_id", "nunique"), n_streams=("streams", "nunique"))
print("region-week-pos cells:", len(g), "| conflicting track ids:", (g.n_tracks > 1).sum(), "| conflicting streams:", (g.n_streams > 1).sum())
print(g[(g.n_tracks > 1) | (g.n_streams > 1)].head(10).to_string())
prio = {"weekly_page": 0, "track_page": 1, "derived_prev_week": 2}
T["prio"] = T.src.map(prio)
best = T.sort_values("prio").drop_duplicates(["region", "week", "pos"]).sort_values(["region", "week", "pos"])
best.to_csv(os.path.join(PD, "weekly_truth_probe.csv"), index=False)
allweeks = pd.date_range("2025-11-06", "2026-11-26", freq="7D").strftime("%Y-%m-%d")
for region in ("Global", "US"):
    for p in (1, 2):
        have = set(best[(best.region == region) & (best.pos == p)].week)
        miss = [w for w in allweeks if w not in have]
        srcs = best[(best.region == region) & (best.pos == p) & best.week.isin(allweeks)].src.value_counts().to_dict()
        print(f"{region} #{p}: weeks covered {len(allweeks) - len(miss)}/{len(allweeks)} by {srcs}; missing: {miss}")

# compare to Polymarket
m = pd.read_csv(os.path.join(ROOT, "..", "polymarket-history", "data", "markets.csv"))
w = m[m.family.str.startswith("spotify") & (m.won == 1)].copy()
import re, unicodedata
def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\(.*?\)|\[.*?\]", " ", s)).strip()
out = []
for _, r in w.iterrows():
    d = pd.Timestamp(r.close_time_utc).normalize() - pd.Timedelta(days=1)
    while d.day_of_week != 3: d -= pd.Timedelta(days=1)
    region = "US" if r.family == "spotify_us" else "Global"
    b = best[(best.region == region) & (best.week == d.strftime("%Y-%m-%d")) & (best.pos == r["rank"])]
    kn = b.name.iloc[0] if len(b) else None
    ok = None if kn is None else (norm(r.song) in norm(kn))
    out.append({"family": r.family, "rank": r["rank"], "week": d.strftime("%Y-%m-%d"), "pm_song": r.song, "kworb": kn, "src": b.src.iloc[0] if len(b) else None, "ok": ok})
out = pd.DataFrame(out)
out.to_csv(os.path.join(PD, "validate_weekly_vs_polymarket.csv"), index=False)
out["status"] = out.ok.map({True: "match", False: "MISMATCH"}).fillna("no_truth")
print(out.groupby(["family", "rank", "status"]).size().unstack(fill_value=0))
pd.set_option("display.width", 250)
print(out[out.status == "MISMATCH"].to_string())
