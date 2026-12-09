"""Robustness for H1: is the 'lead' just shared weekly seasonality / timing smear?
 (1) remove song-specific weekday means from both series (diagnostic; uses full-sample means),
 (2) add the seasonal own lag (same weekday last week) to the Granger regression,
 (3) winsorise at 1/99%,
 (4) restrict to snapshots taken close to midnight ET with ~24h spacing.
"""
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

warnings.filterwarnings("ignore")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"


def ols(y, X, g):
    return sm.OLS(y, sm.add_constant(X)).fit(cov_type="cluster", cov_kwds={"groups": g})


def build(var, deseason, winsor):
    p = pd.read_parquet(R + rf"\strategy\data_ext\05_panel_{var}.parquet")
    p["snap_off"] = (pd.to_datetime(p.snap) - (p.date + pd.Timedelta(days=1))).dt.total_seconds() / 3600
    for c in ["ds_adj", "dy_adj"]:
        if winsor:
            lo, hi = p[c].quantile([.01, .99])
            p[c] = p[c].clip(lo, hi)
        if deseason:
            wd = p.date.dt.weekday
            cnt = p.groupby(["song", wd])[c].transform("count")
            mu = p.groupby(["song", wd])[c].transform("mean")
            p[c] = np.where(cnt >= 4, p[c] - mu, np.nan)
    cal = pd.date_range(p.date.min(), p.date.max())
    W = {c: p.pivot(index="date", columns="song", values=c).reindex(cal) for c in ["ds_adj", "dy_adj", "gap_h", "snap_off"]}
    d = {}
    for k in range(-7, 8):
        d[f"s{k:+d}"] = W["ds_adj"].shift(-k).stack(future_stack=True)
    for k in range(0, 2):
        d[f"y-{k}"] = W["dy_adj"].shift(k).stack(future_stack=True)
    d["y+1"] = W["dy_adj"].shift(-1).stack(future_stack=True)
    d["gap"] = W["gap_h"].stack(future_stack=True)
    d["off"] = W["snap_off"].stack(future_stack=True)
    d["off_prev"] = W["snap_off"].shift(1).stack(future_stack=True)
    for h in [3, 7]:
        d[f"cum{h}"] = sum(W["ds_adj"].shift(-j) for j in range(1, h + 1)).stack(future_stack=True)
    L = pd.DataFrame(d)
    L.index.names = ["date", "song"]
    L = L.reset_index()
    L = L[L["y-0"].notna()]
    meta = p.groupby("song").agg(cont=("cont", "max"), first=("first", "first"))
    L = L.join(meta, on="song")
    L["age"] = (L.date - L["first"]).dt.days
    return L


