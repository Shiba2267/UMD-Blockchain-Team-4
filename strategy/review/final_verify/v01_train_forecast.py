import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)
e = events(); m = markets()
tr = e[(~e.is_holdout) & (e.status == "resolved")]
print("train events", len(tr), tr["rank"].value_counts().to_dict(), "weeks", tr.tracking_week_thu.nunique())
print("fee_flag", tr.fee_flag.value_counts().to_dict(), "| tracking fri >= 2026-04-10:", (tr.tracking_week_fri >= "2026-04-10").sum())
print("other_won", (tr.other_won.astype(str) == "True").sum(), "late_chart", (tr.late_chart_flag.astype(str) == "True").sum())
print("contested median by fee_flag", tr.groupby("fee_flag").contested_taker_usd.agg(["size", "median"]).to_dict())
print("contested median by regime(post=fri>=04-10)", tr.groupby(tr.tracking_week_fri >= "2026-04-10").contested_taker_usd.agg(["size", "median"]).to_dict())
print("weeks with tracking fri>=2026-04-10:", tr[tr.tracking_week_fri >= "2026-04-10"].tracking_week_thu.nunique())
print("weeks with any fee-flag event:", tr[tr.fee_flag].tracking_week_thu.nunique())
top2 = tr.nlargest(2, "taker_usd").event_id.tolist(); print("top2", top2)
g = pd.read_parquet(S + "backtest/out/decision_grid.parquet")
print("grid rows", len(g), "events", g.event_id.nunique(), "coherent", int(g.coherent.sum()), "tradable", int(g.tradable.sum()))
won = m[["market_id", "won"]].copy(); won = won[won.won.notna()]; won["won"] = won.won.astype(str) == "True"
# sanity: exactly <=1 winner per event; events without a named winner = Other
wq = m[m.event_id.isin(tr.event_id)].assign(w=lambda d: d.won.astype(str) == "True").groupby("event_id").w.sum()
print("named winners per train event:", wq.value_counts().to_dict())
res = {}
for mod in ["baseline_rank_rule", "m1_projection", "m2_dynamics", "m3_market_blend", "baseline_mid"]:
    p = pd.read_parquet(S + f"models/{mod}/preds.parquet")[KEYS + ["p_model"]]
    x = g.merge(p, on=KEYS).merge(won, on="market_id")
    assert len(x) == len(g), (len(x), len(g))
    y = x.won.astype(float).to_numpy()
    x["llm"] = ll(x.p_model, y); x["llk"] = ll(x.mid, y); x["d"] = x.llm - x.llk
    x["wk"] = x.week_key; res[mod] = x
    xc = x[x.coherent]
    for name, d in [("both", xc), ("fast", xc[xc.feed == "fast"]), ("kworb", xc[xc.feed == "kworb"]),
                    ("both ex_top2", xc[~xc.event_id.isin(top2)]), ("both rank1", xc[xc["rank"] == 1]), ("both rank2", xc[xc["rank"] == 2]),
                    ("both ex_wk_1008", xc[xc.week_key != "2026-10-08"]), ("both all_priced", x)]:
        c = cluster_ratio(d, "d")
        # alternative: equal-weight week-mean t interval
        wm = d.groupby("week_key").d.mean(); alt = stats.ttest_1samp(wm, 0)
        ci = alt.confidence_interval()
        print(f"{mod:20s} {name:16s} n={len(d):5d} wk={c['n_weeks']} ll_mid={d.llk.mean():.4f} diff={c['est']:+.4f} ({c['lo']:+.4f},{c['hi']:+.4f}) p={c['p']:.4f} better={c['n_neg']}/{c['n_weeks']} | wk-mean {wm.mean():+.4f} ({ci.low:+.4f},{ci.high:+.4f})")
    # weekly contributions
    wk = xc.groupby("week_key").d.sum() / len(xc)
    print("   top weekly contributions:", wk.reindex(wk.abs().sort_values(ascending=False).index).head(3).round(5).to_dict())
    hol = xc[xc.week_key == "2025-12-11"]; print("   week 2025-12-11 contribution", round(hol.d.sum() / len(xc), 5))
# m3: exact sign-flip distribution check w/ wilcoxon and binomial for 41/48
from scipy.stats import binomtest, wilcoxon
xc = res["m3_market_blend"]; xc = xc[xc.coherent]
a = xc.groupby("week_key").d.sum()
print("m3 weekly sums: neg", (a < 0).sum(), "pos", (a > 0).sum(), "zero", (a == 0).sum(), "sign test p", binomtest(int((a < 0).sum()), int((a != 0).sum())).pvalue, "wilcoxon p", wilcoxon(a).pvalue)
print("m3 fast weekly: ", {f: (lambda s: (int((s < 0).sum()), len(s)))(xc[xc.feed == f].groupby("week_key").d.sum()) for f in ["fast", "kworb"]})
# m3 preds carry mid: check equals grid mid
p3 = pd.read_parquet(S + "models/m3_market_blend/preds.parquet")
j = g.merge(p3, on=KEYS, suffixes=("", "_p")); print("m3 preds mid==grid mid:", np.allclose(j.mid, j.mid_p), "coherent eq:", (j.coherent == j.coherent_p).all())
print("m3 |p-mid| on coherent rows: mean", (j[j.coherent].p_model - j[j.coherent].mid).abs().mean(), "max", (j[j.coherent].p_model - j[j.coherent].mid).abs().max())
# coverage table (fig 1)
cov = g.groupby(["event_id", "feed", "days_known"]).coherent.first().reset_index().groupby(["feed", "days_known"]).coherent.agg(["sum", "size"])
cov["share_of_64"] = cov["sum"] / 64; print(cov.T.to_string())
print(pd.read_csv(S + "report/tables/t02_coherent_coverage.csv").to_string())
import pickle; pickle.dump(res, open(S + "review/final_verify/_train_x.pkl", "wb"))
