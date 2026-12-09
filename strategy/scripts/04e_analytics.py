"""Weekly reconstruction variants (sum vs max over track ids, interpolation), partial-week predictability,
margins, day-of-week seasonality, new-release decay, price-vs-leader check."""
import sys
sys.path.insert(0, r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\scripts")
import importlib
c = importlib.import_module("04_common")
import pandas as pd, numpy as np
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 40)
OUT = c.R + r"\strategy\data_ext"
s = c.load_spotify()
alld = pd.date_range("2025-10-01", "2026-11-07")


def panel(agg):
    d = s.groupby(["date", "song_key"], as_index=False).streams.agg(agg)
    return d.pivot(index="date", columns="song_key", values="streams").reindex(alld)


P_sum, P_max = panel("sum"), panel("max")
# interpolated panel: log-linear interpolation of INTERNAL gaps up to 4 days (uses future data -> labels only, never features)
P_int = np.exp(np.log(P_max).interpolate(method="linear", limit=4, limit_area="inside"))

m = c.match_markets(c.load_markets("spotify_global"), s)
ev = m.groupby(["rank", "event_id"]).agg(title_date=("title_date", "first"), open=("open_time_utc", "min"), closed=("closed", "min")).reset_index()
ev["thu"] = ev.title_date.map(lambda d: d - pd.Timedelta(days=(d.day_of_week - 3) % 7))
win = m[m.won == 1].set_index("event_id")[["label", "song_key", "market_id", "close_time_utc"]]
ev = ev.join(win, on="event_id")
cl = ev[(ev.closed == 1) & ev.song_key.notna()]


def rank_of(key, tot):
    if key not in tot.index or np.isnan(tot[key]): return np.nan
    return int((tot > tot[key]).sum() + 1)


print("== A. reconstruction accuracy by panel variant (closed events with a named winner) ==")
for name, P in (("sum over track ids", P_sum), ("max over track ids", P_max), ("max + interpolated gaps<=4d", P_int)):
    out = {}
    for rk in (1, 2):
        a = cl[cl["rank"] == rk]
        hits = [rank_of(r.song_key, P.loc[r.thu - pd.Timedelta(days=6): r.thu].sum(min_count=1)) == rk for r in a.itertuples()]
        out[rk] = (sum(hits), len(hits))
    print(f"{name:32s} rank1 {out[1][0]}/{out[1][1]}  rank2 {out[2][0]}/{out[2][1]}")
for r in cl.itertuples():
    tot = P_int.loc[r.thu - pd.Timedelta(days=6): r.thu].sum(min_count=1).sort_values(ascending=False)
    if rank_of(r.song_key, tot) != r.rank:
        print("  still missed w/ interpolation:", r.rank, r.thu.date(), r.label, "recon rank", rank_of(r.song_key, tot), "top3", list(tot.index[:3]), (tot.iloc[:3] / 1e6).round(2).tolist())
# both #1 and #2 jointly right
j = cl.pivot(index="thu", columns="rank", values="song_key").dropna()
ok = 0
for thu, r in j.iterrows():
    tot = P_int.loc[thu - pd.Timedelta(days=6): thu].sum(min_count=1).sort_values(ascending=False)
    ok += (tot.index[0] == r[1]) and (tot.index[1] == r[2])
print("weeks with both #1 and #2 markets:", len(j), "both reconstructed correctly:", ok)

# ---- weekly table over ALL full Fri-Thu weeks
thus = pd.date_range("2025-10-09", "2026-11-05", freq="W-THU")
W = []
for thu in thus:
    w = P_int.loc[thu - pd.Timedelta(days=6): thu]
    raw = P_max.loc[thu - pd.Timedelta(days=6): thu]
    tot = w.sum(min_count=1).dropna().sort_values(ascending=False)
    W.append(dict(thu=thu, r1=tot.index[0], r2=tot.index[1], r3=tot.index[2], w1=tot.iloc[0], w2=tot.iloc[1], w3=tot.iloc[2],
                  r1_rawdays=int(raw[tot.index[0]].notna().sum()), r2_rawdays=int(raw[tot.index[1]].notna().sum())))
