import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
pd.set_option("display.width",250); pd.set_option("display.max_columns",60); pd.set_option("display.max_rows",300)
from backtest import data, pit, grid
ev = data.load_events(); mk = data.load_markets()
g = grid.load_grid()
# for each event at k=0 (fast): listed songs and their prior-week status in history
rows=[]
for eid, r in g[(g.feed=="fast")].groupby("event_id"):
    k0 = r.days_known.min(); rr = r[r.days_known==k0]
    t = rr.decision_time_utc.iloc[0]; e = data.get_event(eid); F = e.tracking_week_fri
    h = pit.daily_history(t, "fast", event=eid, start=F-pd.Timedelta(days=7))
    for sk_ in rr.song_key:
        x = h[h.song_key==sk_]
        rows.append(dict(eid=eid, F=F.date(), k0=k0, song=sk_, n_rows=len(x), n_val=int(x.streams.notna().sum()), n_off=int(x.known_off_chart.sum()), anyhist=None))
df = pd.DataFrame(rows)
print(df.groupby(["n_val","n_off"]).size())
print(df[(df.n_val==0)].head(60).to_string())
h = pit.daily_history(pd.Timestamp("2026-11-01"), "fast")
m = h[h.flag=="missing"]
print(m.method.value_counts()); print(m.quality.value_counts()); print(m.off_chart_basis.value_counts()); print(m.not_yet_published.value_counts())
print(m.upper_bound_streams.notna().mean())
print(h.groupby("stream_date").day_has_full_top200.max().mean())
