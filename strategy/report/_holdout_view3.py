import sys, hashlib; sys.path.insert(0, ".")
import pandas as pd
from backtest import data
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 80)
ev = data.load_events(include_holdout=True, holdout_unlock=data.HOLDOUT_UNLOCK, include_unresolved=True)
h = ev[ev.is_holdout]
print(h[["event_id","rank","title_date","status","resolution_time_utc","winner_label","other_won","late_chart_flag","late_resolution_flag","taker_usd","contested_taker_usd","n_taker_fills"]].to_string(index=False))
for f in ["FREEZE.md","frozen_spec.json"]:
    print(f, hashlib.sha256(open("report/"+f,"rb").read()).hexdigest())
for tag in ["m3_market_blend_base"]:
    c = pd.read_csv(f"report/holdout/calibration_{tag}.csv"); print(c.columns.tolist())
p = pd.read_parquet("report/holdout/preds_m3_market_blend_base.parquet")
print(p.groupby("feed").n_train_events.agg(["min","max"]))
