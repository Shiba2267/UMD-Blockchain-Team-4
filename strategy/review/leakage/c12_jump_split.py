"""Does the models' apparent advantage sit on days where the market repriced AFTER the assumed decision time?
Training events only."""
import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 400)
mk = data.load_markets(); ev = data.load_events(); out = data.load_outcomes()
assert not ev.is_holdout.any()
p1 = data.load_prices("1m")
p1i = {k: v.drop_duplicates("ts_utc").set_index("ts_utc").yes_mid.sort_index() for k, v in p1.groupby("market_id")}
rows = []
for e in ev.itertuples():
    ms = mk[mk.event_id == e.event_id].market_id.tolist()
    for k in range(1, 7):
        day = e.tracking_week_fri + pd.Timedelta(days=k)
        idx = pd.date_range(day + pd.Timedelta(hours=12), day + pd.Timedelta(hours=23, minutes=55), freq="5min")
        best, bt = 0.0, pd.NaT
        for m in ms:
            s = p1i.get(m)
            if s is None: continue
            v = s.reindex(s.index.union(idx)).ffill().reindex(idx)
            d = v.diff().abs()
            d[idx > e.resolution_time_utc] = np.nan
            if d.notna().any() and d.max() > best:
                best, bt = float(d.max()), d.idxmax()
        rows.append(dict(event_id=e.event_id, days_known=k, jump=best, jump_time=bt,
                         jump_hhmm=(bt.strftime("%H:%M") if pd.notna(bt) else None), jump_h=(bt - day).total_seconds()/3600 if pd.notna(bt) else np.nan))
J = pd.DataFrame(rows)
J.to_csv(ROOT + "/review/leakage/out/day_jumps.csv", index=False)
big = J[J.jump >= 0.10]
print("event-days:", len(J), " with a single 5-minute mid move >= 10c between 12:00 and 24:00 UTC:", len(big), "in", big.event_id.nunique(), "events")
print("time of that move (UTC hour bins):"); print(pd.cut(big.jump_h, [12, 14, 14.25, 14.5, 14.75, 15, 15.5, 16, 17, 18, 20, 20.25, 24], right=True).value_counts(sort=False).to_string())
def cls(feed, r):
    if r.days_known == 0: return "dk0"
    if not r.jump >= 0.10: return "no_jump_day"
    cut = 14.5 if feed == "fast" else 20.25
    return "jump_AFTER_decision" if r.jump_h > cut + 1e-9 else "jump_before_decision"
g = pd.read_parquet(ROOT + "/backtest/out/decision_grid.parquet")
g = g.merge(out[["market_id","won"]], on="market_id").merge(J, on=["event_id","days_known"], how="left")
g["cls"] = [cls(f, r) for f, r in zip(g.feed, g.itertuples())]
print(g[g.days_known>0].drop_duplicates(["event_id","feed","days_known"]).groupby(["feed","cls"]).size().unstack())
def ll(p, y):
    p = np.clip(p, 0.001, 0.999); return -(y*np.log(p) + (1-y)*np.log(1-p))
rng = np.random.default_rng(7)
def boot(d, col):
    wk = d.groupby("week_key")[col].agg(["sum","size"])
    if len(wk) < 3: return (np.nan, np.nan)
    a = wk.to_numpy(); n = len(a); bs = []
    for _ in range(2000):
        i = rng.integers(0, n, n); bs.append(a[i,0].sum()/a[i,1].sum())
    return tuple(np.percentile(bs, [2.5, 97.5]))
for m in ("m1_projection","m2_dynamics","m3_market_blend","baseline_rank_rule"):
    pr = pd.read_parquet(f"{ROOT}/models/{m}/preds.parquet")[["event_id","market_id","feed","days_known","p_model"]]
    x = g.merge(pr, on=["event_id","market_id","feed","days_known"])
    x = x[x.coherent & x.tradable & x.mid.notna()].copy()
    x["dll"] = ll(x.p_model.to_numpy(), x.won.astype(float).to_numpy()) - ll(x.mid.to_numpy(), x.won.astype(float).to_numpy())
    print("=====", m, "coherent rows: log loss model - mid (negative = model better), week-clustered 95% CI")
    for feed in ("fast","kworb"):
        xf = x[x.feed==feed]
        lo, hi = boot(xf, "dll")
        print(f"  {feed} ALL rows n={len(xf)} diff={xf.dll.mean():+.4f} ({lo:+.4f}..{hi:+.4f})")
        for c, d in xf.groupby("cls"):
            lo, hi = boot(d, "dll")
            print(f"     {c:22s} rows={len(d):5d} decisions={d.drop_duplicates(['event_id','days_known']).shape[0]:4d} weeks={d.week_key.nunique():3d} diff={d.dll.mean():+.4f} ({lo:+.4f}..{hi:+.4f})  share of total sum={d.dll.sum()/xf.dll.sum():+.2f}")
        d = xf[xf.cls!="jump_AFTER_decision"]; lo, hi = boot(d, "dll")
        print(f"     EXCLUDING jump_AFTER   rows={len(d):5d} diff={d.dll.mean():+.4f} ({lo:+.4f}..{hi:+.4f})")
# trades
tf = {"m1_projection": ROOT+"/models/m1_projection/out/trades_exec_0.05.csv", "m1_projection quote": ROOT+"/models/m1_projection/out/trades_quote_0.05.csv",
      "m2_dynamics": ROOT+"/models/m2_dynamics/out/trades_exec_05.csv", "m2_dynamics quote": ROOT+"/models/m2_dynamics/out/trades_quote_05.csv",
      "baseline_rank_rule": ROOT+"/backtest/out/baseline_rank_rule_trades.csv", "baseline_rank_rule quote": ROOT+"/backtest/out/baseline_rank_rule_quote_trades.csv"}
T = {k: pd.read_csv(f) for k, f in tf.items()}
m3 = pd.read_csv(ROOT+"/models/m3_market_blend/trades_all_runs.csv")
T["m3_market_blend"] = m3[(m3.trigger=="exec")&(m3.threshold==0.05)]; T["m3_market_blend quote"] = m3[(m3.trigger=="quote")&(m3.threshold==0.05)]
print("===== trades (threshold 0.05) split by class")
for k, t in T.items():
    t = t.merge(J, on=["event_id","days_known"], how="left")
    t["cls"] = [cls(f, r) for f, r in zip(t.feed, t.itertuples())]
    s = t.groupby(["feed","cls"]).agg(n=("pnl_usd","size"), wins=("won","sum"), pnl_usd=("pnl_usd","sum"), cost=("cost_usd","sum"), pps=("pnl_per_share","mean")).round(3)
    tot = t.groupby("feed").agg(n=("pnl_usd","size"), pnl_usd=("pnl_usd","sum"), pps=("pnl_per_share","mean")).round(3)
    print("---", k); print(s.to_string()); print(tot.to_string())
    a = t[(t.cls=="jump_AFTER_decision")]
    if len(a): print(a[["feed","event_id","label","days_known","decision_time_utc","jump_hhmm","jump","p_model","mid","price","exec_source","cost_usd","won","pnl_usd"]].to_string())
