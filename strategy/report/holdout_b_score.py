"""HOLDOUT stage B: the one scoring run. Five evaluate() calls fixed in FREEZE.md, in order.
   python holdout_b_score.py <timing> <model> [...]     env BT_TIMING=<timing>"""
import os, sys, json
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
timing = sys.argv[1]
assert os.environ.get("BT_TIMING", "base") == timing
from backtest import data, grid
from backtest.evaluate import evaluate, Rule, format_report, EPS
PH = data.HOLDOUT_UNLOCK
OUT = ROOT / "report" / "holdout"
keys = ["event_id", "market_id", "feed", "days_known"]
g = grid.load_grid(holdout_unlock=PH)
oc = data.load_outcomes(holdout_unlock=PH)[["market_id", "won", "other_won", "late_chart_flag"]]
for model in sys.argv[2:]:
    tag = f"{model}_{timing}"
    preds = pd.read_parquet(OUT / f"preds_{tag}.parquet")
    res = evaluate(preds, Rule(), model_name=model, holdout_unlock=PH,
                   notes=f"FROZEN HOLDOUT RUN, timing {timing}, strategy/report/FREEZE.md")
    assert res["meta"]["holdout_run"] and res["meta"]["is_primary_rule"]
    for k in ("prob_metrics", "later_mid", "calibration", "trades", "trade_summary"):
        res[k].to_csv(OUT / f"{k}_{tag}.csv", index=False)
    (OUT / f"meta_{tag}.json").write_text(json.dumps(res["meta"], indent=1, default=str))
    (OUT / f"report_{tag}.txt").write_text(format_report(res, max_rows=200))
    # per-week / per-event forecast table (pre-declared quantity D per week)
    x = g.merge(preds[keys + ["p_model"]], on=keys, how="inner").merge(oc, on="market_id", how="inner")
    x = x[x["tradable"] & x["mid"].notna()].copy()
    y = x["won"].astype(float)
    for c, src in (("ll_model", "p_model"), ("ll_mid", "mid")):
        p = x[src].clip(EPS, 1 - EPS)
        x[c] = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    x["br_model"] = (x["p_model"] - y) ** 2; x["br_mid"] = (x["mid"] - y) ** 2
    rows = []
    xc = x[x["coherent"]]
    for name, d in (("coherent", xc), ("all_rows", x)):
        for feed, df in list(d.groupby("feed")) + [("both", d)]:
            for lvl, gcols in (("total", []), ("week", ["week_key"]), ("event", ["week_key", "event_id", "rank"])):
                grp = [((), df)] if not gcols else df.groupby(gcols)
                for kk, dd in grp:
                    kk = kk if isinstance(kk, tuple) else (kk,)
                    r = {"rows": name, "feed": feed, "level": lvl, **dict(zip(gcols, kk)), "n_rows": len(dd),
                         "n_markets": dd["market_id"].nunique(), "ll_model": dd["ll_model"].mean(),
                         "ll_mid": dd["ll_mid"].mean(), "ll_diff": dd["ll_model"].mean() - dd["ll_mid"].mean(),
                         "brier_model": dd["br_model"].mean(), "brier_mid": dd["br_mid"].mean()}
                    rows.append(r)
    pd.DataFrame(rows).to_csv(OUT / f"forecast_by_week_{tag}.csv", index=False)
    cov = x.groupby(["event_id", "feed", "days_known"]).agg(coherent=("coherent", "first")).reset_index()
    cov.to_csv(OUT / f"coverage_{tag}.csv", index=False)
    print("DONE", tag, res["meta"]["n_events"], "events", res["meta"]["n_rows_scored"], "rows", res["meta"]["n_trades"], "trades", "warnings", res["meta"]["warnings"], flush=True)
