import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
pd.set_option("display.width",250); pd.set_option("display.max_columns",60); pd.set_option("display.max_rows",300)
from backtest import data, pit, grid
t = pd.Timestamp("2025-11-15 12:00")
h = pit.holiday_history(t, "fast")
hh = h[h.holiday_flag & h.streams.notna()].copy()
hh["delta"] = (hh.stream_date - pd.to_datetime(hh.season.astype(str)+"-12-25")).dt.days
print(hh.groupby(["season"]).agg(n=("streams","size"), songs=("holiday_song","nunique"), tr=("track_id","nunique")))
c = hh.groupby(["season","delta"]).size().unstack(0); print(c.loc[-45:12].T.to_string())
# panel holiday songs
t2 = pd.Timestamp("2026-02-01 12:00")
d = pit.daily_history(t2, "fast")
ids = pd.read_csv(data.ROOT/"data_ext/holiday/holiday_track_ids.csv")
print(ids.columns.tolist())
tid = set(ids[[c for c in ids.columns if "track_id" in c][0]])
m = d[d.primary_track_id.isin(tid)]
print(m.song_key.nunique(), m.groupby("song_key").streams.max().sort_values(ascending=False).head(25))
dec = d[(d.stream_date=="2025-12-24")].sort_values("streams",ascending=False).head(30)
print(dec[["song_key","streams","primary_track_id"]].assign(hol=dec.primary_track_id.isin(tid)).to_string())
print(d.groupby("song_key").stream_date.min().dt.date.value_counts().sort_index().head(70).to_string())
