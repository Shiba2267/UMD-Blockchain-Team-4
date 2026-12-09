"""Does YouTube matter for WHO WINS the Spotify Global week (Fri-Thu)?
Run after 05_yt_build_panel.py. Uses augmented matching (variant B) to give YouTube its best shot,
and reports variant A coverage alongside.
"""
import re
import sys
import unicodedata
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 200)
R = r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"


def nrm(s):
    s = unicodedata.normalize("NFKD", str(s)).lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


P = {v: pd.read_parquet(R + rf"\strategy\data_ext\05_panel_{v}.parquet") for v in "AB"}
p = P["B"].copy()
p["yvA"] = P["A"].yv.values
p["dyA"] = P["A"].dy_adj.values
# tracking week: Friday..Thursday, labelled by its Thursday
p["wk_thu"] = p.date + pd.to_timedelta((3 - p.date.dt.weekday) % 7, unit="D")
p["dow"] = (p.date.dt.weekday - 4) % 7  # 0=Fri ... 6=Thu
days_in_week = p.groupby("wk_thu").date.nunique()
full = days_in_week[days_in_week == 7].index
p = p[p.wk_thu.isin(full)]
wk = p.groupby(["wk_thu", "song"]).agg(tot=("streams", "sum"), nd=("date", "nunique")).reset_index()
print("complete Fri-Thu weeks in Spotify file:", len(full), full.min().date(), "..", full.max().date())

rows = []
for w, g in wk.groupby("wk_thu"):
    g = g.sort_values("tot", ascending=False)
    a, b = g.iloc[0], g.iloc[1]
    rows.append(dict(wk_thu=w, win=a.song, run=b.song, win_nd=a.nd, run_nd=b.nd, margin=np.log(a.tot / b.tot)))
W = pd.DataFrame(rows)
print("weeks where winner or runner-up has <7 days of data:", ((W.win_nd < 7) | (W.run_nd < 7)).sum())

# ---- verify mapping against Polymarket resolutions
mk = pd.read_csv(R + r"\polymarket-history\data\markets.csv")
g = mk[(mk.family == "spotify_global") & (mk["rank"] == 1) & (mk.won == 1)].copy()
g["wed"] = pd.to_datetime(g.week_end_date).dt.tz_localize(None).dt.normalize()
g["k"] = g.song.map(nrm)
W["k"] = W.win.map(lambda s: nrm(s.split(" || ")[1]))
for off in [0, 1, 2, 7, 8]:
    m = g.assign(wk_thu=g.wed - pd.Timedelta(days=off)).merge(W, on="wk_thu", suffixes=("_pm", "_sp"))
    if len(m):
        print(f"offset week_end_date - {off}d = tracking Thursday: matched events {len(m)}, winner agrees {(m.k_pm == m.k_sp).mean():.3f}")
print("week_end_date weekday counts:", g.wed.dt.day_name().value_counts().to_dict())
# general rule: tracking Thursday = last Thursday on or before week_end_date
g["wk_thu"] = g.wed - pd.to_timedelta((g.wed.dt.weekday - 3) % 7, unit="D")
m = g.merge(W, on="wk_thu", suffixes=("_pm", "_sp"))
print("general rule (last Thursday <= week_end_date): resolved #1 events", len(g), "matched to a complete Spotify week", len(m), "winner agrees", round((m.k_pm == m.k_sp).mean(), 3), "n agree", (m.k_pm == m.k_sp).sum())
print("disagreements:")
print(m[m.k_pm != m.k_sp][["wk_thu", "song", "win", "run", "margin"]].to_string())
W["pm_week"] = W.wk_thu.isin(m.wk_thu)

# ---- margins
print("\nwinner vs runner-up weekly log margin (all complete weeks): n=%d" % len(W))
print(W.margin.describe(percentiles=[.1, .25, .5, .75, .9]).round(4).to_string())
for thr in [0.02, 0.03, 0.05, 0.10]:
    print(f"  weeks with margin < {thr:.0%}: {(W.margin < thr).sum()} of {len(W)}; within Polymarket-covered weeks: {(W[W.pm_week].margin < thr).sum()} of {W.pm_week.sum()}")

# ---- checkpoints: after n days of the week are known (Spotify), who leads, and does the lead hold?
piv = p.pivot_table(index=["wk_thu", "song"], columns="dow", values="streams", aggfunc="sum")
out = []
for n in [1, 2, 3, 4, 5]:
    part = piv[list(range(n))].sum(axis=1, min_count=n)
    rest = piv[list(range(n, 7))].sum(axis=1, min_count=7 - n)
    for w in W.wk_thu:
        pa = part.loc[w].dropna().sort_values(ascending=False)
        if len(pa) < 2:
            continue
        lead, chal = pa.index[0], pa.index[1]
        winner = W.set_index("wk_thu").win[w]
        out.append(dict(n=n, wk_thu=w, lead=lead, chal=chal, winner=winner, held=(lead == winner),
                        part_gap=np.log(pa.iloc[0] / pa.iloc[1]),
                        rest_gap=np.log(rest.loc[(w, lead)] / rest.loc[(w, chal)]) if (w, chal) in rest.index and pd.notna(rest.loc[(w, lead)]) and pd.notna(rest.loc[(w, chal)]) else np.nan))
