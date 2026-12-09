import pandas as pd
ROOT = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/statistics/out/"
pd.set_option("display.width", 200, "display.max_columns", 60, "display.float_format", "{:.1f}".format)
r = pd.read_csv(ROOT + "s02_trades.csv")
r["boot_p"] = (r["boot_p"] * 1000).round(0)
r["sf_p"] = (r["signflip_p"] * 1000).round(0)
c = ["model", "trig", "th", "feed", "seg", "n", "n_events", "n_weeks", "wins", "pps_c", "lo_c", "hi_c", "t_lo_c", "t_hi_c",
     "boot_p", "sf_p", "usd", "cost", "usd_top2_events", "usd_rest", "pps_c_drop_best2_events", "pps_c_drop_best4_events",
     "n_longshot_lt10c"]
ren = {"usd_top2_events": "usd_top2", "pps_c_drop_best2_events": "drop2", "pps_c_drop_best4_events": "drop4",
       "n_longshot_lt10c": "n_lt10c", "n_events": "n_ev", "n_weeks": "n_wk"}
r["th"] = r["th"] * 100
print("p-values are x1000")
print(r[r.seg == "all"][c].rename(columns=ren).to_string(index=False))
print()
print(r[(r.th == 5) & r.seg.isin(["ex_top2", "ex_holiday", "ex_top2_holiday", "tape"])][c].rename(columns=ren).to_string(index=False))
sig = r[(r.lo_c > 0) | (r.hi_c < 0)]
print("\nCI excludes zero:")
print(sig[c].rename(columns=ren).to_string(index=False))
print("cells", len(r), "sig", len(sig), "t also sig", int(((sig.t_lo_c > 0) | (sig.t_hi_c < 0)).sum()),
      "positive sig", int((sig.lo_c > 0).sum()))
pos = r[r.pps_c > 0]
print("min boot_p x1000 among positive cells", pos.boot_p.min(), "min signflip", pos.sf_p.min(), "bonferroni x1000", 50 / len(r))
print("cells by seg type: pooled", int((r.seg == "all").sum()))
