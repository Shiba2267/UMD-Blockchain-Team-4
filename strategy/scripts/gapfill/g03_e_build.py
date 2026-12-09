"""G03 step e: assemble the final Spotify weekly Top 200 tables (Global, US) + coverage + Polymarket cross-check.
Inputs: interim/g03_chart_rows.parquet (step c), interim/g03_track_weekly.parquet (step d, optional),
        interim/g03_daily7_rows.parquet (step h, optional).
Outputs (data_ext/spotify/): weekly_top200_global.parquet, weekly_top200_us.parquet, weekly_top200_coverage.csv,
weekly_top200_polymarket_check.csv. No network."""
import os, sys, re
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from g03_common import OUT, STRAT
from c00_common import ntitle, nartist

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 500)
INT = os.path.join(OUT, "interim")
A = pd.read_parquet(os.path.join(INT, "g03_chart_rows.parquet"))
tp = os.path.join(INT, "g03_track_weekly.parquet")
if os.path.exists(tp):
    T = pd.read_parquet(tp)
else:
    T = pd.DataFrame(columns=["track_id", "title", "artist", "region", "week_end_thursday", "rank", "streams", "page_file", "capture_ts"])
A["week_end_thursday"] = pd.to_datetime(A.week_end_thursday)
T["week_end_thursday"] = pd.to_datetime(T.week_end_thursday)
k = ["region", "week_end_thursday", "track_id"]

# ---------- 1. validate track-page cells against direct chart rows
D = A[A.quality == "direct"]
v = T.merge(D[k + ["rank", "streams"]], on=k, suffixes=("", "_chart"))
print("TRACK-PAGE vs DIRECT CHART: common cells", len(v), "| streams equal", int((v.streams == v.streams_chart).sum()),
      "| rank equal", int((v["rank"] == v.rank_chart).sum()))
if len(v):
    bad = v[(v.streams != v.streams_chart) | (v["rank"] != v.rank_chart)]
    print("  mismatching cells:", len(bad))
    if len(bad):
        print(bad[k + ["title", "rank", "rank_chart", "streams", "streams_chart"]].head(12).to_string())
    held = set(T.track_id)
    r = D[D.track_id.isin(held)].merge(T[k].assign(on_page=1), on=k, how="left")
    r["on_page"] = r.on_page.fillna(0)
    r["period"] = r.week_end_thursday.dt.to_period("Q").astype(str)
    print("  share of direct chart rows (tracks we hold a page for) present in the track page weekly table, by quarter:")
    print(r.groupby(["region", "period"]).on_page.agg(["mean", "size"]).round(3).unstack(0).to_string())
vd = T.merge(A[A.quality != "direct"][k + ["rank", "streams"]], on=k, suffixes=("", "_der"))
print("TRACK-PAGE vs DERIVED rows: common cells", len(vd), "| streams equal", int((vd.streams == vd.streams_der).sum()),
      "| rank equal", int((vd["rank"] == vd.rank_der).sum()), "of", int(vd.rank_der.notna().sum()))

# ---------- 2. assemble exact rows: weekly chart pages > derived from next week's page > track pages
meta = A.sort_values("capture_ts").drop_duplicates("track_id", keep="last").set_index("track_id")[["title", "artist", "artist_title_raw"]]
Tn = T.copy()
Tn["source"] = "kworb_track_page"
Tn["quality"] = "track_page"
Tn["prio"] = 2.0
ap = os.path.join(INT, "g03_track_weekly_archived.parquet")
if os.path.exists(ap):
    TA = pd.read_parquet(ap)
    TA["week_end_thursday"] = pd.to_datetime(TA.week_end_thursday)
    va = TA.merge(D[k + ["rank", "streams"]], on=k, suffixes=("", "_chart"))
    print("ARCHIVED TRACK-PAGE vs DIRECT CHART: common cells", len(va), "| streams equal", int((va.streams == va.streams_chart).sum()),
          "| rank equal", int((va["rank"] == va.rank_chart).sum()))
    vb = TA.merge(T[k + ["rank", "streams"]], on=k, suffixes=("", "_live"))
    print("ARCHIVED vs LIVE TRACK-PAGE: common cells", len(vb), "| streams equal", int((vb.streams == vb.streams_live).sum()),
          "| rank equal", int((vb["rank"] == vb.rank_live).sum()))
    cap = TA.groupby("track_id").capture_ts.max().dt.tz_localize(None)
    ra = D[D.track_id.isin(cap.index) & (D.week_end_thursday >= "2023-01-05")].copy()
    ra = ra[ra.week_end_thursday + pd.Timedelta(days=3) < ra.track_id.map(cap)]
    ra = ra.merge(TA[k].assign(on_page=1), on=k, how="left")
    print("  direct chart rows of archived tracks dated before the page capture:", len(ra), "| present on the archived page:",
          int(ra.on_page.notna().sum()))
    TA["source"] = "kworb_track_page_wayback"; TA["quality"] = "track_page_archived"; TA["prio"] = 2.5
    Tn = pd.concat([Tn, TA], ignore_index=True)
