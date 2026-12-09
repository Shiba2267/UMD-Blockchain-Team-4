import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60)
for mod in ["m1_projection", "m2_dynamics", "m3_market_blend", "baseline_rank_rule"]:
    pm = pd.read_csv(S + f"models/{mod}/results/prob_metrics_all.csv")
    b = pm[(pm.timing == "base") & (pm.policy == "keep") & (pm.variant.isna() if "variant" in pm else True)]
    print("\n==", mod, "prob rows", len(pm), "base/keep", len(b), " combos:", pm.groupby(["timing", "policy"] + (["variant"] if "variant" in pm else []), dropna=False).size().to_dict())
    excl = b[(b.logloss_diff_lo > 0) | (b.logloss_diff_hi < 0)]
    print(" base cells with interval:", b.logloss_diff_lo.notna().sum(), " excluding zero:", len(excl), " of which model better:", (excl.logloss_diff < 0).sum(), " p_holm<0.05:", (b.p_holm < 0.05).sum(), " min p_value:", b.p_value.min())
    print(b[(b.p_holm < 0.05)][["feed", "rows", "segment", "slice", "n_rows", "n_weeks", "logloss_diff", "logloss_diff_lo", "logloss_diff_hi", "p_value", "p_holm", "n_weeks_model_better"]].round(4).to_string())
    if mod == "m3_market_blend":
        print(b[(b.rows == "coherent") & (b.feed == "both")][["feed", "rows", "segment", "slice", "n_rows", "n_weeks", "logloss_diff", "logloss_diff_lo", "logloss_diff_hi", "p_value", "p_holm", "n_weeks_model_better"]].round(4).to_string())
        print("number of non-primary cells with p in base call:", b.p_value.notna().sum() - 1)
p = pd.read_csv(S + "backtest/out/train_scoreboard_pooled.csv"); print(p.columns.tolist()); print(len(p), p.model.value_counts().to_dict())
q = p[p.model.isin(["m1_projection", "m2_dynamics", "m3_market_blend", "baseline_rank_rule"]) & (p.n_trades > 0)]
print("cells with trades", len(q), "with per$ interval", q.pnl_per_dollar_lo.notna().sum(), "with $ interval", q.pnl_usd_lo.notna().sum())
ex = q[(q.pnl_per_dollar_lo > 0) | (q.pnl_per_dollar_hi < 0)]; print("per$ excl zero:", len(ex), ex.feed.value_counts().to_dict(), "positive:", (ex.pnl_per_dollar > 0).sum())
exd = q[(q.pnl_usd_lo > 0) | (q.pnl_usd_hi < 0)]; print("$ excl zero:", len(exd), exd.feed.value_counts().to_dict())
print("is_primary among those with interval:", q[q.pnl_per_dollar_lo.notna()].is_primary.sum())
print("p_holm<0.05:", (q.p_holm < 0.05).sum()); print(q[q.p_holm < 0.06][["model", "feed", "timing", "policy", "rule_name", "threshold", "n_trades", "n_weeks", "cost_usd", "pnl_usd", "pnl_usd_lo", "pnl_usd_hi", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "p_value", "p_holm"]].round(4).to_string())
print(q[(q.model == "m1_projection") & (q.feed == "fast") & (q.timing == "base") & (q.rule_name == "primary") & (q.threshold == 0.05) & (q.policy == "keep")][["pnl_usd", "pnl_usd_lo", "pnl_usd_hi", "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "p_value", "p_holm"]].to_string())
print(ex.groupby(["model", "feed", "timing"]).size().to_string())
c = pd.read_csv(S + "backtest/out/comparisons_log.csv")
print(c.groupby(["harness_version", "holdout_run"]).agg(rows=("feed", "size"), first=("logged_at_utc", "min"), last=("logged_at_utc", "max")).to_string())
v2 = c[(c.harness_version == "v2") & (~c.holdout_run)]; print("v2 train calls:", len(v2) / 2, "intervals sum (per call counted once):", v2.drop_duplicates(["logged_at_utc", "model_name", "rule", "timing", "notes"]).n_intervals.sum(), v2.groupby(v2.index // 2).n_intervals.first().sum())
h = c[c.holdout_run]; print(h[["comparisons_tried", "logged_at_utc", "timing", "model_name", "feed", "n_pred_rows", "n_scored_rows", "n_events", "logloss_diff", "n_trades", "pnl_usd", "notes"]].to_string()); print(h.rule.unique())
print("rows logged after first holdout row that are not holdout:", ((c.logged_at_utc > h.logged_at_utc.min()) & ~c.holdout_run).sum(), " last train row:", c[~c.holdout_run].logged_at_utc.max())
print("models scored in v2 train:", v2.model_name.value_counts().to_dict())
