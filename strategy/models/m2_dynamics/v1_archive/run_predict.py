"""Walk-forward predictions for all TRAINING events (is_holdout False), both feeds -> preds.parquet.
Usage: python run_predict.py [keep|mask]"""
import sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pandas as pd
import model
from backtest import data

policy = sys.argv[1] if len(sys.argv) > 1 else "keep"
ev = data.load_events()                      # training events only (holdout removed by the loader)
assert not ev["is_holdout"].any()
t = time.time()
preds = model.predict(ev["event_id"].tolist(), approx_policy=policy)
name = "preds.parquet" if policy == "keep" else f"preds_{policy}.parquet"
preds.to_parquet(HERE / name, index=False)
print(policy, len(preds), "rows", preds["event_id"].nunique(), "events", round(time.time() - t), "s")
