import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 400)
mk = data.load_markets(); ev = data.load_events()
p1 = data.load_prices("1m"); p10 = data.load_prices("10m")
for nm, p in (("1m", p1), ("10m", p10)):
    x = p[p.market_id.isin([5219996]) & (p.ts_utc >= "2026-10-08 14:00") & (p.ts_utc <= "2026-10-08 16:00")]
    print(nm, len(x)); print(x.iloc[::(6 if nm=="1m" else 1)].to_string())
# systematic: when does the market reprice? per event-day, minute (10m grid from 1m data) by which half of the
# day's 12:00->22:00 absolute mid move (summed over the event's markets) has happened
rows = []
p1i = {k: v.set_index("ts_utc").yes_mid for k, v in p1.groupby("market_id")}
for e in ev.itertuples():
    ms = mk[mk.event_id == e.event_id].market_id.tolist()
    for k in range(1, 7):
        day = e.tracking_week_fri + pd.Timedelta(days=k)
        t0, t1 = day + pd.Timedelta(hours=12), day + pd.Timedelta(hours=22)
        if e.resolution_time_utc < t1: continue
        idx = pd.date_range(t0, t1, freq="5min")
        M = []
        for m in ms:
            s = p1i.get(m)
            if s is None: continue
            s = s[~s.index.duplicated()].sort_index()
            v = s.reindex(s.index.union(idx)).ffill().reindex(idx)
            if v.notna().all(): M.append(v.to_numpy())
        if not M: continue
        M = np.array(M)
        net = np.abs(M[:, -1] - M[:, 0])
        j = int(np.argmax(net))
        if net[j] < 0.10: continue          # a day with a real repricing of at least 10c in one market
        path = (M[j] - M[j, 0]) / (M[j, -1] - M[j, 0])
        half = idx[int(np.argmax(path >= 0.5))]
        first = idx[int(np.argmax(path >= 0.2))]
        rows.append(dict(event_id=e.event_id, rank=e.rank, day=day.date(), k=k, market=ms[j], net=round(float(M[j,-1]-M[j,0]),3),
                         t20=first.strftime("%H:%M"), t50=half.strftime("%H:%M"), h50=half.hour + half.minute/60,
                         mid_1430=round(float(M[j, list(idx).index(day+pd.Timedelta(hours=14,minutes=30))]),3), mid_start=round(float(M[j,0]),3), mid_end=round(float(M[j,-1]),3)))
R = pd.DataFrame(rows)
R["us_dst"] = (pd.to_datetime(R.day) >= "2026-03-08") & (pd.to_datetime(R.day) < "2026-11-01")
R["frac_done_by_1430"] = (R.mid_1430 - R.mid_start) / (R.mid_end - R.mid_start)
R.to_csv(ROOT + "/review/leakage/out/repricing_times.csv", index=False)
print("event-days with a >=10c move between 12:00 and 22:00 UTC:", len(R), "events", R.event_id.nunique())
b = pd.cut(R.h50, [11.9, 14.0, 14.25, 14.5, 15.0, 15.5, 16.0, 18.0, 20.0, 22.1], right=False)
print(pd.crosstab(b, R.us_dst))
print("share with half-move time strictly after 14:30:", round((R.h50 > 14.5).mean(), 3), " after 14:15:", round((R.h50 > 14.25).mean(),3))
print("median fraction of the day's move already done at 14:30:", round(R.frac_done_by_1430.median(), 3), " share of days with <20% done at 14:30:", round((R.frac_done_by_1430 < 0.2).mean(), 3))
print(R.groupby("us_dst").agg(n=("h50","size"), med_h50=("h50","median"), after_1430=("h50", lambda s: (s>14.5).mean()), lt20_done=("frac_done_by_1430", lambda s: (s<0.2).mean())))
print(R.groupby("k").agg(n=("h50","size"), med_h50=("h50","median"), after_1430=("h50", lambda s: (s>14.5).mean()), lt20_done=("frac_done_by_1430", lambda s: (s<0.2).mean())))
print(R.sort_values("day").to_string())
