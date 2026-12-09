"""G04 step e: validation against the official Spotify chart files (ground truth) and track-id handling checks. No network.
Run after g04_c/g04_d have been built twice: normally, and with G04_VARIANT=noofficial (a panel that never saw the official
files; g04_run_all.py does both).
 A  every non-official source value vs the official value of the same (stream_date, track_id)
 B  the no-official panel vs official, by flag and method (this is the honest accuracy of observed / derived_exact /
    derived_approx cells on days where no official file exists)
 C  how the weekly chart treats several track ids of one song (own id / sum of ids / max per day), on weeks whose
    7 days are all official
 D  how kworb's daily page treats two ids of one song on one day (it adds them), on official days
 E  kworb daily pages with a missing rank (= two chart entries merged into one row), incl. the 2025-12-24 Last Christmas case
Outputs: spotify/g04_tables/validation_*.csv, spotify/logs/g04_e_validate.log"""
import os, sys, warnings
warnings.simplefilter("ignore")
import pandas as pd, numpy as np
from g04_common import DX, OUT, INT, TAB

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 60)
pd.set_option("display.max_rows", 300)
LOG = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); LOG.append(s)


O = pd.read_parquet(os.path.join(INT, "g04_obs_official.parquet"))
O = O.drop_duplicates(["date", "track_id"])
odays = sorted(O.date.unique())
say("official GLOBAL daily files:", len(odays), "days", odays[0], "..", odays[-1], "| rows", len(O))
rng = pd.date_range(odays[0], odays[-1]).strftime("%Y-%m-%d")
gaps = [d for d in rng if d not in set(odays)]
say("days inside that range without an official file:", len(gaps), gaps)
off = O.set_index(["date", "track_id"]).streams

# ---------------------------------------------------------------- A  source by source
cand = pd.read_parquet(os.path.join(INT, "g04_candidates.parquet"))
c = cand[cand.source != "official_spotify_charts"].drop_duplicates(["date", "track_id", "source", "streams"])
c = c.join(off.rename("official"), on=["date", "track_id"]).dropna(subset=["official"])
c["fam"] = c.source.str.replace(r"^g02:.*", "g02_kworb_recent", regex=True)
c["exact"] = c.streams == c.official
c["rel"] = (c.streams - c.official) / c.official
A = c.groupby("fam").agg(n_cells=("exact", "size"), n_exact=("exact", "sum"), n_days=("date", "nunique"),
                         max_abs_rel=("rel", lambda s: s.abs().max())).reset_index()
A["agreement_rate"] = A.n_exact / A.n_cells
A.to_csv(os.path.join(TAB, "validation_official_vs_source.csv"), index=False)
say("\nA. non-official source values vs official, same (stream_date, track_id):")
say(A.to_string(index=False))
u = c.drop_duplicates(["date", "track_id", "streams"])
ucell = u.groupby(["date", "track_id"]).exact.all()
say("distinct cells with at least one kworb/Wayback/team value and an official value:", len(ucell),
    "| all non-official values equal official:", int(ucell.sum()), f"({ucell.mean():.5f})")
bad = c[~c.exact].sort_values(["date", "track_id"])
bad.to_csv(os.path.join(TAB, "validation_official_vs_source_disagreements.csv"), index=False)
say("disagreeing (cell, source) pairs:", len(bad), "| distinct cells:", bad[["date", "track_id"]].drop_duplicates().shape[0])
if len(bad):
    say(bad[["date", "track_id", "source", "streams", "official", "rel"]].head(40).to_string())

# official cells that no other source had at all
allc = set(zip(c.date, c.track_id))
only = O[[(d, t) not in allc for d, t in zip(O.date, O.track_id)]]
say("official cells with no kworb/Wayback/team value at all (new information):", len(only), "of", len(O),
    "| with official rank <= 50:", int((only["rank"] <= 50).sum()))

