"""G14 step 1c: add songs that reached the Spotify Global daily top 10 AFTER the end of spotify_daily.csv
(source: G02 output data_ext/spotify/daily_recent_global_us.parquet) to song_universe.csv.
Adds column in_sp_top10_recent_g02. Idempotent; run after g14_01_universe.py and g14_01b_universe_ext.py. No network."""
import pandas as pd, numpy as np
from g14_common import *

U = pd.read_csv(CAL / "song_universe.csv")
if "recent_row" in U.columns:
    U = U[U.recent_row != True].copy()
p = ST / "data_ext/spotify/daily_recent_global_us.parquet"
U["in_sp_top10_recent_g02"] = False
U["recent_row"] = False
if p.exists():
    d = pd.read_parquet(p)
    g = d[d.region == "Global"].copy()
    g["key"] = g.title.map(tkey) + "|" + g.artist.map(akey)
    top = g[g["rank"] <= 10]
    U["in_sp_top10_recent_g02"] = U.key.isin(top.key)
    new = sorted(set(top.key) - set(U.key))
    rows = []
    for k in new:
        x = g[g.key == k].sort_values("stream_date")
        rows.append(dict(key=k, sp_title=x.title.iloc[0], sp_artist=x.artist.iloc[0], sp_track_ids=",".join(sorted(set(x.track_id))),
                         sp_first_date=str(x.stream_date.min())[:10], sp_best_rank=int(x["rank"].min()), sp_days=int(x.stream_date.nunique()),
                         sp_max_streams=float(x.streams.max()), sp_top10_days=int((x["rank"] <= 10).sum()),
                         sp_first_top10=str(x[x["rank"] <= 10].stream_date.min())[:10],
                         in_polymarket=False, in_spotify_top10=True, in_hot100_top10=False, in_sp_top50_debut=False, ext_row=False,
                         in_sp_top10_recent_g02=True, recent_row=True, title=x.title.iloc[0], artist_full=x.artist.iloc[0],
                         primary_artist=primary_artist(x.artist.iloc[0]), pm_taker_usd=0.0))
    U = pd.concat([U, pd.DataFrame(rows)], ignore_index=True)
    print("G02 window", str(g.stream_date.min())[:10], str(g.stream_date.max())[:10], "| top-10 songs in window", top.key.nunique(), "| new rows added", new)
U.to_csv(CAL / "song_universe.csv", index=False, encoding="utf-8")
print("universe rows", len(U))