Tn["artist_title_raw"] = Tn.track_id.map(meta.artist_title_raw)
Tn["title"] = Tn.track_id.map(meta.title).fillna(Tn.title)
Tn["artist"] = Tn.track_id.map(meta.artist).fillna(Tn.artist)
Tn["artist_title_raw"] = Tn.artist_title_raw.fillna(Tn.artist.fillna("") + " - " + Tn.title.fillna(""))
for c in ("weeks_on_chart", "peak", "total_streams", "streams_change"):
    Tn[c] = np.nan
Tn = Tn[Tn.streams.notna()]
direct_weeks = set(zip(D.region, D.week_end_thursday))
Tn = Tn[[(r, w) not in direct_weeks for r, w in zip(Tn.region, Tn.week_end_thursday)]]
Tn = Tn[Tn.week_end_thursday >= "2022-12-22"]
cols = ["region", "week_end_thursday", "rank", "track_id", "title", "artist", "artist_title_raw", "streams", "streams_change",
        "weeks_on_chart", "peak", "total_streams", "source", "capture_ts", "quality"]
A["prio"] = A.quality.map({"direct": 0, "derived_next_week": 1, "derived_next_week_rank_unknown": 3})
Tn["capture_ts"] = pd.to_datetime(Tn.capture_ts, utc=True)
A["capture_ts"] = pd.to_datetime(A.capture_ts, utc=True)
F = pd.concat([A[cols + ["prio"]], Tn[cols + ["prio"]]], ignore_index=True).sort_values(["region", "week_end_thursday", "prio", "rank"])
n0 = len(F)
F = F.drop_duplicates(k, keep="first")                      # same track from two sources -> chart-page row wins
# same song under several kworb track ids (identical rank and streams): keep one row, list the other ids
rk_key = ["region", "week_end_thursday", "rank", "streams"]
ranked = F[F["rank"].notna()]
al = ranked.groupby(rk_key).track_id.agg(list)
al = al[al.map(len) > 1]
keep = ~(F["rank"].notna() & F.duplicated(rk_key, keep="first"))
print("rows dropped as same-track duplicates:", n0 - len(F), "| alias-id rows collapsed (same rank and streams, other track id):", int((~keep).sum()))
F = F[keep].copy()
amap = {key: ",".join(v[1:]) for key, v in al.items()}
F["alias_track_ids"] = [None if pd.isna(x) else amap.get((r, w, x, y)) for r, w, x, y in zip(F.region, F.week_end_thursday, F["rank"], F.streams)]
dupr = F[F["rank"].notna() & F.duplicated(["region", "week_end_thursday", "rank"], keep=False)]
print("rows sharing a rank with DIFFERENT streams:", len(dupr))
if len(dupr):
    print(dupr[cols[:8] + ["quality"]].head(30).to_string())
F["rank_is_estimated"] = False

