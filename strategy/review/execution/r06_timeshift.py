"""Sensitivity: same predictions (stream-only models: valid until the next release), decision time delayed.
Uses the harness's own snapshot() and evaluate(log=False) read-only; nothing is appended to the comparisons log."""
import sys
from common import *
sys.path.insert(0, S)
from backtest import data, grid as G
from backtest.evaluate import evaluate, Rule
ev = data.load_events(); assert not ev.is_holdout.any()
pts0 = G.decision_points(ev)
preds = {"rank_rule": pd.read_parquet(S + "models/baseline_rank_rule/preds.parquet"),
         "m1": pd.read_parquet(S + "models/m1_projection/preds.parquet"),
         "m2": pd.read_parquet(S + "models/m2_dynamics/preds.parquet")}
rows = []
for shift in (0, 30, 60, 120, 240):
    pts = pts0.copy()
    k = pts.days_known > 0                      # days_known 0 (Saturday noon) is left where it is
    pts.loc[k, "decision_time_utc"] = pts.loc[k, "decision_time_utc"] + pd.Timedelta(minutes=shift)
    # a fast decision delayed 4h is still before the next fast release (next day 14:15); kworb 20:15+4h = 00:15 also before next 20:00
    g = G.snapshot(pts)
    for nm, p in preds.items():
        for trig in ("exec", "quote"):
            r = evaluate(p, Rule(threshold=0.05, trigger_on=trig), model_name="review_" + nm, grid=g, n_boot=1000, log=False)
            s = r["trade_summary"]; s = s[s.segment.isin(["all", "tape_fills_only"])]
            for x in s.itertuples():
                rows.append(dict(shift_min=shift, model=nm, trigger=trig, feed=x.feed, segment=x.segment, n=x.n_trades, n_tape=getattr(x, "n_tape_fills", np.nan),
                                 pps_c=100 * x.pnl_per_share, lo=100 * x.pnl_per_share_lo, hi=100 * x.pnl_per_share_hi, cost=x.cost_usd, pnl_usd=x.pnl_usd,
                                 usd_lo=x.pnl_usd_lo, usd_hi=x.pnl_usd_hi))
            t = r["trades"]
            rows[-1]["note"] = ""
R = pd.DataFrame(rows)
R.to_csv(HERE + "out_timeshift.csv", index=False)
print(R[R.segment == "all"].drop(columns=["segment", "note"]).round(1).sort_values(["model", "trigger", "feed", "shift_min"]).to_string(index=False))
