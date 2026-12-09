"""(a) when does the mid move around the fast decision time; (b) fast-feed predictions vs the mid a few hours later;
(c) both feeds pooled as one week cluster; (d) calibration with event counts; (e) audit section 3; (f) cell counts."""
import sys, glob, os
import numpy as np
import pandas as pd

ROOT = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
from backtest import data, grid, baselines  # noqa: E402
OUT = ROOT + "/review/statistics/out/"
pd.set_option("display.width", 220, "display.max_columns", 60, "display.float_format", "{:.4f}".format)
EPS = 1e-3
HOL = [pd.Timestamp(d) for d in ("2025-12-04", "2025-12-11", "2025-12-18", "2025-12-25", "2026-01-01")]


def ll(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(d, col, n=10000, seed=5):
    w = d.groupby("week_key")[col].agg(["sum", "size"])
    a, b = w["sum"].to_numpy(float), w["size"].to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n, len(a)))
    s = a[idx].sum(1) / b[idx].sum(1)
    return a.sum() / b.sum(), np.percentile(s, 2.5), np.percentile(s, 97.5), len(a)


sc = {k: pd.read_parquet(OUT + f"scored_{k}.parquet") for k in ("m1", "m2", "m3", "rank")}
g = sc["m3"]

# ---------------- (a) mid movement around the fast decision time (14:30 UTC), days_known 1..6 -------------
gf = g[(g.feed == "fast") & (g.days_known >= 1)]
top = gf.sort_values("mid", ascending=False).groupby(["event_id", "days_known"]).head(3)   # 3 highest mids per decision
px = data.load_prices(freq="1m", market_ids=sorted(top.market_id.unique()))
px = px.sort_values("ts_utc")
rows = []
offs = {"m90": -90, "m45": -45, "m15": -15, "0": 0, "p15": 15, "p30": 30, "p60": 60, "p120": 120, "p345": 345}
for mid_id, d in top.groupby("market_id"):
    p = px[px.market_id == mid_id]
    if p.empty:
        continue
    ts = p["ts_utc"].to_numpy()
    v = p["yes_mid"].to_numpy()
    for r in d.itertuples(index=False):
        rec = {"event_id": r.event_id, "week_key": r.week_key, "days_known": r.days_known, "market_id": mid_id}
        ok = True
        for name, o in offs.items():
            t = np.datetime64(r.decision_time_utc + pd.Timedelta(minutes=o))
            i = np.searchsorted(ts, t, side="right") - 1
            if i < 0 or (t - ts[i]) > np.timedelta64(30, "m"):
                ok = False
                break
            rec[name] = v[i]
        if ok:
            rows.append(rec)
mv = pd.DataFrame(rows)
print("(a) rows", len(mv), "events", mv.event_id.nunique())
wins = {"13:00-13:45 (t-90..t-45)": ("m90", "m45"), "13:45-14:15 (t-45..t-15)": ("m45", "m15"),
        "14:15-14:30 (t-15..t)": ("m15", "0"), "14:30-14:45": ("0", "p15"), "14:45-15:00": ("p15", "p30"),
        "15:00-15:30": ("p30", "p60"), "15:30-16:30": ("p60", "p120"), "16:30-20:15": ("p120", "p345")}
tot = sum((mv[b] - mv[a]).abs().sum() for a, b in wins.values())
for name, (a, b) in wins.items():
    d = (mv[b] - mv[a]).abs()
    print(f"   {name:28s} sum|dmid| {d.sum():7.2f}  share {d.sum() / tot:6.1%}  n moves >= 5c: {(d >= 0.05).sum():3d}"
          f"  events with a >=5c move: {mv[d >= 0.05].event_id.nunique()}")
big_after = mv[((mv["p60"] - mv["0"]).abs() >= 0.05)]
big_before = mv[((mv["0"] - mv["m45"]).abs() >= 0.05)]
print("   event-days with a >=5c move of a top-3 market in the 60 min AFTER the fast decision time:",
      big_after.groupby(["event_id", "days_known"]).ngroups, "| in the 45 min BEFORE:",
      big_before.groupby(["event_id", "days_known"]).ngroups, "| event-days total", mv.groupby(["event_id", "days_known"]).ngroups)