# ---------- 2b. weeks without a full exact chart: add rows from Thursday/Friday daily-chart captures (step h)
dp = os.path.join(INT, "g03_daily7_rows.parquet")
if os.path.exists(dp):
    R = pd.read_parquet(dp)
    R["week_end_thursday"] = pd.to_datetime(R.week_end_thursday)
    R["capture_ts"] = pd.to_datetime(R.capture_ts, utc=True)
    R["prio"] = R.quality.map({"daily7_thursday_page": 4, "daily7_friday_page": 5})
    R = R.sort_values(["region", "week_end_thursday", "prio", "rank_est"]).drop_duplicates(k, keep="first")
    nex = F[F["rank"].notna()].groupby(["region", "week_end_thursday"]).size()
    parts = []
    for (reg, W), g in R.groupby(["region", "week_end_thursday"]):
        if nex.get((reg, W), 0) >= 200:
            continue
        ex = F[(F.region == reg) & (F.week_end_thursday == W)]
        g = g[~g.track_id.isin(set(ex.track_id)) & ~g.streams.isin(set(ex.streams))].copy()   # second test removes alias ids
        g = g.sort_values(["rank_est", "track_id"]).drop_duplicates("streams", keep="first")   # alias ids within the daily page itself
        u = pd.concat([ex[["track_id", "rank", "streams"]].assign(exact=True), g[["track_id", "streams"]].assign(exact=False)], ignore_index=True)
        u = u.sort_values(["streams", "exact"], ascending=[False, False])
        cur, est = 0, {}
        for tid, r_, ex_ in zip(u.track_id, u["rank"], u.exact):       # walk down by streams; exact rows re-anchor the counter
            if ex_ and not pd.isna(r_):
                cur = int(r_)
            elif not ex_:
                cur += 1; est[tid] = cur
        g["rank"] = g.track_id.map(est).astype(float)
        taken = set(ex["rank"].dropna().astype(int))
        conflict = g["rank"].isin(taken) | g["rank"].duplicated(keep=False)   # also two estimated rows landing on one rank
        g.loc[conflict, "quality"] = g.quality[conflict] + "_rank_conflict"
        g.loc[conflict, "rank"] = np.nan
        g = g[g["rank"].isna() | (g["rank"] <= 200)]
        parts.append(g)
    if parts:
        G = pd.concat(parts, ignore_index=True)
        for c in ("weeks_on_chart", "peak", "total_streams", "streams_change"):
            G[c] = np.nan
        G["alias_track_ids"] = None
        G["rank_is_estimated"] = True
        print("daily-7Day rows added:", len(G), "| weeks:", G.groupby("region").week_end_thursday.nunique().to_dict(),
              "| rank conflicts (rank left empty):", int(G["rank"].isna().sum()))
        F = pd.concat([F, G[list(F.columns)]], ignore_index=True)

# streams_change: the kworb Streams+ value on direct rows; otherwise computed from the previous week's row of the same track id
prev = F[k + ["streams"]].copy()
prev["week_end_thursday"] += pd.Timedelta(days=7)
F = F.merge(prev.rename(columns={"streams": "prev_streams"}), on=k, how="left")
F["streams_change_src"] = np.where(F.streams_change.notna(), "kworb_page", None)
both = F[F.streams_change.notna() & F.prev_streams.notna() & ~F.rank_is_estimated]
print("streams_change check (kworb Streams+ vs own previous-week row): cells", len(both), "| equal",
      int((both.streams - both.prev_streams == both.streams_change).sum()))
fill = F.streams_change.isna() & F.prev_streams.notna()
F.loc[fill, "streams_change"] = F.streams[fill] - F.prev_streams[fill]
F.loc[fill, "streams_change_src"] = "computed_prev_week_row"
F = F.drop(columns=["prev_streams", "prio"]).rename(columns={"peak": "peak_rank"})
F["week_start_friday"] = F.week_end_thursday - pd.Timedelta(days=6)
F = F.sort_values(["region", "week_end_thursday", "rank", "streams"], ascending=[True, True, True, False]).reset_index(drop=True)
rk = F[F["rank"].notna()]
viol = (rk.groupby(["region", "week_end_thursday"]).streams.diff() > 0)
print("rank-order violations (streams increase with rank within a week):", int(viol.sum()))
if viol.sum():
    print(rk[viol][["region", "week_end_thursday", "rank", "title", "streams", "quality"]].head(20).to_string())
    F.loc[rk[viol].index, "quality"] = F.loc[rk[viol].index, "quality"] + "_suspect_rank_order"


def wq(g):
    q = g.quality
    n = int(g["rank"].notna().sum())
    if (q == "direct").all():
        return "direct_capture_200"
    if not q.str.startswith("daily7").any():
        return "reconstructed_exact_200" if n >= 200 else "reconstructed_exact_partial"
    return "daily7_estimated_ranks"


wn = F.groupby(["region", "week_end_thursday"])[["quality", "rank"]].apply(wq).rename("week_quality")
F = F.merge(wn.reset_index(), on=["region", "week_end_thursday"])
F["is_holdout_week"] = F.week_end_thursday > pd.Timestamp("2026-11-13")
for c in ("rank", "weeks_on_chart", "peak_rank"):
    F[c] = F[c].astype("Int64")
for c in ("streams", "streams_change", "total_streams"):
    F[c] = F[c].round().astype("Int64")
F["week_end_thursday"] = F.week_end_thursday.dt.date
F["week_start_friday"] = F.week_start_friday.dt.date
out_cols = ["region", "week_end_thursday", "week_start_friday", "rank", "rank_is_estimated", "track_id", "alias_track_ids", "title", "artist",
            "artist_title_raw", "streams", "streams_change", "streams_change_src", "weeks_on_chart", "peak_rank", "total_streams", "source",
            "capture_ts", "quality", "week_quality", "is_holdout_week"]
