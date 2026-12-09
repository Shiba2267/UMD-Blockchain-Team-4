"""HOLDOUT stage A: predictions only (no outcomes read by this script, no scoring).
   python holdout_a_predict.py <timing> <model> [<model> ...]      env: BT_TIMING=<timing>, PYTHONHASHSEED=0"""
import importlib.util, os, sys, time, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
timing = sys.argv[1]
assert os.environ.get("BT_TIMING", "base") == timing and os.environ.get("PYTHONHASHSEED") == "0"
from backtest import data, grid
PH = data.HOLDOUT_UNLOCK
OUT = ROOT / "report" / "holdout"
ev = data.load_events(include_holdout=True, holdout_unlock=PH, include_unresolved=True)
ho = ev[ev["is_holdout"]].sort_values(["title_date", "rank"])
cols = ["event_id", "rank", "event_title", "title_date", "tracking_week_fri", "tracking_week_thu", "status",
        "is_resolved", "fee_flag", "first_price_time_utc", "n_named_markets"]
ho[cols].to_csv(OUT / "holdout_events_scope.csv", index=False)
ids = ho.loc[ho["is_resolved"].astype(bool), "event_id"].astype(int).tolist()
print("holdout events", len(ho), "resolved", len(ids), ids, flush=True)
g = grid.load_grid(holdout_unlock=PH)
assert grid.active_timing() == timing and (g["timing"] == timing).all() and g["is_holdout"].all()
gs = g[g["event_id"].isin(ids) & g["tradable"] & g["mid"].notna()]
print("holdout grid rows", len(g), "resolved+tradable", len(gs), flush=True)
keys = ["event_id", "market_id", "feed", "days_known"]
for model in sys.argv[2:]:
    t0 = time.time()
    if model == "baseline_mid":
        preds = gs[keys + ["mid"]].rename(columns={"mid": "p_model"}).copy()
    else:
        mdir = ROOT / "models" / model
        sys.path.insert(0, str(mdir))
        spec = importlib.util.spec_from_file_location(f"{model}_model", mdir / "model.py")
        M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
        preds = M.predict(ids, holdout_unlock=PH)
        sys.path.remove(str(mdir))
    assert preds["p_model"].between(0, 1).all() and not preds.duplicated(keys).any()
    assert set(preds["event_id"]) <= set(ids)
    n_match = len(gs.merge(preds[keys], on=keys))
    preds.to_parquet(OUT / f"preds_{model}_{timing}.parquet", index=False)
    print(f"{model} {timing}: {len(preds)} rows, {preds['event_id'].nunique()} events, grid rows {len(gs)}, matched {n_match}, {time.time()-t0:.0f} s", flush=True)
