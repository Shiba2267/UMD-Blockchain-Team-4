"""Re-simulate trades with the harness simulator (no logging) and redo the inference independently."""
import sys
import numpy as np
import pandas as pd

ROOT = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
from backtest import data, grid  # noqa: E402
from backtest.evaluate import _simulate, Rule  # noqa: E402

OUT = ROOT + "/review/statistics/out/"
KEYS = ["event_id", "market_id", "feed", "days_known"]
pd.set_option("display.width", 280, "display.max_columns", 60, "display.float_format", "{:.3f}".format)
g = grid.load_grid()
out = data.load_outcomes()[["market_id", "won", "other_won", "late_chart_flag"]]
HOL = [pd.Timestamp(d) for d in ("2025-12-04", "2025-12-11", "2025-12-18", "2025-12-25", "2026-01-01")]
MODELS = {"mid": "baseline_mid", "rank": "baseline_rank_rule", "m1": "m1_projection", "m2": "m2_dynamics",
          "m3": "m3_market_blend"}


def boot_mean(d, col, n=10000, seed=3):
    w = d.groupby("week_key")[col].agg(["sum", "size"])
    a, b = w["sum"].to_numpy(float), w["size"].to_numpy(float)
    W = len(a)
    if W < 2:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, W, size=(n, W))
    s = a[idx].sum(1) / b[idx].sum(1)
    lo, hi = np.percentile(s, [2.5, 97.5])
    return lo, hi, 2 * min((s <= 0).mean(), (s >= 0).mean())


def signflip(d, col, n=20000, seed=4):
    a = d.groupby("week_key")[col].sum().to_numpy(float)
    rng = np.random.default_rng(seed)
    s = rng.choice([-1.0, 1.0], size=(n, len(a)))
    return float((np.abs((s * a).sum(1)) >= abs(a.sum()) - 1e-12).mean())


def t_ci(d, col):
    """week-cluster t interval on the mean of week means weighted: use cluster-robust (CR1-like) for a mean."""
    w = d.groupby("week_key")[col].agg(["sum", "size"])
    N, W = w["size"].sum(), len(w)
    if W < 2:
        return np.nan, np.nan
    m = w["sum"].sum() / N
    r = w["sum"] - m * w["size"]
    se = np.sqrt(W / (W - 1) * (r ** 2).sum()) / N
    from scipy import stats
    tq = stats.t.ppf(0.975, W - 1)
    return m - tq * se, m + tq * se


rows, alltr = [], []
for tag, name in MODELS.items():
    p = pd.read_parquet(f"{ROOT}/models/{name}/preds.parquet")[KEYS + ["p_model"]]
    x = g.merge(p, on=KEYS, how="inner").merge(out, on="market_id", how="inner")
    for trig in ("exec", "quote"):
        for th in (0.03, 0.05, 0.08, 0.12):
            if tag in ("mid", "rank") and th != 0.05:
                continue
            t = _simulate(x, Rule(threshold=th, trigger_on=trig))
            if t.empty:
                continue
            t["model"], t["trig"], t["th"] = tag, trig, th
            t["is_hol"] = t["week_key"].isin(HOL)
            alltr.append(t)
            for feed, d in t.groupby("feed"):
                segs = {"all": d, "ex_top2": d[~d.is_top2_by_taker_usd], "ex_holiday": d[~d.is_hol],
                        "ex_top2_holiday": d[~d.is_top2_by_taker_usd & ~d.is_hol], "tape": d[d.exec_source == "tape"],
                        "rank1": d[d["rank"] == 1], "rank2": d[d["rank"] == 2]}
                for k in sorted(d.days_known.unique()):
                    segs[f"dk{k}"] = d[d.days_known == k]
                for seg, s in segs.items():
                    if s.empty:
                        continue
                    lo, hi, pb = boot_mean(s, "pnl_per_share")
                    tl, tu = t_ci(s, "pnl_per_share")
                    ev_p = s.groupby("event_id")["pnl_usd"].sum().sort_values(ascending=False)
                    ev_s = s.groupby("event_id")["pnl_per_share"].sum().sort_values(ascending=False)
                    n = len(s)
                    rows.append({"model": tag, "trig": trig, "th": th, "feed": feed, "seg": seg, "n": n,
                                 "n_events": s.event_id.nunique(), "n_weeks": s.week_key.nunique(),
                                 "wins": int(s.win_side.sum()), "mean_price": s.price.mean(),
                                 "pps_c": 100 * s.pnl_per_share.mean(), "lo_c": 100 * lo, "hi_c": 100 * hi,
                                 "t_lo_c": 100 * tl, "t_hi_c": 100 * tu, "boot_p": pb,
                                 "signflip_p": signflip(s, "pnl_per_share"),
                                 "usd": s.pnl_usd.sum(), "cost": s.cost_usd.sum(),
                                 "usd_top2_events": ev_p.iloc[:2].sum(), "usd_rest": ev_p.iloc[2:].sum(),
                                 "pps_c_drop_best2_events": 100 * (s.pnl_per_share.sum() - ev_s.iloc[:2].sum())
                                 / max(n - s[s.event_id.isin(ev_s.index[:2])].shape[0], 1),
                                 "pps_c_drop_best4_events": 100 * (s.pnl_per_share.sum() - ev_s.iloc[:4].sum())
                                 / max(n - s[s.event_id.isin(ev_s.index[:4])].shape[0], 1),
                                 "max_trades_one_event": int(s.groupby("event_id").size().max()),
                                 "n_longshot_lt10c": int((s.price < 0.10).sum())})
res = pd.DataFrame(rows)
res.to_csv(OUT + "s02_trades.csv", index=False)
tr = pd.concat(alltr, ignore_index=True)
tr.to_parquet(OUT + "s02_all_trades.parquet", index=False)
main = res[res.seg.isin(["all", "ex_top2", "ex_holiday", "ex_top2_holiday", "tape"])]
cols = ["model", "trig", "th", "feed", "seg", "n", "n_events", "n_weeks", "wins", "mean_price", "pps_c", "lo_c", "hi_c",
        "t_lo_c", "t_hi_c", "boot_p", "signflip_p", "usd", "cost", "usd_top2_events", "usd_rest",
        "pps_c_drop_best2_events", "pps_c_drop_best4_events", "max_trades_one_event", "n_longshot_lt10c"]
print(main[(main.th == 0.05)][cols].to_string(index=False))
print("\n== pooled 'all' rows, every threshold")
print(res[res.seg == "all"][cols].to_string(index=False))
print("\n== cells whose bootstrap CI excludes zero (all segs incl. days_known):")
sig = res[(res.lo_c > 0) | (res.hi_c < 0)]
print(sig[cols].to_string(index=False))
print("\ncells computed here:", len(res), " CI excludes 0:", len(sig), " of which t-interval also excludes 0:",
      int(((sig.t_lo_c > 0) | (sig.t_hi_c < 0)).sum()))
print("min boot_p among positive-pnl cells:", res[res.pps_c > 0].boot_p.min(), "Bonferroni threshold", 0.05 / len(res))
