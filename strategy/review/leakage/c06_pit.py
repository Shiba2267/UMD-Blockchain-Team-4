import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
g = pd.read_parquet(ROOT + "/backtest/out/decision_grid.parquet")
ev = data.load_events().set_index("event_id"); mk = data.load_markets(); out = data.load_outcomes()
pts = g.drop_duplicates(["event_id","feed","days_known"])[["event_id","feed","days_known","decision_time_utc"]]
pts = pts[pts.feed=="fast"]
rows_b, rows_c, rows_g = [], [], []
for r in pts.itertuples():
    if r.days_known == 0: continue
    sk = pit.streams_known(r.event_id, r.decision_time_utc, r.feed)
    m_ev = mk[mk.event_id==r.event_id]
    later = m_ev[m_ev.tradable_from_utc > r.decision_time_utc]
    b = sk[(sk.flag=="missing") & (~sk.is_listed)]
    if len(b):
        for s_ in b.song_key.unique():
            lm = later[later.song_key==s_]
            rows_b.append(dict(event_id=r.event_id, dk=r.days_known, song=s_, n_rows=int((b.song_key==s_).sum()),
                               listed_later_same_event=bool(len(lm)), later_won=bool(lm.won.any()) if len(lm) else None))
    c = sk[(sk.flag=="derived_exact") & sk.quality.astype(str).str.contains("below_top200")]
    if len(c):
        rows_c.append(dict(event_id=r.event_id, dk=r.days_known, n=len(c), n_listed=int(c.is_listed.sum())))
    w = sk[(sk.method=="weekly_total_minus_6_days")]
    if len(w):
        rows_g.append(dict(event_id=r.event_id, dk=r.days_known, n=len(w), n_listed=int(w.is_listed.sum()),
                           listed_songs=";".join(sorted(w[w.is_listed].song_key.unique()))[:120]))
B = pd.DataFrame(rows_b); C = pd.DataFrame(rows_c); G = pd.DataFrame(rows_g)
print("(b) streams_known rows flag=missing for songs NOT listed at t (fast feed, all training decisions):")
if len(B):
    print(" decisions:", B.groupby(["event_id","dk"]).ngroups, " events:", B.event_id.nunique(), " song-decisions:", len(B))
    print(" of which the song is listed LATER in the same event:", int(B.listed_later_same_event.sum()), " later-listed song won:", int((B.later_won==True).sum()))
    print(B.drop_duplicates(["event_id","song"]).to_string())
print("(c) in-week derived_exact cells with quality *below_top200* returned WITH a value:", 0 if C.empty else (int(C.n.sum()), "cells-decisions; listed:", int(C.n_listed.sum()), "events:", C.event_id.nunique()))
print("(g) in-week weekly_total_minus_6_days cells returned as knowable: decisions", len(G), "events", G.event_id.nunique() if len(G) else 0,
      "with a LISTED song:", int((G.n_listed>0).sum()) if len(G) else 0)
if len(G): print(G[G.n_listed>0].drop_duplicates(["event_id"]).to_string())
# (d) weekly history knowable before the chart was public
e = 250298; fri = ev.loc[e,"tracking_week_fri"]
for lab, t in (("k=0 Sat 12:00", fri+pd.Timedelta(days=1,hours=12)), ("k=1 fast Sat 14:30", fri+pd.Timedelta(days=1,hours=14,minutes=30)), ("k=1 kworb Sat 20:15", fri+pd.Timedelta(days=1,hours=20,minutes=15))):
    w = pit.weekly_history(t, event=e)
    print("(d)", lab, "t=", t, "latest weekly chart returned:", w.week_end_thursday.max().date(), "rows", int((w.week_end_thursday==w.week_end_thursday.max()).sum()),
          "| prev-week event 235086 resolved", ev.loc[235086,"resolution_time_utc"], "other_cause:", ev.loc[235086,"other_cause"])
# (e) history derived_approx kept under mask
res = []
d_all = data._raw_daily_song()
for eid, r in ev.iterrows():
    fri = r.tracking_week_fri; t0 = fri + pd.Timedelta(days=1, hours=12)
    h = pit.daily_history(t0, "fast", event=eid, approx_policy="mask", start=fri-pd.Timedelta(days=14))
    a = h[(h.flag=="derived_approx") & h.streams.notna()]
    if a.empty: continue
    # trailing: no exact/observed value of the song between the approx day and the tracking Friday
    ex = h[(h.flag!="derived_approx") & h.streams.notna()]
    last_exact = ex.groupby("song_key").stream_date.max()
    a = a.assign(last_exact=a.song_key.map(last_exact))
    tr = a[a.last_exact.isna() | (a.stream_date > a.last_exact)]
    listed = set(mk[mk.event_id==eid].song_key.dropna())
    # rank of song by last-week total
    lw = h[h.stream_date >= fri-pd.Timedelta(days=7)].groupby("song_key").streams.sum().rank(ascending=False)
    res.append(dict(event_id=eid, rank=r["rank"], fri=fri.date(), n_approx_kept=len(a), songs=a.song_key.nunique(), all_pit_safe=bool(a.pit_safe.all()),
                    n_trailing=len(tr), trailing_songs=tr.song_key.nunique(), trailing_listed=len(set(tr.song_key)&listed),
                    trailing_top10_lastweek=int((tr.drop_duplicates("song_key").song_key.map(lw)<=10).sum())))
E = pd.DataFrame(res)
print("(e) events whose 14-day history still contains derived_approx values under approx_policy='mask':", len(E), "of", len(ev))
print(E.to_string())
E.to_csv(ROOT + "/review/leakage/out/history_approx_kept_under_mask.csv", index=False)