C = pd.DataFrame(out)
C["pm_week"] = C.wk_thu.isin(m.wk_thu)
print("\npartial-week leader (Spotify only) ends up winning the week:")
for n, gch in C.groupby("n"):
    print(f"  after {n} day(s): {gch.held.sum()}/{len(gch)} = {gch.held.mean():.3f}; Polymarket weeks {gch[gch.pm_week].held.sum()}/{gch.pm_week.sum()}; flips: {(~gch.held).sum()}")

# ---- YouTube availability for the two songs that matter, by checkpoint
p["has_dy"] = p.dy_adj.notna()
p["has_dyA"] = p.dyA.notna()
ydy = p.pivot_table(index=["wk_thu", "song"], columns="dow", values="dy_adj", aggfunc="first")
ydyA = p.pivot_table(index=["wk_thu", "song"], columns="dow", values="dyA", aggfunc="first")
sds = p.pivot_table(index=["wk_thu", "song"], columns="dow", values="ds_adj", aggfunc="first")


def partial_mean(tbl, w, song, n):
    if (w, song) not in tbl.index:
        return np.nan
    v = tbl.loc[(w, song)].reindex(range(n)).dropna()
    return v.mean() if len(v) else np.nan


for col, tbl in [("yt", ydy), ("ytA", ydyA), ("sp", sds)]:
    C[col + "_lead"] = [partial_mean(tbl, r.wk_thu, r.lead, r.n) for r in C.itertuples()]
    C[col + "_chal"] = [partial_mean(tbl, r.wk_thu, r.chal, r.n) for r in C.itertuples()]
    C[col + "_rel"] = C[col + "_lead"] - C[col + "_chal"]
print("\nYouTube change data available for BOTH leader and challenger (>=1 real consecutive-day change inside the partial week):")
for n, gch in C.groupby("n"):
    fl = gch[~gch.held]
    close = gch[gch.part_gap < 0.10]
    print(f"  after {n} day(s): augmented {gch.yt_rel.notna().sum()}/{len(gch)}, repo matching {gch.ytA_rel.notna().sum()}/{len(gch)}; "
          f"in flip weeks: {fl.yt_rel.notna().sum()}/{len(fl)}; in close weeks (partial gap<10%): {close.yt_rel.notna().sum()}/{len(close)}")

# ---- does relative YouTube momentum predict the rest-of-week gap beyond Spotify's own?
print("\nrest-of-week log gap (leader vs challenger) ~ partial gap + relative Spotify momentum [+ relative YouTube momentum]:")
for n in [2, 3, 4]:
    x = C[(C.n == n)].dropna(subset=["rest_gap", "part_gap", "sp_rel", "yt_rel"])
    if len(x) < 12:
        print(f"  after {n} days: n={len(x)} too small")
        continue
    m0 = sm.OLS(x.rest_gap, sm.add_constant(x[["part_gap", "sp_rel"]])).fit(cov_type="HC1")
    m1 = sm.OLS(x.rest_gap, sm.add_constant(x[["part_gap", "sp_rel", "yt_rel"]])).fit(cov_type="HC1")
    # leave-one-out
    e0, e1 = [], []
    for i in range(len(x)):
        tr = x.drop(x.index[i])
        te = x.iloc[[i]]
        a0 = sm.OLS(tr.rest_gap, sm.add_constant(tr[["part_gap", "sp_rel"]])).fit()
        a1 = sm.OLS(tr.rest_gap, sm.add_constant(tr[["part_gap", "sp_rel", "yt_rel"]])).fit()
        e0.append(float(te.rest_gap.iloc[0] - a0.predict(sm.add_constant(te[["part_gap", "sp_rel"]], has_constant="add")).iloc[0]))
        e1.append(float(te.rest_gap.iloc[0] - a1.predict(sm.add_constant(te[["part_gap", "sp_rel", "yt_rel"]], has_constant="add")).iloc[0]))
    print(f"  after {n} days: n={len(x)} weeks; b(yt_rel)={m1.params['yt_rel']:+.3f} (t={m1.tvalues['yt_rel']:+.2f}, p={m1.pvalues['yt_rel']:.3f}); "
          f"R2 {m0.rsquared:.3f} -> {m1.rsquared:.3f}; leave-one-out RMSE {np.sqrt(np.mean(np.square(e0))):.4f} -> {np.sqrt(np.mean(np.square(e1))):.4f}")

# ---- flips in detail
print("\nflip weeks at the 3-day checkpoint (leader after Fri-Sun did not win):")
f3 = C[(C.n == 3) & (~C.held)]
print(f3[["wk_thu", "lead", "winner", "part_gap", "rest_gap", "sp_rel", "yt_rel", "pm_week"]].round(4).to_string())
f3y = f3.dropna(subset=["yt_rel"])
print("flips with YouTube for both:", len(f3y), "; YouTube relative momentum pointed at the challenger (yt_rel<0):", (f3y.yt_rel < 0).sum(),
      "; Spotify relative momentum pointed at the challenger (sp_rel<0):", (f3.sp_rel < 0).sum(), "of", f3.sp_rel.notna().sum())
h3 = C[(C.n == 3) & (C.held)].dropna(subset=["yt_rel"])
print("held weeks with YouTube for both:", len(h3), "; YouTube pointed at challenger anyway (false alarm):", (h3.yt_rel < 0).sum())
C.to_csv(R + r"\strategy\data_ext\05_whowins_checkpoints.csv", index=False)
W.to_csv(R + r"\strategy\data_ext\05_weekly_winners_from_spotify.csv", index=False)
