import pandas as pd
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 500)
s = pd.read_csv("backtest/out/train_scoreboard.csv")
c = ["model","feed","threshold","rank_market","n_trades","n_weeks","n_wins","pnl_per_dollar","pnl_sign_flip_p","total_pnl_usd_at_cap","total_stake_usd_at_cap","n_trades_with_fallback","pnl_usd_with_fallback","cost_usd_with_fallback","n_rows_logloss","n_weeks_logloss","logloss_model","logloss_market","logloss_diff","logloss_diff_lo","logloss_diff_hi","logloss_p_value"]
print(s[s.model!="baseline_mid"][c].round(4).to_string(index=False))
p = pd.read_csv("backtest/out/train_scoreboard_pooled.csv")
print(p.columns.tolist()); print(len(p))
print(p.groupby(["timing","policy","variant","rule_name","family"],dropna=False).size())
q = p[(p.rule_name=="primary")&(p.threshold==0.05)&(p.model!="baseline_mid")]
print(q[["model","feed","segment","timing","policy","variant","n_trades","n_weeks","n_wins","cost_usd","pnl_usd","pnl_per_dollar","p_value","p_holm"]].round(3).to_string(index=False))
l = pd.read_csv("backtest/out/comparisons_log.csv"); print(len(l), l.holdout_run.sum(), l.n_intervals.sum())
