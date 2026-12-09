import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
pd.set_option("display.width",250); pd.set_option("display.max_columns",60); pd.set_option("display.max_rows",300)
from backtest import data, pit, grid
t = pd.Timestamp("2025-11-15 12:00")
h = pit.holiday_history(t, "fast")
print(h.dtypes); print(h.head(8).to_string())
for c in ["value_type","quality","season","source"]:
    if c in h.columns: print(h[c].value_counts())
print(h.groupby(h.stream_date.dt.to_period("M")).agg(n=("streams","size"), tracks=("title","nunique")))
lh = pit.long_history(); print(lh.week_quality.value_counts()); print(lh.week_end_thursday.nunique())
