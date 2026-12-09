"""H1 first pass: cross-correlations and Granger-style panel regressions.
Run after 05_yt_build_panel.py.

Conventions
  ds_adj(t) = Spotify log-change of the song from day t-1 to t, minus that day's cross-song median.
  dy_adj(t) = YouTube log-change (same video set on both days, both days REAL and consecutive),
              minus that day's median log-change over all ~200 videos (removes snapshot-window jitter + weekday).
  Lag L > 0 means YouTube at t is compared with Spotify at t+L (YouTube leading).
"""
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
pd.set_option("display.width", 250)
R = r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"


def load(var):
    p = pd.read_parquet(R + rf"\strategy\data_ext\05_panel_{var}.parquet")
    cal = pd.date_range(p.date.min(), p.date.max())
    W = {c: p.pivot(index="date", columns="song", values=c).reindex(cal) for c in ["ds_adj", "dy_adj", "gap_h"]}
    meta = p.groupby("song").agg(cont=("cont", "max"), first=("first", "first"), peak=("peak", "first"))
    return p, W, meta


def long(W, meta):
    d = {}
    for k in range(-7, 8):
        d[f"s{k:+d}"] = W["ds_adj"].shift(-k).stack(future_stack=True)
    for k in range(0, 3):
        d[f"y-{k}"] = W["dy_adj"].shift(k).stack(future_stack=True)
    d["y+1"] = W["dy_adj"].shift(-1).stack(future_stack=True)
    d["gap"] = W["gap_h"].stack(future_stack=True)
    for h in range(1, 8):
        d[f"cum{h}"] = sum(W["ds_adj"].shift(-j) for j in range(1, h + 1)).stack(future_stack=True)
    L = pd.DataFrame(d)
    L.index.names = ["date", "song"]
    L = L.reset_index()
    L = L[L["y-0"].notna()]
    L = L.join(meta, on="song")
    L["age"] = (L.date - L["first"]).dt.days
    return L


def samples(L):
    new = (L.age <= 28) & (L["first"] >= "2025-10-15")
    return {
        "all_matched": L,
        "contenders": L[L.cont],
        "new_release": L[new],
        "contender_new_release": L[L.cont & new],
        "established_age_gt60": L[L.age > 60],
    }


def ols(y, X, g):
    return sm.OLS(y, sm.add_constant(X)).fit(cov_type="cluster", cov_kwds={"groups": g})


def joint_p(m, n_last):
    Rm = np.eye(len(m.params))[-n_last:]
    return float(m.wald_test(Rm, use_f=True, scalar=True).pvalue)


