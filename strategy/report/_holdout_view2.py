import pandas as pd, json
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 80); pd.set_option("display.max_rows", 500)
O = "report/holdout/"
for tag in ["m3_market_blend_base","m3_market_blend_late","m1_projection_base","m2_dynamics_base","baseline_mid_base"]:
    print("\n=====", tag)
    pm = pd.read_csv(O+f"prob_metrics_{tag}.csv")
    q = pm[(pm.slice=="pooled")&(pm.segment=="all")]
    print(q[["feed","rows","n_rows","n_weeks","logloss_model","logloss_mid","logloss_diff","p_value","brier_model","brier_mid","n_weeks_model_better"]].round(4).to_string(index=False))
    f = pd.read_csv(O+f"forecast_by_week_{tag}.csv")
    ff = f[(f.rows=="coherent")&(f.level!="total")]
    print(ff[["feed","level","week_key","event_id","rank","n_rows","ll_model","ll_mid","ll_diff"]].round(4).to_string(index=False))
    t = pd.read_csv(O+f"trades_{tag}.csv")
    if tag=="m3_market_blend_base": print(t.columns.tolist())
    if len(t):
        cols=[c for c in ["feed","event_id","market_id","rank","label","week_key","days_known","decision_time_utc","p_model","mid","quote","limit","price","shares","cost_usd","fee_usd","won","pnl_usd","n_fills","fill_source","first_fill_utc"] if c in t.columns]
        print(t[cols].round(4).to_string(index=False))
    s = pd.read_csv(O+f"trade_summary_{tag}.csv")
    if len(s): print(s[["feed","segment","n_trades","n_weeks","n_wins","cost_usd","pnl_usd","pnl_per_dollar","p_value","pnl_per_share","mean_price","fee_usd"]].round(4).to_string(index=False))
    lm = pd.read_csv(O+f"later_mid_{tag}.csv"); print(lm.round(4).to_string(index=False))
c = pd.read_csv(O+"coverage_m3_market_blend_base.csv"); print(c.groupby(["feed","days_known"]).coherent.agg(["sum","count"]).T.to_string())
l = pd.read_csv("backtest/out/comparisons_log.csv"); print(len(l), l.holdout_run.sum()); print(l[l.holdout_run][["logged_at_utc","timing","model_name","feed","n_events","logloss_diff","n_trades","pnl_usd"]].to_string(index=False))
