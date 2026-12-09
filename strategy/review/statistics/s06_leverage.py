import pandas as pd, numpy as np
ROOT = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
pd.set_option("display.width", 220, "display.max_columns", 60, "display.float_format", "{:.1f}".format)
tr = pd.read_parquet(ROOT + "/review/statistics/out/s02_all_trades.parquet")
d = tr[(tr.th == 0.05)]
print("top-2 P&L events vs the harness 'two largest events' (111963, 183450), threshold 0.05")
for (m, trig, feed), s in d.groupby(["model", "trig", "feed"]):
    e = s.groupby("event_id")["pnl_usd"].sum().sort_values(ascending=False)
    top = e.index[:2].tolist()
    ex_vol = s[~s.is_top2_by_taker_usd]
    ex_pnl = s[~s.event_id.isin(top)]
    print(f"{m:5s} {trig:5s} {feed:5s} total ${s.pnl_usd.sum():7.1f} | ex 2 largest-by-volume ${ex_vol.pnl_usd.sum():7.1f} "
          f"({100*ex_vol.pnl_per_share.mean():+.1f}c) | ex 2 largest contributors {top} ${ex_pnl.pnl_usd.sum():7.1f} "
          f"({100*ex_pnl.pnl_per_share.mean():+.1f}c, n={len(ex_pnl)}) | trades in vol-top2 events: {int(s.is_top2_by_taker_usd.sum())}")
print("\nshare of trades with cost < $30:", (d.cost_usd < 30).groupby([d.model, d.trig, d.feed]).mean().round(2).to_dict())
# m1's own saved summary: cells whose CI excludes zero
t = pd.read_csv(ROOT + "/models/m1_projection/out/trade_summary_all.csv")
print("\nm1 own trade_summary_all.csv columns:", list(t.columns)[:12])
sig = t[(t.pnl_per_share_lo > 0) | (t.pnl_per_share_hi < 0)]
print("m1 saved cells with CI excluding zero:", len(sig), "of", len(t), "| positive:", int((sig.pnl_per_share_lo > 0).sum()),
      "negative:", int((sig.pnl_per_share_hi < 0).sum()))
c = [x for x in t.columns if x in ("threshold", "trigger_on", "trigger", "th", "feed", "segment", "n_trades", "n_weeks", "n_wins",
                                   "pnl_per_share", "pnl_per_share_lo", "pnl_per_share_hi")]
print((sig[c].assign(pnl_per_share=sig.pnl_per_share * 100, pnl_per_share_lo=sig.pnl_per_share_lo * 100,
                     pnl_per_share_hi=sig.pnl_per_share_hi * 100)).to_string(index=False))
for f in ("models/m2_dynamics/out/trade_table.csv", "models/m3_market_blend/trade_summary_all_runs.csv"):
    t = pd.read_csv(ROOT + "/" + f)
    if "pnl_per_share_lo" in t.columns:
        sig = t[(t.pnl_per_share_lo > 0) | (t.pnl_per_share_hi < 0)]
        print(f, "cells", len(t), "CI excl zero", len(sig), "with n_weeks<=6:", int((sig.n_weeks <= 6).sum()),
              "all-win or all-loss:", int(((sig.n_wins == sig.n_trades) | (sig.n_wins == 0)).sum()))