def report(S, tag):
    out = []
    xc = {}
    for k in [-7, -2, -1, 0, 1, 2, 7]:
        c = f"s{k:+d}"
        x = S[["y-0", c]].dropna()
        xc[k] = (np.corrcoef(x["y-0"], x[c])[0, 1], len(x)) if len(x) > 50 else (np.nan, len(x))
    print(f"  [{tag}] n={len(S)} songs={S.song.nunique()} xcorr " + " ".join(f"L{k:+d}:{v[0]:+.3f}" for k, v in xc.items()))
    specs = [("k=1 own(t..t-2)", "s+1", ["s+0", "s-1", "s-2"]),
             ("k=1 own(t..t-2)+seasonal(t-6)", "s+1", ["s+0", "s-1", "s-2", "s-6"]),
             ("cum3 own+seasonal", "cum3", ["s+0", "s-1", "s-2", "s-6", "s-5", "s-4"]),
             ("cum7 own(t..t-6)", "cum7", ["s+0", "s-1", "s-2", "s-3", "s-4", "s-5", "s-6"])]
    for name, tgt, own in specs:
        x = S[list(dict.fromkeys([tgt] + own + ["y-0", "y-1", "song", "date"]))].dropna()
        if len(x) < 80 or x.song.nunique() < 8:
            print(f"     {name}: n={len(x)} too small")
            continue
        m0 = ols(x[tgt], x[own], x.song)
        m1 = ols(x[tgt], x[own + ["y-0", "y-1"]], x.song)
        tr = x[x.date < "2026-06-01"]
        te = x[x.date >= "2026-06-01"]
        oos = np.nan
        if len(tr) > 80 and len(te) > 50:
            a0 = sm.OLS(tr[tgt], sm.add_constant(tr[own])).fit()
            a1 = sm.OLS(tr[tgt], sm.add_constant(tr[own + ["y-0", "y-1"]])).fit()
            e0 = te[tgt] - a0.predict(sm.add_constant(te[own], has_constant="add"))
            e1 = te[tgt] - a1.predict(sm.add_constant(te[own + ["y-0", "y-1"]], has_constant="add"))
            oos = 100 * (np.sqrt((e1 ** 2).mean()) / np.sqrt((e0 ** 2).mean()) - 1)
        print(f"     {name}: n={len(x)} b(y_t)={m1.params['y-0']:+.4f} (t={m1.tvalues['y-0']:+.2f}) b(y_t-1)={m1.params['y-1']:+.4f} (t={m1.tvalues['y-1']:+.2f}) "
              f"R2 {m0.rsquared:.4f}->{m1.rsquared:.4f} OOS RMSE change {oos:+.2f}%")
        out.append(dict(tag=tag, spec=name, n=len(x), b=m1.params["y-0"], t=m1.tvalues["y-0"], b1=m1.params["y-1"], t1=m1.tvalues["y-1"],
                        r2_own=m0.rsquared, r2_yt=m1.rsquared, oos_rmse_change_pct=oos))
    # nowcast with seasonal lag
    own = ["s-1", "s-2", "s-3", "s-7"]
    x = S[["s+0"] + own + ["y-0", "y-1", "song", "date"]].dropna()
    if len(x) >= 80 and x.song.nunique() >= 8:
        m0 = ols(x["s+0"], x[own], x.song)
        m1 = ols(x["s+0"], x[own + ["y-0", "y-1"]], x.song)
        tr = x[x.date < "2026-06-01"]
        te = x[x.date >= "2026-06-01"]
        oos = np.nan
        if len(tr) > 80 and len(te) > 50:
            a0 = sm.OLS(tr["s+0"], sm.add_constant(tr[own])).fit()
            a1 = sm.OLS(tr["s+0"], sm.add_constant(tr[own + ["y-0", "y-1"]])).fit()
            e0 = te["s+0"] - a0.predict(sm.add_constant(te[own], has_constant="add"))
            e1 = te["s+0"] - a1.predict(sm.add_constant(te[own + ["y-0", "y-1"]], has_constant="add"))
            oos = 100 * (np.sqrt((e1 ** 2).mean()) / np.sqrt((e0 ** 2).mean()) - 1)
        print(f"     NOWCAST dS_t ~ own(t-1..t-3,t-7)+YT(t,t-1): n={len(x)} b(y_t)={m1.params['y-0']:+.4f} (t={m1.tvalues['y-0']:+.2f}) R2 {m0.rsquared:.4f}->{m1.rsquared:.4f} OOS RMSE change {oos:+.2f}%")
        out.append(dict(tag=tag, spec="nowcast", n=len(x), b=m1.params["y-0"], t=m1.tvalues["y-0"], r2_own=m0.rsquared, r2_yt=m1.rsquared, oos_rmse_change_pct=oos))
    # reverse
    x = S[["y+1", "y-0", "y-1", "s+0", "s-1", "song"]].dropna()
    if len(x) >= 80 and x.song.nunique() >= 8:
        m0 = ols(x["y+1"], x[["y-0", "y-1"]], x.song)
        m1 = ols(x["y+1"], x[["y-0", "y-1", "s+0", "s-1"]], x.song)
        print(f"     REVERSE dYT_t+1 ~ YT(t,t-1)+SP(t,t-1): n={len(x)} b(s_t)={m1.params['s+0']:+.4f} (t={m1.tvalues['s+0']:+.2f}) R2 {m0.rsquared:.4f}->{m1.rsquared:.4f}")
        out.append(dict(tag=tag, spec="reverse", n=len(x), b=m1.params["s+0"], t=m1.tvalues["s+0"], r2_own=m0.rsquared, r2_yt=m1.rsquared))
    return out


def main():
    allres = []
    for var in ["A", "B"]:
        for deseason, winsor, lab in [(False, False, "raw"), (False, True, "winsor"), (True, True, "deseason+winsor")]:
            L = build(var, deseason, winsor)
            new = (L.age <= 28) & (L["first"] >= "2025-10-15")
            print(f"\n##### variant {var} / {lab}")
            for nm, S in [("all", L), ("contenders", L[L.cont]), ("new_release", L[new])]:
                allres += report(S, f"{var}|{lab}|{nm}")
            if lab == "winsor":
                tc = L[(L.gap >= 20) & (L.gap <= 28) & (L.off.between(-6, 2)) & (L.off_prev.between(-6, 2))]
                print("  -- timing-clean subset: both snapshots within [-6h,+2h] of midnight ET, spacing 20-28h")
                for nm, S in [("all", tc), ("contenders", tc[tc.cont])]:
                    allres += report(S, f"{var}|timingclean|{nm}")
    pd.DataFrame(allres).to_csv(R + r"\strategy\data_ext\05_robust_results.csv", index=False)


if __name__ == "__main__":
    main()
