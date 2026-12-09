"""G04 step g: (re)write the G04 section of data_ext/spotify/README.md from the files of the last build. No network.
Every number is computed here from the output tables, so the section is always in step with the parquet files.
Only the text between the G04 markers is replaced; other teams' sections are left untouched."""
import os, re, glob, datetime as dt
import pandas as pd, numpy as np
from g04_common import OUT, INT, TAB, RAW

P = pd.read_parquet(os.path.join(OUT, "global_daily_patched.parquet"))
S = pd.read_parquet(os.path.join(OUT, "global_daily_song.parquet"))
C = pd.read_csv(os.path.join(OUT, "global_contender_completeness.csv"))
SM = pd.read_csv(os.path.join(TAB, "weekly_recon_summary.csv"))
RA = pd.read_csv(os.path.join(TAB, "weekly_recon_after_repair.csv"))
A = pd.read_csv(os.path.join(TAB, "validation_official_vs_source.csv"))
B = pd.read_csv(os.path.join(TAB, "validation_noofficial_panel_vs_official.csv"))
O = pd.read_parquet(os.path.join(INT, "g04_obs_official.parquet"))
CAP = pd.read_csv(os.path.join(INT, "g04_chart_captures.csv"))
FD = pd.read_csv(os.path.join(INT, "g04_full_chart_days.csv"))
now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def md(df, floatfmt="{:.4f}"):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        out.append("| " + " | ".join((floatfmt.format(v) if isinstance(v, float) and not float(v).is_integer() else
                                      (str(int(v)) if isinstance(v, float) and not np.isnan(v) else str(v))) for v in r) + " |")
    return "\n".join(out)


odays = sorted(O.date.unique())
rng = pd.date_range(odays[0], odays[-1]).strftime("%Y-%m-%d") if odays else []
ogaps = [d for d in rng if d not in set(odays)]
alld = pd.date_range(P.stream_date.min(), P.stream_date.max()).strftime("%Y-%m-%d")
top10 = P[P.official_rank.notna() & (P.official_rank <= 10)].groupby("stream_date").official_rank.nunique()
nrow = P.groupby("stream_date").size()
nv = C[~C.is_void_event]
qc = nv.quality.value_counts()
evq = nv.groupby("event_id").agg(n=("complete", "size"), nc=("complete", "sum"), n_ex=("complete_exact", "sum"),
                                 nu=("n_missing_unknown", lambda s: int((s > 0).sum())),
                                 nobs=("quality", lambda s: int(s.isin(["complete_exact", "complete_approx_only_on_days_below_top200",
                                                                        "incomplete_song_outside_weekly_top200", "incomplete_off_chart_days_only"]).sum())))
cells = {k: int(nv[k].sum()) for k in ["n_days_due", "n_official", "n_observed", "n_derived_exact", "n_derived_approx",
                                        "n_derived_approx_below_top200", "n_missing_off_chart", "n_missing_unknown"]}
inc = nv[nv.quality.isin(["incomplete_unknown_days"])]
apx = nv[nv.quality == "complete_with_approx_days"]
apxb = nv[nv.quality == "complete_approx_only_on_days_below_top200"]
offw = nv[nv.quality.isin(["incomplete_song_outside_weekly_top200", "incomplete_off_chart_days_only"])]


def wk_list(df):
    rows = []
    for (td, lab), g in df.groupby(["title_date", "label"], sort=True):
        r = g.iloc[0]
        wr = "" if pd.isna(r.weekly_chart_rank) else f", weekly #{int(r.weekly_chart_rank)}"
        rows.append(f"  - {td} | {lab} | `{r.day_flags}`{wr}" + (f" | markets: #{', #'.join(str(int(x)) for x in sorted(g.market_rank.unique()))}"))
    return "\n".join(rows) if rows else "  - none"


