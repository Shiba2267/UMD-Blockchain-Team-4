"""Day-1 15:00 'first print' cell (+18.7c mid / +16.1c exec): what could be bought, and what a real fill looked like."""
from common import *
ev = events(); tp = tape(ev); mm = pd.read_csv(D + "pm/market_master.csv"); xw = pd.read_csv(D + "xwalk/market_to_song.csv")
r = pd.read_csv(S + "backtest/out/baseline_audit_section3_rows.csv")
d = r[(r.k == 1) & (r.lag == "D+1 15:00") & r.coh].copy()
d["decision_time_utc"] = pd.to_datetime(d.decision_time_utc)
mk = mm[mm.family == "spotify_global"].merge(xw[["market_id", "song_key"]], on="market_id")
d = d.merge(mk[["event_id", "market_id", "song_key"]], left_on=["event_id", "lead"], right_on=["event_id", "song_key"], how="left")
tk = tp[tp.is_taker & (tp.ydir == 1)]
out = []
for x in d.itertuples():
    f = tk[(tk.market_id == x.market_id) & (tk.ts_utc >= x.decision_time_utc) & (tk.ts_utc < x.decision_time_utc + pd.Timedelta(minutes=60))]
    cap = (f.size_shares * f.py).sum(); vw = cap / f.size_shares.sum() if len(f) else np.nan
    out.append(dict(event_id=x.event_id, week=x.week_key, mid=x.p_lead, exec=x.exec_yes_buy, src=x.exec_source, vw_re=vw, cap_usd=cap, n_fills=len(f), won=x.won,
                    fee=x.fee_per_share, first_delay_min=(f.ts_utc.iloc[0] - x.decision_time_utc).total_seconds() / 60 if len(f) else np.nan))
o = pd.DataFrame(out)
o["e_exec"] = o.won - o.exec - o.fee; o["e_mid"] = o.won - o.mid
o["stake"] = np.where(o.src == "tape", np.minimum(100, o.cap_usd), 25.0)
o["pnl"] = o.stake / o.exec * (o.won - o.exec - o.fee)
print(o.round(3).to_string(index=False))
print("n", len(o), "won", int(o.won.sum()), "mean e_mid c", round(100 * o.e_mid.mean(), 1), "mean e_exec c", round(100 * o.e_exec.mean(), 1), "max |vw diff|", (o.vw_re - o.exec)[o.src == "tape"].abs().max())
print("tape rows:", int((o.src == "tape").sum()), " e_exec tape-only c:", round(100 * o[o.src == "tape"].e_exec.mean(), 1), " fallback-only c:", round(100 * o[o.src != "tape"].e_exec.mean(), 1))
print("capacity on tape rows USD: median", round(o[o.src == "tape"].cap_usd.median(), 1), "sum", round(o[o.src == "tape"].cap_usd.sum(), 1), "; total stake", round(o.stake.sum(), 1), " total pnl USD", round(o.pnl.sum(), 1),
      " by regime:", o.assign(post=o.week >= "2026-04-16").groupby("post").agg(n=("pnl", "size"), pnl=("pnl", "sum"), stake=("stake", "sum"), e=("e_exec", "mean")).round(2).to_dict("index"))
print("contribution of the rows with mid < 0.5:", o[o.mid < 0.5][["event_id", "mid", "exec", "src", "cap_usd", "won", "e_exec", "pnl"]].round(3).to_dict("records"))
print("mean e_exec excluding rows with mid<0.5:", round(100 * o[o.mid >= 0.5].e_exec.mean(), 1), "n", int((o.mid >= 0.5).sum()))
