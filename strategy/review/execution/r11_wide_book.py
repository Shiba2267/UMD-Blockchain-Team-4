"""Scenario F: fallback half spread for mids 0.30-0.70 set to the live Spotify-Global book median (0.38) instead of 0.045;
scenario G: no fallback fills at all for mids 0.10-0.90 (contested prices need a tape fill). Harness evaluate(log=False)."""
import sys
from common import *
sys.path.insert(0, S)
from backtest.evaluate import evaluate, Rule
g0 = pd.read_parquet(S + "backtest/out/decision_grid.parquet")
def reprice(g, hs_new):
    g = g.copy(); mid = g.mid.to_numpy(float); fb = np.clip(mid + hs_new, 0.001, 0.999)
    g["quote_yes_buy"] = np.where(np.isnan(mid), g.quote_yes_buy, fb)
    nt = (g.exec_yes_buy_source == "no_tape_fill").to_numpy()
    g["exec_yes_buy"] = np.where(nt, fb, g.exec_yes_buy)
    g["fee_per_share_yes_buy"] = np.where(g.fee_flag.to_numpy(bool), 0.01, 0.0) * g.exec_yes_buy * (1 - g.exec_yes_buy)
    return g
hs0 = g0.half_spread_est.fillna(0).to_numpy(); mid = g0.mid.fillna(0.5).to_numpy()
gF = reprice(g0, np.where((mid >= 0.30) & (mid < 0.70), 0.38, hs0))
gG = g0.copy(); kill = (gG.exec_yes_buy_source == "no_tape_fill") & (gG.mid >= 0.10) & (gG.mid < 0.90)
gG.loc[kill, "exec_yes_buy"] = np.nan
preds = {"rank_rule": pd.read_parquet(S + "models/baseline_rank_rule/preds.parquet"), "m1": pd.read_parquet(S + "models/m1_projection/preds.parquet"),
         "m2": pd.read_parquet(S + "models/m2_dynamics/preds.parquet"), "m3": pd.read_parquet(S + "models/m3_market_blend/preds.parquet")}
rows = []
for sn, g in (("A baseline", g0), ("F mid 0.30-0.70 fallback hs 0.38", gF), ("G no fallback fill for mid 0.10-0.90", gG)):
    for nm, p in preds.items():
        r = evaluate(p, Rule(threshold=0.05, trigger_on="quote" if sn[0] == "F" else "exec"), model_name="review", grid=g, n_boot=2000, log=False)
        for x in r["trade_summary"].query("segment=='all'").itertuples():
            rows.append(dict(scenario=sn, model=nm, feed=x.feed, n=x.n_trades, n_tape=x.n_tape_fills, pps_c=100 * x.pnl_per_share, lo=100 * x.pnl_per_share_lo, hi=100 * x.pnl_per_share_hi,
                             cost=x.cost_usd, pnl_usd=x.pnl_usd, usd_lo=x.pnl_usd_lo, usd_hi=x.pnl_usd_hi))
print(pd.DataFrame(rows).round(1).sort_values(["model", "feed", "scenario"]).to_string(index=False))
X = pd.read_parquet(HERE + "out_trades_recomputed.parquet"); X = X[(X.model != "mid") & (X.threshold == 0.05) & (X.trigger == "exec")]
print(X.groupby(["model", "feed"]).cost_usd.agg(n="size", lt5=lambda s: (s < 5).sum(), lt25=lambda s: (s < 25).sum(), eq100=lambda s: (s >= 99.9).sum(), median="median").to_string())
