from common import *
X = pd.read_parquet(HERE + "out_trades_recomputed.parquet")
X = X[X.model != "mid"]
key = ["model", "trigger", "threshold", "feed"]
X["is_5219996"] = X.market_id == 5219996
X["neg_edge_at_fill"] = X.p_model < X.price
X["tape"] = X.exec_source == "tape"
X["longshot_fb"] = (~X.tape) & (X.price < 0.05)
def agg(d):
    return pd.Series(dict(n=len(d), cost=d.cost_usd.sum(), pnl=d.pnl_usd.sum(),
        pnl_mkt5219996=d.loc[d.is_5219996, "pnl_usd"].sum(), pnl_ex_5219996=d.loc[~d.is_5219996, "pnl_usd"].sum(),
        n_tape=d.tape.sum(), pnl_tape=d.loc[d.tape, "pnl_usd"].sum(), pnl_fb=d.loc[~d.tape, "pnl_usd"].sum(),
        n_fb_lt5c=d.longshot_fb.sum(), cost_fb_lt5c=d.loc[d.longshot_fb, "cost_usd"].sum(), pnl_fb_lt5c=d.loc[d.longshot_fb, "pnl_usd"].sum(),
        n_negedge=d.neg_edge_at_fill.sum(), pnl_negedge=d.loc[d.neg_edge_at_fill, "pnl_usd"].sum(),
        pps=d.pnl_per_share.mean(), pps_ex=d.loc[~d.is_5219996, "pnl_per_share"].mean(),
        top_evt_pnl=d.groupby("event_id").pnl_usd.sum().max()))
A = X.groupby(key).apply(agg).round(2)
print(A.to_string())
A.to_csv(HERE + "out_concentration.csv")
# quote trigger fills priced far from the quote
q = X[(X.trigger == "quote")].copy()
q["quote"] = q.p_model - q.edge
q["slip"] = q.price - q.quote
print("\nquote-trigger tape fills: fill minus decision-time quote (per distinct position)")
qq = q[q.tape].drop_duplicates(["feed", "event_id", "market_id", "decision_time_utc"])
print(qq.slip.describe().round(4).to_string())
print(qq.sort_values("slip")[["model", "feed", "event_id", "market_id", "days_known", "decision_time_utc", "mid", "quote", "price", "p_model", "first_fill_delay", "cost_usd", "won", "pnl_usd"]].round(4).to_string())
# all distinct positions: tape fill vs mid at t
u = X[X.tape].drop_duplicates(["feed", "event_id", "market_id", "decision_time_utc"]).copy()
u["px_minus_mid"] = u.price - u.mid; u["first_minus_mid"] = u.first_fill_px - u.mid
print("\nDistinct tape-filled positions:", len(u), " VWAP-mid:", u.px_minus_mid.describe().round(4).to_dict())
print(" first-fill delay (min) quantiles:", (u.first_fill_delay / 60).quantile([.1, .25, .5, .75, .9]).round(1).to_dict())
print(" share with VWAP below mid at t:", (u.px_minus_mid < 0).mean().round(3), " n fills per window median:", u.nf.median(), " range max-min median:", (u.pmax - u.pmin).median())
print(" positions capped by capacity<100:", (u.r_cap < 100).mean().round(3), " median cap:", u.r_cap.median())
# participation sensitivity (tape rows only scale; fallback unchanged)
for part in (1.0, 0.5, 0.25, 0.10):
    cap = np.where(X.tape, part * X.r_cap, X.capacity_usd); cost = np.minimum(100, cap); sh = cost / X.price
    X[f"pnl_p{part}"] = sh * X.won - cost - sh * X.fee_per_share
print("\nparticipation sensitivity (sum pnl USD):")
print(X.groupby(key)[["pnl_p1.0", "pnl_p0.5", "pnl_p0.25", "pnl_p0.1"]].sum().round(1).query("threshold==0.05").to_string())
# unique-position view of winners: how many distinct winning positions make the dollars
for (m, trg, th, fd), d in X[(X.threshold == 0.05)].groupby(key):
    s = d.sort_values("pnl_usd", ascending=False)
    print(m, trg, fd, "total", round(d.pnl_usd.sum(), 1), "top1", round(s.pnl_usd.iloc[0], 1), "top2", round(s.pnl_usd.iloc[:2].sum(), 1), "top3", round(s.pnl_usd.iloc[:3].sum(), 1), "| rest", round(s.pnl_usd.iloc[3:].sum(), 1), "n", len(d))
