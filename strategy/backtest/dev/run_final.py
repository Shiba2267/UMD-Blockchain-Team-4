import sys; sys.path.insert(0, '.')
import pandas as pd
from backtest import grid, data
import backtest.baselines as b
g = grid.build_grid(); print('grid', len(g), g.event_id.nunique(), g.week_key.nunique())
r = b.run_all()
with pd.option_context("display.width", 280, "display.max_columns", 40, "display.float_format", "{:.4f}".format):
    for k in ("mid","mid_quote","rank_rule","rank_rule_quote","rank_rule_mask_approx"):
        ts = r[k]["trade_summary"]; print("==", k, r[k]["meta"]["comparisons_tried"], r[k]["meta"]["warnings"])
        if "pnl_per_share" in ts.columns:
            print(ts[ts.segment.isin(["all","ex_top2_events","pre_2026-04-10","post_2026-04-10","tape_fills_only","rank=1","rank=2"])][["feed","segment","n_trades","n_events","n_weeks","n_wins","n_tape_fills","mean_price","pnl_per_share","pnl_per_share_lo","pnl_per_share_hi","cost_usd","fee_usd","pnl_usd","pnl_usd_lo","pnl_usd_hi","pnl_per_dollar","pnl_per_dollar_lo","pnl_per_dollar_hi"]].to_string(index=False))
    pm = r["rank_rule_mask_approx"]["prob_metrics"]
    print(pm[(pm.slice=="pooled")&(pm.segment=="all")][["feed","rows","n_rows","n_weeks","logloss_model","logloss_mid","logloss_diff","logloss_diff_lo","logloss_diff_hi"]].to_string(index=False))
    a = b.rank_rule_preds(g); m = b.rank_rule_preds(g, approx_policy="mask")
    print("rank rule rows", len(a), "rows whose p changes when approx masked", int((abs(a.p_model.values-m.p_model.values)>1e-9).sum()), "events", a[abs(a.p_model.values-m.p_model.values)>1e-9].event_id.nunique())
    print(r["audit_table"][['days_known','lag','n','won','mean_price','edge_c','ci_lo_c','ci_hi_c','audit_n','audit_edge_c','edge_diff_c']].to_string(index=False))
    print(grid.coverage(g)[["rank","feed","days_known","n_events_listed","n_coherent","n_events_total","share_coherent","n_with_tape_buy"]].to_string(index=False))
    print(g.groupby("exec_yes_buy_source").size().to_dict(), g.groupby("exec_no_buy_source").size().to_dict(), "coherent rows", int(g.coherent.sum()), "tradable", int(g.tradable.sum()))
    gt=g[g.exec_yes_buy_source=="tape"]; print("tape yes-buy rows: median cap usd", gt.cap_yes_buy_usd.median(), "p75", gt.cap_yes_buy_usd.quantile(.75), "by regime", gt.groupby("fee_regime").cap_yes_buy_usd.median().to_dict())
