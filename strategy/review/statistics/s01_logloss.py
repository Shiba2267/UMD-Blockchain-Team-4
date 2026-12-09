"""Independent re-computation of model-vs-mid log loss on identical rows, training events only.
Does not call evaluate(); nothing is logged."""
import sys
import numpy as np
import pandas as pd

ROOT = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
from backtest import data, grid  # noqa: E402

OUT = ROOT + "/review/statistics/out/"
KEYS = ["event_id", "market_id", "feed", "days_known"]
EPS = 1e-3
pd.set_option("display.width", 250, "display.max_columns", 60, "display.float_format", "{:.4f}".format)

g = grid.load_grid()
assert not g["is_holdout"].any()
out = data.load_outcomes()[["market_id", "won", "other_won", "late_chart_flag"]]
ev = data.load_events()
print("grid rows", len(g), "events", g.event_id.nunique(), "weeks", g.week_key.nunique())
print("events per week:", ev.groupby("week_key").size().value_counts().to_dict(),
      "| rank1 events per week max", ev[ev["rank"] == 1].groupby("week_key").size().max())
x0 = g.merge(out, on="market_id", how="inner")
x0 = x0[x0["tradable"] & x0["mid"].notna()]

MODELS = {"m1": "m1_projection", "m2": "m2_dynamics", "m3": "m3_market_blend", "rank": "baseline_rank_rule"}
HOL = [pd.Timestamp(d) for d in ("2025-12-04", "2025-12-11", "2025-12-18", "2025-12-25", "2026-01-01")]


def ll(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(week_num, week_den, n=10000, seed=1):
    rng = np.random.default_rng(seed)
    a, b = np.asarray(week_num, float), np.asarray(week_den, float)
    W = len(a)
    idx = rng.integers(0, W, size=(n, W))
    s = a[idx].sum(1) / b[idx].sum(1)
    return np.percentile(s, [2.5, 97.5]), s


def signflip_p(a, n=20000, seed=2):
    """two-sided sign-flip permutation p-value on week sums (H0: symmetric around 0)."""
    rng = np.random.default_rng(seed)
    a = np.asarray(a, float)
    obs = abs(a.sum())
    s = rng.choice([-1.0, 1.0], size=(n, len(a)))
    return float((np.abs((s * a).sum(1)) >= obs - 1e-15).mean())


rows = []
weektabs = {}
for tag, name in MODELS.items():
    p = pd.read_parquet(f"{ROOT}/models/{name}/preds.parquet")[KEYS + ["p_model"]]
    assert not p.duplicated(KEYS).any()
    x = x0.merge(p, on=KEYS, how="inner")
    print(f"\n==== {name}: pred rows {len(p)}, joined scored rows {len(x)} of {len(x0)}; "
          f"sealed events in preds: {p.event_id.isin(data.holdout_event_ids()).sum()}")
    y = x["won"].astype(float).to_numpy()
    x["d"] = ll(x["p_model"].to_numpy(), y) - ll(x["mid"].to_numpy(), y)
    x["is_hol"] = x["week_key"].isin(HOL)
    for feed in ("fast", "kworb"):
        for scope in ("coherent", "all_priced"):
            xs = x[(x.feed == feed) & (x.coherent if scope == "coherent" else True)]
            for seg, d in (("all", xs), ("ex_top2", xs[~xs.is_top2_by_taker_usd]), ("ex_dec2025_holiday", xs[~xs.is_hol]),
                           ("ex_top2_and_holiday", xs[~xs.is_top2_by_taker_usd & ~xs.is_hol]),
                           ("rank1", xs[xs["rank"] == 1]), ("rank2", xs[xs["rank"] == 2])):
                w = d.groupby("week_key")["d"].agg(["sum", "size"])
                (lo, hi), s = boot(w["sum"], w["size"])
                est = w["sum"].sum() / w["size"].sum()
                # equal-weight-per-week estimand
                wm = (w["sum"] / w["size"]).to_numpy()
                tse = wm.std(ddof=1) / np.sqrt(len(wm))
                # leave-one-week-out extremes and drop the k most favourable weeks
                srt = w.sort_values("sum")
                def drop(k):
                    r = srt.iloc[k:]
                    return r["sum"].sum() / r["size"].sum()
                rows.append({"model": tag, "feed": feed, "rows": scope, "seg": seg, "n_rows": len(d), "n_weeks": len(w),
                             "diff": est, "lo": lo, "hi": hi, "boot_p2": 2 * min((s >= 0).mean(), (s <= 0).mean()),
                             "signflip_p": signflip_p(w["sum"]),
                             "weeks_neg": int((w["sum"] < 0).sum()), "weeks_pos": int((w["sum"] > 0).sum()),
                             "eqweek_mean": wm.mean(), "eqweek_t": wm.mean() / tse if tse > 0 else np.nan,
                             "drop_best1": drop(1), "drop_best2": drop(2), "drop_best3": drop(3), "drop_best5": drop(5),
                             "share_top3_weeks": srt["sum"].iloc[:3].sum() / w["sum"].sum()})
                if scope == "coherent" and seg == "all":
                    weektabs[(tag, feed)] = w
    x.to_parquet(OUT + f"scored_{tag}.parquet", index=False)

res = pd.DataFrame(rows)
res.to_csv(OUT + "s01_logloss.csv", index=False)
print(res[res.rows == "coherent"].to_string(index=False))
print(res[(res.rows == "all_priced") & (res.seg == "all")].to_string(index=False))

for k, w in weektabs.items():
    if k[0] in ("m3", "m2", "m1"):
        print("\nweek sums of ll diff, coherent,", k, "(8 most negative, 5 most positive)")
        s = w.sort_values("sum")
        print(pd.concat([s.head(8), s.tail(5)]).T.to_string())
