import sys
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
from backtest import data, pit
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 80)
b = data.load_books()
print(b.columns.tolist())
print(b.groupby(["family", "book_state"]).token_id.nunique())
print(b.ts_utc.min(), b.ts_utc.max(), b.ts_utc.nunique())
t = data.load_tape()
print(t.head(3).T)
print(t.groupby(["side", "outcome", "yes_dir"]).size())
print(len(t), t.tx_hash.nunique())
ev = data.load_events()
print(len(ev), ev.is_holdout.sum())
print(pit.weekly_knowable_time(pd.Timestamp("2026-03-05")), pit.weekly_knowable_time(pd.Timestamp("2026-03-12")), pit.weekly_knowable_time(pd.Timestamp("2026-11-19")), pit.weekly_knowable_time(pd.Timestamp("2024-03-07")))
x = pit.streams_known(111963, "2025-12-25 14:30", "fast"); print(x[x.song_key.str.contains("lastchristmas")][["stream_date","song_key","streams","flag","pit_safe","quality"]])
x = pit.streams_known(111963, "2025-12-25 14:30", "fast", approx_policy="mask"); print(x[x.song_key.str.contains("lastchristmas")][["stream_date","song_key","streams","flag","pit_safe","quality"]])
p = data.load_prices("1m"); print(len(p), p.market_id.nunique())
import os
for k, v in data.PATHS.items():
    if v.exists() and v.is_file(): print(k, pd.Timestamp(os.path.getmtime(v), unit="s"))
