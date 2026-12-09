import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60)
e = events(); m = markets()
tr = e[(~e.is_holdout) & (e.status == "resolved") & (e["rank"] == 1)]
xw = pd.read_csv(S + "data_ext/xwalk/market_to_song.csv")[["market_id", "song_key"]]
mm = m[m.has_price_history].merge(xw, on="market_id", how="left")
d = pd.read_parquet(S + "data_ext/spotify/global_daily_song.parquet"); d["stream_date"] = pd.to_datetime(d.stream_date)
p1 = pd.read_parquet(S + "data_ext/pm/prices_1m/spotify_global.parquet")[["market_id", "ts_utc", "yes_mid"]]; p1["ts_utc"] = p1.ts_utc.astype("datetime64[ns]"); p1 = p1.sort_values("ts_utc")
p10 = pd.read_parquet(S + "data_ext/pm/prices_10m_all.parquet"); p10 = p10[p10.family == "spotify_global"][["market_id", "ts_utc", "yes_mid"]]; p10["ts_utc"] = p10.ts_utc.astype("datetime64[ns]"); p10 = p10.sort_values("ts_utc")
def mid_at(mk, t):
    for p, tol in ((p1, "15min"), (p10, "30min")):
        q = p[(p.market_id == mk) & (p.ts_utc <= t) & (p.ts_utc >= t - pd.Timedelta(tol))]
        if len(q): return q.yes_mid.iloc[-1]
    return np.nan
p1g = {k: g for k, g in p1.groupby("market_id")}; p10g = {k: g for k, g in p10.groupby("market_id")}
def mid_at(mk, t):
    for pg, tol in ((p1g, "15min"), (p10g, "30min")):
        g = pg.get(mk)
        if g is None: continue
        q = g[(g.ts_utc <= t) & (g.ts_utc >= t - pd.Timedelta(tol))]
        if len(q): return q.yes_mid.iloc[-1]
    return np.nan
for K in [1, 2, 3, 4]:
  for lag_name, lag in [("D+1 15:00", pd.Timedelta(hours=15)), ("D+1 20:00", pd.Timedelta(hours=20))]:
    rows = []
    for ev in tr.itertuples():
        t = ev.tracking_week_fri + pd.Timedelta(days=K) + lag
        if pd.notna(ev.resolution_time_utc) and t >= ev.resolution_time_utc: continue
        L = mm[(mm.event_id == ev.event_id) & (mm.tradable_from_utc <= t)].copy()
        if L.empty: continue
        L["mid"] = [mid_at(k, t) for k in L.market_id]
        s = L.mid.sum()
        if not (0.90 <= s <= 1.10): continue
        days = pd.date_range(ev.tracking_week_fri, periods=K)
        dd = d[d.stream_date.isin(days) & d.song_key.isin(L.song_key) & d.streams.notna()]
        w = dd.groupby("song_key").streams.agg(["sum", "size"]); w = w[w["size"] == K]
        if w.empty: continue
        lead = w["sum"].astype(float).idxmax(); r = L[L.song_key == lead].iloc[0]
        if pd.isna(r.mid): continue
        rows.append(dict(event_id=ev.event_id, week=ev.tracking_week_thu, lead=lead, p=r.mid, won=float(str(r.won) == "True")))
    R = pd.DataFrame(rows); R["edge"] = R.won - R.p
    rng = np.random.default_rng(0); bs = [R.edge.sample(len(R), replace=True, random_state=int(rng.integers(1e9))).mean() for _ in range(4000)]
    hol = R.week.between("2025-12-04", "2026-01-01")
    print(f"k={K} {lag_name}: n={len(R)} won={int(R.won.sum())} mean_price={R.p.mean():.3f} edge={100*R.edge.mean():+.1f}c boot CI ({100*np.percentile(bs,2.5):+.1f},{100*np.percentile(bs,97.5):+.1f}) t-p={stats.ttest_1samp(R.edge,0).pvalue:.3f} | ex-holiday n={int((~hol).sum())} edge={100*R.edge[~hol].mean():+.1f}c | post n={int((R.week>='2026-04-16').sum())} edge={100*R.edge[R.week>='2026-04-16'].mean():+.1f}c")
