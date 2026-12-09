import sys, glob, os
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
from backtest import data, pit, grid
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50); pd.set_option("display.max_rows", 200)
ev = data.load_events(); mk = data.load_markets()
print("train events", len(ev), "markets", len(mk))
hold = data.holdout_event_ids(); print("n holdout ids", len(hold))
# 1. holdout ids in any artefact
root = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
for pat in ["models/**/*.parquet", "models/**/*.csv", "backtest/out/*.parquet", "backtest/out/*.csv"]:
    for f in glob.glob(os.path.join(root, pat), recursive=True):
        try:
            df = pd.read_parquet(f) if f.endswith(".parquet") else pd.read_csv(f, low_memory=False)
        except Exception as e:
            print("ERR", f, e); continue
        if "event_id" in df.columns:
            n = df["event_id"].isin(hold).sum()
            if n: print("HOLDOUT ROWS", n, f)
        for c in df.columns:
            if "week" in c.lower() or "date" in c.lower() or c.endswith("_utc"):
                try:
                    mx = pd.to_datetime(df[c], errors="coerce").max()
                    if pd.notna(mx) and mx > pd.Timestamp("2026-11-21"): print("LATE DATE", c, mx, f)
                except Exception: pass
print("artefact scan done")
# 2. panel flags inside training tracking weeks
d = data._raw_daily_song()
print(d.columns.tolist())
wk = set(ev["tracking_week_thu"])
dt = d[d["week_end_thursday"].isin(wk)]
print(dt.groupby(["flag","method"]).size())
print(dt.groupby(["flag","quality"]).size().sort_values(ascending=False).head(30))
# 3. holiday file seasons
h = pd.read_parquet(data.PATHS["holiday_daily"]); print(h.columns.tolist())
print(h.groupby("season")["stream_date"].agg(["min","max","size"]))
# 4. catalysts
c = pd.read_csv(os.path.join(root, "data_ext/calendar/catalysts.csv"))
print(c.columns.tolist()); c["date"]=pd.to_datetime(c["date"]); c["snap"]=pd.to_datetime(c["first_listed_snapshot"], errors="coerce")
print("rows", len(c), "snap notna", c.snap.notna().sum(), "snap>date", (c.snap>c.date).sum(), "snap NaN", c.snap.isna().sum())
print(c.groupby("type").agg(n=("date","size"), snap=("snap", lambda s: s.notna().sum()), dmin=("date","min"), dmax=("date","max")))
# 5. weekly lag vs resolution
e1 = ev.sort_values("tracking_week_fri")
e1["res_minus_weekend_h"] = (e1["resolution_time_utc"] - (e1["tracking_week_thu"] + pd.Timedelta(days=1))).dt.total_seconds()/3600
print(e1["res_minus_weekend_h"].describe())
print(e1[e1["res_minus_weekend_h"]>36][["event_id","rank","title_date","tracking_week_thu","resolution_time_utc","other_won","late_chart_flag","res_minus_weekend_h"]])
