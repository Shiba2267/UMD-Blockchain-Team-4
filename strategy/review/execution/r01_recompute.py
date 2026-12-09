"""Recompute every simulated trade from raw tape / raw 1m mids / raw outcomes. Training events only."""
from common import *
ev = events(); ma = markets(ev); tp = tape(ev); p1 = prices1m(ev)
print("events", len(ev), "tape rows", len(tp))
# sanity of the tape's own columns vs independent ones
print("price_yes mismatch", (np.abs(tp.py - tp.price_yes) > 1e-9).sum(), " yes_dir mismatch", (tp.ydir != tp.yes_dir).sum())
print("tx with !=1 taker row:", (tp.groupby("tx_hash").is_taker.sum() != 1).sum(), "of", tp.tx_hash.nunique())
T = all_trades()
print(T.groupby(["model", "trigger", "threshold", "feed"]).agg(n=("pnl_usd", "size"), pnl=("pnl_usd", "sum"), cost=("cost_usd", "sum"), pps=("pnl_per_share", "mean")).round(3).to_string())
print("sides:", T.side.value_counts().to_dict(), " holdout rows:", int(T.is_holdout.sum()))
print("dups per (file,trigger,threshold,feed,event,market):", int(T.duplicated(["file", "trigger", "threshold", "feed", "event_id", "market_id"]).sum()))
assert T.event_id.isin(ev.event_id).all()
res = ev.set_index("event_id").resolution_time_utc
tk = tp[tp.is_taker]
st = pd.read_csv(S + "backtest/out/spread_table.csv")
resol = pd.read_csv(D + "pm/resolutions.csv"); resol = resol[resol.market_id.isin(ma.market_id)]
won_raw = ma.set_index("market_id").won
uma = resol.set_index("market_id").uma_price.astype(float)
feeflag_ev = ev.set_index("event_id").fee_flag.astype(bool)
feeflag_mk = ma.set_index("market_id").fees_enabled.astype(bool)
g1 = {m: d for m, d in p1.groupby("market_id")}
gt = {m: d for m, d in tk.groupby("market_id")}
rows = []
U = T.drop_duplicates(["feed", "event_id", "market_id", "decision_time_utc"])[["feed", "event_id", "market_id", "decision_time_utc"]]
for r in U.itertuples(index=False):
    t0 = r.decision_time_utc; t1 = min(t0 + pd.Timedelta(minutes=60), res[r.event_id])
    f = gt.get(r.market_id)
    f = f[(f.ts_utc >= t0) & (f.ts_utc < t1) & (f.ydir == 1)] if f is not None else None
    pm = g1[r.market_id]; pm = pm[pm.ts_utc <= t0]
    mid = pm.yes_mid.iloc[-1] if len(pm) else np.nan; age = (t0 - pm.ts_utc.iloc[-1]).total_seconds() if len(pm) else np.nan
    first_px = g1[r.market_id].ts_utc.min()
    if f is not None and len(f):
        px = (f.size_shares * f.py).sum() / f.size_shares.sum(); cap = (f.size_shares * f.py).sum(); src = "tape"
        first_fill_px = f.py.iloc[0]; first_fill_delay = (f.ts_utc.iloc[0] - t0).total_seconds(); nf = len(f)
        nbuyyes = int(((f.side == "BUY") & (f.outcome == "Yes")).sum())
        pmin, pmax = f.py.min(), f.py.max()
    else:
        b = np.clip(np.searchsorted(st.lo.values, mid, side="right") - 1, 0, len(st) - 1)
        px = min(max(mid + st.half_spread.values[b], 0.001), 0.999); cap = np.nan; src = "no_tape_fill"
        first_fill_px = np.nan; first_fill_delay = np.nan; nf = 0; nbuyyes = 0; pmin = pmax = np.nan
    w = won_raw[r.market_id]
    rows.append(dict(feed=r.feed, event_id=r.event_id, market_id=r.market_id, decision_time_utc=t0, r_price=px, r_src=src, r_cap=cap,
                     r_mid=mid, r_mid_age=age, r_first_px_ts=first_px, r_won=bool(w), r_uma=uma.get(r.market_id, np.nan),
                     r_fee_ev=feeflag_ev[r.event_id], r_fee_mk=feeflag_mk[r.market_id], first_fill_px=first_fill_px,
                     first_fill_delay=first_fill_delay, nf=nf, nbuyyes=nbuyyes, pmin=pmin, pmax=pmax, res_time=res[r.event_id]))
R = pd.DataFrame(rows)
X = T.merge(R, on=["feed", "event_id", "market_id", "decision_time_utc"], how="left")
X["d_price"] = X.price - X.r_price
print("\nPRICE: max |harness - recomputed| =", X.d_price.abs().max(), " source mismatch:", int((X.exec_source != X.r_src).sum()))
print("MID: max diff", (X.mid - X.r_mid).abs().max(), " max mid age s", X.r_mid_age.max())
print("WON: mismatch vs markets_all.won", int((X.won.astype(bool) != X.r_won).sum()), "; uma_price(1e18=Yes) vs won mismatch", int(((X.r_uma > 0.5e18) != X.r_won).sum()), X.r_uma.isna().sum())
print("decision before first 1m price:", int((X.decision_time_utc < X.r_first_px_ts).sum()), "; decision >= resolution:", int((X.decision_time_utc >= X.res_time).sum()))
print("fee flag event vs harness:", int((X.fee_flag.astype(bool) != X.r_fee_ev).sum()), "; event flag True but market fees_enabled False:", int((X.r_fee_ev & ~X.r_fee_mk).sum()), "; reverse:", int((~X.r_fee_ev & X.r_fee_mk).sum()))
fee = np.where(X.r_fee_ev, 0.01 * X.r_price * (1 - X.r_price), 0.0)
cap = np.where(X.r_src == "tape", X.r_cap, X.capacity_usd)
cost = np.minimum(100.0, cap); sh = cost / X.r_price
pnl = sh * X.r_won - cost - sh * fee
print("PNL: max |harness - recomputed| USD =", np.abs(pnl - X.pnl_usd).max(), "; cost max diff", np.abs(cost - X.cost_usd).max())
print("tape rows: share of fills that are literal BUY-Yes:", X.loc[X.r_src == "tape", "nbuyyes"].sum() / X.loc[X.r_src == "tape", "nf"].sum())
print("no-tape capacity values:", X.loc[X.r_src != "tape", "capacity_usd"].round(2).value_counts().to_dict())
X.to_parquet(HERE + "out_trades_recomputed.parquet", index=False)
# other / late chart events
oth = ev[ev.other_won.astype(str) == "True"][["event_id", "title_date", "late_chart_flag", "resolution_time_utc"]]
print("\nOther events:\n", oth.to_string())
for e in oth.event_id:
    d = X[X.event_id == e]
    print(" event", e, "named markets won sum:", int(ma[(ma.event_id == e) & ma.is_named].won.sum()), " simulated trades:", len(d), "wins:", int(d.won.sum()), "pnl sum", round(d.pnl_usd.sum(), 2),
          "by model:", d.groupby(["model"]).size().to_dict())