W = pd.DataFrame(W)
W["m12"] = (W.w1 - W.w2) / W.w1; W["m23"] = (W.w2 - W.w3) / W.w2
W["prev_r1"] = W.r1.shift(1); W["prev_r2"] = W.r2.shift(1)
W.to_csv(OUT + r"\04_weekly_reconstructed_top3.csv", index=False)
print("\n== B. margins over", len(W), "full Fri-Thu weeks (interpolated panel) ==")
print("margin #1 vs #2 (w1-w2)/w1:", W.m12.describe().round(3).to_dict())
print("  share of weeks with margin <2%:", round((W.m12 < .02).mean(), 3), "<5%:", round((W.m12 < .05).mean(), 3), "<10%:", round((W.m12 < .10).mean(), 3), ">20%:", round((W.m12 > .20).mean(), 3))
print("margin #2 vs #3:", W.m23.describe().round(3).to_dict())
print("  share <2%:", round((W.m23 < .02).mean(), 3), "<5%:", round((W.m23 < .05).mean(), 3), "<10%:", round((W.m23 < .10).mean(), 3))
print("weekly #1 streams (M):", (W.w1 / 1e6).describe().round(1).to_dict())
print("distinct #1 songs:", W.r1.nunique(), "| #1 repeats previous week's #1:", round((W.r1 == W.prev_r1).iloc[1:].mean(), 3), f"({int((W.r1 == W.prev_r1).iloc[1:].sum())}/{len(W) - 1})",
      "| #2 repeats prev #2:", round((W.r2 == W.prev_r2).iloc[1:].mean(), 3), "| #1 was prev #1 or #2:", round(((W.r1 == W.prev_r1) | (W.r1 == W.prev_r2)).iloc[1:].mean(), 3))
first_seen = P_max.apply(lambda col: col.first_valid_index())
W["r1_age_at_weekstart"] = [(t - pd.Timedelta(days=6) - first_seen[k]).days for t, k in zip(W.thu, W.r1)]
print("#1 is a song that debuted in data during that same week (age<0 at week start, i.e. new release):", int((W.r1_age_at_weekstart <= 0).sum()), "of", len(W),
      "| debuted within prior 7d:", int(((W.r1_age_at_weekstart > 0) & (W.r1_age_at_weekstart <= 7)).sum()))
print(W.assign(w1=(W.w1 / 1e6).round(1), w2=(W.w2 / 1e6).round(1))[["thu", "r1", "r2", "w1", "w2", "m12", "m23", "r1_rawdays", "r2_rawdays", "r1_age_at_weekstart"]].round(3).to_string())

print("\n== C. partial-week predictability (features from RAW max panel, no interpolation; label = reconstructed final #1/#2) ==")
res = []
for i, r in W.iterrows():
    fri = r.thu - pd.Timedelta(days=6)
    raw = P_max.loc[fri: r.thu]
    for k in range(0, 8):
        if k == 0:
            # only the Thursday before the week (last day of previous week)
            last = P_max.loc[fri - pd.Timedelta(days=1)].dropna().sort_values(ascending=False)
            cum = last; proj = last
        else:
            part = raw.iloc[:k]
            cum = part.sum(min_count=1).dropna().sort_values(ascending=False)
            lastday = part.iloc[-1]
            proj = (part.sum(min_count=1) + (7 - k) * lastday).dropna().sort_values(ascending=False)
        if len(cum) < 2 or len(proj) < 2:
            res.append(dict(thu=r.thu, k=k, lead_ok=np.nan)); continue
        res.append(dict(thu=r.thu, k=k, lead=cum.index[0], lead_ok=cum.index[0] == r.r1, proj_ok=proj.index[0] == r.r1,
                        second_ok=cum.index[1] == r.r2, proj_second_ok=proj.index[1] == r.r2, top2set_ok=set(cum.index[:2]) == {r.r1, r.r2},
                        r1_in_top2=r.r1 in cum.index[:2], r1_in_top3=r.r1 in cum.index[:3],
                        lead_margin=(cum.iloc[0] - cum.iloc[1]) / cum.iloc[0], m12=r.m12))
