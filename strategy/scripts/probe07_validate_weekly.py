"""Validate kworb track-page weekly history as ground truth against Polymarket resolutions.
1. Map each Polymarket Spotify winner (won==1) to kworb track id(s) via the weekly totals pages.
2. Fetch each track page (cached in data_ext/probe_spotify/tracks/), parse weekly Global/US pos+streams.
3. For each resolved market: chart week = last Thursday strictly before the close date. Check pos == market rank.
"""
import os, re, sys, time, unicodedata
import pandas as pd, requests
sys.path.insert(0, os.path.dirname(__file__))
from probe07_kworb_track import parse_kworb_track

ROOT = os.path.join(os.path.dirname(__file__), "..")
PD = os.path.join(ROOT, "data_ext", "probe_spotify")
TD = os.path.join(PD, "tracks"); os.makedirs(TD, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-probe/1.0)"}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


tot = {"spotify_us": pd.read_csv(os.path.join(PD, "parsed_us_weekly_totals.csv")),
       "spotify_global": pd.read_csv(os.path.join(PD, "parsed_global_weekly_totals.csv"))}
for k, d in tot.items():
    d["n"] = d["Artist and Title"].map(norm)
    d["TotalN"] = d["Total"].str.replace(",", "").astype(float)

m = pd.read_csv(os.path.join(ROOT, "..", "polymarket-history", "data", "markets.csv"))
w = m[m.family.str.startswith("spotify") & (m.won == 1)].copy()

def find_ids(family, song, artist):
    d = tot[family]
    ns, na = norm(song), norm(artist).split(" ")[0]
    c = d[d.n.str.contains(r"\b" + re.escape(ns) + r"\b") & d.n.str.contains(re.escape(na)) & (d.Pk <= 2)]
    return c.sort_values("TotalN", ascending=False).track_id.tolist()[:2]

w["cands"] = [find_ids(f, s, a) for f, s, a in zip(w.family, w.song, w.artist)]
print("winner markets", len(w), "unmapped", (w.cands.str.len() == 0).sum())
print(w[w.cands.str.len() == 0][["family", "song", "artist"]].drop_duplicates().to_string())
ids = sorted({i for c in w.cands for i in c})
print("distinct track pages to fetch", len(ids))

weekly = {}
for i in ids:
    fp = os.path.join(TD, i + ".html")
    if not os.path.exists(fp):
        r = requests.get(f"https://kworb.net/spotify/track/{i}.html", headers=UA, timeout=60)
        if r.status_code != 200:
            print("fail", i, r.status_code); time.sleep(3); continue
        open(fp, "wb").write(r.content)
        time.sleep(2.5)
    t = parse_kworb_track(fp)
    wk = t["weekly"]; wk["track_id"] = i; weekly[i] = wk
allw = pd.concat(weekly.values(), ignore_index=True)
allw = allw[allw.country.isin(["Global", "US"])]
allw.to_csv(os.path.join(PD, "parsed_winner_tracks_weekly.csv"), index=False)

res = []
for _, r in w.iterrows():
    close = pd.Timestamp(r.close_time_utc).normalize()
    d = close - pd.Timedelta(days=1)
    while d.dayofweek != 3:
        d -= pd.Timedelta(days=1)
    ctry = "US" if r.family == "spotify_us" else "Global"
    best = None
    for i in r.cands:
        x = allw[(allw.track_id == i) & (allw.country == ctry) & (allw.date == d.strftime("%Y-%m-%d"))]
        if len(x):
            if best is None or x.pos.iloc[0] < best[0]:
                best = (int(x.pos.iloc[0]), x.streams.iloc[0], i)
    res.append({"family": r.family, "rank": r["rank"], "week_end_date": r.week_end_date, "close": r.close_time_utc,
                "kworb_week": d.strftime("%Y-%m-%d"), "song": r.song, "kworb_pos": best[0] if best else None,
                "kworb_streams": best[1] if best else None, "track_id": best[2] if best else None})
res = pd.DataFrame(res)
res["match"] = res.kworb_pos == res["rank"]
res.to_csv(os.path.join(PD, "validate_weekly_vs_polymarket.csv"), index=False)
print(res.groupby(["family", "rank"]).agg(n=("match", "size"), match=("match", "sum"), nopos=("kworb_pos", lambda s: s.isna().sum())))
pd.set_option("display.width", 250)
print(res[~res.match].to_string())
