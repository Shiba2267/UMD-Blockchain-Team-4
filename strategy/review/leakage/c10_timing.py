import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 400)
mk = data.load_markets(); ev = data.load_events()
p = data.load_prices("1m")
# (1) the Oct 8 2026 case
x = p[p.market_id.isin([5219996, 5219994]) & (p.ts_utc >= "2026-10-08 13:30") & (p.ts_utc <= "2026-10-08 16:30")]
x = x.pivot_table(index="ts_utc", columns="market_id", values="yes_mid")
chg = x[(x.diff().abs() > 0.02).any(axis=1)]
print("Oct 8 2026, 1-minute mids, rows with a move > 2c:"); print(chg.to_string())
tp = data.load_tape(taker_only=True, event_ids=[1121443])
t = tp[(tp.market_id==5219996) & (tp.ts_utc >= "2026-10-08 14:00") & (tp.ts_utc <= "2026-10-08 16:00")]
print(t[["ts_utc","side","outcome","size_shares","price_yes","usd","yes_dir"]].to_string())