Rk = pd.DataFrame(res)
Rk.to_csv(OUT + r"\04_partial_week_leader.csv", index=False)
g = Rk.groupby("k").agg(n=("lead_ok", "count"), cum_leader_is_final_1=("lead_ok", "mean"), runrate_proj_is_final_1=("proj_ok", "mean"), cum_2nd_is_final_2=("second_ok", "mean"),
                        runrate_2nd_is_final_2=("proj_second_ok", "mean"), top2_set=("top2set_ok", "mean"), final1_in_top2=("r1_in_top2", "mean"), final1_in_top3=("r1_in_top3", "mean"))
print("k = number of days of the tracking week observed (k=0: only the Thursday before the week starts)")
print(g.round(3).to_string())
print("baseline 'last week's #1 repeats':", round((W.r1 == W.prev_r1).iloc[1:].mean(), 3))
# conditional on leader margin
for k in (1, 2, 3, 4):
    a = Rk[(Rk.k == k)].dropna(subset=["lead_ok"])
    for lo, hi in ((0, .05), (.05, .15), (.15, 1)):
        b = a[(a.lead_margin >= lo) & (a.lead_margin < hi)]
        print(f"  k={k} cum-leader margin in [{lo},{hi}): n={len(b)} leader wins {b.lead_ok.astype(float).mean():.3f}")
print("weeks where day-1 (Friday) leader != final #1:")
a = Rk[(Rk.k == 1) & (Rk.lead_ok == False)].merge(W[["thu", "r1", "m12"]], on="thu")
print(a[["thu", "lead", "r1", "lead_margin", "m12_x"]].round(3).to_string())

print("\n== C2. same test restricted to Polymarket rank-1 events, label = Polymarket winner, with Yes price of the leader ==")
pr = pd.read_csv(c.R + r"\polymarket-history\data\prices_spotify_global.csv", usecols=["ts", "market_id", "yes_price"])
pr = pr.sort_values("ts")
mk = m[(m.volume_shares > 0) & m.song_key.notna()][["event_id", "market_id", "song_key", "rank", "won", "open_time_utc"]]
by_mkt = {k: v for k, v in pr.groupby("market_id")}


def price_at(mid, t):
    v = by_mkt.get(mid)
    if v is None: return np.nan, np.nan
    i = np.searchsorted(v.ts.values, t, side="right") - 1
    if i < 0: return np.nan, np.nan
    return float(v.yes_price.values[i]), (t - v.ts.values[i]) / 3600


