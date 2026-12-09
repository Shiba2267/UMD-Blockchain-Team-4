"""G02 - Spotify Global + US daily streams for the rolling ~31-day kworb window (audit report 07, recipe R1).

Usage:  python G02_kworb_recent_daily.py            full run: chart pages -> seeds -> crawl -> gap seeds -> build -> validate
        python G02_kworb_recent_daily.py --build    no network: rebuild parquet + validation from the raw files on disk
        python G02_kworb_recent_daily.py --fresh    force a new chart-page snapshot (default reuses one younger than 6 h)

Seeds (track ids only from kworb pages fetched now, never from spotify_daily.csv):
  A. all rows of the four live chart pages (global_daily, us_daily, global_weekly, us_weekly)
  B. Polymarket contender labels (markets.csv + gap_fill + open Gamma events) matched by title/artist to the live chart and
     totals pages (all matching ids are crawled, because one song can have several ids)
  C. every track id on Wayback copies of global_daily / us_daily captured inside the window
  D. gap round: for each day/region where a rank <= 50 is still absent, the song NAME at that rank is looked up in
     spotify_daily.csv (name only) and mapped to ids through the live totals pages
Everything is cached; re-running only fetches what is missing for the current kworb chart date.
"""
import os, sys, json, glob, time
import pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from G02_common import *

BUILD_ONLY = "--build" in sys.argv
FRESH = "--fresh" in sys.argv
WINDOW_START = "2026-10-30"
TOPK = 50
OUT = os.path.join(SP, "daily_recent_global_us.parquet")
DERIV = os.path.join(SP, "g02_tables")
os.makedirs(DERIV, exist_ok=True)
WB = os.path.join(RAW, "wayback")


def latest_chart_dir():
    ds = sorted(d for d in glob.glob(os.path.join(RAW, "charts", "*")) if all(os.path.exists(os.path.join(d, p + ".html")) for p in CHART_PAGES + TOTALS_PAGES))
    return ds[-1] if ds else None


