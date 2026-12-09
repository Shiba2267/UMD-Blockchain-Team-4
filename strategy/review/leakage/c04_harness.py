import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
g = pd.read_parquet(ROOT + "/backtest/out/decision_grid.parquet")
ev = data.load_events(); mk = data.load_markets(); out = data.load_outcomes()
print("grid rows", len(g), "cols with outcome-like names:", [c for c in g.columns if any(s in c for s in ("won","winner","resol","other"))])
# (a) independent mid check from raw price files
p1 = pd.read_parquet(ROOT + "/data_ext/pm/prices_1m/spotify_global.parquet", columns=["market_id","ts_utc","yes_mid"])
p10 = pd.read_parquet(ROOT + "/data_ext/pm/prices_10m_all.parquet", columns=["market_id","family","ts_utc","yes_mid"])
p10 = p10[p10.family=="spotify_global"]
for p in (p1,p10):
    p["ts_utc"] = pd.to_datetime(p["ts_utc"], utc=True).dt.tz_localize(None).astype("datetime64[ns]")
print("mid_ts > decision:", int((g.mid_ts_utc > g.decision_time_utc).sum()), " tradable_from > decision:", int((g.tradable_from_utc > g.decision_time_utc).sum()))
bad = 0; chk = 0
gi = {k: v.sort_values("ts_utc") for k, v in p1.dropna(subset=["yes_mid"]).groupby("market_id")}
g10 = {k: v.sort_values("ts_utc") for k, v in p10.dropna(subset=["yes_mid"]).groupby("market_id")}
samp = g.sample(1500, random_state=1)
for r in samp.itertuples():
    t = r.decision_time_utc; exp = np.nan
    a = gi.get(r.market_id)
    if a is not None:
        a = a[(a.ts_utc <= t) & (a.ts_utc >= t - pd.Timedelta(minutes=15))]
        if len(a): exp = a.yes_mid.iloc[-1]
    if np.isnan(exp):
        b = g10.get(r.market_id)
        if b is not None:
            b = b[(b.ts_utc <= t) & (b.ts_utc >= t - pd.Timedelta(minutes=30))]
            if len(b): exp = b.yes_mid.iloc[-1]
    chk += 1
    if not (abs(exp - r.mid) < 1e-9 or (np.isnan(exp) and np.isnan(r.mid))): bad += 1
print("independent mid recompute: checked", chk, "mismatch", bad)
# first price really = tradable_from
fp = pd.concat([p1, p10[["market_id","ts_utc","yes_mid"]]]).dropna(subset=["yes_mid"]).groupby("market_id")["ts_utc"].min()
x = mk.set_index("market_id")["tradable_from_utc"].to_frame().join(fp.rename("first_px"))
print("tradable_from later than first raw price (would hide early prices) n=", int((x.tradable_from_utc > x.first_px + pd.Timedelta(minutes=1)).sum()),
      " earlier than first raw price n=", int((x.tradable_from_utc < x.first_px - pd.Timedelta(minutes=11)).sum()))
# (a2) tape window check on tape rows
tp = data.load_tape(taker_only=True)
tb = tp[tp.yes_dir > 0]
bad = 0; n = 0
for r in g[g.exec_yes_buy_source=="tape"].sample(200, random_state=2).itertuples():
    f = tb[(tb.market_id==r.market_id) & (tb.ts_utc >= r.decision_time_utc) & (tb.ts_utc < r.window_end_utc)]
    v = (f.size_shares*f.price_yes).sum()/f.size_shares.sum() if len(f) else np.nan
    n += 1; bad += not abs(v - r.exec_yes_buy) < 1e-9
print("tape exec recompute: checked", n, "mismatch", bad)
# (e) conditioning on future flow: realised edge of Yes-buy rows with / without a taker fill in the next hour
gg = g.merge(out[["market_id","won"]], on="market_id")
gg = gg[gg.coherent & gg.tradable]
for feed in ("fast","kworb"):
    a = gg[(gg.feed==feed)]
    t_ = a[a.exec_yes_buy_source=="tape"]; nt = a[a.exec_yes_buy_source!="tape"]
    print(feed, "coherent rows: tape-fill rows n=%d weeks=%d mean(won-mid)=%.4f mean(won-exec)=%.4f | no-fill rows n=%d mean(won-mid)=%.4f" % (
        len(t_), t_.week_key.nunique(), (t_.won-t_.mid).mean(), (t_.won-t_.exec_yes_buy).mean(), len(nt), (nt.won-nt.mid).mean()))
    w = t_.cap_yes_buy_usd.clip(upper=100)
    print("   flow-weighted (min(flow,100)) mean(won-exec) on tape rows = %.4f ; rows mid in [0.1,0.9]: n=%d mean(won-exec)=%.4f, no-fill n=%d mean(won-mid)=%.4f" % (
        ((t_.won-t_.exec_yes_buy)*w).sum()/w.sum(), ((t_.mid>0.1)&(t_.mid<0.9)).sum(), (t_.won-t_.exec_yes_buy)[(t_.mid>0.1)&(t_.mid<0.9)].mean(),
        ((nt.mid>0.1)&(nt.mid<0.9)).sum(), (nt.won-nt.mid)[(nt.mid>0.1)&(nt.mid<0.9)].mean()))
