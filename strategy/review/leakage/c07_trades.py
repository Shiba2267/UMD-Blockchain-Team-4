import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
files = {"m1": ROOT+"/models/m1_projection/out/trades_exec_0.05.csv", "m2": ROOT+"/models/m2_dynamics/out/trades_exec_05.csv",
         "m3": ROOT+"/models/m3_market_blend/trades_all_runs.csv", "rank": ROOT+"/backtest/out/baseline_rank_rule_trades.csv"}
T = {}
for k, f in files.items():
    t = pd.read_csv(f); T[k] = t
    print(k, len(t), [c for c in t.columns if c not in ("feed","event_id","market_id","days_known","pnl_usd")][:40])
m3 = T["m3"]; print(m3[[c for c in m3.columns if "run" in c or "trigger" in c or "thr" in c]].drop_duplicates().head(20))
ev_int = [111963, 153446, 341004, 438484, 98168, 250298, 1121443]
cols = ["feed","event_id","market_id","label","days_known","decision_time_utc","p_model","mid","price","exec_source","cost_usd","won","pnl_usd"]
for k, t in T.items():
    x = t[t.event_id.isin(ev_int)]
    if k == "m3":
        rc = [c for c in t.columns if "run" in c][0]
        print("m3 runs:", t[rc].unique()[:12]); x = x[x[rc]==t[rc].unique()[0]]
    print("=====", k); print(x[[c for c in cols if c in x.columns]].to_string())
# the 2025-12-24 Last Christmas cell
ev = data.load_events().set_index("event_id"); fri = ev.loc[111963,"tracking_week_fri"]
for feed, tt in (("fast", fri+pd.Timedelta(days=6,hours=14,minutes=30)), ("kworb", fri+pd.Timedelta(days=6,hours=20,minutes=15))):
    sk = pit.streams_known(111963, tt, feed)
    c = sk[(sk.song_key=="lastchristmas|wham")][["stream_date","streams","flag","method","quality","pit_safe"]]
    print(feed, tt); print(c.to_string())
    w = pit.week_to_date(111963, tt, feed); print(w.head(3)[["song_key","wtd_streams","complete","wtd_rank_complete"]].to_string())
