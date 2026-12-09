"""Is the 1-day YouTube 'lead' a window-overlap artifact? Split by when the rolling-24h snapshot was taken.
Early snapshots (window ends well before midnight ET) cannot contain next-day activity; late ones can."""
import sys, warnings
import numpy as np, pandas as pd, statsmodels.api as sm
warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\scripts")
R = r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
import importlib.util, io, contextlib
spec = importlib.util.spec_from_file_location("rb", R + r"\strategy\scripts\05_yt_robust.py")
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)
rows = []
for var in ["A", "B"]:
    for des in [False, True]:
        L = rb.build(var, des, True)
        L["avg_off"] = (L.off + L.off_prev) / 2
        for nm, S in [("all", L), ("contenders", L[L.cont])]:
            for lab, m in [("early: both snaps <= -4h (window ends <=20:00 ET)", (S.off <= -4) & (S.off_prev <= -4)),
                           ("mid: both snaps in (-4h,+1h]", S.off.between(-3.99, 1) & S.off_prev.between(-3.99, 1)),
                           ("late: both snaps > +1h (window ends after 01:00 ET next day)", (S.off > 1) & (S.off_prev > 1))]:
                x = S[m][["s+1", "s+0", "s-1", "s-2", "y-0", "song"]].dropna()
                if len(x) < 60 or x.song.nunique() < 8:
                    print(var, des, nm, lab, "n=", len(x), "too small"); continue
                c0 = np.corrcoef(x["y-0"], x["s+0"])[0, 1]; c1 = np.corrcoef(x["y-0"], x["s+1"])[0, 1]
                xm = S[m][["s-1", "y-0"]].dropna(); cm1 = np.corrcoef(xm["y-0"], xm["s-1"])[0, 1]
                mod = sm.OLS(x["s+1"], sm.add_constant(x[["s+0", "s-1", "s-2", "y-0"]])).fit(cov_type="cluster", cov_kwds={"groups": x.song})
                print(f"{var} deseason={des} {nm:10s} {lab}: n={len(x)} corr L-1={cm1:+.3f} L0={c0:+.3f} L+1={c1:+.3f} | Granger k=1 b(y_t)={mod.params['y-0']:+.4f} t={mod.tvalues['y-0']:+.2f}")
                rows.append(dict(variant=var, deseason=des, sample=nm, bucket=lab, n=len(x), c_m1=cm1, c0=c0, c_p1=c1, b=mod.params["y-0"], t=mod.tvalues["y-0"]))
pd.DataFrame(rows).to_csv(R + r"\strategy\data_ext\05_offset_split.csv", index=False)
