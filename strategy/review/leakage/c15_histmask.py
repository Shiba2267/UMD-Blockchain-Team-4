"""Sensitivity: mask EVERY derived_approx cell in the pre-week history (pit.daily_history under approx_policy='mask'
keeps them once week_end+2d <= t). usage: python c15_histmask.py <model> <event_id>"""
import sys, importlib.util
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit, grid as grid_mod
model, eid = sys.argv[1], int(sys.argv[2])
g0 = pd.read_parquet(ROOT + "/backtest/out/decision_grid.parquet")
grid_mod.load_grid = lambda *a, **k: g0.copy()
_odh = pit.daily_history
fri = data.get_event(eid)["tracking_week_fri"]
def daily_history(*a, **k):
    h = _odh(*a, **k)
    m = h["flag"].eq("derived_approx") & (h["stream_date"] >= fri - pd.Timedelta(days=7)) & (h["stream_date"] < fri)
    h["streams"] = h["streams"].astype("Int64").mask(m)
    h.loc[m, "flag"] = "missing"
    print("   [masked", int(m.sum()), "approx cells of the week before the tracking Friday]", flush=True)
    return h
pit.daily_history = daily_history
spec = importlib.util.spec_from_file_location("mdl", f"{ROOT}/models/{model}/model.py")
mdl = importlib.util.module_from_spec(spec); spec.loader.exec_module(mdl)
if model == "m1_projection":
    raw = mdl.predict_raw([eid]); res = mdl.calibrate(raw, pd.read_parquet(f"{ROOT}/models/{model}/raw_train.parquet"))
else:
    res = mdl.predict([eid])
st = pd.read_parquet(f"{ROOT}/models/{model}/preds.parquet")[["event_id","market_id","feed","days_known","p_model"]].rename(columns={"p_model":"p_stored"})
x = res[["event_id","market_id","feed","days_known","p_model"]].merge(st, on=["event_id","market_id","feed","days_known"])
x = x.merge(g0[["event_id","market_id","feed","days_known","label","mid","quote_yes_buy","exec_yes_buy","coherent"]], on=["event_id","market_id","feed","days_known"])
x["d"] = x.p_model - x.p_stored
pd.set_option("display.width", 250)
print(model, eid, "rows", len(x), "max|d| by days_known:", x.groupby("days_known").d.apply(lambda s: round(float(s.abs().max()),4)).to_dict())
print(x[(x.days_known==0)&(x.feed=="fast")].sort_values("p_stored", ascending=False).head(5)[["label","days_known","mid","exec_yes_buy","p_stored","p_model","d"]].to_string())
