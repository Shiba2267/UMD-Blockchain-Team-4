import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60)
e = events(); m = markets()
def check_grid(gpath, label, offs):
    g = pd.read_parquet(S + gpath)
    ev = e.set_index("event_id")
    # 1 decision times
    fri = g.event_id.map(ev.tracking_week_fri)
    exp = np.where(g.days_known == 0, fri + pd.Timedelta(days=1, hours=12),
                   fri + pd.to_timedelta(g.days_known, unit="D") + np.where(g.feed == "fast", pd.Timedelta(hours=14, minutes=15) + offs["fast"], pd.Timedelta(hours=20) + offs["kworb"]))
    print(label, "decision time matches my rule:", (pd.to_datetime(exp) == g.decision_time_utc.values).mean())
    # tracking week: last Thursday on/before title date
    td = ev.title_date; thu = td - pd.to_timedelta((td.dt.dayofweek - 3) % 7, unit="D")
    print(label, "tracking thu == last Thu on/before title:", (thu == ev.tracking_week_thu).mean(), " fri==thu-6:", ((ev.tracking_week_thu - pd.Timedelta(days=6)) == ev.tracking_week_fri).mean())
    # 2 mids from raw prices
    p1 = pd.read_parquet(S + "data_ext/pm/prices_1m/spotify_global.parquet"); p10 = pd.read_parquet(S + "data_ext/pm/prices_10m_all.parquet")
    p10 = p10[p10.family == "spotify_global"]
    def prep(p):
        p = p[["market_id", "ts_utc", "yes_mid"]].copy(); p["ts_utc"] = p.ts_utc.astype("datetime64[ns]"); return p.sort_values("ts_utc")
    p1, p10 = prep(p1), prep(p10)
    # all listed markets per event at each decision point
    pts = g[["event_id", "feed", "days_known", "decision_time_utc"]].drop_duplicates()
    mm = m[m.has_price_history][["event_id", "market_id", "tradable_from_utc"]]
    q = pts.merge(mm, on="event_id"); q = q[q.tradable_from_utc <= q.decision_time_utc].sort_values("decision_time_utc")
    a = pd.merge_asof(q, p1.rename(columns={"ts_utc": "t1", "yes_mid": "m1"}), left_on="decision_time_utc", right_on="t1", by="market_id", tolerance=pd.Timedelta("15min"))
    a = pd.merge_asof(a, p10.rename(columns={"ts_utc": "t10", "yes_mid": "m10"}), left_on="decision_time_utc", right_on="t10", by="market_id", tolerance=pd.Timedelta("30min"))
    a["mid_me"] = a.m1.fillna(a.m10)
    s = a.groupby(["event_id", "feed", "days_known"]).agg(sum_me=("mid_me", "sum"), n_listed_me=("market_id", "size"), n_mid_me=("mid_me", "count")).reset_index()
    a = a.merge(s, on=["event_id", "feed", "days_known"]); a["coh_me"] = a.sum_me.between(0.90, 1.10)
    j = g.merge(a[KEYS + ["mid_me", "sum_me", "coh_me", "n_listed_me", "n_mid_me"]], on=KEYS, how="left")
    print(label, "grid rows", len(g), "| my listed rows", len(a), "| rows w/ my mid", a.mid_me.notna().sum())
    print("  mid equal:", np.isclose(j.mid, j.mid_me).mean(), " max abs diff", (j.mid - j.mid_me).abs().max(), " sum equal:", np.isclose(j.sum_mid_listed, j.sum_me).mean(), " coherent equal:", (j.coherent == j.coh_me).mean(), " my coherent rows:", int(j.coh_me.sum()), "grid coherent:", int(g.coherent.sum()))
    bad = j[j.coherent != j.coh_me]
    if len(bad): print(bad[KEYS + ["mid", "mid_me", "sum_mid_listed", "sum_me", "n_listed", "n_listed_me", "n_listed_with_mid", "n_mid_me"]].head(10).to_string())
    # coherent books with missing mids for some listed markets?
    part = g[g.coherent & (g.n_listed_with_mid < g.n_listed)]
    print("  coherent rows where some listed market has no mid:", len(part), "events", part.event_id.nunique())
    return g
check_grid("backtest/out/decision_grid.parquet", "TRAIN base", {"fast": pd.Timedelta("15min"), "kworb": pd.Timedelta("15min")})
check_grid("backtest/out/decision_grid_HOLDOUT.parquet", "HOLDOUT base", {"fast": pd.Timedelta("15min"), "kworb": pd.Timedelta("15min")})
check_grid("backtest/out/decision_grid_HOLDOUT_late.parquet", "HOLDOUT late", {"fast": pd.Timedelta("165min"), "kworb": pd.Timedelta("6h")})
