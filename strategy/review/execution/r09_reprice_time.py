"""When does the market actually reprice on the daily print? Largest 5-minute mid move per event-day, 12:00-18:00 UTC."""
from common import *
ev = events(); p1 = prices1m(ev)
rows = []
for e in ev.itertuples():
    pe = p1[p1.event_id == e.event_id]
    for k in range(1, 7):
        day = e.tracking_week_fri + pd.Timedelta(days=k)
        w = pe[(pe.ts_utc >= day + pd.Timedelta(hours=12)) & (pe.ts_utc < day + pd.Timedelta(hours=18))]
        if w.empty: continue
        piv = w.pivot_table(index="ts_utc", columns="market_id", values="yes_mid").resample("1min").last().ffill()
        d5 = piv.diff(5).abs()
        mk = d5.max().idxmax(); t = d5[mk].idxmax(); mv = d5[mk].max()
        if not np.isfinite(mv): continue
        rows.append(dict(event_id=e.event_id, rank=e.rank, day=day, k=k, t_move=t, move=mv, minute=(t - day).total_seconds() / 60 - 5))
R = pd.DataFrame(rows)
big = R[R.move >= 0.10].copy()
big["hhmm"] = (big.minute // 60).astype(int).astype(str) + ":" + (big.minute % 60).astype(int).astype(str).str.zfill(2)
print("event-days with a >=10c 5-minute move between 12:00 and 18:00 UTC:", len(big), "of", len(R))
bins = [720, 840, 855, 870, 885, 900, 930, 960, 1080]
lab = ["12:00-14:00", "14:00-14:15", "14:15-14:30", "14:30-14:45", "14:45-15:00", "15:00-15:30", "15:30-16:00", "16:00-18:00"]
big["bin"] = pd.cut(big.minute, bins, labels=lab, right=False)
print(big.bin.value_counts().sort_index().to_string())
print("share starting at or after 14:30 (the fast decision time):", round((big.minute >= 870).mean(), 3), " at or after 14:15:", round((big.minute >= 855).mean(), 3))
post = big[big.day >= "2026-04-10"]
print("post 2026-04-10:", len(post), post.bin.value_counts().sort_index().to_dict())
print(big.sort_values("day").tail(25)[["event_id", "rank", "day", "hhmm", "move"]].to_string(index=False))
R.to_csv(HERE + "out_reprice_times.csv", index=False)
