import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
g = pd.read_parquet(ROOT + "/backtest/out/decision_grid.parquet")
e = 1121443
x = g[(g.event_id==e)&(g.feed=="fast")][["days_known","decision_time_utc","label","song_key","mid","sum_mid_listed","coherent","exec_yes_buy","exec_yes_buy_source","cap_yes_buy_usd","tradable_from_utc"]]
print(x.to_string())
ev = data.load_events().set_index("event_id"); fri = ev.loc[e,"tracking_week_fri"]
for k in (1,3,6):
    t = fri + pd.Timedelta(days=k, hours=14, minutes=30)
    w = pit.week_to_date(e, t, "fast")
    print("k", k, t); print(w.head(6)[["song_key","is_listed","n_present","n_approx","wtd_streams","last_day_streams","wtd_rank_complete"]].to_string())
sk = pit.streams_known(e, fri + pd.Timedelta(days=6, hours=14, minutes=30), "fast")
top = sk.groupby("song_key").streams.sum().sort_values(ascending=False).head(5).index
print(sk[sk.song_key.isin(top)].pivot_table(index="song_key", columns="day_index", values="streams", aggfunc="max").to_string())
print(sk[sk.song_key.isin(top)].pivot_table(index="song_key", columns="day_index", values="flag", aggfunc="first").to_string())
d = data._raw_daily_song()
print(d[d.song_key.isin(top) & (d.stream_date>=fri) & (d.stream_date<=fri+pd.Timedelta(days=6))][["stream_date","song_key","streams","official_rank","flag","n_track_ids_song_day","track_ids_day","streams_sum_distinct_ids"]].sort_values(["song_key","stream_date"]).to_string())
w = data._raw_weekly("weekly_global"); print(w[w.week_end_thursday==fri+pd.Timedelta(days=6)].sort_values("rank").head(5)[["rank","title","artist","streams","track_id","quality"]].to_string())
# mids of the three main markets through the week (10m)
mk = data.load_markets(); m = mk[mk.event_id==e][["market_id","label","won","tradable_from_utc"]]; print(m.to_string())
p = data.load_prices("10m", market_ids=m.market_id.tolist())
p = p.merge(m[["market_id","label"]]); p["h"] = p.ts_utc.dt.floor("12h")
print(p.groupby(["h","label"]).yes_mid.last().unstack().to_string())
