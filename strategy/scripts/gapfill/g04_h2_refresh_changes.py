"""G04 refresh verification part 2 (2026-12-06): what changed in cells that existed in the 2026-12-01 build. No network."""
import pandas as pd, numpy as np
SP = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/data_ext/spotify"
BK = SP + "/_backup_20261201_build"
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300)
n = pd.read_parquet(f"{SP}/global_daily_patched.parquet"); o = pd.read_parquet(f"{BK}/global_daily_patched.parquet")
b = o.merge(n, on=["stream_date", "track_id"], suffixes=("_o", "_n"))
b["rel"] = (b.streams_n - b.streams_o) / b.streams_o
ch = b[b.streams_o != b.streams_n]
print("changed cells", len(ch))
print(ch.groupby(["flag_o", "flag_n"]).agg(n=("rel", "size"), med_abs=("rel", lambda x: x.abs().median()), max_abs=("rel", lambda x: x.abs().max())).to_string())
print("flag transitions (all common cells):")
print(b[b.flag_o != b.flag_n].groupby(["flag_o", "flag_n", "method_o", "method_n"]).size().to_string())
print("changed cells by week:")
print(ch.groupby("week_end_thursday_n").agg(n=("rel", "size"), max_abs=("rel", lambda x: x.abs().max())).to_string())
x = ch[~((ch.flag_o == "derived_approx") & (ch.flag_n == "derived_approx"))]
print("changed cells that are not approx->approx:", len(x))
print(x.groupby(["title_n","source_n"]).size().to_string())
(x[["stream_date", "track_id", "title_n", "streams_o", "streams_n", "flag_o", "flag_n", "method_o", "method_n", "source_n", "rel"]].head(60).to_string(index=False))
# weekly sums of changed song-weeks: unchanged?
for lab, d in (("old", o), ("new", n)):
    pass
so = o.groupby(["week_end_thursday", "track_id"]).streams.sum(); sn = n.groupby(["week_end_thursday", "track_id"]).streams.sum()
j = pd.concat([so.rename("o"), sn.rename("n")], axis=1).dropna()
j = j[j.index.get_level_values(0).astype(str) <= "2026-11-26"]
print("track-weeks (<= 2026-11-26) with a different weekly sum:", int((j.o != j.n).sum()), "of", len(j))
print(j[j.o != j.n].assign(rel=lambda d: (d.n - d.o) / d.o).sort_values("rel").to_string())
# Rockin' week 2026-12-03
r = n[(n.track_id == "2EjXfH91m7f8HiJN1yQg97") & (n.stream_date.astype(str) >= "2026-11-27") & (n.stream_date.astype(str) <= "2026-12-03")]
print(r[["stream_date", "streams", "official_rank", "flag", "method", "quality", "n_sources", "n_track_ids_song_day", "song_key"]].to_string(index=False))
s = n[n.title.str.contains("Rockin' Around", na=False) & (n.stream_date.astype(str) >= "2026-11-27")]
print(s.groupby(["track_id", "artist"]).agg(n=("streams", "size"), first=("stream_date", "min"), last=("stream_date", "max"), tot=("streams", "sum")).to_string())
sc = pd.read_csv(f"{SP}/g04_tables/suspect_kworb_merged_cells.csv")
print("suspect merged cells file rows", len(sc)); print(sc.tail(8).to_string(index=False))
