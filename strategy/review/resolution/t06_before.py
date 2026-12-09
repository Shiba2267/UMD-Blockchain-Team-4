import pandas as pd
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 40)
B = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/before/"
for f in ("m1_projection/out/prob_metrics.csv", "m1_projection/out/trade_summary_all.csv", "m2_dynamics/out/prob_metrics.csv",
          "m2_dynamics/out/trade_summary_exec_05.csv", "m2_dynamics/out/trade_summary_quote_05.csv",
          "m3_market_blend/prob_metrics.csv", "m3_market_blend/trade_summary_all_runs.csv",
          "backtest_out/baseline_rank_rule_prob_metrics.csv", "backtest_out/baseline_rank_rule_trade_summary.csv"):
    d = pd.read_csv(B + f)
    print("=====", f, d.shape); print(list(d.columns))
    if "segment" in d.columns:
        d = d[d.segment == "all"]
    if "slice" in d.columns:
        d = d[d["slice"] == "pooled"]
    keep = [c for c in d.columns if c in ("feed","rows","run","trigger","trigger_on","threshold","model","n_rows","n_weeks","logloss_model","logloss_mid","logloss_diff","logloss_diff_lo","logloss_diff_hi","n_trades","n_tape_fills","n_wins","cost_usd","pnl_usd","pnl_usd_lo","pnl_usd_hi","pnl_per_dollar","pnl_per_dollar_lo","pnl_per_dollar_hi","pnl_per_share","pnl_per_share_lo","pnl_per_share_hi","policy","approx_policy","variant")]
    print(d[keep].head(24).to_string())