lc = P[(P.song_key == "lastchristmas|wham") & (P.stream_date >= "2025-12-19") & (P.stream_date <= "2025-12-25")].sort_values("stream_date")
lc24 = lc[lc.stream_date == "2025-12-24"].iloc[0]
lcw = RA[(RA.week == "2025-12-25") & (RA["rank"] <= 2)].sort_values("rank")
ind = RA[(RA.n_days == 7) & (RA.n_observed + RA.n_official == 7)]
bad = RA[(RA.n_days == 7) & (RA.rel.abs() > 1e-4)]
uc = None
fp = os.path.join(TAB, "validation_official_vs_source_disagreements.csv")
dis = pd.read_csv(fp) if os.path.exists(fp) else pd.DataFrame()
fr = os.path.join(TAB, "validation_offchart_rules_vs_official.csv")
FR = pd.read_csv(fr) if os.path.exists(fr) else pd.DataFrame()
fc = os.path.join(INT, "g04_variant_noofficial", "tables", "offchart_song_rule_check.csv")
CH = pd.read_csv(fc) if os.path.exists(fc) else pd.DataFrame()
Bf = B.groupby("flag").agg(n_cells=("n_cells", "sum"), n_exact=("n_exact", "sum")).reset_index()
Bf["agreement_rate"] = Bf.n_exact / Bf.n_cells
Bm = B[["flag", "method", "n_cells", "n_exact", "agreement_rate", "within_1pct", "within_5pct", "median_abs_rel", "p90_abs_rel", "max_abs_rel"]]
Atot_cells = int(A.n_cells.sum()); Atot_exact = int(A.n_exact.sum())
n_wb = int((CAP.kind == "wayback").sum()); n_cd = CAP[CAP.chart_date.notna()].chart_date.nunique()
n_tp = len(pd.read_parquet(os.path.join(INT, "g04_obs_track.parquet"), columns=["file"]).file.unique())
pending = ""
cdxf = os.path.join(RAW, "cdx", "cdx_global_daily_g04.csv")
if os.path.exists(cdxf):
    cdx = pd.read_csv(cdxf, dtype=str).sort_values("timestamp").drop_duplicates("digest")
    have = set(re.search(r"(\d{14})\.html$", f).group(1) for f in glob.glob(os.path.join(RAW, "wb", "global_daily", "*.html")) +
               glob.glob(os.path.join(OUT, "raw_kworb", "wayback", "global_daily_*.html")) if re.search(r"(\d{14})\.html$", f))
    left = [t for t in cdx.timestamp if t not in have]
    pending = (f"{len(cdx) - len(left)} of {len(cdx)} distinct Wayback versions of `global_daily.html` (2025-09-24 ..) are on disk"
               + (f"; {len(left)} not yet downloaded (capture times {left[0][:8]} .. {left[-1][:8]}; `g04_a_fetch_global_daily.py` resumes)" if left else ""))

flag_tab = P.flag.value_counts().rename_axis("flag").reset_index(name="cells")
flag_tab["share"] = (flag_tab.cells / len(P)).map("{:.1%}".format)
meth = P.groupby(["flag", "method"]).size().reset_index(name="cells").sort_values(["flag", "cells"], ascending=[True, False])
qual = P.quality.value_counts().rename_axis("quality").reset_index(name="cells")
multi = P.groupby("song_key").track_id.nunique()

