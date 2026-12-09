"""G14 step 1b: extend song_universe.csv with every song whose FIRST appearance in spotify_daily.csv (after the
file's first day) was at rank <= 50 (worklist: "every Friday top-50 debut"; we take all weekdays).
Adds column in_sp_top50_debut. Idempotent: run after g14_01_universe.py."""
import pandas as pd, numpy as np
from g14_common import *

U = pd.read_csv(CAL / "song_universe.csv")
U = U[U.get("ext_row", False) != True].copy() if "ext_row" in U.columns else U
sp = pd.read_csv(REPO / "YoutubeSpotify-data/spotify_daily.csv", encoding="utf-8-sig", parse_dates=["date"])
sp["key"] = sp.title.map(tkey) + "|" + sp.artist.map(akey)
first = sp.sort_values(["date", "rank"]).groupby("key").first()
deb = first[(first.date > sp.date.min()) & (first["rank"] <= 50)]
U["in_sp_top50_debut"] = U.key.isin(deb.index)
U["ext_row"] = False
new = deb[~deb.index.isin(U.key)]
allsp = sp.groupby("key").agg(sp_title=("title", "first"), sp_artist=("artist", "first"), sp_featured=("featured", "first"),
                              sp_track_ids=("track_id", lambda x: ",".join(sorted(set(x.dropna())))), sp_first_date=("date", "min"),
                              sp_best_rank=("rank", "min"), sp_days=("date", "nunique"), sp_max_streams=("streams", "max")).reset_index()
E = allsp[allsp.key.isin(new.index)].copy()
E["sp_first_date"] = E.sp_first_date.dt.strftime("%Y-%m-%d")
E["in_polymarket"] = False
E["in_spotify_top10"] = False
E["in_hot100_top10"] = False
E["in_sp_top50_debut"] = True
E["ext_row"] = True
E["title"] = E.sp_title
E["artist_full"] = E.sp_artist
E["primary_artist"] = E.artist_full.map(primary_artist)
E["pm_taker_usd"] = 0.0
out = pd.concat([U, E.sort_values("key")], ignore_index=True)
out.to_csv(CAL / "song_universe.csv", index=False, encoding="utf-8")
print("universe rows", len(out), "| core", int((~out.ext_row).sum()), "| top-50 debut extension", int(out.ext_row.sum()),
      "| top-50 debuts total", int(out.in_sp_top50_debut.sum()))
