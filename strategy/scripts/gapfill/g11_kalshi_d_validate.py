"""G11 step D - validate the Kalshi event -> chart-week mapping against independent chart labels (no requests).
Billboard: data_ext/billboard/hot100_weekly.parquet (#1/#2 by chart date). Spotify US weekly: audit/tables_00/weekly_recon_vs_truth.csv (kworb weekly #1).
Writes data_ext/kalshi/mapping_validation.csv
"""
import sys
import pandas as pd, numpy as np
from g11_kalshi_common import *
sys.path.insert(0, str(ST / "scripts"))
import c00_common as c00

ev = pd.read_parquet(OUT / "events.parquet")
h = pd.read_parquet(ST / "data_ext" / "billboard" / "hot100_weekly.parquet")
h = h[h["rank"] <= 2].copy(); h["k"] = h.title.map(c00.ntitle)
truth = {(pd.Timestamp(r.chart_date), int(r["rank"])): (r.k, r.title) for _, r in h.iterrows()}
w = pd.read_csv(ST / "audit" / "tables_00" / "weekly_recon_vs_truth.csv")
us = {pd.Timestamp(r.thu): r.t1.split("|")[0] for _, r in w[w.region == "US"].iterrows()}
rows = []
for r in ev[ev.series_ticker.isin(["KXTOPSONG", "KXHOT100", "KXBILLBOARDRUNNERUPSONG", "KXSPOTIFYW"]) & (ev.status == "settled")].itertuples():
    bb = r.family == "billboard_hot100"
    res = {}
    for sh in (-7, 0, 7):
        if bb:
            t = truth.get((r.chart_date + pd.Timedelta(days=sh), int(r.chart_rank)))
            t = t[0] if t else None
        else:
            t = us.get(r.tracking_week_thu + pd.Timedelta(days=sh))
        if t is None:
            res[sh] = "no_truth"
        elif r.n_yes == 0:
            res[sh] = "no_listed_winner"
        else:
            k = c00.ntitle(r.winner_label)
            res[sh] = "match" if (k == t or (len(k) >= 4 and (k in t or t in k))) else "mismatch"
    tr = truth.get((r.chart_date, int(r.chart_rank))) if bb else (us.get(r.tracking_week_thu),)
    rows.append(dict(event_ticker=r.event_ticker, series_ticker=r.series_ticker, chart_date=r.chart_date, tracking_week_thu=r.tracking_week_thu,
                     kalshi_winner=r.winner_label, truth_title=(tr[-1] if tr else None), check=res[0], check_week_minus1=res[-7], check_week_plus1=res[7],
                     week_key_convention=r.week_key_convention, quality=r.quality))
v = pd.DataFrame(rows)
v.to_csv(OUT / "mapping_validation.csv", index=False)
print(v.groupby("series_ticker")[["check", "check_week_minus1", "check_week_plus1"]].agg(lambda x: dict(x.value_counts())).to_string())
print(v[v.check == "mismatch"].to_string())
print(v[v.week_key_convention.str.contains("legacy")].to_string())