# ---------------- (b) fast predictions against the kworb-time mid (same days_known, 5h45 later) ----------
print("\n(b) fast-feed p_model vs mid at the fast decision time and vs the mid 5h45m later (kworb decision time), "
      "rows coherent at both times")
for k, s in sc.items():
    f = s[s.feed == "fast"][["event_id", "market_id", "days_known", "week_key", "won", "p_model", "mid", "coherent"]]
    kw = s[s.feed == "kworb"][["event_id", "market_id", "days_known", "mid", "coherent", "p_model"]].rename(
        columns={"mid": "mid_later", "coherent": "coh_later", "p_model": "p_kworb"})
    x = f.merge(kw, on=["event_id", "market_id", "days_known"])
    x = x[x.coherent & x.coh_later & (x.days_known >= 1)]
    y = x.won.astype(float).to_numpy()
    x["d_now"] = ll(x.p_model.to_numpy(), y) - ll(x.mid.to_numpy(), y)
    x["d_later"] = ll(x.p_model.to_numpy(), y) - ll(x.mid_later.to_numpy(), y)
    x["mid_now_vs_later"] = ll(x.mid.to_numpy(), y) - ll(x.mid_later.to_numpy(), y)
    for c in ("d_now", "d_later", "mid_now_vs_later"):
        e, lo, hi, W = boot(x, c)
        print(f"   {k:5s} {c:17s} n={len(x)} weeks={W}  {e:+.4f} ({lo:+.4f}..{hi:+.4f})")

# ---------------- (c) both feeds pooled, one cluster per week ------------------------------------------------
print("\n(c) coherent rows, BOTH feeds pooled, cluster = week (feeds are not independent samples)")
for k, s in sc.items():
    x = s[s.coherent]
    for seg, d in (("all", x), ("ex week 2026-10-08", x[x.week_key != pd.Timestamp("2026-10-08")]),
                   ("ex Dec-2025 holiday weeks", x[~x.week_key.isin(HOL)]), ("ex top2 events", x[~x.is_top2_by_taker_usd])):
        e, lo, hi, W = boot(d, "d")
        print(f"   {k:5s} {seg:26s} n={len(d)} weeks={W}  {e:+.4f} ({lo:+.4f}..{hi:+.4f})")
    for feed in ("fast", "kworb"):
        d = x[(x.feed == feed) & (x.week_key != pd.Timestamp("2026-10-08"))]
        e, lo, hi, W = boot(d, "d")
        print(f"   {k:5s} {feed} ex week 2026-10-08       n={len(d)} weeks={W}  {e:+.4f} ({lo:+.4f}..{hi:+.4f})")

# ---------------- (d) calibration with honest counts ---------------------------------------------------------
print("\n(d) calibration, coherent rows: rows vs distinct markets (event x song) vs events vs weeks per bin")
bins = [0, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50, 0.70, 0.90, 0.98, 1.0000001]
for k in ("m1", "m2", "m3"):
    s = sc[k]
    for feed in ("fast", "kworb"):
        x = s[s.coherent & (s.feed == feed)].copy()
        x["bin"] = pd.cut(x.p_model, bins, right=False).astype(str)
        t = x.groupby("bin").agg(rows=("won", "size"), markets=("market_id", "nunique"), events=("event_id", "nunique"),
                                 weeks=("week_key", "nunique"), mean_p=("p_model", "mean"), win_rate=("won", "mean"),
                                 winner_markets=("market_id", lambda v: x.loc[v.index][x.loc[v.index, "won"]]["market_id"].nunique()))
        print(k, feed)
        print(t.to_string())

# ---------------- (e) audit section 3 ------------------------------------------------------------------------
print("\n(e) audit section 3 re-derived through baselines.audit_section3() (no logging)")
tab, rows_ = baselines.audit_section3()
tab2, _ = baselines.compare_with_audit(tab, rows_)
print(tab2[["days_known", "lag", "n", "won", "mean_price", "edge_c", "ci_lo_c", "ci_hi_c", "audit_n", "audit_edge_c",
            "edge_exec_net_c", "exec_ci_lo_c", "exec_ci_hi_c", "n_tape_fill"]].to_string(index=False))
