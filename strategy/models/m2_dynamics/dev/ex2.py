import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 400)
from backtest import data, pit, grid
hh = pit.holiday_history(pd.Timestamp("2025-11-01"), "fast")
hh["md"] = hh.stream_date.dt.strftime("%m-%d")
print(hh.groupby(["season","holiday_flag"]).track_id.nunique())
# per season/date count of holiday tracks and nonholiday tracks with streams
c = hh.groupby(["season","stream_date","holiday_flag"]).size().unstack().fillna(0).astype(int)
print(c.to_string())
main = hh[hh.holiday_song.isin(["All I Want for Christmas Is You","Last Christmas"])]
print(main.groupby(["season","holiday_song","track_id"]).size())
p = main.groupby(["season","holiday_song","stream_date"]).streams.max().unstack([0,1])
print(p.to_string())
# duplicates (track, date)?
print(hh.duplicated(["season","track_id","stream_date"]).sum(), hh.groupby(["season","track_id","stream_date"]).streams.nunique().max())