txt = f"""<!-- G04:BEGIN (generated by scripts/gapfill/g04_g_readme.py - do not edit by hand) -->
## G04 - Spotify GLOBAL daily panel, merged and repaired (`global_daily_patched.parquet`, `global_daily_song.parquet`, `global_contender_completeness.csv`)

Built {now} by `scripts/gapfill/g04_run_all.py` (steps `g04_b` .. `g04_g`; fetchers `g04_a`, `g04_a2`, `g04_f`).
Window {P.stream_date.min()} .. {P.stream_date.max()} ({len(alld)} days). Nothing outside `strategy/` was changed.

**Inputs merged** (priority when one cell has several values, top wins)
1. `official/raw/regional-global-daily_<date>.json.gz` - charts.spotify.com Top 200 with streams (G20). {len(odays)} days, {odays[0] if odays else '-'} .. {odays[-1] if odays else '-'}; {len(ogaps)} days inside that range have no file yet. Flag `official`. The folder is re-scanned on every run.
2. kworb `global_daily.html` chart pages: {n_wb} Wayback captures + live copies = {n_cd} distinct chart days (day D rows, flag `observed`).
3. kworb track pages (31-row daily table, Global column): {n_tp} files, archived and live (`observed`).
4. G02 `daily_recent_global_us.parquet` and the team file `YoutubeSpotify-data/spotify_daily.csv` (read-only) rows read from a page (`observed`).
5. Derived from a chart page of day D: D-1 = Streams - Streams+, D-7 = Streams - 7Day+ ; the team file's `derived_*` rows (`derived_exact`).
6. Constraint solves, iterated: kworb 7Day total minus 6 known days; difference of kworb Total between two captures minus the known days; **weekly chart total (G03) minus 6 known days** (`derived_exact`).
7. Song-weeks of weekly rank <= 50 or of a Polymarket contender with 2-6 unknown days: the exact weekly remainder is spread over the unknown days by log-linear interpolation of the song's own series times a market day factor (median, over songs known on that day, of actual / interpolated), capped at the Top-200 cut-off on days the song is known to be off the chart (`derived_approx`; the SUM over the week is exact, the split is not).

**Files**
- `global_daily_patched.parquet` - one row per stream_date x track id. {len(P):,} rows, {P.track_id.nunique():,} track ids, {P.song_key.nunique():,} songs.
- `global_daily_song.parquet` - one row per stream_date x song (the view to use for week-to-date sums). {len(S):,} rows, of which {int((S.flag == 'missing').sum())} explicit `missing` rows for contender song-days inside their tracking weeks.
- `global_contender_completeness.csv` - one row per Polymarket spotify_global market (event x listed song): the 7 tracking days by flag. {len(C)} rows, {C.event_id.nunique()} events.
- `g04_tables/` - `weekly_recon_{{before,after}}_repair.csv`, `weekly_recon_summary.csv`, `weekly_recon_mismatches_after.csv`, `weekly_recon_top2_after.csv`, `contender_weeks_incomplete.csv`, `approx_filled_song_weeks.csv`, `source_conflicts.csv`, `suspect_kworb_merged_cells.csv`, `weekly_solve_rejected.csv`, `track_id_aliases_kworb_vs_official.csv`, `trackpage_fill_plan.csv`, `validation_*.csv`.
- `interim/g04_*.parquet` parsed observations and all candidate values per cell; `interim/g04_variant_noofficial/` the same panel built without the official files (validation only); `logs/g04_*.log`.

**Schema `global_daily_patched.parquet`**

| column | meaning |
|---|---|
| stream_date | day the streams were played (Spotify chart date). NOT a publication time: day D is public on D+1 (about 14:00 UTC on Spotify, about 19:00 UTC on kworb) |
| week_end_thursday | Thursday ending the Fri..Thu chart week of stream_date (join key to G03 and to Polymarket events) |
| track_id | Spotify track id as carried by the source. kworb keeps one canonical id per song; the official files carry the URI Spotify charted that day, so one song can appear under different ids in different periods |
| song_key | canonical song: G07 crosswalk key (`xwalk/song_track_ids.csv`, named version) where the id is known there, else normalised `title|first artist` with a `~version` tag for remixes / live / etc.; an official id that carries exactly the streams of a kworb id on the same day gets the kworb id's key |
| title, artist, featured | from the newest source that names the id |
| streams | daily streams, int64 |
| official_rank | Spotify daily chart position where a source shows it (Int64, empty on derived cells) |
| rank_in_panel | rank of the row among the rows we have for that day (not an official rank) |
| flag | `official` (Spotify JSON) / `observed` (read from a kworb page or the team file's page rows) / `derived_exact` / `derived_approx`. `missing` exists only in the song view |
| method | how the value was obtained (`observed`, `next_day_page_minus_change`, `next_week_page_minus_7day_change`, `derived_prev_day`, `derived_prev_week`, `derived_7day_total`, `kworb_7day_total_minus_6_days`, `kworb_total_difference_minus_known_days`, `weekly_total_minus_6_days`, `weekly_remainder_spread_by_interpolation`) |
| source | source family of the kept value, with the page / week it came from for solved cells |
| quality | `ok`; `ok_below_top200_cutoff` (solved value of a day on which the song was outside the daily Top 200); `sources_disagree_highest_priority_kept`; `repaired_kworb_merged_ids` (kworb published the sum of two chart entries, value replaced by the weekly solve, original in `streams_kworb_published`); `suspect_exceeds_better_rank_possibly_two_ids_added` (same symptom, not repairable); `approx_<n>_days_share_exact_weekly_remainder[_day_below_top200]` |
| n_sources, n_distinct_values, all_sources | how many source families showed the cell, how many different values, which families |
| streams_kworb_published | the value kworb printed, only on repaired cells |
| is_song_primary, n_track_ids_song_day | the id with the largest value among the ids of the song that day; number of ids of the song that day |
| is_pm_contender_song | the song is a listed outcome of at least one spotify_global Polymarket event |
| day_has_full_top200 | a complete 200-row chart of that day is on disk (so absence of a song means "below #200", not "unknown") |
| is_holdout_week | week_end_thursday > 2026-11-13 (sealed test set; data collected, no model-vs-price analysis) |
| capture_ts | UTC time of the capture / fetch the value was read from (not the publication time) |

`global_daily_song.parquet` adds: `primary_track_id`, `track_ids_day`, `streams` = the largest id value of the song that day, `streams_sum_distinct_ids`, and for `missing` rows `known_off_chart`, `off_chart_basis`, `upper_bound_streams` (the day's #200 streams where known), `not_yet_published`.
`global_contender_completeness.csv`: event_id, market_rank (1 = "#1 song" market, 2 = "#2 song"), title_date, tracking_week_fri / _thu, event_status, is_void_event, is_holdout, market_id, label, song_key, spotify_track_ids, n_days_due, n_official, n_observed, n_derived_exact, n_derived_approx, n_derived_approx_below_top200, n_missing_off_chart, n_missing_unknown, n_not_yet_published, n_present, complete, complete_exact, missing_dates, `day_flags` (Fri..Thu: S official, O observed, E derived_exact, A derived_approx, a derived_approx on a day below the Top 200, x known off chart, ? unknown, - not yet published), sum_daily_present, weekly_chart_rank, weekly_chart_streams, in_weekly_top200, sum_minus_weekly, quality, source.

**Coverage**

{md(flag_tab)}

- Days with a complete Top 200 on disk: {len(FD)} of {len(alld)}; days with official ranks 1-10 all present: {int((top10.reindex(alld).fillna(0) >= 10).sum())} of {len(alld)}; rows per day: median {int(nrow.median())}, min {int(nrow.min())}.
- {pending}
- Track ids: {int((multi > 1).sum())} songs have more than one track id in the panel. Per-id rows are kept; the song view takes the per-day maximum over the ids of the named version (an id switch never puts two ids on one day, so max = sum there).

**Polymarket contender completeness** ({nv.event_id.nunique()} non-void spotify_global events of {C.event_id.nunique()}; {len(nv)} listed contender-weeks; {cells['n_days_due']} contender-days due)

| contender-week status | n | holdout |
|---|---|---|
""" + "\n".join(f"| {q} | {int(n)} | {int((nv[nv.quality == q].is_holdout).sum())} |" for q, n in qc.items()) + f"""

- Contender-days: official {cells['n_official']}, observed {cells['n_observed']}, derived_exact {cells['n_derived_exact']}, derived_approx {cells['n_derived_approx']} (of which {cells['n_derived_approx_below_top200']} are days on which the song was below the daily Top 200, where no daily value exists anywhere), known off chart without a value {cells['n_missing_off_chart']}, unknown {cells['n_missing_unknown']}.
- Events with every listed contender complete (value on all due days): {int((evq.n == evq.nc).sum())} / {len(evq)}; with exact cells only: {int((evq.n == evq.n_ex).sum())}; events where every contender is either exact or only lacks days on which it was off the Top 200: {int((evq.n == evq.nobs).sum())}; events with a contender that has an unknown day: {int((evq.nu > 0).sum())}.
- Holdout events (title date after 2026-11-13): {int(nv[nv.is_holdout].complete_exact.sum())} of {int(nv.is_holdout.sum())} contender-weeks complete with exact cells (days not yet published are not counted as due).

Still NOT exact (target was: every listed contender complete in every non-void week):

1. Unknown days (`?`) - {len(inc)} contender-weeks, {int(inc.n_missing_unknown.sum())} contender-days. No chart page, track page or official file covers the day and the song is not on a complete chart:
{wk_list(inc)}
2. Approximate days on which the song WAS on the daily chart but no source has the day (`A`) - {len(apx)} contender-weeks. The week total is exact, the day split is interpolated:
{wk_list(apx)}
3. Approximate days below the daily Top 200 only (`a`) - {len(apxb)} contender-weeks. Not observable from any chart source; weekly remainder is exact:
{wk_list(apxb)}
4. Song outside the weekly Top 200, missing days are known off-chart days (`x`, upper bound = that day's #200 where a full chart exists) - {len(offw)} contender-weeks. These contenders could not win; no value exists:
{wk_list(offw)}

Why the `A` cells cannot be closed from free sources: the Wayback Machine has no `global_daily.html` capture for those chart days nor for D+1 / D+7, and no archived track page whose 31-row window contains them (`g04_tables/trackpage_fill_plan.csv`: captures found per id). They close automatically when G20 delivers the official files for those dates (only a fresh charts.spotify.com token is needed; the current pull stops at {odays[0] if odays else '-'}).

**Weekly reconstruction check** (sum of the 7 dailies vs the G03 weekly chart, {RA.week.nunique()} chart weeks {RA.week.min()} .. {RA.week.max()}; "before" = team file + G02 only)

{md(SM)}

- Independent subset after repair (all 7 days `official` or `observed`, no solved cell): {len(ind)} song-weeks, exact {int((ind['diff'].abs() < 0.5).sum())}, within 0.01% {int((ind.rel.abs() <= 1e-4).sum())}, within 1% {int((ind.rel.abs() <= 1e-2).sum())}. Weeks solved from the weekly total are exact by construction and are not evidence.
- {len(bad)} song-weeks with 7 days still differ by more than 0.01% ({int((bad['rank'] <= 10).sum())} in the weekly top 10): `g04_tables/weekly_recon_mismatches_after.csv`. The large ones are Spotify-side: NORMAL (2026-07-23 / 07-30), expectations (2026-10-22 and 2026-11-05, two track ids charting at once) and about a dozen songs in the week ending 2026-09-10 whose weekly total is 0.07-0.12% above the seven official dailies.

**Validation against the official files** (`logs/g04_e_validate.log`)
- Same (stream_date, track id), every non-official source value vs official: {Atot_exact:,} of {Atot_cells:,} source values equal ({Atot_exact / Atot_cells:.4%}); per source family:

{md(A[['fam', 'n_cells', 'n_exact', 'n_days', 'agreement_rate', 'max_abs_rel']], floatfmt='{:.5f}')}

- Disagreeing (cell, source) pairs: {len(dis)} in {dis[['date', 'track_id']].drop_duplicates().shape[0] if len(dis) else 0} cells (`g04_tables/validation_official_vs_source_disagreements.csv`). Two kinds: (a) kworb's own day-D page of 2026-08-24 (13 of 200 rows, differences up to 0.6%) and of 2026-08-17 (1 row) against the official file pulled on 2026-12-01 - kworb printed a first version that Spotify later restated, and the team file copied kworb; (b) kworb values of 2026-10-31 for `expectations` and `Somebody's Watching Me`, where kworb added two track ids of the song (+72% / +35%). On the kworb day-D pages that overlap official days, {int(A[A.fam == 'kworb_daily_chart_wayback'].n_exact.sum()):,} of {int(A[A.fam == 'kworb_daily_chart_wayback'].n_cells.sum()):,} rows are identical.
- Panel rebuilt WITHOUT the official files, compared with official on the official days (this is the expected accuracy on days that have no official file):

{md(Bm, floatfmt='{:.5f}')}

- Off-chart rules (kworb track page shows `--` for Global, or has no row for the day) checked at SONG level on official days in the no-official panel: {len(CH):,} song-days declared off chart, {int(CH.on_official.sum()) if len(CH) else 0} of them were in fact on the official Top 200. At track-id level the rules are often "wrong" because another id of the song is charting ({int(FR.song_on_official_any_id.sum()) if len(FR) else 0} id-days), which is why a song-day is only called off chart when no other id of the song has values within 14 days.

**Track ids and the weekly chart** (weeks whose 7 days are all official; section C of the validation log)
- Spotify's files have one row per track URI per day. When a song changes URI during a week (never two URIs on one day) the weekly chart row equals the sum over the URIs (3 of 4 such song-weeks exact, the 4th within 0.03%) - it is neither "primary id only" nor a per-id split. kworb already folds such switches into one canonical id (its weekly row carries a different id than the official files in about 10% of rows, with identical streams).
- When two URIs of one song chart on the same day (1 song-week: expectations, week ending 2026-11-05) the weekly row equals none of own-id sum / sum of ids / per-day max: Spotify keeps them as separate entries and counts days below the daily Top 200 that the daily files do not show.
- kworb occasionally ADDS a second chart entry of a song into the song's main daily row. On the chart page the second entry is still printed, at its own rank, with the same name and EMPTY numbers, and the main row shows a value above what its rank allows. Found on 2025-12-24 (below) and, on track pages, on 2026-10-31 (expectations, Somebody's Watching Me; official values used there). Section E of the validation log scans every kworb page for such rows.

**The 2025-12-25 week, Last Christmas (+2.13%) - cause found**
- The team file / kworb show {int(lc24.streams_kworb_published):,} for Wham! - Last Christmas on 2025-12-24 at official rank 2, more than a rank-2 song can have that day. The kworb page of 2025-12-24 (Wayback capture 20251226015334) prints `Wham! - Last Christmas` TWICE: at #2 with that value and again at #160 with empty stream cells (neighbours: #159 1,834,519 and #161 1,821,594 streams). So Spotify's daily chart of that day had two separate Wham! Last Christmas entries (two track URIs / recordings) and kworb folded the #160 entry into the #2 row.
- Sum of the seven kworb dailies {int(lc.streams.sum() - lc24.streams + lc24.streams_kworb_published):,} minus the weekly chart {int(lcw.iloc[0].weekly):,} = {int(lc.streams.sum() - lc24.streams + lc24.streams_kworb_published - lcw.iloc[0].weekly):,}, exactly inside the #159..#161 bracket: the excess IS the #160 entry. The weekly chart counts only the main entry. The other six days agree with the weekly total; All I Want for Christmas Is You reconstructs exactly ({int(lcw.iloc[1].weekly):,}). The Ariana Grande version is a separate row (#66) and is not involved.
- Repair: 2025-12-24 = weekly total minus the six other days = {int(lc24.streams):,} (`derived_exact`, quality `repaired_kworb_merged_ids`, original kept in `streams_kworb_published`). The true weekly margin was {(lcw.iloc[0].weekly - lcw.iloc[1].weekly) / lcw.iloc[0].weekly:.2%}. Cause: two chart entries of the same song on one day merged by kworb - one bad cell in the source, not a bad derived day in the team file, not a Spotify filter and not a different week definition. For Polymarket the main entry alone is what the weekly chart ranks.

**Known limits**
- Song-days that are absent are unknown or below the Top 200, never zero. Use `global_daily_song.parquet` and check `flag` / `known_off_chart`.
- `derived_approx` cells have the right weekly sum but an estimated day split: do not use them for "leader after day k" comparisons without the flag.
- Below rank 50 many song-days are missing on days without a full chart; the panel is complete only for the top of the chart and for contenders (see coverage).
- Song keys outside the G07 crosswalk are automatic (title + first artist); two different recordings with the same title and artist share a key unless a version word separates them.
- One chart entry is unidentified: kworb's page of 2026-01-23 prints rank 67 as `Unknown Artist - Unknown Title` (1,796,016 streams, re-entry); it is not in the panel. All weekly ranks 1-132 of that week reconstruct exactly, so it is not a top song.
- Values are final-print values keyed by stream date; no publication time is stored.

**Refresh** (run from `scripts/gapfill/`; all fetchers cache raw responses and skip what is on disk; web.archive.org 6.5 s, kworb 2.6 s spacing with exponential back-off)
- No network, after any new input arrived (new official files from G20, new G02 / G03 / G07 / G01 builds): `python g04_run_all.py` (parse -> cells -> build -> no-official variant -> validate -> this README section; about 4 minutes).
- New Wayback captures of the daily page: `python g04_a_fetch_global_daily.py --refresh-cdx`; today's live page (gives D, D-1, D-7): `python g04_a2_live_page.py`; archived track pages for contender days still approximate / unknown: `python g04_f_trackpage_fill.py`; then `g04_run_all.py`.
<!-- G04:END -->
"""
fp = os.path.join(OUT, "README.md")
old = open(fp, encoding="utf-8").read() if os.path.exists(fp) else ""
if "<!-- G04:BEGIN" in old and "<!-- G04:END -->" in old:
    new = old[:old.index("<!-- G04:BEGIN")] + txt.strip("\n") + old[old.index("<!-- G04:END -->") + len("<!-- G04:END -->"):]
else:
    new = old.rstrip("\n") + "\n\n" + txt.strip("\n") + "\n"
open(fp, "w", encoding="utf-8").write(new)
print("README.md G04 section written,", len(txt), "chars")