r = rows_[rows_.coh].copy()
r["e"] = r.won - r.p_lead
r["ex"] = r.won - r.exec_yes_buy - r.fee_per_share
print("one row per week per cell:", r.groupby(["k", "lag"]).apply(lambda d: d.week_key.is_unique).all())
d1 = r[(r.k == 1) & (r.lag == "D+1 15:00")]
print("day-1 15:00 cell rows:")
print(d1[["event_id", "week_key", "lead", "p_lead", "won", "lead_is_fav", "p_fav", "exec_yes_buy", "exec_source", "e"]]
      .sort_values("e").to_string(index=False))
rng = np.random.default_rng(9)
def bci(v, n=20000):
    v = np.asarray(v, float)
    m = v[rng.integers(0, len(v), size=(n, len(v)))].mean(1)
    return v.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)
from scipy import stats
for name, d in (("all", d1), ("ex Dec-2025 holiday weeks", d1[~d1.week_key.isin(HOL)]), ("leader is favourite", d1[d1.lead_is_fav]),
                ("leader not favourite", d1[~d1.lead_is_fav]), ("drop 2 best rows", d1.sort_values("e").iloc[:-2]),
                ("drop 3 best rows", d1.sort_values("e").iloc[:-3])):
    if len(d) < 2:
        print(f"   {name}: n={len(d)}")
        continue
    m, lo, hi = bci(d.e)
    mx, xlo, xhi = bci(d.ex)
    tse = d.e.std(ddof=1) / np.sqrt(len(d))
    tq = stats.t.ppf(0.975, len(d) - 1)
    print(f"   {name:26s} n={len(d)} won={int(d.won.sum())} mid edge {100*m:+.1f}c ({100*lo:+.1f}..{100*hi:+.1f}) "
          f"t-CI ({100*(m-tq*tse):+.1f}..{100*(m+tq*tse):+.1f}) | exec net {100*mx:+.1f}c ({100*xlo:+.1f}..{100*xhi:+.1f})")
# all 18 cells: how many exclude zero, t-interval
cnt = 0
for (k, lag), d in r.groupby(["k", "lag"]):
    tse = d.e.std(ddof=1) / np.sqrt(len(d)); tq = stats.t.ppf(0.975, len(d) - 1)
    p = 2 * (1 - stats.t.cdf(abs(d.e.mean() / tse), len(d) - 1))
    m, lo, hi = bci(d.e, 4000)
    if lo > 0 or hi < 0:
        cnt += 1
        print(f"   cell k={k} {lag}: n={len(d)} wins={int(d.won.sum())} edge {100*m:+.1f}c boot ({100*lo:+.1f}..{100*hi:+.1f}) t-test p={p:.4f} "
              f"Bonferroni x18 p={min(1, 18*p):.3f}  losses in cell={int((1-d.won).sum())}")
print("   cells with bootstrap CI excluding zero:", cnt, "of 18")

# ---------------- (f) how many CI cells were actually produced by the model runs ----------------------------
print("\n(f) cells with a CI in saved model outputs")
for pat in ("models/m1_projection/out/trade_summary_all.csv", "models/m2_dynamics/out/trade_summary_*.csv",
            "models/m3_market_blend/trade_summary_all_runs.csv", "models/m1_projection/out/prob_metrics.csv",
            "models/m2_dynamics/out/prob_metrics.csv", "models/m3_market_blend/prob_metrics.csv",
            "models/m2_dynamics/out/segment_metrics.csv", "models/m3_market_blend/subhypotheses.csv",
            "models/m3_market_blend/nested_comparison.csv", "models/m3_market_blend/logloss_by_mid_bucket.csv",
            "backtest/out/baseline_*trade_summary.csv", "backtest/out/baseline_*prob_metrics.csv",
            "backtest/out/baseline_audit_section3.csv"):
    n = 0
    for f in glob.glob(ROOT + "/" + pat):
        try:
            n += len(pd.read_csv(f))
        except Exception:  # noqa: BLE001
            pass
    print(f"   {pat:55s} rows {n}")
lg = pd.read_csv(ROOT + "/backtest/out/comparisons_log.csv")
print("   comparisons_log rows", len(lg), "distinct (model, rule) =", lg.groupby(["model_name", "rule"]).ngroups,
      "numbers unique:", lg.comparisons_tried.is_unique)