for LAG_H, lagname in ((24, "data for day d usable at d+1 24:00 UTC (conservative)"), (15, "usable at d+1 15:00 UTC (optimistic, UNVERIFIED publish time)")):
    rows = []
    for r in ev[(ev.closed == 1)].itertuples():
        fri = r.thu - pd.Timedelta(days=6)
        em = mk[mk.event_id == r.event_id]
        if em.empty: continue
        raw = P_max.loc[fri: r.thu]
        for k in range(0, 7):
            if k == 0:
                cum = P_max.loc[fri - pd.Timedelta(days=1)].dropna().sort_values(ascending=False)
            else:
                cum = raw.iloc[:k].sum(min_count=1).dropna().sort_values(ascending=False)
            if len(cum) < r.rank: continue
            pick = cum.index[r.rank - 1]
            # time the k-th day's data is usable: day index k-1 is date fri+k-1 ; +1 day + LAG
            t = (fri + pd.Timedelta(days=k) + pd.Timedelta(hours=LAG_H)).timestamp()
            row = em[em.song_key == pick]
            listed = len(row) > 0
            p, age = price_at(row.market_id.iloc[0], t) if listed else (np.nan, np.nan)
            rows.append(dict(rank=r.rank, thu=r.thu, k=k, pick=pick, listed=listed, price=p, stale_h=age, won=float(pick == r.song_key) if isinstance(r.song_key, str) else 0.0,
                             closed_before=t > pd.Timestamp(r.close_time_utc).timestamp()))
    Q = pd.DataFrame(rows)
    Q.to_csv(OUT + rf"\04_leader_price_lag{LAG_H}h.csv", index=False)
    print(f"-- {lagname}")
    for rk in (1, 2):
        q = Q[Q["rank"] == rk]
        g = q.groupby("k").agg(n=("won", "size"), pick_wins=("won", "mean"), listed=("listed", "mean"), has_price=("price", lambda v: v.notna().mean()),
                               mean_price=("price", "mean"), median_price=("price", "median"), med_stale_h=("stale_h", "median"), after_close=("closed_before", "mean"))
        qq = q.dropna(subset=["price"])
        g["won_priced"] = qq.groupby("k").won.mean(); g["edge=won-price"] = qq.groupby("k").apply(lambda d: (d.won - d.price).mean(), include_groups=False)
        g["n_price<0.9"] = qq[qq.price < .9].groupby("k").size(); g["won|price<0.9"] = qq[qq.price < .9].groupby("k").won.mean(); g["meanprice|<0.9"] = qq[qq.price < .9].groupby("k").price.mean()
        print(f"rank-{rk} market: pick = cumulative #{rk} after k days"); print(g.round(3).to_string())

print("\n== D. day-of-week seasonality ==")
s["dow"] = s.date.dt.day_name()
order = ["Friday", "Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"]
full = s[s.full_chart_day]
tot = full.groupby("date").streams.sum()
print("full-chart days by dow:", full.drop_duplicates("date").dow.value_counts().reindex(order).to_dict())
print("Top-200 total streams by dow (full chart days, M): mean", (tot.groupby(tot.index.day_name()).mean() / 1e6).reindex(order).round(1).to_dict())
# per-song share of week for mature songs (first seen >=28d before week start, present 7 raw days), excluding Dec (Christmas) weeks
shares = []
for thu in thus:
    fri = thu - pd.Timedelta(days=6)
    w = P_max.loc[fri: thu]
    okc = w.columns[w.notna().all() & (first_seen.reindex(w.columns) <= fri - pd.Timedelta(days=28))]
    sh = (w[okc] / w[okc].sum()).assign(dow=order).set_index("dow").T
    sh["thu"] = thu
    shares.append(sh)
SH = pd.concat(shares)
nx = SH[~SH.thu.dt.month.isin([12]) & ~((SH.thu.dt.month == 1) & (SH.thu.dt.day <= 8)) & ~((SH.thu.dt.month == 11) & (SH.thu.dt.day <= 6) & (SH.thu.dt.year == 2025))]
print("mature songs (>=28d old, 7/7 days): song-weeks", len(SH), "; ex-December", len(nx))
print("mean share of weekly streams by day x7 (1.00 = flat), ex-Dec:", (nx[order].mean() * 7).round(3).to_dict())
print("  p10:", (nx[order].quantile(.1) * 7).round(3).to_dict()); print("  p90:", (nx[order].quantile(.9) * 7).round(3).to_dict())
top = []
for thu in thus:
    fri = thu - pd.Timedelta(days=6); w = P_max.loc[fri: thu]
    t5 = w.sum().sort_values(ascending=False).index[:5]
    okc = [k for k in t5 if w[k].notna().all() and first_seen[k] <= fri - pd.Timedelta(days=28)]
    if okc: top.append((w[okc] / w[okc].sum()).assign(dow=order).set_index("dow").T)
T5 = pd.concat(top); print("weekly top-5 mature songs only (n=%d): x7 share" % len(T5), (T5[order].mean() * 7).round(3).to_dict())
# share of week accumulated after k days (mature songs)
print("cumulative share of week after k days (mature, ex-Dec):", nx[order].mean().cumsum().round(3).to_dict())

