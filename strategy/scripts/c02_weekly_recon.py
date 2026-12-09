"""Critic check 2: rebuild weekly Spotify Global (and US) #1/#2 from spotify_daily.csv with my own song key,
compare with (a) kworb weekly truth incl. stream totals, (b) Polymarket winners. Also partial-week leader hit rates."""
import pandas as pd, numpy as np, os
from c00_common import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
s = pd.read_csv(os.path.join(REPO, "YoutubeSpotify-data", "spotify_daily.csv"), parse_dates=["date"], encoding="utf-8-sig")
s["key"] = s.title.map(ntitle) + "|" + s.artist.map(nartist)
print("rows", len(s), "dates", s.date.min().date(), s.date.max().date(), "keys", s.key.nunique(), "track_ids", s.track_id.nunique())
g = s.groupby(["date", "key"]).agg(streams=("streams", "max"), us=("us_streams", "max"), nid=("track_id", "nunique")).reset_index()
print("song-days with >1 track id same day:", int((g.nid > 1).sum()))
t = pd.read_csv(os.path.join(ST, "data_ext", "probe_spotify", "weekly_truth_probe.csv"), parse_dates=["week"])
t["artist"] = t.name.str.split(" - ", n=1).str[0]; t["song"] = t.name.str.split(" - ", n=1).str[1]
t["key"] = t.song.map(ntitle) + "|" + t.artist.map(nartist)
G = g.pivot(index="date", columns="key", values="streams"); U = g.pivot(index="date", columns="key", values="us")
thus = pd.date_range("2025-10-09", "2026-11-05", freq="W-THU")
out = []
for reg, P in [("Global", G), ("US", U)]:
    for thu in thus:
        wk = P.loc[thu - pd.Timedelta(days=6): thu]
        if len(wk) < 7: continue
        tot = wk.sum(min_count=1).dropna().sort_values(ascending=False); nd = wk.notna().sum()
        tt = t[(t.region == reg) & (t.week == thu)].set_index("pos")
        if len(tt) < 2: continue
        rec = dict(region=reg, thu=thu, r1=tot.index[0] if len(tot) else None, r2=tot.index[1] if len(tot) > 1 else None)
        for pos in (1, 2):
            k = tt.loc[pos, "key"]; rec[f"t{pos}"] = k; rec[f"t{pos}_days"] = int(nd.get(k, 0))
            rec[f"t{pos}_sum"] = tot.get(k, np.nan); rec[f"t{pos}_truth"] = tt.loc[pos, "streams"]
        out.append(rec)
o = pd.DataFrame(out)
for reg in ("Global", "US"):
    x = o[o.region == reg]
    print(f"\n== {reg}: weeks compared {len(x)} ({x.thu.min().date()}..{x.thu.max().date()})")
    print(f"  recon #1 == truth #1: {(x.r1 == x.t1).sum()}/{len(x)};  recon #2 == truth #2: {(x.r2 == x.t2).sum()}/{len(x)}; both: {((x.r1 == x.t1) & (x.r2 == x.t2)).sum()}")
    for pos in (1, 2):
        full = x[x[f"t{pos}_days"] == 7]; ratio = full[f"t{pos}_sum"] / full[f"t{pos}_truth"]
        print(f"  truth #{pos}: weeks with all 7 daily rows {len(full)}/{len(x)}; daily-sum / weekly-truth ratio: exact(<1e-4) {int((abs(ratio-1)<1e-4).sum())}, within 0.5% {int((abs(ratio-1)<0.005).sum())}, min {ratio.min():.4f}, max {ratio.max():.4f}")
        print(f"     days-present distribution for truth #{pos}: {x[f't{pos}_days'].value_counts().sort_index().to_dict()}")
    miss = x[(x.r1 != x.t1)]
    print("  #1 misses:"); print(miss[["thu", "r1", "t1", "t1_days", "t1_sum", "t1_truth"]].to_string(index=False)[:1800])
o.to_csv(os.path.join(ST, "audit", "tables_00", "weekly_recon_vs_truth.csv"), index=False)
# truth-based base rates
for reg in ("Global", "US"):
    tt = t[t.region == reg].pivot(index="week", columns="pos", values="key"); st_ = t[t.region == reg].pivot(index="week", columns="pos", values="streams")
    rep = (tt[1] == tt[1].shift(1)).iloc[1:]; mg = (st_[1] - st_[2]) / st_[1]
    print(f"\n{reg} truth: weeks {len(tt)}, #1 repeats {int(rep.sum())}/{len(rep)}, #1 changes {int((~rep).sum())}, distinct #1 {tt[1].nunique()}, margin median {mg.median():.3f}, <5% {int((mg<.05).sum())}, <2% {int((mg<.02).sum())}")
# partial week leader (Global), label = kworb truth #1, feature = raw cumulative leader after k days (missing = not counted)
x = o[o.region == "Global"]
print("\nGlobal partial-week leader vs kworb truth #1 (weeks", len(x), "):")
for k in range(0, 8):
    hit = 0; hit_rr = 0; n = 0
    for r in x.itertuples():
        fri = r.thu - pd.Timedelta(days=6)
        if k == 0: cum = G.loc[fri - pd.Timedelta(days=1)]
        else: cum = G.loc[fri: fri + pd.Timedelta(days=k - 1)].sum(min_count=1)
        cum = cum.dropna()
        if len(cum) == 0: continue
        n += 1; hit += cum.idxmax() == r.t1
        if k >= 1 and k < 7:
            last = G.loc[fri + pd.Timedelta(days=k - 1)]
            proj = (cum + (7 - k) * last.reindex(cum.index)).dropna()
            hit_rr += (proj.idxmax() == r.t1) if len(proj) else 0
    print(f"  k={k}: cumulative leader = final #1 in {hit}/{n} = {hit/n:.3f}" + (f" ; run-rate {hit_rr}/{n} = {hit_rr/n:.3f}" if 1 <= k < 7 else ""))