# ---------------------------------------------------------------- B  no-official panel vs official
vp = os.path.join(INT, "g04_variant_noofficial", "global_daily_patched.parquet")
if os.path.exists(vp):
    Pn = pd.read_parquet(vp)
    x = Pn.join(off.rename("official"), on=["stream_date", "track_id"]).dropna(subset=["official"])
    x["rel"] = (x.streams - x.official) / x.official
    x["exact"] = x.streams == x.official
    x["m"] = x.method.where(x.flag != "observed", "observed")

    def agg(g):
        a = g.rel.abs()
        return pd.Series(dict(n_cells=len(g), n_exact=int(g.exact.sum()), agreement_rate=g.exact.mean(),
                              within_0_1pct=int((a <= 1e-3).sum()), within_1pct=int((a <= 1e-2).sum()), within_5pct=int((a <= 5e-2).sum()),
                              median_abs_rel=a.median(), p90_abs_rel=a.quantile(0.9), max_abs_rel=a.max()))
    B1 = x.groupby("flag").apply(agg).reset_index()
    B2 = x.groupby(["flag", "m"]).apply(agg).reset_index().rename(columns={"m": "method"})
    B2.to_csv(os.path.join(TAB, "validation_noofficial_panel_vs_official.csv"), index=False)
    say("\nB. panel rebuilt WITHOUT official files, compared with official on the", x.stream_date.nunique(), "official days:")
    say(B1.to_string(index=False))
    say(B2.to_string(index=False))
    xb = x[~x.exact & x.flag.isin(["observed", "derived_exact"])].sort_values("rel", key=abs, ascending=False)
    xb[["stream_date", "track_id", "title", "artist", "streams", "official", "rel", "flag", "method", "source", "quality"]].to_csv(
        os.path.join(TAB, "validation_noofficial_exact_cells_wrong.csv"), index=False)
    say("observed / derived_exact cells of the no-official panel that differ from official:", len(xb))
    if len(xb):
        say(xb[["stream_date", "title", "streams", "official", "rel", "flag", "method", "source"]].head(30).to_string())
    have = set(zip(Pn.stream_date, Pn.track_id))
    O["in_noofficial_panel"] = [(d, t) in have for d, t in zip(O.date, O.track_id)]
    cov = O.assign(top10=O["rank"] <= 10, top50=O["rank"] <= 50)
    say("coverage of the official Top 200 cells by the no-official panel: all", f"{cov.in_noofficial_panel.mean():.4f}",
        "| rank<=50", f"{cov[cov.top50].in_noofficial_panel.mean():.4f}", "| rank<=10", f"{cov[cov.top10].in_noofficial_panel.mean():.4f}")
    # contender cells
    xc = x[x.is_pm_contender_song]
    if len(xc):
        say("  contender-song cells only:")
        say(xc.groupby("flag").apply(agg).reset_index().to_string(index=False))
else:
    say("\nB. skipped: no-official variant panel not built (run with G04_VARIANT=noofficial)")

# ---------------------------------------------------------------- C  weekly chart and several ids of one song
P = pd.read_parquet(os.path.join(OUT, "global_daily_patched.parquet"))
key_of = P.drop_duplicates("track_id").set_index("track_id").song_key.to_dict()
W = pd.read_parquet(os.path.join(OUT, "weekly_top200_global.parquet"))
W["week"] = W.week_end_thursday.astype(str).str[:10]
W = W[W.quality.isin(["direct", "derived_next_week"])].copy()
oset = set(odays)
O["song_key"] = O.track_id.map(key_of)
rows = []
for wk in sorted(W.week.unique()):
    days = [(pd.Timestamp(wk) - pd.Timedelta(days=k)).strftime("%Y-%m-%d") for k in range(6, -1, -1)]
    if not all(d in oset for d in days):
        continue
    o = O[O.date.isin(days)]
    piv = o.pivot(index="date", columns="track_id", values="streams").reindex(days)
    wkrows = W[W.week == wk]
    nrow_song = wkrows.assign(k=wkrows.track_id.map(key_of)).groupby("k").size()
    for r in wkrows.itertuples():
        k = key_of.get(r.track_id)
        ids = [r.track_id] + [a for a in str(r.alias_track_ids or "").split(",") if len(a) == 22]
        sid = sorted(set(o[o.song_key == k].track_id)) if k else []
        own = piv[r.track_id] if r.track_id in piv.columns else pd.Series(np.nan, index=days)
        M = piv[[i for i in sid if i in piv.columns]] if sid else pd.DataFrame(index=days)
        rec = dict(week=wk, rank=r.rank, track_id=r.track_id, title=r.title, weekly=int(r.streams), n_ids_song_on_daily=len(sid),
                   n_weekly_rows_song=int(nrow_song.get(k, 1)) if k else 1,
                   own_days=int(own.notna().sum()), own_sum=float(own.sum()),
                   song_days=int(M.notna().any(axis=1).sum()) if len(sid) else 0,
                   sum_ids=float(M.sum(axis=1).sum()) if len(sid) else np.nan,
                   max_ids=float(M.max(axis=1).sum()) if len(sid) else np.nan,
                   days_two_ids=int((M.notna().sum(axis=1) > 1).sum()) if len(sid) else 0)
        rows.append(rec)
