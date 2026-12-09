import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60)
e = events(); m = markets(); hold = set(e[e.is_holdout].event_id)
won = m[["market_id", "won"]].copy(); won = won[won.won.notna()]; won["won"] = won.won.astype(str) == "True"
t = tape(); tp = Tape(t[~t.event_id.isin(hold)])
# yes-side window counts for the fallback rule
def n_window(mk, t0, t1):
    rec = tp.by.get(int(mk))
    if rec is None: return 0
    ts = rec[0]; return int(np.searchsorted(ts, pd.Timestamp(t1).value, "left") - np.searchsorted(ts, pd.Timestamp(t0).value, "left"))
def sim_fallback(x, thr=0.05):
    x = x[x.coherent & x.mid.notna()].sort_values(["feed", "event_id", "market_id", "decision_time_utc"]); out = []
    for (feed, eid, mk), g in x.groupby(["feed", "event_id", "market_id"], sort=False):
        for r in g.itertuples(index=False):
            limit = r.p_model - thr; q = r.quote_yes_buy
            if not limit > 0 or pd.isna(q) or not q < limit: continue
            coef = 0.01 if r.fee_flag else 0.0
            f = tp.walk(mk, r.decision_time_utc, r.window_end_utc, limit, fee_coef=coef)
            if f is not None:
                cost, sh, fee, src = f["cost_usd"], f["shares"], f["fee_usd"], "tape"
            elif n_window(mk, r.decision_time_utc, r.window_end_utc) == 0 and r.mid >= 0.05 and r.n_taker_buy_prior24h > 0 and r.n_taker_sell_prior24h > 0 and 0 < q < 1:
                cap = min(25.0, r.book_depth_est_yes_buy_usd) if not pd.isna(r.book_depth_est_yes_buy_usd) else 25.0
                cost = min(100.0, cap)
                if not cost > 0: continue
                sh = cost / q; fee = sh * coef * q * (1 - q); src = "fallback"
            else: continue
            out.append(dict(feed=feed, event_id=eid, market_id=mk, label=r.label, week_key=r.week_key, days_known=r.days_known, src=src, cost_usd=cost, won=bool(r.won), pnl_usd=sh * float(r.won) - cost - fee))
            break
    return pd.DataFrame(out)
X = {}
for mod in ["m1_projection", "m2_dynamics", "m3_market_blend"]:
    for tim in ["base", "d30", "d60", "late"]:
        g = pd.read_parquet(S + "backtest/out/decision_grid" + ("" if tim == "base" else "_" + tim) + ".parquet")
        p = pd.read_parquet(S + f"models/{mod}/preds_variants/preds_{tim}_keep.parquet")
        x = g.merge(p[KEYS + ["p_model"]], on=KEYS).merge(won, on="market_id"); X[(mod, tim)] = x
        y = x.won.astype(float).to_numpy(); x["d"] = ll(x.p_model, y) - ll(x.mid, y)
        xc = x[x.coherent]
        line = f"{mod:16s} {tim:5s} rows={len(x)} coh={len(xc)}"
        for feed in ["both", "fast", "kworb"]:
            d = xc if feed == "both" else xc[xc.feed == feed]; c = cluster_ratio(d, "d")
            line += f" | {feed} {c['est']:+.4f} ({c['lo']:+.4f},{c['hi']:+.4f})"
        T = simulate(x, tp)
        for feed in ["fast", "kworb"]:
            d = T[T.feed == feed] if len(T) else T
            line += f" | {feed} n={len(d)} pnl={d.pnl_usd.sum() if len(d) else 0:+.0f} on {d.cost_usd.sum() if len(d) else 0:.0f}"
        print(line)
        if tim == "base":
            pb = pd.read_parquet(S + f"models/{mod}/preds.parquet"); jj = pb.merge(p, on=KEYS, suffixes=("", "_v"))
            print("   preds.parquet == preds_base_keep:", len(jj) == len(pb) and np.allclose(jj.p_model, jj.p_model_v))
            # later mid (training)
            f = xc[xc.feed == "fast"]; k = x[x.feed == "kworb"][["event_id", "market_id", "days_known", "mid", "coherent", "decision_time_utc"]].rename(columns={"mid": "mid_l", "coherent": "coh_l", "decision_time_utc": "t_l"})
            mm = f.merge(k, on=["event_id", "market_id", "days_known"]); mm = mm[mm.coh_l & (mm.days_known >= 1) & mm.mid_l.notna()].copy()
            yy = mm.won.astype(float).to_numpy(); mm["a"] = ll(mm.p_model, yy) - ll(mm.mid_l, yy); mm["b"] = ll(mm.mid, yy) - ll(mm.mid_l, yy)
            ca, cb = cluster_ratio(mm, "a"), cluster_ratio(mm, "b")
            print(f"   later mid n={len(mm)} model-later {ca['est']:+.4f} ({ca['lo']:+.4f},{ca['hi']:+.4f}) mid-later {cb['est']:+.4f} ({cb['lo']:+.4f},{cb['hi']:+.4f}) hrs {((mm.t_l-mm.decision_time_utc).dt.total_seconds()/3600).median()}")
    # masked
    g = pd.read_parquet(S + "backtest/out/decision_grid.parquet"); p = pd.read_parquet(S + f"models/{mod}/preds_variants/preds_base_mask.parquet")
    x = g.merge(p[KEYS + ["p_model"]], on=KEYS).merge(won, on="market_id"); y = x.won.astype(float).to_numpy(); x["d"] = ll(x.p_model, y) - ll(x.mid, y)
    c = cluster_ratio(x[x.coherent], "d"); print(f"   masked-cells pooled diff {c['est']:+.4f} ({c['lo']:+.4f},{c['hi']:+.4f})")
# m3 fast d60 with fallback
T = sim_fallback(X[("m3_market_blend", "d60")]); d = T[T.feed == "fast"]
tot = cluster_ratio(d, "pnl_usd", kind="sum"); roi = cluster_ratio(d, "pnl_usd", "cost_usd")
print(f"m3 fast d60 fallback: n={len(d)} (fallback {int((d.src=='fallback').sum())}) weeks={d.week_key.nunique()} pnl={d.pnl_usd.sum():+.2f} on {d.cost_usd.sum():.2f} $CI ({tot['lo']:+.0f},{tot['hi']:+.0f}) per$ {roi['est']:+.2f} ({roi['lo']:+.2f},{roi['hi']:+.2f}) p={roi['p']:.5f}")
print(d.sort_values("pnl_usd").tail(4)[["label", "week_key", "src", "cost_usd", "pnl_usd"]].to_string())
# Holm in harness files for m3 forecast secondary cells
pm = pd.read_csv(S + "models/m3_market_blend/results/prob_metrics_all.csv"); print(pm.columns.tolist())
ec = pd.read_csv(S + "models/m3_market_blend/results/evaluate_calls.csv"); print(ec.to_string())
