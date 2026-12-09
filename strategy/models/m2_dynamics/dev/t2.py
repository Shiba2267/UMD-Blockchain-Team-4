import sys, time, warnings; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics")
warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 500); pd.set_option("display.max_colwidth", 30)
import model
from model import *
for eid in [111963, 1325775]:
    H = Hist(eid, "fast", None, "keep")
    pool = model._pool(H, "fast", "keep")
    print(eid, H.fri.date(), "pool weeks", pool.week.nunique(), "rows", len(pool))
    for k in range(7):
        f = model._fit_k(pool[pool.k==k])
        if not f["ok"]: print(k, "no fit"); continue
        print(k, "b=%.2f nw=%d c_w sd=%.3f c_rr mean=%.3f sd=%.3f" % (f["b"], f["n_weeks"], np.std(f["c_w"]), np.mean(f["c_rr"]), np.std(f["c_rr"])),
              {key: (round(v[0],3), round(float(np.std(v[1])),3), v[2]) for key, v in f.items() if key[:2] in ("w_","rr") and len(v)==3},
              {key: (round(v[0],3), v[1]) for key, v in f.items() if "cat" in key})
    seqs, dows = model._debut_seqs(H)
    print("debuts", len(seqs), "friday", (dows==4).sum())
    for m,n in [(1,6),(2,5),(3,4),(4,3),(6,1)]:
        v = model._debut_vals(seqs, dows, m, n, True); print(" debut m,n", m, n, len(v), np.round(np.percentile(v,[10,50,90]),3) if len(v) else None)
    A,B = model._weekly_debut_classes(H, eid, None)
    print("A n", len(A), np.round(np.percentile(A,[10,50,90,99]),3), "B n", len(B), np.round(np.percentile(B,[10,50,75,90,95,99]),3), "P(B>0.9)", (B>0.9).mean())
    a,b,nl,ne = model._pm_debut_samples(H, eid, None); print("pm_new", np.round(a,2), "pm_unl", np.round(b,2), nl, ne)
    if model._in_window(H.fri, model.HOLIDAY_SEASON):
        s = model._seasonal_obs(H, "fast")
        for hol in (True, False):
            f = s[hol]
            if f is None: print("seasonal", hol, None); continue
            print("seasonal hol=",hol, "n_obs", f["n_obs"], "units", f["n_units"], f["seasons"], "sig_c %.3f sig_i %.3f"%(f["sig_c"], f["sig_i"]))
            print(" f:", dict(zip(f["knots"].astype(int), np.round(f["f"]-f["f"][0],2))))
            print(" w:", np.round(f["w"]-f["w"].mean(),3))