print("\n== E. decay of new releases (first appearance in data on a Friday, >=2025-10-10, debut daily rank<=50) ==")
deb = []
for k in P_max.columns:
    f = first_seen[k]
    if f is None or f < pd.Timestamp("2025-10-10") or f.day_name() != "Friday": continue
    d0 = P_max.loc[f, k]
    r0 = int((P_max.loc[f] > d0).sum() + 1)
    if r0 > 50: continue
    v = P_max.loc[f: f + pd.Timedelta(days=20), k].values
    if len(v) < 21: continue
    deb.append((k, f, r0, d0, *v))
D = pd.DataFrame(deb, columns=["key", "debut", "r0", "dz"] + [f"d{i}" for i in range(21)])
print("Friday debuts in top-50 with 21 days of window:", len(D), "| debut rank<=10:", int((D.r0 <= 10).sum()), "| debut #1:", int((D.r0 == 1).sum()))
ratio = D[[f"d{i}" for i in range(21)]].div(D.dz, axis=0)
for name, sel in (("all top-50 debuts", D.r0 <= 50), ("debut rank<=10", D.r0 <= 10), ("debut rank 11-50", D.r0 > 10)):
    q = ratio[sel]
    print(f"{name} (n={sel.sum()}): median streams/day0 by day ->", {i: round(q[f'd{i}'].median(), 2) for i in (1, 2, 3, 4, 5, 6, 7, 10, 13, 14, 20)})
    print(f"   p25/p75 at d6: {q.d6.quantile(.25):.2f}/{q.d6.quantile(.75):.2f}; still in data (non-NaN) at d6: {q.d6.notna().mean():.2f}, d13: {q.d13.notna().mean():.2f}, d20: {q.d20.notna().mean():.2f}")
wk1 = D[[f"d{i}" for i in range(7)]].sum(axis=1, min_count=7); wk2 = D[[f"d{i}" for i in range(7, 14)]].sum(axis=1, min_count=7); wk3 = D[[f"d{i}" for i in range(14, 21)]].sum(axis=1, min_count=7)
print("week2/week1 total: median", round((wk2 / wk1).median(), 3), "p25", round((wk2 / wk1).quantile(.25), 3), "p75", round((wk2 / wk1).quantile(.75), 3), "n", int((wk2 / wk1).notna().sum()),
      "| week3/week2 median", round((wk3 / wk2).median(), 3), "n", int((wk3 / wk2).notna().sum()))
print("first-week total / (7 x Friday): median", round((wk1 / (7 * D.dz)).median(), 3), "p10", round((wk1 / (7 * D.dz)).quantile(.1), 3), "p90", round((wk1 / (7 * D.dz)).quantile(.9), 3))
t10 = D[D.r0 <= 3].assign(wk1M=(wk1 / 1e6).round(1), d0M=(D.dz / 1e6).round(2), ratio_d1=ratio.d1.round(2), ratio_d6=ratio.d6.round(2))
print("debuts at daily rank<=3:"); print(t10[["key", "debut", "r0", "d0M", "ratio_d1", "ratio_d6", "wk1M"]].to_string())
# did a Friday-debut #1 win the week?
dd = D[D.r0 == 1].merge(W, left_on=D[D.r0 == 1].debut + pd.Timedelta(days=6), right_on="thu")
print("Friday debut at daily #1 -> won that week:", int((dd.key == dd.r1).sum()), "of", len(dd))
dd = D[D.r0 <= 3].copy(); dd["thu"] = dd.debut + pd.Timedelta(days=6); dd = dd.merge(W, on="thu")
print("Friday debut at daily rank<=3 -> won that week:", int((dd.key == dd.r1).sum()), "of", len(dd), "| was #1 or #2:", int(((dd.key == dd.r1) | (dd.key == dd.r2)).sum()))
