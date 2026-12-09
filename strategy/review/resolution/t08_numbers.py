import pandas as pd, numpy as np
pd.set_option("display.width", 330); pd.set_option("display.max_columns", 50); pd.set_option("display.max_rows", 400)
R = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/"
tot_calls = tot_int = 0
for m in ("baseline_mid", "baseline_rank_rule", "m1_projection", "m2_dynamics", "m3_market_blend"):
    ts = pd.read_csv(R + f"models/{m}/results/trade_summary_all.csv"); pm = pd.read_csv(R + f"models/{m}/results/prob_metrics_all.csv")
    mc = pd.read_csv(R + f"models/{m}/results/evaluate_calls.csv"); tot_calls += len(mc); tot_int += mc.n_intervals.sum()
    print("=====", m, "calls", len(mc), "intervals", mc.n_intervals.sum())
    for d in (ts, pm): d["variant"] = d["variant"].fillna("")
    b = pm[(pm.timing == "base") & (pm.variant == "") & (pm.rows == "coherent") & (pm.segment == "all") & (pm["slice"] == "pooled")]
    print(b[["policy", "feed", "n_rows", "logloss_model", "logloss_mid", "logloss_diff", "logloss_diff_lo", "logloss_diff_hi", "p_value"]].round(4).to_string(index=False))
    t = ts[(ts.timing == "base") & (ts.variant == "") & (ts.threshold == 0.05) & ts.segment.isin(["all", "ex_largest_market", "ex_2_most_influential_weeks", "tape_fills_only", "no_tape_fill_only"])]
    print(t[["policy", "rule_name", "feed", "segment", "n_trades", "n_weeks", "n_wins", "n_tape_fills", "cost_usd", "pnl_usd", "pnl_usd_lo", "pnl_usd_hi", "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "p_value", "p_holm", "pnl_per_share", "dropped"]].round(3).to_string(index=False))
print("TOTAL calls", tot_calls, "intervals", tot_int)
lg = pd.read_csv(R + "backtest/out/comparisons_log.csv"); print(len(lg), lg.harness_version.value_counts().to_dict(), "sum n_intervals v2:", lg.loc[lg.harness_version == "v2", "n_intervals"].sum())
sb = pd.read_csv(R + "backtest/out/train_scoreboard.csv"); print(list(sb.columns)); print(sb[sb.threshold == 0.05].drop(columns=["capacity_cap", "rule"]).round(3).to_string(index=False))
g = pd.read_parquet(R + "backtest/out/decision_grid.parquet"); c = g[g.coherent]
print("grid", len(g), "coherent", len(c), "two-sided prior flow", int(((c.n_taker_buy_prior24h > 0) & (c.n_taker_sell_prior24h > 0)).sum()))
