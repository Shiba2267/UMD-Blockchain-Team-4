"""Cost sensitivity through the harness's own evaluate(log=False) on a re-priced copy of the saved grid."""
import sys
from common import *
sys.path.insert(0, S)
from backtest.evaluate import evaluate, Rule
ev = events(); tp = tape(ev); p1 = prices1m(ev)
EDGES = [0.0, 0.02, 0.05, 0.10, 0.30, 0.70, 0.90, 0.98, 1.0000001]
g0 = pd.read_parquet(S + "backtest/out/decision_grid.parquet"); assert not g0.is_holdout.any()
# empirical taker cost (fill - mid one minute earlier), by mid bucket and fee regime, Sat..Thu, Yes-adding taker fills
tk = tp[tp.is_taker & (tp.ydir == 1)].copy(); tk["market_id"] = tk.market_id.astype("int64"); p1["market_id"] = p1.market_id.astype("int64")
tk["t_ref"] = tk.ts_utc - pd.Timedelta(seconds=61)
pp = p1.rename(columns={"ts_utc": "mid_ts", "yes_mid": "mid_before"})[["market_id", "mid_ts", "mid_before"]].sort_values("mid_ts")
tk = pd.merge_asof(tk.sort_values("t_ref"), pp, left_on="t_ref", right_on="mid_ts", by="market_id", direction="backward", tolerance=pd.Timedelta(minutes=10)).dropna(subset=["mid_before"])
fri = tk.event_id.map(ev.set_index("event_id").tracking_week_fri)
tk = tk[(tk.ts_utc >= fri + pd.Timedelta(days=1)) & (tk.ts_utc < fri + pd.Timedelta(days=7))].copy()
tk["regime"] = np.where(fri.loc[tk.index] >= pd.Timestamp("2026-04-10"), "post", "pre")
tk["bucket"] = np.clip(np.searchsorted(EDGES, tk.mid_before.values, side="right") - 1, 0, 7)
tk["eff"] = tk.py - tk.mid_before
emp = tk.groupby(["regime", "bucket"]).eff.median().unstack(0)
print("empirical median taker cost over mid (training tape):\n", emp.round(4).to_string())
def reprice(g, hs_new):
    g = g.copy()
    mid = g.mid.to_numpy(float)
    fb = np.clip(mid + hs_new, 0.001, 0.999)
    g["quote_yes_buy"] = np.where(np.isnan(mid), g.quote_yes_buy, fb)
    nt = (g.exec_yes_buy_source == "no_tape_fill").to_numpy()
    g["exec_yes_buy"] = np.where(nt, fb, g.exec_yes_buy)
    g["fee_per_share_yes_buy"] = np.where(g.fee_flag.to_numpy(bool), 0.01, 0.0) * g.exec_yes_buy * (1 - g.exec_yes_buy)
    return g
bk = np.clip(np.searchsorted(EDGES, g0.mid.fillna(0.5).to_numpy(), side="right") - 1, 0, 7)
hs0 = g0.half_spread_est.fillna(0).to_numpy()
hsB = np.where(bk == 0, 0.0077, hs0)                       # live-book median cost of walking the 2-cent depth the harness assumes
e = np.array([emp.loc[b, r] for b, r in zip(bk, g0.fee_regime)])
hsC = np.maximum(hsB, e)                                   # never cheaper than what takers actually paid at the median
scen = {"A baseline": g0, "B bucket<2c at mid+0.77c": reprice(g0, hsB), "C = B + max(fallback, empirical taker median)": reprice(g0, hsC),
        "E baseline ex market 5219996": g0[g0.market_id != 5219996]}
gD = g0.copy()
preds = {"rank_rule": pd.read_parquet(S + "models/baseline_rank_rule/preds.parquet"), "m1": pd.read_parquet(S + "models/m1_projection/preds.parquet"),
         "m2": pd.read_parquet(S + "models/m2_dynamics/preds.parquet"), "m3": pd.read_parquet(S + "models/m3_market_blend/preds.parquet")}
rows = []
for sn, g in scen.items():
    for nm, p in preds.items():
        pp_ = p[p.market_id.isin(g.market_id)]
        for trig in ("exec", "quote"):
            r = evaluate(pp_, Rule(threshold=0.05, trigger_on=trig), model_name="review", grid=g, n_boot=2000, log=False)
            for x in r["trade_summary"].query("segment=='all'").itertuples():
                rows.append(dict(scenario=sn, model=nm, trigger=trig, feed=x.feed, n=x.n_trades, n_tape=x.n_tape_fills, pps_c=100 * x.pnl_per_share, lo=100 * x.pnl_per_share_lo,
                                 hi=100 * x.pnl_per_share_hi, cost=x.cost_usd, pnl_usd=x.pnl_usd, usd_lo=x.pnl_usd_lo, usd_hi=x.pnl_usd_hi))
for part in (0.25,):
    for nm, p in preds.items():
        for trig in ("exec", "quote"):
            r = evaluate(p, Rule(threshold=0.05, trigger_on=trig, participation=part), model_name="review", grid=g0, n_boot=2000, log=False)
            for x in r["trade_summary"].query("segment=='all'").itertuples():
                rows.append(dict(scenario=f"D baseline, participation {part}", model=nm, trigger=trig, feed=x.feed, n=x.n_trades, n_tape=x.n_tape_fills, pps_c=100 * x.pnl_per_share,
                                 lo=100 * x.pnl_per_share_lo, hi=100 * x.pnl_per_share_hi, cost=x.cost_usd, pnl_usd=x.pnl_usd, usd_lo=x.pnl_usd_lo, usd_hi=x.pnl_usd_hi))
R = pd.DataFrame(rows); R.to_csv(HERE + "out_cost_sensitivity.csv", index=False)
print(R.round(1).sort_values(["model", "trigger", "feed", "scenario"]).to_string(index=False))
