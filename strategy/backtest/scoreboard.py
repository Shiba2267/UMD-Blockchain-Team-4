"""Training scoreboard: one row per model x feed x threshold x rank market.

    python -m backtest.scoreboard

Reads models/<m>/results/{trade_summary_all,prob_metrics_all}.csv written by ``backtest.report`` (base timing, cells
kept, no variant) and writes backtest/out/train_scoreboard.csv plus train_scoreboard_pooled.csv (both ranks pooled,
all timings, all four rules). Training events only; nothing here touches a holdout event.

Headline columns use the pre-declared primary rule (quote trigger, tape fills only, 25% of each later taker fill up
to $100 per position = the capacity cap). ``*_with_fallback`` columns use the quote_fallback rule. Intervals are
week-cluster t intervals and are blank below 10 weeks. Log loss is on coherent rows of that feed and rank market.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data

MODELS = ("baseline_mid", "baseline_rank_rule", "m1_projection", "m2_dynamics", "m3_market_blend")
THRESHOLDS = (0.03, 0.05, 0.08, 0.12)
T = ["n_trades", "n_weeks", "n_wins", "pnl_per_share", "pnl_per_share_lo", "pnl_per_share_hi", "pnl_per_dollar",
     "pnl_per_dollar_lo", "pnl_per_dollar_hi", "cost_usd", "pnl_usd", "pnl_usd_lo", "pnl_usd_hi", "p_value",
     "median_cost_usd", "mean_price"]


def _pick(ts, **kw):
    m = np.ones(len(ts), bool)
    for k, v in kw.items():
        m &= (ts[k] == v).to_numpy()
    return ts[m].iloc[0] if m.any() else None


def build() -> tuple:
    rows, pooled = [], []
    for m in MODELS:
        r = data.MODELS / m / "results"
        if not (r / "trade_summary_all.csv").exists():
            continue
        ts = pd.read_csv(r / "trade_summary_all.csv")
        pm = pd.read_csv(r / "prob_metrics_all.csv")
        for d in (ts, pm):
            d["variant"] = d["variant"].astype(object).where(d["variant"].notna(), "")
        tb = ts[(ts["timing"] == "base") & (ts["policy"] == "keep") & (ts["variant"] == "")]
        pb = pm[(pm["timing"] == "base") & (pm["policy"] == "keep") & (pm["variant"] == "") & (pm["rows"] == "coherent")
                & (pm["segment"] == "all")]
        for feed in ("fast", "kworb"):
            for th in THRESHOLDS:
                for rank in (1, 2):
                    row = {"model": m, "feed": feed, "threshold": th, "rank_market": rank, "rule": "primary_tape_only",
                           "capacity_cap": "25% of each later taker fill inside the limit, max $100 per position"}
                    t = _pick(tb, rule_name="primary", threshold=th, feed=feed, segment=f"rank={rank}")
                    for c in T:
                        row[c] = (0 if c == "n_trades" else np.nan) if t is None else t[c]
                    row["total_pnl_usd_at_cap"] = 0.0 if t is None else t["pnl_usd"]
                    row["total_stake_usd_at_cap"] = 0.0 if t is None else t["cost_usd"]
                    f = _pick(tb, rule_name="quote_fallback", threshold=th, feed=feed, segment=f"rank={rank}")
                    for c in ("n_trades", "n_weeks", "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "cost_usd", "pnl_usd"):
                        row[c + "_with_fallback"] = (0 if c == "n_trades" else np.nan) if f is None else f[c]
                    p = _pick(pb, feed=feed, slice=f"rank={rank}")
                    if p is not None:
                        row.update(n_rows_logloss=p["n_rows"], n_weeks_logloss=p["n_weeks"], logloss_model=p["logloss_model"],
                                   logloss_market=p["logloss_mid"], logloss_diff=p["logloss_diff"],
                                   logloss_diff_lo=p["logloss_diff_lo"], logloss_diff_hi=p["logloss_diff_hi"],
                                   logloss_p_value=p["p_value"])
                    rows.append(row)
        a = ts[(ts["segment"] == "all") & (ts["variant"] == "")].copy()
        a.insert(0, "model", m)
        pooled.append(a)
    sb = pd.DataFrame(rows).drop(columns=["pnl_usd", "cost_usd"])
    sb = sb.rename(columns={"p_value": "pnl_sign_flip_p", "median_cost_usd": "median_stake_usd"})
    return sb, pd.concat(pooled, ignore_index=True)


if __name__ == "__main__":
    sb, pooled = build()
    sb.to_csv(data.OUT / "train_scoreboard.csv", index=False)
    pooled.to_csv(data.OUT / "train_scoreboard_pooled.csv", index=False)
    print(len(sb), "rows;", sb["model"].nunique(), "models;", len(pooled), "pooled rows")