res = []
OWN = ["s+0", "s-1", "s-2"]
YTL = ["y-0", "y-1"]
for var in ["A", "B"]:
    p, W, meta = load(var)
    L = long(W, meta)
    label = "repo matching" if var == "A" else "augmented matching"
    print(f"\n################ VARIANT {var} ({label}) rows with dy: {len(L)} songs: {L.song.nunique()}")
    print("sd dy_adj", round(L["y-0"].std(), 4), "sd ds_adj (same rows)", round(L["s+0"].std(), 4))
    for name, S in samples(L).items():
        print(f"\n=== sample: {name} n={len(S)} songs={S.song.nunique()}")
        row = []
        for k in range(-7, 8):
            c = f"s{k:+d}"
            x = S[["y-0", c, "song"]].dropna()
            if len(x) < 50 or x.song.nunique() < 5:
                row.append((k, np.nan, len(x), np.nan))
                continue
            xs = (x["y-0"] - x["y-0"].mean()) / x["y-0"].std()
            ys = (x[c] - x[c].mean()) / x[c].std()
            m = ols(ys, xs, x.song)
            row.append((k, m.params.iloc[1], len(x), m.tvalues.iloc[1]))
            res.append(dict(variant=var, sample=name, test="xcorr", k=k, est=m.params.iloc[1], t=m.tvalues.iloc[1], n=len(x)))
        print("xcorr corr(dYT_t, dSP_{t+L}); L>0 = YouTube leads")
        for chunk in (row[:7], row[7:8], row[8:]):
            print("  " + "  ".join(f"L{k:+d}:{r:+.3f}(t{t:+.1f},n{n})" for k, r, n, t in chunk))
        print("Granger single-day dS_{t+k} ~ own(t,t-1,t-2) + YT(t,t-1):")
        for k in range(1, 8):
            c = f"s{k:+d}"
            x = S[list(dict.fromkeys([c] + OWN + YTL + ["song"]))].dropna()
            if len(x) < 80 or x.song.nunique() < 8:
                print(f"  k={k}: n={len(x)} too small")
                continue
            m0 = ols(x[c], x[OWN], x.song)
            m1 = ols(x[c], x[OWN + YTL], x.song)
            pj = joint_p(m1, 2)
            print(f"  k={k}: n={len(x)} songs={x.song.nunique()} b(y_t)={m1.params['y-0']:+.4f} (t={m1.tvalues['y-0']:+.2f}) "
                  f"b(y_t-1)={m1.params['y-1']:+.4f} (t={m1.tvalues['y-1']:+.2f}) jointF p={pj:.3f} R2 own={m0.rsquared:.4f} +YT={m1.rsquared:.4f}")
            res.append(dict(variant=var, sample=name, test="granger_single", k=k, est=m1.params["y-0"], t=m1.tvalues["y-0"],
                            n=len(x), p_joint=pj, r2_own=m0.rsquared, r2_yt=m1.rsquared))
        print("Granger cumulative sum dS_{t+1..t+h}:")
        for h in [1, 3, 7]:
            c = f"cum{h}"
            x = S[[c] + OWN + YTL + ["song"]].dropna()
            if len(x) < 80 or x.song.nunique() < 8:
                print(f"  h={h}: n={len(x)} too small")
                continue
            m0 = ols(x[c], x[OWN], x.song)
            m1 = ols(x[c], x[OWN + YTL], x.song)
            pj = joint_p(m1, 2)
            print(f"  h={h}: n={len(x)} songs={x.song.nunique()} b(y_t)={m1.params['y-0']:+.4f} (t={m1.tvalues['y-0']:+.2f}) "
                  f"b(y_t-1)={m1.params['y-1']:+.4f} (t={m1.tvalues['y-1']:+.2f}) jointF p={pj:.3f} R2 own={m0.rsquared:.4f} +YT={m1.rsquared:.4f} sd(target)={x[c].std():.4f} sd(y_t)={x['y-0'].std():.4f}")
            res.append(dict(variant=var, sample=name, test="granger_cum", k=h, est=m1.params["y-0"], t=m1.tvalues["y-0"],
                            n=len(x), p_joint=pj, r2_own=m0.rsquared, r2_yt=m1.rsquared, sd_target=x[c].std(), sd_y=x["y-0"].std()))
        # Nowcast: YouTube day t is observable before Spotify day t is published
        cols = ["s+0", "s-1", "s-2", "s-3", "y-0", "y-1", "song"]
        x = S[cols].dropna()
        if len(x) >= 80 and x.song.nunique() >= 8:
            m0 = ols(x["s+0"], x[["s-1", "s-2", "s-3"]], x.song)
            m1 = ols(x["s+0"], x[["s-1", "s-2", "s-3", "y-0", "y-1"]], x.song)
            print(f"Nowcast dS_t ~ own(t-1..t-3) + YT(t,t-1): n={len(x)} b(y_t)={m1.params['y-0']:+.4f} (t={m1.tvalues['y-0']:+.2f}) "
                  f"b(y_t-1)={m1.params['y-1']:+.4f} (t={m1.tvalues['y-1']:+.2f}) R2 own={m0.rsquared:.4f} +YT={m1.rsquared:.4f}")
            res.append(dict(variant=var, sample=name, test="nowcast", k=0, est=m1.params["y-0"], t=m1.tvalues["y-0"], n=len(x),
                            r2_own=m0.rsquared, r2_yt=m1.rsquared))
        # Reverse direction
        x = S[["y+1", "y-0", "y-1", "s+0", "s-1", "song"]].dropna()
        if len(x) >= 80 and x.song.nunique() >= 8:
            m0 = ols(x["y+1"], x[["y-0", "y-1"]], x.song)
            m1 = ols(x["y+1"], x[["y-0", "y-1", "s+0", "s-1"]], x.song)
            pj = joint_p(m1, 2)
            print(f"Reverse dYT_t+1 ~ own YT(t,t-1) + SP(t,t-1): n={len(x)} b(s_t)={m1.params['s+0']:+.4f} (t={m1.tvalues['s+0']:+.2f}) "
                  f"b(s_t-1)={m1.params['s-1']:+.4f} (t={m1.tvalues['s-1']:+.2f}) jointF p={pj:.3f} R2 own={m0.rsquared:.4f} +SP={m1.rsquared:.4f}")
            res.append(dict(variant=var, sample=name, test="reverse", k=1, est=m1.params["s+0"], t=m1.tvalues["s+0"], n=len(x),
                            p_joint=pj, r2_own=m0.rsquared, r2_yt=m1.rsquared))
        # Timing-clean robustness
        x = S[(S.gap >= 20) & (S.gap <= 28)][["s+1"] + OWN + ["y-0", "song"]].dropna()
        if len(x) >= 80 and x.song.nunique() >= 8:
            m0 = ols(x["s+1"], x[OWN], x.song)
            m1 = ols(x["s+1"], x[OWN + ["y-0"]], x.song)
            print(f"Timing-clean (snapshot gap 20-28h) k=1, YT_t only: n={len(x)} b(y_t)={m1.params['y-0']:+.4f} (t={m1.tvalues['y-0']:+.2f}) "
                  f"R2 own={m0.rsquared:.4f} +YT={m1.rsquared:.4f}")
            res.append(dict(variant=var, sample=name, test="granger_k1_timingclean", k=1, est=m1.params["y-0"], t=m1.tvalues["y-0"],
                            n=len(x), r2_own=m0.rsquared, r2_yt=m1.rsquared))
        # Out of sample
        for tgt in ["s+1", "cum3"]:
            x = S[[tgt] + OWN + YTL + ["song", "date"]].dropna()
            tr = x[x.date < "2026-06-01"]
            te = x[x.date >= "2026-06-01"]
            if len(tr) >= 80 and len(te) >= 50:
                m0 = sm.OLS(tr[tgt], sm.add_constant(tr[OWN])).fit()
                m1 = sm.OLS(tr[tgt], sm.add_constant(tr[OWN + YTL])).fit()
                e0 = te[tgt] - m0.predict(sm.add_constant(te[OWN], has_constant="add"))
                e1 = te[tgt] - m1.predict(sm.add_constant(te[OWN + YTL], has_constant="add"))
                r0 = np.sqrt((e0 ** 2).mean())
                r1 = np.sqrt((e1 ** 2).mean())
                rn = np.sqrt((te[tgt] ** 2).mean())
                print(f"OOS {tgt}: train n={len(tr)} test n={len(te)} RMSE zero={rn:.5f} own={r0:.5f} own+YT={r1:.5f} (YT changes RMSE by {100 * (r1 / r0 - 1):+.2f}%)")
                res.append(dict(variant=var, sample=name, test="oos_" + tgt, k=1, est=100 * (r1 / r0 - 1), n=len(te)))
pd.DataFrame(res).to_csv(R + r"\strategy\data_ext\05_leadlag_results.csv", index=False)