for reg in ("global", "us"):
    F[F.region == reg][out_cols].to_parquet(os.path.join(OUT, f"weekly_top200_{reg}.parquet"), index=False)
    print("wrote", f"weekly_top200_{reg}.parquet", int((F.region == reg).sum()), "rows", F[F.region == reg].week_end_thursday.nunique(), "weeks")
# G13 (Spotify part): the same rows for the model-fitting window only, both regions in one file
HIST = os.path.join(STRAT, "data_ext", "history"); os.makedirs(HIST, exist_ok=True)
Hh = F[(F.week_end_thursday >= pd.Timestamp("2022-12-29").date()) & (F.week_end_thursday < pd.Timestamp("2025-10-02").date())][out_cols]
Hh.to_parquet(os.path.join(HIST, "spotify_weekly_2023_2025.parquet"), index=False)
print("wrote history/spotify_weekly_2023_2025.parquet", len(Hh), "rows")
print("rows by quality:")
print(F.groupby(["region", "quality"]).size().unstack(0).to_string())
print("weeks by week_quality:")
print(F.drop_duplicates(["region", "week_end_thursday"]).groupby(["region", "week_quality"]).size().unstack(0).to_string())

# ---------- 3. coverage by week
rows = []
latest = max(F.week_end_thursday)
for reg in ("global", "us"):
    R_ = F[F.region == reg]
    for W in pd.date_range("2022-12-22", latest, freq="W-THU"):
        g = R_[R_.week_end_thursday == W.date()]
        ranks = set(g["rank"].dropna().astype(int))
        exr = set(g[~g.rank_is_estimated]["rank"].dropna().astype(int))

        def nm(i):
            x = g[g["rank"] == i]
            return (x.artist_title_raw.iloc[0], int(x.streams.iloc[0])) if len(x) else (None, None)
        r1, r2 = nm(1), nm(2)
        rows.append(dict(region=reg, week_end_thursday=W.date(), target_window=W >= pd.Timestamp("2025-10-02"),
                         is_holdout_week=W > pd.Timestamp("2026-11-13"),
                         week_source=("none" if not len(g) else g.week_quality.iloc[0]),
                         n_rows=len(g), n_ranked=len(ranks), n_exact_rank=len(exr),
                         n_direct=int((g.quality == "direct").sum()), n_derived_next_week=int(g.quality.str.startswith("derived").sum()),
                         n_track_page=int(g.quality.str.startswith("track_page").sum()), n_daily7=int(g.quality.str.startswith("daily7").sum()),
                         top2_complete={1, 2} <= ranks, top10_complete=set(range(1, 11)) <= ranks, top50_complete=set(range(1, 51)) <= ranks,
                         top10_exact=set(range(1, 11)) <= exr,
                         n_missing_ranks=200 - len(ranks & set(range(1, 201))),
                         missing_ranks_top50=" ".join(str(i) for i in range(1, 51) if i not in ranks) if len(g) else "all",
                         rank1=r1[0], rank1_streams=r1[1], rank2=r2[0], rank2_streams=r2[1],
                         capture_ts_max=g.capture_ts.max() if len(g) else None))
C = pd.DataFrame(rows)
C.to_csv(os.path.join(OUT, "weekly_top200_coverage.csv"), index=False)
bstart = pd.Timestamp("2023-01-05").date()
for reg in ("global", "us"):
    for name, m in (("TARGET 2025-10-02..latest", C.target_window), ("BACKWARD 2023-01-05..2025-09-25", ~C.target_window & (C.week_end_thursday >= bstart))):
        c = C[(C.region == reg) & m]
        print(f"{reg} {name}: weeks {len(c)} | direct capture {int((c.week_source == 'direct_capture_200').sum())} | all-200 exact {int((c.n_exact_rank == 200).sum())} | "
              f"all-200 incl. estimated ranks {int((c.n_ranked == 200).sum())} | >=150 ranked {int((c.n_ranked >= 150).sum())} | top10 exact {int(c.top10_exact.sum())} | "
              f"top10 complete {int(c.top10_complete.sum())} | top2 complete {int(c.top2_complete.sum())} | no rows {int((c.n_rows == 0).sum())}")
    c = C[(C.region == reg) & C.target_window & (C.n_exact_rank < 200)]
    print(c[["week_end_thursday", "n_ranked", "n_direct", "n_derived_next_week", "n_track_page", "top10_complete", "missing_ranks_top50"]].to_string())
    b = C[(C.region == reg) & ~C.target_window & (C.week_end_thursday >= bstart)]
    b = b.assign(y=pd.to_datetime(b.week_end_thursday).dt.year)
    print(reg, "backward weeks by year:")
    print(b.groupby("y").agg(weeks=("n_rows", "size"), direct=("week_source", lambda s: int((s == "direct_capture_200").sum())),
                             exact200=("n_exact_rank", lambda s: int((s == 200).sum())),
                             daily7=("week_source", lambda s: int((s == "daily7_estimated_ranks").sum())),
                             ge150=("n_ranked", lambda s: int((s >= 150).sum())), top10_exact=("top10_exact", "sum"),
                             top10=("top10_complete", "sum"), top2=("top2_complete", "sum")).to_string())