Cw = pd.DataFrame(rows)
if len(Cw):
    for k_ in ("own_sum", "sum_ids", "max_ids"):
        Cw["eq_" + k_] = (Cw[k_] - Cw.weekly).abs() < 0.5
    Cw.to_csv(os.path.join(TAB, "validation_weekly_vs_official_dailies.csv"), index=False)
    say("\nC. weekly chart rows (kworb weekly page) vs the 7 OFFICIAL dailies; weeks with 7 official days:", Cw.week.nunique(),
        sorted(Cw.week.unique()))
    full = Cw[Cw.song_days == 7]
    one = full[full.n_ids_song_on_daily == 1]
    say("  songs with ONE official id and all 7 days on the daily chart:", len(one), "| weekly == sum of 7 official dailies:", int(one.eq_sum_ids.sum()),
        f"({one.eq_sum_ids.mean():.4f})", "| of these the kworb weekly row carries a different id than the official files:", int((one.own_days == 0).sum()))
    if (~one.eq_sum_ids).any():
        o1 = one[~one.eq_sum_ids].assign(rel=lambda d: (d.sum_ids - d.weekly) / d.weekly)
        say("  one-id rows that differ:", len(o1), "| max |rel|", f"{o1.rel.abs().max():.5f}")
        say(o1.sort_values("rel", key=abs, ascending=False)[["week", "rank", "title", "weekly", "sum_ids", "rel"]].head(12).to_string())
    multi = full[full.n_ids_song_on_daily > 1]
    say("  song-weeks with SEVERAL official ids on the daily chart during the week (7 song-days):", len(multi))
    sw = multi[multi.days_two_ids == 0]; co = multi[multi.days_two_ids > 0]
    say("    id SWITCH (never two ids on one day):", len(sw), "| weekly == sum over ids (= per-day max):", int(sw.eq_sum_ids.sum()),
        "| weekly == the kworb row's own id only:", int(sw.eq_own_sum.sum()))
    say("    CONCURRENT ids (two ids on at least one day):", len(co), "| weekly == own id only:", int(co.eq_own_sum.sum()),
        "| == sum over ids:", int(co.eq_sum_ids.sum()), "| == per-day max over ids:", int(co.eq_max_ids.sum()))
    say(multi[["week", "rank", "title", "track_id", "weekly", "n_weekly_rows_song", "own_days", "days_two_ids", "own_sum", "sum_ids", "max_ids",
               "eq_own_sum", "eq_sum_ids", "eq_max_ids"]].to_string())
    part = Cw[(Cw.song_days < 7) & (Cw.song_days > 0)]
    say("  rows with fewer than 7 days on the daily Top 200 (weekly total includes off-chart days, cannot be checked):", len(part),
        "| rows where daily-sum exceeds the weekly total (would be an error):", int((part.max_ids > part.weekly + 0.5).sum()))

