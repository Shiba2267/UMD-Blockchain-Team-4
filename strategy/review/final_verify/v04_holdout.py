import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60)
e = events(); m = markets()
ho = e[e.is_holdout]; print(ho[["event_id", "rank", "title_date", "status", "tracking_week_thu", "resolution_time_utc", "fee_flag", "other_won", "late_chart_flag", "winner_label", "contested_taker_usd", "taker_usd"]].to_string())
hr = ho[ho.status == "resolved"]
# independent truth: weekly chart
wk = pd.read_parquet(S + "data_ext/spotify/weekly_top200_global.parquet"); print(wk.columns.tolist())
wcol = [c for c in wk.columns if "week" in c.lower() or "date" in c.lower()]; print(wcol)
try:
    dcol = "week_end" if "week_end" in wk.columns else wcol[0]
    w2 = wk[pd.to_datetime(wk[dcol]) >= "2026-11-19"]
    rc = "rank" if "rank" in wk.columns else [c for c in wk.columns if "rank" in c.lower() or "pos" in c.lower()][0]
    print(w2[w2[rc] <= 3].sort_values([dcol, rc]).iloc[:, :8].to_string())
except Exception as ex: print("weekly truth print failed", ex)
won = m[["market_id", "won"]].copy(); won = won[won.won.notna()]; won["won"] = won.won.astype(str) == "True"
t = tape(); th = t[t.event_id.isin(set(hr.event_id))]; tp = Tape(th)
rows = []
for tag, gp in [("m3_market_blend_base", "decision_grid_HOLDOUT"), ("m3_market_blend_late", "decision_grid_HOLDOUT_late"), ("m1_projection_base", "decision_grid_HOLDOUT"), ("m2_dynamics_base", "decision_grid_HOLDOUT"), ("baseline_mid_base", "decision_grid_HOLDOUT")]:
    g = pd.read_parquet(S + f"backtest/out/{gp}.parquet")
    p = pd.read_parquet(S + f"report/holdout/preds_{tag}.parquet")
    if "n_train_events" in p.columns: print(tag, "n_train_events unique:", p.n_train_events.unique())
    x = g.merge(p[KEYS + ["p_model"]], on=KEYS).merge(won, on="market_id")
    x = x[x.tradable & x.mid.notna()]
    y = x.won.astype(float).to_numpy(); x["llm"] = ll(x.p_model, y); x["llk"] = ll(x.mid, y); x["d"] = x.llm - x.llk
    xc = x[x.coherent]
    print(f"\n== {tag}: rows {len(x)} events {x.event_id.nunique()} coherent {len(xc)} (fast {int((xc.feed=='fast').sum())}, kworb {int((xc.feed=='kworb').sum())})")
    for name, d in [("both", xc), ("fast", xc[xc.feed == "fast"]), ("kworb", xc[xc.feed == "kworb"]), ("all_priced both", x)]:
        a = d.groupby("week_key").d.sum()
        print(f"  {name:16s} n={len(d)} model={d.llm.mean():.4f} mid={d.llk.mean():.4f} D={d.d.mean():+.4f} weeks_better={(a<0).sum()}/{len(a)} signflip p={signflip(a):.3f} brier m={((d.p_model-d.won)**2).mean():.4f} mid={((d.mid-d.won)**2).mean():.4f}")
    print("  by week pooled:", xc.groupby("week_key").d.mean().round(4).to_dict())
    print("  by week fast:", xc[xc.feed == "fast"].groupby("week_key").d.mean().round(4).to_dict(), " kworb:", xc[xc.feed == "kworb"].groupby("week_key").d.mean().round(4).to_dict())
    print("  by event pooled:", xc.groupby(["week_key", "rank"]).d.mean().round(4).to_dict())
    print("  by event x feed: n negative of", xc.groupby(["event_id", "feed"]).d.mean().lt(0).sum(), "/", xc.groupby(["event_id", "feed"]).ngroups)
    cov = x.groupby(["feed", "days_known", "event_id"]).coherent.first().groupby(["feed", "days_known"]).sum(); print("  coherent events by dk:", cov.to_dict())
    # later mid
    f = xc[xc.feed == "fast"]; k = x[x.feed == "kworb"][["event_id", "market_id", "days_known", "mid", "coherent", "decision_time_utc"]].rename(columns={"mid": "mid_l", "coherent": "coh_l", "decision_time_utc": "t_l"})
    mm = f.merge(k, on=["event_id", "market_id", "days_known"]); mm = mm[mm.coh_l & (mm.days_known >= 1)]
    yy = mm.won.astype(float).to_numpy()
    print(f"  later mid: n={len(mm)} model-later={np.mean(ll(mm.p_model,yy)-ll(mm.mid_l,yy)):+.4f} mid-later={np.mean(ll(mm.mid,yy)-ll(mm.mid_l,yy)):+.4f} hours={((mm.t_l-mm.decision_time_utc).dt.total_seconds()/3600).median()}")
    T = simulate(x, tp)
    if len(T):
        for feed, d in T.groupby("feed"):
            print(f"  TRADES {feed}: n={len(d)} won={int(d.won.sum())} stake={d.cost_usd.sum():.2f} pnl={d.pnl_usd.sum():+.2f} fee={d.fee_usd.sum():.3f} weeks={d.week_key.nunique()}")
        print(T[["feed", "event_id", "label", "week_key", "days_known", "decision_time_utc", "p_model", "mid", "price", "cost_usd", "fee_usd", "won", "pnl_usd"]].to_string())
        T.to_csv(S + f"review/final_verify/out_holdout_trades_{tag}.csv", index=False)
    else: print("  TRADES: none")
    # compare with saved harness trades
    ht = pd.read_csv(S + f"report/holdout/trades_{tag}.csv")
    print("  harness trades file rows:", len(ht), "pnl", round(ht.pnl_usd.sum(), 2) if len(ht) else 0)
# m3 base vs late: events x feeds x timings all negative?