# ---------- 4. Polymarket cross-check (non-holdout events only)
E = pd.read_csv(os.path.join(STRAT, "audit", "tables_00", "events_mapping.csv"))
E = E[E.family.isin(["spotify_global", "spotify_us"]) & (E.resolved == True)].copy()
E["title_date"] = pd.to_datetime(E.title_date)
E["wk"] = pd.to_datetime(E.thu_A).dt.date
print("\nPolymarket events in mapping: resolved Spotify", len(E), "| title_date range", E.title_date.min().date(), E.title_date.max().date(),
      "| holdout (title date > 2026-11-13) excluded:", int((E.title_date > "2026-11-13").sum()))
E = E[E.title_date <= "2026-11-13"]
E["check_source"] = "audit_events_mapping"
emp = os.path.join(STRAT, "data_ext", "pm", "event_master.csv")
if os.path.exists(emp):
    M = pd.read_csv(emp)
    M = M[M.family.isin(["spotify_global", "spotify_us"]) & (M.status == "resolved") & (M.is_holdout == False) & ~M.event_id.isin(E.event_id)].copy()
    M["title_date"] = pd.to_datetime(M.title_date)
    M = M[M.title_date <= "2026-11-13"]
    M["wk"] = pd.to_datetime(M.tracking_week_thu).dt.date
    M["win_other"] = M.other_won.astype(str).str.lower() == "true"
    M["win_label"] = M.winner_label
    M["win_song"] = M.winner_label.astype(str).str.rsplit(" - ", n=1).str[0]
    M["check_source"] = "g01_event_master"
    print("additional non-holdout resolved Spotify events from pm/event_master.csv:", len(M), sorted(M.title_date.dt.date.astype(str).unique()))
    E = pd.concat([E, M[["event_id", "family", "rank", "title_date", "wk", "win_other", "win_label", "win_song", "check_source"]]], ignore_index=True)
res = []
for _, e in E.iterrows():
    reg = "global" if e.family == "spotify_global" else "us"
    g = F[(F.region == reg) & (F.week_end_thursday == e.wk) & (F["rank"] == int(e["rank"]))]
    rec = dict(event_id=e.event_id, family=e.family, pm_rank=int(e["rank"]), title_date=e.title_date.date(), week_end_thursday=e.wk,
               pm_winner=e.win_label, pm_other=bool(e.win_other), check_source=e.check_source)
    if len(g):
        x = g.iloc[0]
        rec.update(chart_title=x.title, chart_artist=x.artist, chart_streams=int(x.streams), chart_quality=x.quality)
        if e.win_other:
            rec["agree"] = None
        else:
            a, b = ntitle(e.win_song), ntitle(x.title)
            rec["agree"] = bool(a == b or (len(a) > 3 and (a in b or b in a)))
    else:
        rec.update(chart_title=None, agree=None, chart_quality="missing")
    res.append(rec)
P = pd.DataFrame(res)
P.to_csv(os.path.join(OUT, "weekly_top200_polymarket_check.csv"), index=False)
named = P[~P.pm_other]
print("named winners:", len(named), "| chart row found:", int(named.chart_title.notna().sum()), "| agree:", int((named.agree == True).sum()))
print(named.groupby(["family", "pm_rank"]).agg(n=("agree", "size"), agree=("agree", lambda s: int((s == True).sum()))).to_string())
print("named winners by chart row quality:", named.chart_quality.value_counts().to_dict())
print("disagreements / missing:")
print(named[named.agree != True].to_string())
print("Other-resolved events (chart song shown for reference):")
print(P[P.pm_other][["family", "pm_rank", "title_date", "week_end_thursday", "chart_title", "chart_artist"]].to_string())