def wayback_seed_captures():
    """CDX list of daily-chart captures inside the window, then download each (>= 6.5 s apart)."""
    got = []
    for page in ("global_daily", "us_daily"):
        cdxp = os.path.join(WB, f"cdx_{page}_{now_utc():%Y-%m-%d}.json")
        url = ("https://web.archive.org/cdx/search/cdx?url=kworb.net/spotify/country/" + page +
               ".html&from=20261030&output=json&filter=statuscode:200&collapse=digest")
        try:
            fetch(url, cdxp)
            rows = json.load(open(cdxp, encoding="utf-8"))[1:]
        except Exception as e:
            log("CDX failed for", page, repr(e)); rows = []
            old = os.path.join(PROBE, f"cdx_{page}.csv")
            if os.path.exists(old):
                c = pd.read_csv(old, dtype=str); c = c[c.timestamp >= "20261030"].drop_duplicates("digest")
                rows = [[None, t] for t in c.timestamp]
        log("wayback captures in window", page, len(rows))
        for r in rows:
            ts = r[1]
            p = os.path.join(WB, f"{page}_{ts}.html")
            try:
                code, _ = fetch(f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/country/{page}.html", p)
                if code == 200:
                    got.append(p)
            except RuntimeError as e:
                log("  wayback refused, skipping the rest of", page, "-", e)
                break
    return got


def load_all_rows():
    """Stack every raw file on disk into long rows. One row per (stream_date, region, track_id, source file)."""
    mt = manifest_times()
    rows, meta = [], {}
    # track pages (all snapshot keys) + the 81 pages of the 2026-11-30 probe
    tdirs = [(d, "kworb_track_page") for d in sorted(glob.glob(os.path.join(RAW, "tracks", "*")))]
    tdirs.append((os.path.join(PROBE, "tracks"), "kworb_track_page_probe07"))
    nfiles = 0
    for d, src in tdirs:
        for fp in glob.glob(os.path.join(d, "*.html")):
            tid = os.path.basename(fp)[:-5]
            rel = os.path.relpath(fp, RAW).replace("\\", "/")
            fa = mt.get(rel) or pd.Timestamp(os.path.getmtime(fp), unit="s", tz="UTC").isoformat(timespec="seconds")
            t = parse_track(fp)
            nfiles += 1
            if t["title"]:
                meta.setdefault(tid, (t["title"], t["artist"]))
            for (dte, reg, rk, st) in t["daily"]:
                rows.append((dte, tid, reg, rk, st, src, fa, 1))
    log("track pages parsed", nfiles)
    # full daily chart pages: live snapshots, probe copy, Wayback copies (top 200 of one day each)
    cfiles = []
    for d in sorted(glob.glob(os.path.join(RAW, "charts", "*"))):
        for pg in ("global_daily", "us_daily"):
            cfiles.append((os.path.join(d, pg + ".html"), pg, "kworb_daily_chart_live"))
    for pg in ("global_daily", "us_daily"):
        cfiles.append((os.path.join(PROBE, f"kworb_{pg}.html"), pg, "kworb_daily_chart_live_probe07"))
        for fp in glob.glob(os.path.join(WB, pg + "_*.html")):
            cfiles.append((fp, pg, "wayback_daily_chart"))
        for fp in glob.glob(os.path.join(PROBE, "wb", pg, "*.html")):
            cfiles.append((fp, pg, "wayback_daily_chart_probe07"))
    for fp, pg, src in cfiles:
        if not os.path.exists(fp):
            continue
        try:
            cd, df = parse_chart(fp)
        except Exception as e:
            log("chart parse failed", fp, repr(e)); continue
        if not cd or df.empty or "Streams" not in df or "Pos" not in df:
            continue
        rel = os.path.relpath(fp, RAW).replace("\\", "/")
        fa = mt.get(rel) or pd.Timestamp(os.path.getmtime(fp), unit="s", tz="UTC").isoformat(timespec="seconds")
        reg = "Global" if pg.startswith("global") else "US"
        for r in df.itertuples():
            meta.setdefault(r.track_id, (r.title, r.artist_all))
            if pd.notna(r.Pos) and pd.notna(r.Streams):
                rows.append((cd, r.track_id, reg, int(r.Pos), int(r.Streams), src, fa, 2))
    A = pd.DataFrame(rows, columns=["stream_date", "track_id", "region", "rank", "streams", "source", "fetched_at", "prio"])
    return A, meta


def build():
    A, meta = load_all_rows()
    A = A[A.stream_date >= WINDOW_START].copy()
    # cross-source consistency before de-duplication
    g = A.dropna(subset=["streams"]).groupby(["stream_date", "region", "track_id"]).agg(n=("streams", "size"), nun=("streams", "nunique"), nrk=("rank", "nunique"))
    multi = g[g.n > 1]
    cons = {"cells_seen_in_2plus_files": int(len(multi)), "cells_with_conflicting_streams": int((multi.nun > 1).sum()), "cells_with_conflicting_rank": int((multi.nrk > 1).sum())}
    A["n_sources"] = A.groupby(["stream_date", "region", "track_id"]).source.transform("nunique")
    A = A.sort_values(["prio", "fetched_at"], ascending=[True, False]).drop_duplicates(["stream_date", "region", "track_id"], keep="first")
    A["title"] = A.track_id.map(lambda i: meta.get(i, ("", ""))[0])
    A["artist"] = A.track_id.map(lambda i: meta.get(i, ("", ""))[1])
    A["quality"] = np.where(A.streams.isna(), "rank_only_no_streams", "official_as_published_by_kworb")
    A["stream_date"] = pd.to_datetime(A.stream_date).dt.date
    A["rank"] = A["rank"].astype("int32")
    A["streams"] = A.streams.astype("Int64")
    A = A[["stream_date", "track_id", "title", "artist", "region", "rank", "streams", "source", "fetched_at", "quality", "n_sources"]]
    A = A.sort_values(["stream_date", "region", "rank", "track_id"]).reset_index(drop=True)
    # One song can be live under two kworb track ids (album / single versions): identical date, region, rank AND streams.
    # Keep one row per chart position: prefer the id on the current live chart pages, then the id with most rows.
    cdir = latest_chart_dir()
    live = set()
    if cdir:
        for pg in CHART_PAGES:
            live |= set(parse_chart(os.path.join(cdir, pg + ".html"))[1].track_id)
    nrows = A.track_id.map(A.track_id.value_counts())
    A["_pref"] = A.track_id.isin(live).astype(int) * 100000 + nrows
    A_full = A.drop(columns="_pref").copy()
    key = ["stream_date", "region", "rank", "streams"]
    A["_k"] = A.streams.notna()
    dupm = A._k & A.duplicated(key, keep=False)
    al = A[dupm].groupby(key).track_id.agg(lambda x: sorted(x)).rename("_ids").reset_index()
    A = A.sort_values("_pref", ascending=False)
    A = A[~(A._k & A.duplicated(key, keep="first"))].merge(al, on=key, how="left")
    A["alias_track_ids"] = [",".join(i for i in ids if i != t) if isinstance(ids, list) else "" for ids, t in zip(A._ids, A.track_id)]
    A = A.drop(columns=["_pref", "_k", "_ids"]).sort_values(["stream_date", "region", "rank", "track_id"]).reset_index(drop=True)
    # kworb sometimes publishes a cell whose streams exceed those of the next better known rank of the same day (seen on
    # 2026-10-30..11-01 for two tracks; spotify_daily.csv carries the same values). Keep the value, flag it.
    prev = A.groupby(["stream_date", "region"]).streams.shift(1)
    sus = A.streams.notna() & prev.notna() & (A.streams > prev)
    A.loc[sus, "quality"] = "suspect_streams_exceed_better_rank"
    cons["suspect_streams_exceed_better_rank"] = int(sus.sum())
    cons["alias_rows_collapsed"] = int(len(A_full) - len(A))
    cons["rank_conflicts_after_collapse"] = int(A.duplicated(["stream_date", "region", "rank"]).sum())
    A.to_parquet(OUT, index=False)
    log("wrote", OUT, len(A), "rows;", cons["alias_rows_collapsed"], "alias rows collapsed")
    build.full = A_full
    return A, cons


def completeness(A, k=TOPK):
    rows = []
    for (d, reg), g in A.groupby(["stream_date", "region"]):
        s = set(g["rank"])
        depth = 0
        while depth + 1 in s:
            depth += 1
        miss = [r for r in range(1, k + 1) if r not in s]
        rows.append({"stream_date": d, "region": reg, "n_rows": len(g), "n_ranks_1_200": len([r for r in s if r <= 200]), "contiguous_depth": depth,
                     f"top{k}_complete": not miss, f"missing_ranks_le{k}": " ".join(map(str, miss)), "dup_rank_rows": int(g.duplicated("rank").sum()),
                     "top10_streams_null": int(g[g["rank"] <= 10].streams.isna().sum())})
    return pd.DataFrame(rows)


def gap_seed_names(comp, C):
    """Names for still-missing ranks from spotify_daily.csv (names only), mapped to ids via the live kworb catalog."""
    s = pd.read_csv(os.path.join(ROOT, "YoutubeSpotify-data", "spotify_daily.csv"), encoding="utf-8-sig", usecols=["date", "official_rank", "artist", "title", "us_rank"])
    labs = []
    for r in comp.itertuples():
        miss = [int(x) for x in getattr(r, f"missing_ranks_le{TOPK}").split()] if getattr(r, f"missing_ranks_le{TOPK}") else []
        if not miss:
            continue
        day = s[s.date == str(r.stream_date)]
        col = "official_rank" if r.region == "Global" else "us_rank"
        for x in day[day[col].isin(miss)].itertuples():
            labs.append(f"{x.title} - {x.artist}")
    if not labs:
        return pd.DataFrame(columns=["label", "track_id", "match"])
    return map_labels(labs, C)


HALLOWEEN = (r"halloween|monster|ghost|thriller|spook|somebody.s watching|witch|zombie|addams|nightmare|dead|boo|skeleton|haunt|"
             r"devil|hell|vampire|freak|scary|psycho|heads will roll|superstition|disturbia|calling all|time warp|purple people|werewol")


def gap_seed_totals(A, comp, cdir, have):
    """Candidates for still-missing ranks from the live *_daily_totals pages (every song that ever charted, with peak rank
    and streams on the peak day): (1) songs whose all-time peak rank equals the missing rank and whose peak-day streams lie
    between the neighbouring known ranks of that day; (2) if 31 Oct is incomplete, Halloween-titled songs with peak <= 60."""
    ids = []
    T = {"US": parse_chart(os.path.join(cdir, "us_daily_totals.html"))[1], "Global": parse_chart(os.path.join(cdir, "global_daily_totals.html"))[1]}
    for r in comp.itertuples():
        mm = getattr(r, f"missing_ranks_le{TOPK}")
        miss = [int(x) for x in mm.split()] if isinstance(mm, str) and mm else []
        if not miss:
            continue
        g = A[(A.stream_date == r.stream_date) & (A.region == r.region)].dropna(subset=["streams"]).set_index("rank").streams.sort_index()
        t = T[r.region]
        for x in miss:
            hi = g[g.index < x]; lo = g[g.index > x]
            if hi.empty or lo.empty:
                continue
            ids += t[(t.Pk == x) & (t.PkStreams >= lo.iloc[0]) & (t.PkStreams <= hi.iloc[-1])].track_id.tolist()
        if str(r.stream_date)[5:] in ("10-31", "11-01"):
            ids += t[t.title.str.contains(HALLOWEEN, case=False, regex=True) & (t.Pk <= 60)].track_id.tolist()
    return [i for i in dict.fromkeys(ids) if i not in have]


def validate(A, AF):
    """A = one row per chart position (by-rank checks); AF = before alias collapse (by-track-id checks)."""
    s = pd.read_csv(os.path.join(ROOT, "YoutubeSpotify-data", "spotify_daily.csv"), encoding="utf-8-sig")
    s = s[s.date >= WINDOW_START].copy()
    s["stream_date"] = pd.to_datetime(s.date).dt.date
    out = {"repo_rows_in_window": int(len(s)), "repo_days_in_window": int(s.date.nunique()), "repo_first": s.date.min() if len(s) else None, "repo_last": s.date.max() if len(s) else None}
    G = AF[AF.region == "Global"]; U = AF[AF.region == "US"]
    # by (date, track_id)
    j = s.merge(G, on=["stream_date", "track_id"], how="inner", suffixes=("_repo", ""))
    jj = j.dropna(subset=["streams_repo", "streams"])
    out["global_by_id_rows"] = int(len(jj)); out["global_by_id_streams_equal"] = int((jj.streams_repo.astype("int64") == jj.streams.astype("int64")).sum())
    jr = j.dropna(subset=["official_rank"])
    out["global_by_id_rank_rows"] = int(len(jr)); out["global_by_id_rank_equal"] = int((jr.official_rank.astype(int) == jr["rank"]).sum())
    # by (date, official rank): independent of track ids
    G = A[A.region == "Global"]
    sr = s.dropna(subset=["official_rank", "streams"]).copy(); sr["rank"] = sr.official_rank.astype(int)
    k = sr.merge(G, on=["stream_date", "rank"], how="left", suffixes=("_repo", ""))
    out["global_by_rank_repo_rows"] = int(len(k)); out["global_by_rank_found"] = int(k.streams.notna().sum())
    kk = k.dropna(subset=["streams"])
    out["global_by_rank_streams_equal"] = int((kk.streams_repo.astype("int64") == kk.streams.astype("int64")).sum())
    out["global_by_rank_same_track_id"] = int((kk.track_id_repo == kk.track_id).sum())
    su = s.dropna(subset=["us_rank", "us_streams"]).copy(); su["rank"] = su.us_rank.astype(int)
    ju = su.merge(U, on=["stream_date", "track_id"], how="inner", suffixes=("_repo", "")).dropna(subset=["streams"])
    out["us_by_id_rows"] = int(len(ju)); out["us_by_id_streams_equal"] = int((ju.us_streams.astype("int64") == ju.streams.astype("int64")).sum())
    out["us_by_id_rank_equal"] = int((ju.rank_repo == ju["rank"]).sum()) if "rank_repo" in ju else None
    U = A[A.region == "US"]
    ku = su.merge(U, on=["stream_date", "rank"], how="left", suffixes=("_repo", ""))
    out["us_by_rank_repo_rows"] = int(len(ku)); out["us_by_rank_found"] = int(ku.streams.notna().sum())
    kku = ku.dropna(subset=["streams"])
    out["us_by_rank_streams_equal"] = int((kku.us_streams.astype("int64") == kku.streams.astype("int64")).sum())
    mism = pd.concat([kk[kk.streams_repo.astype("int64") != kk.streams.astype("int64")].assign(region="Global", repo_streams=lambda d: d.streams_repo),
                      kku[kku.us_streams.astype("int64") != kku.streams.astype("int64")].assign(region="US", repo_streams=lambda d: d.us_streams)])
    cols = [c for c in ["stream_date", "region", "rank", "title_repo", "artist_repo", "track_id_repo", "repo_streams", "streams_source", "track_id", "title", "streams", "source"] if c in mism]
    mism[cols].to_csv(os.path.join(DERIV, "validation_mismatches_vs_repo.csv"), index=False)
    return out


def weekly_check(A, chart_dir):
    """Fri..Thu sum of dailies vs the live weekly chart (week ending = weekly page date)."""
    res = []
    for pg, reg in (("global_weekly", "Global"), ("us_weekly", "US")):
        cd, W = parse_chart(os.path.join(chart_dir, pg + ".html"))
        we = pd.Timestamp(cd).date(); lo = (pd.Timestamp(cd) - pd.Timedelta(days=6)).date()
        x = A[(A.region == reg) & (A.stream_date >= lo) & (A.stream_date <= we)]
        s7 = x.groupby("track_id").agg(sum7=("streams", "sum"), n=("streams", "count"))
        j = W.set_index("track_id").join(s7, how="left")
        full = j[j.n == 7]
        rel = ((full.sum7.astype(float) - full.Streams) / full.Streams).abs()
        top = j[j.Pos <= 50]
        res.append({"region": reg, "week_ending": cd, "weekly_rows": len(W), "with_7_dailies": int(len(full)), "exact_equal": int((full.sum7 == full.Streams).sum()),
                    "within_0.1pct": int((rel <= 0.001).sum()), "max_rel_diff": float(rel.max()) if len(rel) else None,
                    "weekly_top50_with_7_dailies": int((top.n == 7).sum()), "weekly_top10_with_7_dailies": int((j[j.Pos <= 10].n == 7).sum())})
    return pd.DataFrame(res)


def main():
    t0 = time.time()
    if BUILD_ONLY:
        cdir = latest_chart_dir()
    else:
        cdir = fetch_chart_pages(with_totals=True, reuse_hours=0 if FRESH else 6)
    dates = {p: parse_chart(os.path.join(cdir, p + ".html"))[0] for p in CHART_PAGES}
    key = dates["global_daily"]
    log("chart dir", cdir, "| chart dates", dates, "| track snapshot key", key)
    C = build_catalog(cdir)
    log("catalog ids from chart + totals pages:", C.track_id.nunique())
    if not BUILD_ONLY:
        # A. live chart rows
        seedA = list(dict.fromkeys(C[C.page.isin(CHART_PAGES)].track_id))
        # B. Polymarket contenders
        L = all_labels()
        M = map_labels(L.label.unique(), C)
        fam = L.groupby("label").family.agg(lambda x: ",".join(sorted(set(x)))).rename("families")
        M = M.merge(fam, on="label", how="left")
        M.to_csv(os.path.join(DERIV, "contender_label_to_track_ids.csv"), index=False)
        un = M[M.match == "unmatched"]
        log(f"contender labels {M.label.nunique()} | matched {M[M.match != 'unmatched'].label.nunique()} | unmatched {len(un)} | ids {M.track_id.nunique()}")
        seedB = [i for i in M.track_id.dropna().unique()]
        seeds = list(dict.fromkeys(seedA + seedB))
        log("seeds A", len(seedA), "B", len(seedB), "union", len(seeds))
        crawl_tracks(seeds, key)
        # C. Wayback captures inside the window
        caps = wayback_seed_captures()
        seedC = []
        for fp in caps + glob.glob(os.path.join(WB, "*_daily_*.html")):
            try:
                cd, df = parse_chart(fp)
            except Exception:
                continue
            if cd and cd >= "2026-10-28" and len(df):
                seedC += df.track_id.tolist()
        seedC = [i for i in dict.fromkeys(seedC) if i not in set(seeds)]
        log("seeds C (wayback daily captures, new ids)", len(seedC))
        crawl_tracks(seedC, key)
        seeds += seedC
        # E. weekly chart captures already on disk (probe 07 Wayback copies) whose week overlaps the window
        seedE = []
        for pg in ("global_weekly", "us_weekly", "global_daily", "us_daily"):
            for fp in glob.glob(os.path.join(PROBE, "wb", pg, "*.html")):
                try:
                    cd, df = parse_chart(fp)
                except Exception:
                    continue
                if cd and cd >= WINDOW_START and len(df):
                    seedE += df.track_id.tolist()
        seedE = [i for i in dict.fromkeys(seedE) if i not in set(seeds)]
        log("seeds E (probe07 weekly/daily Wayback captures in window, new ids)", len(seedE))
        crawl_tracks(seedE, key)
        seeds += seedE
        # D. gap rounds
        for rnd in range(3):
            A, _ = build()
            comp = completeness(A)
            gm = gap_seed_names(comp, C)
            ids = [i for i in gm.track_id.dropna().unique() if i not in set(seeds)]
            log(f"gap round {rnd}: day-regions with a missing rank<= {TOPK}: {(~comp[f'top{TOPK}_complete']).sum()} | new candidate ids {len(ids)}")
            if not ids:
                break
            gm.to_csv(os.path.join(DERIV, f"gap_round{rnd}_name_to_ids.csv"), index=False)
            crawl_tracks(ids, key)
            seeds += ids
        # F. totals-page candidates for whatever is still missing
        A, _ = build()
        comp = completeness(A)
        seedF = gap_seed_totals(A, comp, cdir, set(seeds))
        log(f"seeds F (totals-page candidates for {(~comp[f'top{TOPK}_complete']).sum()} incomplete day-regions)", len(seedF))
        crawl_tracks(seedF, key)
        seeds += seedF
        pd.DataFrame({"track_id": seeds}).to_csv(os.path.join(DERIV, f"seeds_{key}.csv"), index=False)
    A, cons = build()
    comp = completeness(A)
    comp.to_csv(os.path.join(DERIV, "completeness_by_day.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 30)
    print(comp.to_string(index=False))
    summ = {"built_at_utc": now_utc().isoformat(timespec="seconds"), "rows": int(len(A)), "tracks": int(A.track_id.nunique()),
            "first_date": str(A.stream_date.min()), "last_date": str(A.stream_date.max()), "consistency": cons}
    for reg in ("Global", "US"):
        c = comp[comp.region == reg]
        summ[reg] = {"days": int(len(c)), "rows": int((A.region == reg).sum()), f"days_top{TOPK}_complete": int(c[f"top{TOPK}_complete"].sum()),
                     "days_top10_complete": int((c.contiguous_depth >= 10).sum()), "days_top100_contiguous": int((c.contiguous_depth >= 100).sum()),
                     "days_top200_contiguous": int((c.contiguous_depth >= 200).sum()), "min_contiguous_depth": int(c.contiguous_depth.min()),
                     "median_contiguous_depth": float(c.contiguous_depth.median()), "dup_rank_rows": int(c.dup_rank_rows.sum()),
                     "source_rows": A[A.region == reg].source.value_counts().to_dict()}
    summ["validation_vs_spotify_daily_csv"] = validate(A, build.full)
    wk = weekly_check(A, cdir)
    wk.to_csv(os.path.join(DERIV, "weekly_sum_check.csv"), index=False)
    summ["weekly_sum_check"] = wk.to_dict("records")
    json.dump(summ, open(os.path.join(DERIV, "summary.json"), "w"), indent=1, default=str)
    print(json.dumps(summ, indent=1, default=str))
    log(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
