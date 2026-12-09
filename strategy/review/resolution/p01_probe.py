import sys
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
from backtest import data
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)
b = data.load_books()
print(b.columns.tolist()); print(b.dtypes.to_string())
print(b.groupby("family").token_id.nunique() if "family" in b.columns else "no family")
print(b.head(3).T.to_string())
d = data._raw_daily_song()
print(d.columns.tolist())
print(d.flag.value_counts())
m = d[d.flag == "missing"]
print("missing rows", len(m), "contender", m.is_pm_contender_song.mean(), m.method.value_counts().head(), m.quality.value_counts().head())
print(d[d.flag=="derived_approx"].method.value_counts().head(10))
print(d[d.method.astype(str).str.contains("weekly_total")].groupby(["flag","method"]).size())
x = d[d.streams_kworb_published.notna()]
print(x[["stream_date","song_key","streams","streams_kworb_published","flag","method","quality"]].to_string())
ev = data.load_events()
ev["h_after"] = (ev.resolution_time_utc - (ev.week_key + pd.Timedelta(days=2))).dt.total_seconds()/3600
print(ev[ev["rank"]==1].h_after.describe()); print(ev[ev.h_after > 0][["event_id","rank","week_key","resolution_time_utc","h_after","other_won","late_chart_flag","other_cause"]].to_string())
print(ev.columns.tolist())
