"""Critic check 4: (A) USD-volume definitions, (B) the Spotify Global 'March 6' 2026 'Other' event - void or real?,
(D) H2 core claim: cumulative-leader vs price at several information lags,
(E) when does the price respond to day-D stream data (which UTC hour of D+1 / D+2)?"""
import pandas as pd, numpy as np, os, sys
from c00_common import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
m = load_markets(); e = events_table(m); p = load_prices()

# ---------- A. USD definitions
t = pd.read_parquet(os.path.join(ST, "data_ext", "tape_enriched_roles.parquet"), columns=["event_id", "family", "rank", "usd", "taker", "wash", "pe", "size", "ts", "market_id", "contested"])
print("A. tape rows", len(t), "| all-rows USD", round(t.usd.sum()), "| taker-row USD", round(t[t.taker == 1].usd.sum()), "| half of all rows", round(t.usd.sum() / 2),
      "| wash USD (all rows)", round(t[t.wash == 1].usd.sum()))
ev = t.groupby(["family", "rank", "event_id"]).apply(lambda g: pd.Series(dict(taker=g[g.taker == 1].usd.sum(), half=g.usd.sum() / 2,
        cont_taker=g[(g.taker == 1) & (g.contested == 1)].usd.sum(), cont_half=g[g.contested == 1].usd.sum() / 2)), include_groups=False).reset_index()
print(ev.groupby(["family", "rank"])[["taker", "half", "cont_taker", "cont_half"]].median().round(0).to_string())
print("ratio taker/half overall:", round(ev.taker.sum() / ev.half.sum(), 3), "| contested taker/half:", round(ev.cont_taker.sum() / ev.cont_half.sum(), 3))

# ---------- B. March 6 Global event
x = e[(e.family == "spotify_global") & (e["rank"] == 1) & e.title.str.contains(r"\(March 6\)")].iloc[0]
g = m[(m.event_id == x.event_id) & m.named]
tv = t[t.event_id == x.event_id]
print(f"\nB. event {x.event_id} '{x.title}' winner={x.win_label} t_res={x.t_res}; gamma volume_shares sum={g.volume_shares.sum()}; tape taker USD={tv[tv.taker==1].usd.sum():.0f}, taker shares={tv[tv.taker==1]['size'].sum():.0f}, taker fills={int((tv.taker==1).sum())}, last trade {pd.to_datetime(tv.ts.max(), unit='s')}")
pp = p[p.market_id.isin(g.market_id)].merge(g[["market_id", "label"]], on="market_id")
for T in ["2026-03-05 12:00", "2026-03-06 00:00", "2026-03-06 12:00", "2026-03-06 18:00", "2026-03-07 12:00", "2026-03-08 00:00", "2026-03-08 06:00"]:
    ts = to_epoch(pd.Series([pd.Timestamp(T)]))[0]
    s = pp[pp.ts <= ts].sort_values("ts").groupby("label").yes_price.last().sort_values(ascending=False)
    print("   ", T, "sum=%.3f" % s.sum(), "| top:", "; ".join(f"{k[:22]} {v:.3f}" for k, v in s.head(3).items()))
tv2 = tv[(tv.taker == 1) & (tv.ts >= to_epoch(pd.Series([pd.Timestamp('2026-03-06 12:00')]))[0])]
print("    taker USD traded after Fri 2026-03-06 12:00 UTC:", round(tv2.usd.sum()), "in", len(tv2), "fills")
us = e[(e.family == "spotify_us") & (e["rank"] == 1) & e.title.str.contains(r"\(March 6\)")].iloc[0]
print("    US March 6 event t_res:", us.t_res, "| other Spotify events resolved Sat/Sun:", e[e.family.str.startswith("spotify") & e.resolved & e.t_res.dt.dayofweek.isin([5, 6])][["family", "rank", "title", "t_res", "win_label"]].to_string(index=False))

# ---------- C. fees: moved to c05_fees_kworb_clock.py (the first version here mis-parsed mixed-format dates)

# ---------- D/E. Spotify Global leader vs price
s = pd.read_csv(os.path.join(REPO, "YoutubeSpotify-data", "spotify_daily.csv"), parse_dates=["date"], encoding="utf-8-sig")
s["key"] = s.title.map(ntitle) + "|" + s.artist.map(nartist)
G = s.groupby(["date", "key"]).streams.max().unstack()
keys = set(G.columns); bytitle = {}
for k in keys: bytitle.setdefault(k.split("|")[0], []).append(k)
def mkey(song, artist):
    k = ntitle(song) + "|" + nartist(artist)
    if k in keys: return k
    c = bytitle.get(ntitle(song), [])
    if len(c) == 1: return c[0]
    c2 = [z for z in c if nartist(artist)[:5] in z or z.split("|")[1][:5] in nartist(artist)]
    return c2[0] if len(c2) == 1 else None
