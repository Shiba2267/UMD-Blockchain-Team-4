import pandas as pd, json
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 80); pd.set_option("display.max_rows", 500)
O = "report/holdout/"
print(pd.read_csv(O+"holdout_events_scope.csv").to_string(index=False))
for tag in ["m3_market_blend_base","m3_market_blend_late","m1_projection_base","m2_dynamics_base","baseline_mid_base"]:
    print("\n=====", tag)
    pm = pd.read_csv(O+f"prob_metrics_{tag}.csv")
    if tag=="m3_market_blend_base": print(pm.columns.tolist()); print(pm[["rows","segment","slice"]].drop_duplicates().to_string())
    q = pm[(pm.slice=="pooled")&(pm.segment=="all")]
    print(q[["feed","rows","n_rows","n_weeks","logloss_model","logloss_mid","logloss_diff","logloss_diff_lo","logloss_diff_hi","p_value","brier_model","brier_mid","brier_diff","n_weeks_model_better"]].round(4).to_string(index=False))
    f = pd.read_csv(O+f"forecast_by_week_{tag}.csv")
    print(f[(f.rows=="coherent")&(f.level!="total")].round(4).to_string(index=False))
    t = pd.read_csv(O+f"trades_{tag}.csv")
    if tag=="m3_market_blend_base": print(t.columns.tolist())
    if len(t): print(t.round(4).to_string(index=False))
    s = pd.read_csv(O+f"trade_summary_{tag}.csv")
    if len(s): print(s[["feed","segment","n_trades","n_weeks","n_wins","cost_usd","pnl_usd","pnl_per_dollar","pnl_per_dollar_lo","pnl_per_dollar_hi","pnl_usd_lo","pnl_usd_hi","p_value","pnl_per_share","mean_price","fee_usd","dropped"]].round(4).to_string(index=False))
    lm = pd.read_csv(O+f"later_mid_{tag}.csv"); print(lm.round(4).to_string(index=False))
    c = pd.read_csv(O+f"coverage_{tag}.csv"); print(c.groupby(["feed","days_known"]).coherent.agg(["sum","count"]).T.to_string())
l = pd.read_csv("backtest/out/comparisons_log.csv"); print(len(l), l.holdout_run.sum()); print(l[l.holdout_run][["logged_at_utc","timing","model_name","feed","n_events","logloss_diff","n_trades","pnl_usd"]].to_string(index=False))
