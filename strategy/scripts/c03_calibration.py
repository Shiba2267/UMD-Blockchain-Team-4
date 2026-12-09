"""Critic check 3: independent re-run of the coherent-book calibration / favourite test (report 02), plus late-listing counts."""
import pandas as pd, numpy as np, os
from c00_common import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
m = load_markets(); e = events_table(m); p = load_prices()
first = p.groupby("market_id").ts.min(); last = p.groupby("market_id").ts.max()
mm = m[m.market_id.isin(first.index)].copy()
mm["first_ts"] = mm.market_id.map(first); mm["last_ts"] = mm.market_id.map(last)
print("markets with price history:", len(mm), "| named:", int(m.named.sum()), "| named & volume_shares>0:", int((m.named & (m.volume_shares > 0)).sum()),
      "| priced & volume==0:", int((mm.volume_shares == 0).sum()), "of which winners:", int(((mm.volume_shares == 0) & (mm.won == 1)).sum()),
      "| all winners with volume==0:", int(((m.volume_shares == 0) & (m.won == 1)).sum()))
ev_open = mm.groupby("event_id").first_ts.min()
mm["late_h"] = (mm.first_ts - mm.event_id.map(ev_open)) / 3600
for thr in (1, 6, 24):
    l = mm[mm.late_h > thr]
    print(f"late-listed (first price > {thr}h after event's first price): {len(l)} markets in {l.event_id.nunique()} events, winners {int((l.won == 1).sum())}")
mm["open_gap_h"] = (mm.first_ts - to_epoch(mm.open_ts)) / 3600
l2 = mm[mm.open_gap_h > 1]
print(f"using open_time_utc instead (first price > 1h after market open_time): {len(l2)} markets, winners {int((l2.won==1).sum())}")
# anchors
e = e[e.resolved].copy()
e["A"] = np.where(e.family == "billboard_hot100", to_epoch(e.title_date - pd.Timedelta(days=8)), to_epoch(e.thu_A + pd.Timedelta(days=1)))
e["res_ts"] = to_epoch(e.t_res)
e["A02"] = to_epoch(e.t_res.dt.tz_localize(None).dt.normalize().map(lambda d: d - pd.Timedelta(days=(d.weekday() - 4) % 7)))
print("Spotify events where report-02 anchor (Friday on/before t_res) differs from title-based anchor:", int(((e.A != e.A02) & (e.family != "billboard_hot100")).sum()))
e["wk"] = pd.to_datetime(e.res_ts, unit="s").dt.strftime("%G-%V")
print("independent ISO weeks:", e.wk.nunique())
by_m = {k: (v.ts.values, v.yes_price.values) for k, v in p.groupby("market_id")}
ev_m = mm.groupby("event_id")
def snap(eid, T):
    rows = []
    for r in ev_m.get_group(eid).itertuples():
        ts, px = by_m[r.market_id]
        if ts[0] > T or ts[-1] < T - 3600: continue
        i = np.searchsorted(ts, T, side="right") - 1
        rows.append((r.market_id, px[i], r.won))
    return rows
pts = {"Mon12": lambda r: r.A - int(3.5 * 86400), "Wed12": lambda r: r.A - int(1.5 * 86400), "Thu12": lambda r: r.A - 43200, "res-3d": lambda r: r.res_ts - 3 * 86400, "res-1d": lambda r: r.res_ts - 86400}
S = []
for r in e.itertuples():
    if r.event_id not in ev_m.groups: continue
    for name, f in pts.items():
        T = f(r)
        if name.startswith("res") is False and T >= r.res_ts: continue
        sn = snap(r.event_id, T)
        if not sn: continue
        sm = sum(x[1] for x in sn); fav = max(x[1] for x in sn)
        for mid, px, won in sn:
            S.append((r.event_id, r.family, r.rank, r.wk, name, mid, px, won, sm, px == fav, bool(r.win_other)))
S = pd.DataFrame(S, columns=["event_id", "family", "rank", "wk", "pt", "market_id", "p", "won", "sum_p", "is_fav", "win_other"])
S["coh"] = S.sum_p.between(0.90, 1.10)
def boot(d, n=2000, seed=1):
    wks = d.wk.unique(); rng = np.random.default_rng(seed); g = {w: x for w, x in d.groupby("wk")}; out = []
    for _ in range(n):
        s = pd.concat([g[w] for w in rng.choice(wks, len(wks))]); out.append((s.won - s.p).mean())
    return np.percentile(out, [2.5, 97.5])
print("\nFAVOURITE (highest-priced song per event), rank-1 events:")
for coh in (True, False):
    for pt in pts:
        d = S[(S.pt == pt) & S.is_fav & (S["rank"] == 1)]
        d = d[d.coh] if coh else d
        d = d.drop_duplicates("event_id")
        lo, hi = boot(d)
        print(f"  {'coherent' if coh else 'ALL     '} {pt:7s} events {len(d):3d} fav wins {int(d.won.sum()):3d} mean price {d.p.mean():.3f} win {d.won.mean():.3f} edge {100*(d.won-d.p).mean():+.1f}c CI [{100*lo:+.1f},{100*hi:+.1f}]")
print("\nBUCKETS, all ranks pooled, coherent:")
bins = [0, .02, .10, .40, .60, .90, .98, 1.0001]
for pt in pts:
    d = S[(S.pt == pt) & S.coh].copy(); d["b"] = pd.cut(d.p, bins, right=False)
    t = d.groupby("b", observed=True).agg(n=("won", "size"), wins=("won", "sum"), price=("p", "mean"), win=("won", "mean"))
    t["edge_c"] = 100 * (t.win - t.price)
    print(pt); print(t.round(3).to_string())
print("\nMid bucket 0.10-0.60, Mon12, NOT filtered vs coherent:")
for coh in (False, True):
    d = S[(S.pt == "Mon12") & S.p.between(0.10, 0.60)]; d = d[d.coh] if coh else d
    print(f"  coh={coh}: n={len(d)} wins={int(d.won.sum())} mean price={d.p.mean():.3f} win rate={d.won.mean():.3f}")
print("\nShare of events coherent by point:", S.drop_duplicates(["event_id", "pt"]).groupby("pt").coh.agg(["sum", "size"]).to_dict("index"))
S.to_csv(os.path.join(ST, "audit", "tables_00", "calibration_samples_critic.csv"), index=False)
