import sys
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd
from backtest import data
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
ev = data.load_events()
print(ev[["event_id","rank","title_date","tracking_week_fri","resolution_time_utc","other_won","n_named_markets","n_late_listed_markets","taker_usd"]].to_string())
