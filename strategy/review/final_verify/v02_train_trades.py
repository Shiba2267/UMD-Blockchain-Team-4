import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
import pickle
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60)
res = pickle.load(open(S + "review/final_verify/_train_x.pkl", "rb"))
e = events(); hold_ids = set(e[e.is_holdout].event_id)
t = tape(); t = t[~t.event_id.isin(hold_ids)]
print("train taker notional (all spotify_global incl holdout computed separately below)")
tp = Tape(t); print("dir mismatches vs file yes_dir:", tp.dir_mismatch, "price mismatches:", tp.px_mismatch)
# window_end check: min(t+60m, resolution)
g = res["m1_projection"]; ev = e.set_index("event_id").resolution_time_utc
we = np.minimum((g.decision_time_utc + pd.Timedelta("60min")).values, g.event_id.map(ev).values)
print("window_end matches min(t+60m, resolution):", (pd.Series(we) == g.window_end_utc.reset_index(drop=True)).mean())
print("quote = mid+half_spread:", np.allclose(g.quote_yes_buy, g.mid + g.half_spread_est))
print("half_spread_est range for mid in [0.05,0.70):", g[(g.mid >= 0.05) & (g.mid < 0.70)].half_spread_est.agg(["min", "max"]).to_dict())
print("half_spread post-fee:", g[(g.mid >= 0.05) & (g.mid < 0.70) & g.fee_flag].half_spread_est.unique(), "pre:", g[(g.mid >= 0.05) & (g.mid < 0.70) & ~g.fee_flag].half_spread_est.unique())
allT = {}
for mod in ["baseline_mid", "baseline_rank_rule", "m1_projection", "m2_dynamics", "m3_market_blend"]:
    x = res[mod]
    T = simulate(x, tp); allT[mod] = T
    if not len(T): print(mod, "0 trades"); continue
    T["post"] = T.week_key >= pd.Timestamp("2026-04-16")   # tracking Fri >= 04-10 <=> Thu >= 04-16
    for feed in ["kworb", "fast"]:
        d = T[T.feed == feed]
        if not len(d): print(mod, feed, "0 trades"); continue
        tot = cluster_ratio(d, "pnl_usd", kind="sum"); roi = cluster_ratio(d, "pnl_usd", "cost_usd")
        big = d.groupby("market_id").pnl_usd.sum().abs().idxmax(); dx = d[d.market_id != big]
        print(f"{mod:20s} {feed:5s} n={len(d):2d} wk={d.week_key.nunique():2d} won={int(d.won.sum()):2d} stake=${d.cost_usd.sum():7.2f} pnl=${d.pnl_usd.sum():+8.2f} "
              f"$CI=({tot['lo']:+.0f},{tot['hi']:+.0f}) per$={roi['est']:+.2f} ({roi['lo']:+.2f},{roi['hi']:+.2f}) p={roi['p']:.3f} med_stake=${d.cost_usd.median():.2f} fee=${d.fee_usd.sum():.2f} "
              f"| ex largest mkt {big} ({d[d.market_id==big].label.iloc[0][:25]}, pnl {d[d.market_id==big].pnl_usd.sum():+.2f}): n={len(dx)} pnl=${dx.pnl_usd.sum():+.2f} on ${dx.cost_usd.sum():.2f}"
              f" | post-fee: n={int(d.post.sum())} won={int(d[d.post].won.sum())} pnl={d[d.post].pnl_usd.sum():+.2f} on {d[d.post].cost_usd.sum():.2f}")
    # compare with harness trades (primary rule, base timing)
    T.to_csv(S + f"review/final_verify/out_train_trades_{mod}.csv", index=False)
# post-fee kworb of three models
k = pd.concat([allT[m][(allT[m].feed == "kworb") & allT[m].post].assign(model=m) for m in ["m1_projection", "m2_dynamics", "m3_market_blend"]])
print("post-fee kworb 3 models: n", len(k), "won", int(k.won.sum()), "pnl", round(k.pnl_usd.sum(), 2), "stake", round(k.cost_usd.sum(), 2), "weeks", k.week_key.nunique())
print(k[["model", "event_id", "label", "week_key", "days_known", "p_model", "mid", "price", "cost_usd", "won", "pnl_usd"]].round(3).to_string())
for m in ["m1_projection", "m2_dynamics", "m3_market_blend", "baseline_rank_rule"]:
    print("\n", m); print(allT[m][["feed", "event_id", "market_id", "label", "week_key", "days_known", "decision_time_utc", "p_model", "mid", "price", "cost_usd", "fee_usd", "won", "pnl_usd"]].round(3).to_string())
# compare to report table t08
t8 = pd.read_csv(S + "report/tables/t08_train_positions_primary_rule.csv"); print(t8.columns.tolist())
for m in ["m1_projection", "m2_dynamics", "m3_market_blend", "baseline_rank_rule"]:
    a = allT[m][["feed", "market_id", "days_known", "cost_usd", "pnl_usd"]]; b = t8[t8.model == m][["feed", "market_id", "days_known", "cost_usd", "pnl_usd"]]
    j = a.merge(b, on=["feed", "market_id", "days_known"], how="outer", suffixes=("_me", "_rep"), indicator=True)
    print(m, "positions me", len(a), "report", len(b), "merge", j._merge.value_counts().to_dict(), "max |cost diff|", (j.cost_usd_me - j.cost_usd_rep).abs().max(), "max |pnl diff|", (j.pnl_usd_me - j.pnl_usd_rep).abs().max())
