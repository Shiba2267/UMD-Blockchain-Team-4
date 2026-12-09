"""Hand recomputation of the 10 biggest winning simulated positions from the raw tape."""
from common import *
ev = events(); tp = tape(ev); p1 = prices1m(ev)
X = pd.read_parquet(HERE + "out_trades_recomputed.parquet")
U = X.sort_values("pnl_usd", ascending=False).drop_duplicates(["feed", "event_id", "market_id", "decision_time_utc"])
top = U.head(10)
tk = tp[tp.is_taker]
for r in top.itertuples(index=False):
    users = X[(X.feed == r.feed) & (X.event_id == r.event_id) & (X.market_id == r.market_id) & (X.decision_time_utc == r.decision_time_utc)]
    print("=" * 150)
    print(f"event {r.event_id} rank {r.rank} mkt {r.market_id} '{r.label}' feed {r.feed} dk {r.days_known} t={r.decision_time_utc} src={r.exec_source} mid={r.mid:.4f} price={r.price:.4f} cost={r.cost_usd:.2f} shares={r.shares:.2f} fee={r.fee_usd:.3f} won={r.won} pnl={r.pnl_usd:.2f}")
    print("   used by:", sorted(set(users.model + "/" + users.trigger + "/" + users.threshold.astype(str))))
    t0 = r.decision_time_utc; t1 = min(t0 + pd.Timedelta(minutes=60), r.res_time)
    f = tk[(tk.market_id == r.market_id) & (tk.ts_utc >= t0) & (tk.ts_utc < t1)]
    fb = f[f.ydir == 1]
    if len(fb):
        print(fb[["ts_utc", "wallet", "side", "outcome", "size_shares", "price_token", "py", "usd"]].assign(wallet=fb.wallet.str[:8]).to_string(index=False))
        vw = (fb.size_shares * fb.py).sum() / fb.size_shares.sum(); cap = (fb.size_shares * fb.py).sum()
        cost = min(100, cap); sh = cost / vw; fee = sh * 0.01 * vw * (1 - vw) if r.fee_flag else 0
        print(f"   HAND: vwap={vw:.4f} cap=${cap:.2f} cost=${cost:.2f} shares={sh:.2f} fee=${fee:.3f} pnl=${sh * r.r_won - cost - fee:.2f}   n_wallets={fb.wallet.nunique()} first fill {(fb.ts_utc.iloc[0]-t0).total_seconds()/60:.1f} min after t; first px {fb.py.iloc[0]:.3f}")
    else:
        print("   NO taker Yes-adding fill in window. price = mid + fallback half spread; capacity assumed", r.capacity_usd)
        allb = tk[(tk.market_id == r.market_id) & (tk.ydir == 1)]
        prev = allb[allb.ts_utc < t0].tail(1); nxt = allb[allb.ts_utc >= t1].head(1)
        for nm, d in (("prev buy", prev), ("next buy", nxt)):
            if len(d): print(f"   {nm}: {d.ts_utc.iloc[0]} px {d.py.iloc[0]:.3f} sh {d.size_shares.iloc[0]:.1f}  ({(d.ts_utc.iloc[0]-t0).total_seconds()/3600:+.1f} h)")
            else: print(f"   {nm}: none")
    m = p1[(p1.market_id == r.market_id)]
    for dt in (-60, -10, 0, 10, 30, 60, 180):
        mm = m[m.ts_utc <= t0 + pd.Timedelta(minutes=dt)]
        print(f"   mid t{dt:+d}m = {mm.yes_mid.iloc[-1] if len(mm) else float('nan'):.4f}", end=";")
    print()
    fs = f[f.ydir == -1]
    print(f"   sell-side taker fills in window: n={len(fs)} sh={fs.size_shares.sum():.1f} vwap={(fs.size_shares*fs.py).sum()/max(fs.size_shares.sum(),1e-9):.4f}")