sg = m[(m.family == "spotify_global") & m.named].copy()
sg["key"] = [mkey(a, b) for a, b in zip(sg.song, sg.artist)]
has_px = set(p.market_id.unique()); sg = sg[sg.market_id.isin(has_px)]
print(f"\nD. spotify_global named+priced markets {len(sg)}, matched to a Spotify key {sg.key.notna().sum()} ; unmatched labels: {sorted(sg[sg.key.isna()].label.unique())[:8]}")
by_m = {k: (v.ts.values, v.yes_price.values) for k, v in p[p.market_id.isin(sg.market_id)].groupby("market_id")}
def px_at(mid, T):
    ts, px = by_m[mid]
    if ts[0] > T or ts[-1] < T - 3600: return np.nan
    return px[np.searchsorted(ts, T, side="right") - 1]
E1 = e[(e.family == "spotify_global") & e.resolved & (e["rank"] == 1)]
rows = []
LAGS = {"D+1 15:00": 39, "D+1 20:00": 44, "D+2 00:00": 48}
for x in E1.itertuples():
    gm = sg[sg.event_id == x.event_id]
    fri = x.thu_A - pd.Timedelta(days=6)
    for k in range(1, 7):
        D = fri + pd.Timedelta(days=k - 1)
        if D > G.index.max(): continue
        wk = G.loc[fri:D, [c for c in gm.key.dropna().unique()]]
        cum = wk.sum(min_count=1).dropna().sort_values(ascending=False)
        if len(cum) < 1: continue
        lead = cum.index[0]; marg = (cum.iloc[0] - cum.iloc[1]) / cum.iloc[0] if len(cum) > 1 else np.nan
        nd_lead = wk[lead].notna().sum()
        # is the true listed leader possibly missing (any listed contender with fewer days than k)?
        incomplete = bool((wk.notna().sum() < k).any())
        for ln, h in LAGS.items():
            T = to_epoch(pd.Series([D + pd.Timedelta(hours=h)]))[0]
            if T >= to_epoch(pd.Series([x.t_res]))[0]: continue
            pxs = {r.market_id: px_at(r.market_id, T) for r in gm.itertuples()}
            sm = np.nansum(list(pxs.values()))
            lm = gm[gm.key == lead]
            pl = np.nanmax([pxs[i] for i in lm.market_id]) if len(lm) else np.nan
            won = int(lm.won.max() == 1)
            fav = max(pxs, key=lambda i: -1 if np.isnan(pxs[i]) else pxs[i])
            rows.append((x.event_id, x.thu_A, k, ln, lead, marg, nd_lead, incomplete, pl, won, sm, int(m.loc[m.market_id == fav, "won"].iloc[0] == 1), pxs[fav], fav in set(lm.market_id)))
R = pd.DataFrame(rows, columns=["event_id", "thu", "k", "lag", "lead", "margin", "nd_lead", "incomplete", "p_lead", "won", "sum_p", "fav_won", "p_fav", "lead_is_fav"])
R["coh"] = R.sum_p.between(0.9, 1.1)
R.to_csv(os.path.join(ST, "audit", "tables_00", "leader_vs_price_critic.csv"), index=False)
def ci(d, col="edge", n=3000):
    if len(d) < 3: return (np.nan, np.nan)
    ev_ = d.event_id.unique(); rng = np.random.default_rng(7); gg = {w: z[col].values for w, z in d.groupby("event_id")}
    o = [np.concatenate([gg[w] for w in rng.choice(ev_, len(ev_))]).mean() for _ in range(n)]
    return np.percentile(o, [2.5, 97.5])
R["edge"] = R.won - R.p_lead
print("   Buy the cumulative streams leader (listed songs) at the mid, k data days known, by information lag; coherent books only; cluster=event")
for ln in LAGS:
    for k in range(1, 7):
        d = R[(R.lag == ln) & (R.k == k) & R.coh & R.p_lead.notna()]
        if len(d) == 0: continue
        lo, hi = ci(d)
        dis = d[~d.lead_is_fav]
        print(f"   {ln} k={k}: n={len(d):2d} leader wins {int(d.won.sum()):2d} mean price {d.p_lead.mean():.3f} edge {100*d.edge.mean():+5.1f}c CI[{100*lo:+.1f},{100*hi:+.1f}] | leader is NOT the market favourite in {len(dis)} (leader won {int(dis.won.sum())}, favourite won {int(dis.fav_won.sum())}, mean leader price {dis.p_lead.mean():.2f})")
