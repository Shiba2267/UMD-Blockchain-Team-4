import re, pathlib
p = pathlib.Path(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics/model.py")
s = p.read_text(encoding="utf-8")
a = """        if f < 28 or f > last - 1 or H.hol[i] or key in cat_keys or not (rk[f, 0] >= 0):
            continue
        if rk[i, f] > 50 or not H.full[f - 1]:
            continue"""
b = """        if f < 28 or f > last - 1 or H.hol[i] or key in cat_keys:
            continue
        if rk[i, f] > 50 or H.nrows[f - 1] < 150:
            continue"""
assert a in s; s = s.replace(a, b)
a = """        self.daymin = np.nanmin(np.where(fin, self.M, np.nan), axis=0) if len(self.keys) else np.array([])"""
b = a + """
        self.nrows = fin.sum(0)"""
assert a in s; s = s.replace(a, b)
a = """    o["res"] = res
    eta = o.groupby(["season", "date"])["res"].transform("mean")
    cnt = o.groupby(["season", "date"])["res"].transform("size")
    sig_c = float(np.std(eta[cnt >= 3])) if (cnt >= 3).any() else float(np.std(res))
    sig_i = float(np.std((o["res"] - eta)[cnt >= 3])) if (cnt >= 3).any() else float(np.std(res))
"""
b = """    o["res"] = res
    # projection-error scales: change of the residual between a base day and 1..7 days later (common = day mean
    # over units of a season, idiosyncratic = unit residual minus the day mean)
    day = o.groupby(["season", "date"])["res"].agg(["mean", "size"])
    day = day[day["size"] >= 3]["mean"]
    o["idio"] = o["res"] - pd.Series(list(zip(o["season"], o["date"])), index=o.index).map(day)
    dc, di = [], []
    for s_, ds in day.groupby(level=0):
        ser = ds.droplevel(0)
        for j in range(1, 8):
            sh = ser.reindex(ser.index + pd.Timedelta(days=j))
            dc.append(sh.to_numpy() - ser.to_numpy())
    oi = o.dropna(subset=["idio"]).set_index(["unit", "date"])["idio"]
    piv = oi.unstack("unit")
    piv = piv.reindex(pd.date_range(piv.index.min(), piv.index.max(), freq="D"))
    pv = piv.to_numpy()
    for j in range(1, 8):
        di.append((pv[j:] - pv[:-j]).ravel())
    dc = np.concatenate(dc) if dc else np.array([])
    di = np.concatenate(di) if di else np.array([])
    dc, di = dc[np.isfinite(dc)], di[np.isfinite(di)]
    sig_c = float(np.std(dc)) if len(dc) > 20 else float(np.std(res))
    sig_i = float(np.std(di)) if len(di) > 50 else float(np.std(res))
"""
assert a in s; s = s.replace(a, b)
a = "import numpy as np\nimport pandas as pd\n"
b = "import warnings\n\nimport numpy as np\nimport pandas as pd\n\nwarnings.filterwarnings(\"ignore\", message=\"Mean of empty slice\")\n"
assert a in s; s = s.replace(a, b, 1)
p.write_text(s, encoding="utf-8")
