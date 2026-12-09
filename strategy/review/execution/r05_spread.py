from common import *
ev = events(); tp = tape(ev); p1 = prices1m(ev)
st = pd.read_csv(S + "backtest/out/spread_table.csv")
EDGES = [0.0, 0.02, 0.05, 0.10, 0.30, 0.70, 0.90, 0.98, 1.0000001]
# ---------- (1) forensic on market 5219996 -------------------------------------------------
m = 5219996
f = tp[(tp.market_id == m)]
pm = p1[p1.market_id == m]
print("market 5219996: first 1m price", pm.ts_utc.min(), " n taker fills", int(f.is_taker.sum()))
tk = f[f.is_taker & (f.ts_utc < "2026-10-08 16:00")]
rows = []
for r in tk.itertuples():
    b = pm[pm.ts_utc < r.ts_utc - pd.Timedelta(seconds=30)]
    rows.append((r.ts_utc, r.wallet[:8], r.side, r.outcome, round(r.size_shares, 1), round(r.py, 4), r.ydir, b.yes_mid.iloc[-1] if len(b) else np.nan))
print(pd.DataFrame(rows, columns=["ts", "wallet", "side", "outcome", "shares", "py", "ydir", "mid_before"]).to_string(index=False))
x = pm[(pm.ts_utc >= "2026-10-03") & (pm.ts_utc < "2026-10-08 15:00")].set_index("ts_utc").yes_mid.resample("6h").agg(["first", "min", "max"])
print(x.to_string())

# ---------- (2) effective half spread paid by takers, training tape ------------------------
tk = tp[tp.is_taker].sort_values("ts_utc").copy(); tk["market_id"] = tk.market_id.astype("int64"); p1["market_id"] = p1.market_id.astype("int64")
tk["t_ref"] = tk.ts_utc - pd.Timedelta(seconds=61)       # mid sampled at least one minute before the fill
pp = p1.rename(columns={"ts_utc": "mid_ts", "yes_mid": "mid_before"})[["market_id", "mid_ts", "mid_before"]].sort_values("mid_ts")
tk = pd.merge_asof(tk.sort_values("t_ref"), pp, left_on="t_ref", right_on="mid_ts", by="market_id", direction="backward", tolerance=pd.Timedelta(minutes=10))
tk = tk.dropna(subset=["mid_before"])
tk["eff_hs"] = tk.ydir * (tk.py - tk.mid_before)
tk["bucket"] = np.clip(np.searchsorted(EDGES, tk.mid_before.values, side="right") - 1, 0, 7)
evm = ev.set_index("event_id")
tk["fri"] = tk.event_id.map(evm.tracking_week_fri); tk["res"] = tk.event_id.map(evm.resolution_time_utc)
tk = tk[(tk.ts_utc >= tk.fri + pd.Timedelta(days=1)) & (tk.ts_utc < tk.fri + pd.Timedelta(days=7))]   # the grid's decision span Sat..Thu
tk["post"] = tk.fri >= pd.Timestamp("2026-04-10")
def wq(d):
    return pd.Series(dict(n=len(d), n_mk=d.market_id.nunique(), med=d.eff_hs.median(), mean=d.eff_hs.mean(), p25=d.eff_hs.quantile(.25), p75=d.eff_hs.quantile(.75),
                          usd_w_mean=np.average(d.eff_hs, weights=d.usd.clip(lower=1e-9))))
b = tk[tk.ydir == 1].groupby("bucket").apply(wq)
b["fallback_hs"] = st.half_spread.values[b.index]; b["level"] = st.price_level.values[b.index]
print("\nTaker YES-adding fills, Sat..Thu of the tracking week: fill price minus the mid >=1 min earlier, by mid bucket")
print(b.round(4).to_string())
b2 = tk[(tk.ydir == 1) & tk.post].groupby("bucket").apply(wq); b2["fallback_hs"] = st.half_spread.values[b2.index]
print("\nsame, post 2026-04-10 events only"); print(b2.round(4).to_string())
# per market-hour first fill (one obs per market x hour) to avoid large-trader weighting
tk["hour"] = tk.ts_utc.dt.floor("h")
ff = tk[tk.ydir == 1].sort_values("ts_utc").groupby(["market_id", "hour"]).head(1)
b3 = ff.groupby("bucket").apply(wq); b3["fallback_hs"] = st.half_spread.values[b3.index]
print("\nsame, first fill per market-hour only"); print(b3.round(4).to_string())

# ---------- (3) live books (holdout-period; cost statistics only) ---------------------------
bk = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(D + "live/books/*.parquet"))], ignore_index=True)
bk = bk[(~bk.is_other.astype(bool)) & (~bk.is_placeholder.astype(bool))]
print("\nbooks rows", len(bk), "snapshots", bk.ts_utc.nunique(), "states", bk.book_state.value_counts().to_dict())
two = bk[bk.book_state == "two_sided"].copy()
two["bucket"] = np.clip(np.searchsorted(EDGES, two.mid_book.values, side="right") - 1, 0, 7)
two["hs"] = two.spread / 2
def cost_to_buy(r, usd):
    need = usd; paid = 0.0; sh = 0.0
    for i in range(1, 6):
        px, sz = r[f"ask_px_{i}"], r[f"ask_sz_{i}"]
        if pd.isna(px) or pd.isna(sz): break
        take = min(sz, need / px); paid += take * px; sh += take; need -= take * px
        if need <= 1e-9: break
    return (paid / sh if sh > 0 else np.nan, paid)
for usd in (25.0, 100.0):
    cc = two.apply(lambda r: cost_to_buy(r, usd), axis=1)
    two[f"vw{int(usd)}"] = [c[0] for c in cc]; two[f"got{int(usd)}"] = [c[1] for c in cc]
    two[f"slip{int(usd)}"] = two[f"vw{int(usd)}"] - two.mid_book
two["ask1_usd"] = two.ask_px_1 * two.ask_sz_1
for nm, d in (("ALL families", two), ("spotify_global", two[two.family == "spotify_global"]), ("coherent events only, all families", two[two.event_coherent.astype(bool)])):
    t = d.groupby("bucket").agg(n_rows=("hs", "size"), n_tok=("token_id", "nunique"), hs_med=("hs", "median"), hs_p75=("hs", lambda s: s.quantile(.75)), hs_max=("hs", "max"),
                                ask1_usd_med=("ask1_usd", "median"), slip25_med=("slip25", "median"), slip25_p75=("slip25", lambda s: s.quantile(.75)),
                                got25_med=("got25", "median"), slip100_med=("slip100", "median"), got100_med=("got100", "median"))
    t["fallback_hs"] = st.half_spread.values[t.index]; t["level"] = st.price_level.values[t.index]
    print("\n", nm); print(t.round(4).to_string())
lo = two[(two.mid_book >= 0.005) & (two.mid_book < 0.02)]
print("\nbooks, mid in [0.005,0.02):", len(lo), "rows", lo.token_id.nunique(), "tokens; best_ask q:", lo.best_ask.quantile([.25, .5, .75]).to_dict(), " ask-mid med", (lo.best_ask - lo.mid_book).median(),
      " ask_sz_1 (shares) med", lo.ask_sz_1.median(), " ask1 usd med", lo.ask1_usd.median())
print("book mid vs midpoint_api max diff:", (two.mid_book - two.midpoint_api.astype(float)).abs().max())
