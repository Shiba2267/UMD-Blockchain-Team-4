import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 40)
from backtest import data, pit, grid
g = grid.load_grid()
print(g.shape); print(g.dtypes.to_string())
print(g.groupby(["feed","days_known"]).size().unstack(0))
ev = data.load_events()
print(ev[["event_id","rank","title_date","tracking_week_fri","tracking_week_thu","first_price_time_utc","resolution_time_utc","other_won","late_chart_flag","winner_label","n_named_markets"]].sort_values("title_date").to_string())
mk = data.load_markets()
print(mk.dtypes.to_string()); print(mk.head(5).to_string())
t = pd.Timestamp("2026-11-13 12:00")
dh = pit.daily_history(t, "fast")
print(dh.dtypes.to_string()); print(dh.head(3).to_string()); print(dh.stream_date.min(), dh.stream_date.max(), len(dh)); print(dh.flag.value_counts())
print(dh.groupby("stream_date").size().describe())
wh = pit.weekly_history(t)
print(wh.dtypes.to_string()); print(wh.head(3).to_string()); print(wh.week_end_thursday.min(), wh.week_end_thursday.max(), wh.week_end_thursday.nunique())
lh = pit.long_history()
print(lh.dtypes.to_string()); print(lh.head(3).to_string()); print(lh.week_end_thursday.min(), lh.week_end_thursday.max(), lh.week_end_thursday.nunique(), len(lh))
hh = pit.holiday_history(t, "fast")
print(hh.dtypes.to_string()); print(hh.head(3).to_string()); print(len(hh)); print(hh.value_type.value_counts())
cal = data.ROOT/"data_ext"/"calendar"
for f in ["debuts.csv","debuts_daily_first14.csv","catalysts.csv","releases.csv"]:
    d = pd.read_csv(cal/f); print(f, d.shape); print(d.head(3).T.to_string())