print("   pooled k=1..4 by margin bucket (one row per event-k), lag D+1 20:00, coherent:")
d = R[(R.lag == "D+1 20:00") & R.k.between(1, 4) & R.coh & R.p_lead.notna()].copy()
d["mb"] = pd.cut(d.margin, [-1, .05, .15, 2], labels=["<5%", "5-15%", ">=15%"])
for b, z in d.groupby("mb", observed=True):
    lo, hi = ci(z); print(f"     margin {b}: n={len(z)} events={z.event_id.nunique()} wins {int(z.won.sum())} price {z.p_lead.mean():.3f} win {z.won.mean():.3f} edge {100*z.edge.mean():+.1f}c CI[{100*lo:+.1f},{100*hi:+.1f}]")
z = d[~d.lead_is_fav]; lo, hi = ci(z)
print(f"     DISAGREEMENT rows (streams leader != market favourite): n={len(z)} events={z.event_id.nunique()} leader wins {int(z.won.sum())} mean leader price {z.p_lead.mean():.3f} edge {100*z.edge.mean():+.1f}c CI[{100*lo:+.1f},{100*hi:+.1f}]; favourite won {int(z.fav_won.sum())} at mean price {z.p_fav.mean():.3f}")
print("     disagreement events:", z.drop_duplicates('event_id')[["thu", "k", "lead", "p_lead", "p_fav", "won", "fav_won", "margin", "incomplete"]].round(3).to_string(index=False))
print("   NOT coherent-filtered, lag D+2 00:00 (report 04's convention):")
for k in range(1, 7):
    d2 = R[(R.lag == "D+2 00:00") & (R.k == k) & R.p_lead.notna()]
    print(f"     k={k}: n={len(d2)} wins {d2.won.mean():.3f} price {d2.p_lead.mean():.3f} edge {100*d2.edge.mean():+.1f}c")

# ---------- E. response timing: sign(surprise in relative daily streams of top-2) x change in (pA - pB) by UTC hour after day D
rows = []
for x in E1.itertuples():
    gm = sg[sg.event_id == x.event_id]; fri = x.thu_A - pd.Timedelta(days=6)
    kk = [c for c in gm.key.dropna().unique()]
    for k in range(1, 7):
        D = fri + pd.Timedelta(days=k - 1)
        if D > G.index.max() or (D - pd.Timedelta(days=1)) not in G.index: continue
        prev = G.loc[D - pd.Timedelta(days=7): D - pd.Timedelta(days=1), kk].sum(min_count=3).dropna().sort_values(ascending=False)
        if len(prev) < 2: continue
        A, B = prev.index[0], prev.index[1]
        a1, b1, a0, b0 = G.at[D, A], G.at[D, B], G.at[D - pd.Timedelta(days=1), A], G.at[D - pd.Timedelta(days=1), B]
        if any(pd.isna(v) for v in (a1, b1, a0, b0)): continue
        sur = np.log(a1 / b1) - np.log(a0 / b0)
        if abs(sur) < 0.03: continue
        ma, mb = gm[gm.key == A].market_id.iloc[0], gm[gm.key == B].market_id.iloc[0]
        base = to_epoch(pd.Series([D + pd.Timedelta(days=1)]))[0]
        if base + 48 * 3600 > to_epoch(pd.Series([x.t_res]))[0] + 0:
            hmax = int((to_epoch(pd.Series([x.t_res]))[0] - base) // 3600) - 4
        else: hmax = 48
        prevd = None
        for h in range(0, hmax + 1):
            T = base + h * 3600; dd = px_at(ma, T) - px_at(mb, T)
            if prevd is not None and not np.isnan(dd) and not np.isnan(prevd):
                rows.append((x.event_id, k, h, np.sign(sur) * (dd - prevd), abs(dd - prevd)))
            prevd = dd
H = pd.DataFrame(rows, columns=["event_id", "k", "h", "signed", "absmv"])
H["bucket"] = pd.cut(H.h, [0, 12, 13, 14, 15, 16, 19, 21, 24, 36, 38, 39, 40, 48], labels=["D+1 00-12", "D+1 12-13", "D+1 13-14", "D+1 14-15", "D+1 15-16", "D+1 16-19", "D+1 19-21", "D+1 21-24", "D+2 00-12", "D+2 12-14", "D+2 14-15", "D+2 15-16", "D+2 16-24"])
tb = H.groupby("bucket", observed=True).agg(event_days=("signed", lambda v: len(v)), signed_sum=("signed", "sum"), abs_sum=("absmv", "sum"))
tb["hours"] = [12, 1, 1, 1, 1, 3, 2, 3, 12, 2, 1, 1, 8][:len(tb)]
tb["signed_c_per_hour_per_100"] = 100 * 100 * tb.signed_sum / tb.event_days
tb["share_of_signed"] = tb.signed_sum / tb.signed_sum.sum()
print(f"\nE. response of (pA - pB) to the day-D relative-stream surprise (|surprise|>=3%), {H.groupby(['event_id','k']).ngroups} event-days:")
print(tb.round(4).to_string())