# ---------------------------------------------------------------- D  kworb daily page vs official for multi-id songs
ch = pd.read_parquet(os.path.join(INT, "g04_obs_chart.parquet"))
chp = ch.sort_values("capture_ts").drop_duplicates(["chart_date", "track_id"], keep="last")
k = chp[chp.chart_date.isin(oset)].rename(columns={"chart_date": "date"})
say("\nD. kworb daily chart pages on official days:", k.date.nunique(), "days")
if len(k):
    kk = k.join(off.rename("official"), on=["date", "track_id"])
    kk["song_key"] = kk.track_id.map(key_of)
    ssum = O.groupby(["date", "song_key"]).agg(sum_ids=("streams", "sum"), n_ids=("track_id", "nunique"))
    kk = kk.join(ssum, on=["date", "song_key"])
    nrow = k.groupby("date").size()
    say("  rows per kworb page: min", int(nrow.min()), "max", int(nrow.max()), "| pages with fewer than 200 rows:", int((nrow < 200).sum()))
    m = kk[kk.official.notna()]
    say("  kworb row == official value of the same id:", int((m.streams == m.official).sum()), "/", len(m))
    d = m[m.streams != m.official]
    say("  differing rows:", len(d), "| of which kworb == sum of the song's ids that day:", int((d.streams == d.sum_ids).sum()))
    if len(d):
        say(d[["date", "rank", "title", "streams", "official", "sum_ids", "n_ids"]].head(20).to_string())
    noid = kk[kk.official.isna()]
    say("  kworb rows whose id is not on the official chart that day:", len(noid))

# ---------------------------------------------------------------- E  pages with a missing rank
res = []
for cd, g in chp.groupby("chart_date"):
    g = g.dropna(subset=["rank"]).sort_values("rank")
    r = g["rank"].astype(int).values; s = g.streams.values
    if len(r) < 150:
        continue
    for mr in sorted(set(range(1, int(r.max()) + 1)) - set(r)):
        lo = s[r > mr].max() if (r > mr).any() else np.nan
        hi = s[r < mr].min() if (r < mr).any() else np.nan
        res.append(dict(chart_date=cd, missing_rank=mr, hidden_entry_streams_min=lo, hidden_entry_streams_max=hi,
                        has_official=cd in oset))
E = pd.DataFrame(res)
say("\nE. kworb daily pages (>=150 rows):", chp.chart_date.nunique(), "| pages with a rank the parser could not read (row without numbers = second entry of a song merged into its other row; row without track link = unidentified entry):",
    E.chart_date.nunique() if len(E) else 0)
if len(E):
    # candidate merged rows: weekly excess of a song falls inside the bracket of the hidden entry
    RA = pd.read_csv(os.path.join(TAB, "weekly_recon_before_repair.csv"))
    out = []
    for e in E.itertuples():
        wk = (pd.Timestamp(e.chart_date) + pd.Timedelta(days=(3 - pd.Timestamp(e.chart_date).weekday()) % 7)).strftime("%Y-%m-%d")
        g = RA[(RA.week == wk) & (RA.n_days == 7) & (RA["diff"] >= e.hidden_entry_streams_min) & (RA["diff"] <= e.hidden_entry_streams_max)]
        # what the raw kworb page prints at the missing rank (a row without track link / without numbers is dropped by the parser)
        rawrow = ""
        try:
            import re as _re
            cf = pd.read_csv(os.path.join(INT, "g04_chart_captures.csv"))
            for f_ in cf[cf.chart_date == e.chart_date].file:
                raw_ = open(os.path.join(DX, f_), "rb").read().decode("utf-8", "replace")
                for tr_ in _re.findall(r"<tr[^>]*>(.*?)</tr>", raw_[raw_.find("<tbody>"):], _re.S):
                    tds_ = [_re.sub("<[^>]+>", "", x_).strip() for x_ in _re.findall(r"<td[^>]*>(.*?)</td>", tr_, _re.S)]
                    if tds_ and tds_[0] == str(e.missing_rank):
                        rawrow = f"{tds_[2]} | streams='{tds_[6] if len(tds_) > 6 else ''}'"
                if rawrow:
                    break
        except Exception as ex_:
            rawrow = "n/a " + repr(ex_)[:60]
        out.append(dict(e._asdict(), week=wk, raw_row_at_missing_rank=rawrow,
                        songs_whose_weekly_excess_fits="; ".join(f"{t} (+{int(d)})" for t, d in zip(g.title, g["diff"]))))
    E = pd.DataFrame(out).drop(columns="Index")
    E.to_csv(os.path.join(TAB, "validation_kworb_pages_missing_rank.csv"), index=False)
    say(E.to_string(index=False))

# ---------------------------------------------------------------- F  off-chart evidence vs official
okeys = set(zip(O.date, O.song_key)); oids = set(zip(O.date, O.track_id))
say("\nF. off-chart evidence from kworb track pages, checked on official days (is the SONG really absent from the official Top 200?)")
frames = []
fp = os.path.join(INT, "g04_obs_track_dash.parquet")
if os.path.exists(fp):
    frames.append(pd.read_parquet(fp)[["date", "track_id"]].assign(basis="track_page_global_dash"))
fp = os.path.join(INT, "g04_obs_track_norow.parquet")
if os.path.exists(fp):
    frames.append(pd.read_parquet(fp)[["date", "track_id", "basis"]])
if frames:
    D = pd.concat(frames, ignore_index=True)
    D = D[D.date.isin(oset)].copy()
    D["song_key"] = D.track_id.map(key_of)
    D["id_on_official"] = [(d, t) in oids for d, t in zip(D.date, D.track_id)]
    D["song_on_official"] = [((d, t) in oids) or (isinstance(k, str) and (d, k) in okeys) for d, t, k in zip(D.date, D.track_id, D.song_key)]
    F = D.groupby("basis").agg(n_id_days=("date", "size"), n_ids=("track_id", "nunique"), id_on_official=("id_on_official", "sum"),
                               song_on_official_any_id=("song_on_official", "sum")).reset_index()
    F["id_rule_error_rate"] = F.id_on_official / F.n_id_days
    F.to_csv(os.path.join(TAB, "validation_offchart_rules_vs_official.csv"), index=False)
    say("  per (day, track id) evidence cell:")
    say(F.to_string(index=False))
    if D.song_on_official.any():
        x = D[D.song_on_official].groupby(["basis", "track_id", "song_key"]).agg(n=("date", "size"), first=("date", "min"), last=("date", "max")).reset_index()
        say("  ids whose page says 'no chart' while the song is on the official chart (another id of the song is charting):")
        say(x.to_string(index=False))
vo = os.path.join(INT, "g04_variant_noofficial", "global_daily_song.parquet")
if os.path.exists(vo):
    Sn = pd.read_parquet(vo)
    m = Sn[(Sn.flag == "missing") & Sn.known_off_chart & Sn.stream_date.isin(oset)].copy()
    m["on_official"] = [(d, k) in okeys for d, k in zip(m.stream_date, m.song_key)]
    say("  SONG level, no-official panel: contender song-days declared 'known off chart' on official days:", len(m),
        "| actually on the official chart (rule wrong):", int(m.on_official.sum()))
    if "off_chart_basis" in m.columns and len(m):
        say(m.groupby("off_chart_basis").agg(n=("on_official", "size"), wrong=("on_official", "sum")).to_string())
    if m.on_official.any():
        say(m[m.on_official][["stream_date", "song_key", "off_chart_basis"]].to_string())
    m2 = Sn[(Sn.flag == "missing") & ~Sn.known_off_chart & ~Sn.not_yet_published & Sn.stream_date.isin(oset)]
    w2 = [(d, k) in okeys for d, k in zip(m2.stream_date, m2.song_key)]
    say("  SONG level, no-official panel: contender song-days 'missing unknown' on official days:", len(m2), "| actually on the official chart:", int(sum(w2)),
        "| actually off the official chart:", len(m2) - int(sum(w2)))

fp = os.path.join(INT, "g04_variant_noofficial", "tables", "offchart_song_rule_check.csv")
if os.path.exists(fp):
    CH = pd.read_csv(fp)
    say("  SONG level, ALL songs, no-official panel, track-page / kworb-identity evidence only (full-chart shortcut switched off):",
        len(CH), "song-days declared off chart on official days | actually on the official chart:", int(CH.on_official.sum()),
        f"({CH.on_official.mean():.5%})")
    CH["basis_main"] = CH.basis.str.split("|").str[0]
    say(CH.groupby("basis").agg(n=("on_official", "size"), wrong=("on_official", "sum")).to_string())
    if CH.on_official.any():
        say(CH[CH.on_official].to_string())

open(os.path.join(OUT, "logs", "g04_e_validate.log"), "w", encoding="utf-8").write("\n".join(LOG))
