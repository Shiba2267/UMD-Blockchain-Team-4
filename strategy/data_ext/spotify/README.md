
## G02 - Spotify Global + US daily, rolling kworb window (`daily_recent_global_us.parquet`)

<!-- G02-REFRESH:BEGIN -->
**Refresh 2026-12-07 03:43 UTC** (`logs/G02_run6_20261206.log` interrupted after 343 pages, `logs/G02_run7_20261206.log` completed it; full run of `G02_kworb_recent_daily.py`). The numbers of this note supersede the 2026-12-01 figures below.
- kworb chart date at fetch: 2026-12-04 (page Last-Modified Sat 05 Dec 2026 22:11 GMT; 2026-12-05 was still not on kworb at 03:48 UTC on 12-07). Weekly pages: week ending 2026-12-03.
- Parquet now 14,254 rows, 528 track ids, 2026-10-30 .. 2026-12-04 = 36 days in both regions (7,164 Global + 7,090 US), all `kworb_track_page`; 58 alias rows collapsed; 6 `suspect_...` rows (unchanged).
- Global: ranks 1-10 complete 36/36 days, 1-50 36/36, 1-100 contiguous 33/36, 1-200 complete 22/36, median / min contiguous depth 200 / 64. US (not used, out of scope): 36/36, 35/36, 29/36, 10/36, 181.5 / 20.
- 11,849 cells seen in two or more raw files: 0 conflicting streams, 0 conflicting ranks. Overlap with `spotify_daily.csv` unchanged (1,616/1,616 and 1,420/1,420 Global).
- Fri..Thu sum of dailies vs the live weekly chart, week ending 2026-12-03: Global 150/153 exact, 152/153 within 0.1%, max relative diff 0.0097 (Rockin' Around The Christmas Tree, see the G04 section); weekly top 10: 10/10 with 7 dailies, top 50: 50/50. US 159/162 exact, max 0.00085.
- Raw: `raw_kworb/charts/20261207T025842Z/` (8 pages), `raw_kworb/tracks/2026-12-04/` (732 track pages), 3 new Wayback daily-page copies; `manifest.csv` now 1,524 fetches, all HTTP 200.
- The days 2026-10-30 .. 2026-11-03 are no longer on the live track pages; they are kept from the 2026-11-29 snapshot on disk.
<!-- G02-REFRESH:END -->

Built 2026-12-01 10:13 UTC from kworb.net pages fetched 2026-12-01 09:32-10:12 UTC (kworb chart date at fetch: 2026-11-29).

**Schema** (one row per stream_date x region x chart position; 12,257 rows, 504 track ids, 6,169 Global + 6,088 US)

| column | meaning |
|---|---|
| stream_date | date the streams were played (kworb/Spotify chart date). NOT the publication time: day D appears on kworb about 19:00 UTC on D+1 |
| track_id | Spotify track id as used in the kworb URL (taken from pages fetched now, never from spotify_daily.csv) |
| title, artist | from the kworb track page (all credited artists, comma separated) |
| region | `Global` or `US` |
| rank | official daily chart position 1..200 |
| streams | daily streams (Int64) |
| source | `kworb_track_page` (all rows today); `kworb_daily_chart_live` / `wayback_daily_chart` only when a cell exists on a chart page and on no track page |
| fetched_at | UTC time of the HTTP fetch of the file the row came from |
| quality | `official_as_published_by_kworb`, or `suspect_streams_exceed_better_rank` (6 rows: kworb shows more streams than the next better known rank; spotify_daily.csv carries the same values), or `rank_only_no_streams` (0 rows) |
| n_sources | number of distinct source types in which the cell was seen |
| alias_track_ids | other kworb track ids that showed the identical (date, region, rank, streams) cell - the same song under a second id (51 such rows collapsed) |

Nothing is derived, interpolated or repaired. A song-day that is absent is unknown (not crawled, or outside the top 200), not zero.

**Coverage** 2026-10-30 .. 2026-11-29, 31 days in both regions.

| | Global | US |
|---|---|---|
| days with ranks 1-10 complete | 31/31 | 31/31 |
| days with ranks 1-50 complete | 31/31 | 30/31 |
| days with ranks 1-100 contiguous | 29/31 | 25/31 |
| days with ranks 1-200 complete | 20/31 | 8/31 |
| median / min contiguous depth | 200 / 68 | 177 / 20 |

Per-day detail: `g02_tables/completeness_by_day.csv`.

**Validation** (`g02_tables/summary.json`)
- vs `YoutubeSpotify-data/spotify_daily.csv` on the 9 overlap days 2026-10-30..11-07: Global streams equal on 1,616/1,616 rows joined on (date, track_id) and 1,420/1,420 joined on (date, official rank); official rank equal 1,420/1,420. US streams equal 729/729 by track id and 729/729 by rank; US rank equal 729/729. Same track id at the same Global rank in 1,406/1,420 (the other 14 are alias ids).
- 5,780 cells were seen in two or more raw files (today's crawl, the 2026-11-30 probe pages): 0 conflicting streams, 0 conflicting ranks.
- Fri..Thu sum of dailies vs the live weekly chart, week ending 2026-11-26: Global 152/153 exact (max relative diff 0.0001), US 133/134 exact (0.00007). All weekly top-10 songs have 7 dailies in both regions; weekly top-50: 50/50 Global, 49/50 US.

**Known holes**
- US 2026-10-31 (Halloween): ranks 21, 39, 42, 49 not found (one-day catalogue songs that are on no chart page we can reach).
- Below rank 50 the chart is not complete on every day (see table); only ids reachable from the seed lists were crawled.
- 3 Polymarket labels have no kworb page at all: `Lemon Pound Cake - Afroman`, `Hate Sleeping Alone - Drake`, `Don't Chart (from GTAVI: The Album) - Cardi B`. 163/166 labels map to 132 ids (`g02_tables/contender_label_to_track_ids.csv`, column `match`: title+artist / fuzzy / manual - review the 14 fuzzy/manual rows).
- 6 `suspect_...` rows: `Somebody's Watching Me` (10-30 US, 10-31 Global+US, 11-01 US) and `expectations` (10-31 Global+US).
- The window is rolling: once kworb publishes 2026-11-30 (about 19:00 UTC on 12-01) the live pages no longer show 2026-10-30. The raw pages on disk keep it.

**Raw files** `raw_kworb/` (120 MB)
- `charts/<UTC stamp>/` four live chart pages + four totals pages; `tracks/<kworb chart date>/<track_id>.html` (749 pages); `wayback/` 18 Wayback copies of the daily chart pages (seed discovery) + CDX json; `gamma/` open Polymarket events; `manifest.csv` one row per HTTP fetch (fetched_at_utc, url, status, Last-Modified, bytes, path) - 780 fetches, all HTTP 200.

**Refresh**
- Once a day after ~19:30 UTC (not scheduled): `python scripts/gapfill/G02_daily_snapshot.py` - saves the chart pages, the track pages of all Polymarket contenders and of the top 50 of both daily charts, then rebuilds the parquet (`--top 200` for the full charts, `--no-build` to skip the rebuild).
- Full re-crawl with all seed rounds: `python scripts/gapfill/G02_kworb_recent_daily.py` (`--fresh` forces a new chart snapshot, `--build` rebuilds from disk with no network). Seeds: A live chart pages, B Polymarket labels, C Wayback daily captures in the window, E probe-07 weekly captures, D names of missing ranks from spotify_daily.csv mapped through live pages, F totals-page candidates for missing ranks.
- Shared code: `scripts/gapfill/G02_common.py`. Logs: `logs/G02_run*.log`.

## G03 (+ Spotify part of G13) - Spotify WEEKLY Top 200, Global and US (`weekly_top200_global.parquet`, `weekly_top200_us.parquet`)

<!-- G03-REFRESH:BEGIN -->
**Refresh 2026-12-07 UTC** (live kworb weekly pages fetched 2026-12-07 02:58 UTC; `g03_c_parse.py`, `g03_d_trackfill.py` (0 new pages needed), `g03_e_build.py`; logs `logs/g03_*_20261206.log`). No new Wayback CDX pull. The numbers of this note supersede the 2026-12-01 figures below.
- Latest published chart week: week ending Thursday 2026-12-03, `direct_capture_200` in both regions (200 rows, live page).
- `weekly_top200_global.parquet` 37,663 rows, 208 weeks (2022-12-15 .. 2026-12-03); `weekly_top200_us.parquet` 37,663 rows, 207 weeks. `history/spotify_weekly_2023_2025.parquet` 49,963 rows.
- Target window 2025-10-02 .. 2026-12-03 = 62 weeks per region: all 200 ranks exact 62/62 (Global 60 direct + 2 rebuilt; US 59 + 3); #1-#10 exact 62/62.
- Holdout weeks (`is_holdout_week`): 2026-11-19, 2026-11-26, 2026-12-03.
- Polymarket check unchanged and still non-holdout only: 122 of 122 named winners agree. 0 conflicts between captures; derived-vs-direct 32,812 / 32,812 cells equal.
<!-- G03-REFRESH:END -->

Built 2026-12-01 by `scripts/gapfill/g03_*.py`. Latest published chart week at build time: week ending Thursday 2026-11-26.

**Files**
- `weekly_top200_global.parquet` 37,463 rows, 207 weeks (2022-12-15 .. 2026-11-26); `weekly_top200_us.parquet` 37,460 rows, 206 weeks (2022-12-22 .. 2026-11-26).
- `weekly_top200_coverage.csv` one row per region x chart week from 2022-12-22 (week_source, n_ranked, n_exact_rank, n_direct / n_derived_next_week / n_track_page / n_daily7, top2/top10/top50 complete, top10_exact, missing_ranks_top50, #1 and #2 with streams).
- `weekly_top200_polymarket_check.csv` one row per resolved non-holdout Polymarket Spotify event with the chart row at the event's rank.
- `../history/spotify_weekly_2023_2025.parquet` the same rows for 2022-12-29 .. 2025-09-25, both regions (49,960 rows, 144 weeks each) = G13 Spotify part.
- `interim/` parsed inputs (`g03_captures.csv`, `g03_chart_rows.parquet`, `g03_track_weekly.parquet`, `g03_track_weekly_archived.parquet`, `g03_daily7_rows.parquet`, `g03_daily7_captures.csv`); `logs/g03_*.log`.

**Schema** (one row per region x chart week x track)

| column | meaning |
|---|---|
| region | `global` / `us` |
| week_end_thursday, week_start_friday | chart week = Friday..Thursday; the key is the Thursday (kworb's weekly date). Join Polymarket events with "last Thursday on or before the title date" (audit section 8.2) |
| rank | weekly chart position (Int64). Empty on `*_rank_conflict` rows |
| rank_is_estimated | True only on `daily7_*` rows: rank obtained by sorting the 7-day totals between the exact rows of that week |
| track_id | Spotify track id from the kworb link. Ids change over time for the same song: join on normalised title+artist, id second |
| alias_track_ids | other ids that showed the identical (week, rank, streams) cell |
| title, artist | title and FIRST credited artist; `artist_title_raw` = kworb's full "Artist - Title (w/ ...)" string |
| streams | weekly streams (Int64) |
| streams_change | week-over-week change; `streams_change_src` = `kworb_page` (the Streams+ column of a direct capture) or `computed_prev_week_row` (own previous-week row of the same track id); empty if neither exists |
| weeks_on_chart, peak_rank, total_streams | kworb Wks / Pk / Total columns (direct and derived rows only) |
| source | `kworb_weekly_page_wayback`, `kworb_weekly_page_kworb_live`, `derived_from_next_week_page_wayback`, `kworb_track_page`, `kworb_track_page_wayback`, `derived_kworb_daily_page_7day_wayback`, `derived_kworb_daily_page_7day_minus_change_wayback` |
| capture_ts | UTC time of the Wayback capture (or of our own fetch, for live pages) the row was read from. NOT the publication time |
| quality | row flag, see below |
| week_quality | `direct_capture_200`, `reconstructed_exact_200`, `reconstructed_exact_partial`, `daily7_estimated_ranks` |
| is_holdout_week | week_end_thursday > 2026-11-13 (weeks 2026-11-19 and 2026-11-26): sealed test set |

**Row quality flags** (also the priority order when a cell exists in several sources)
1. `direct` - row of a kworb weekly chart page (Wayback capture or live page). Exact.
2. `derived_next_week` - from the following week's page: streams = Streams - Streams+, rank = Pos + P+. Exact: 32,478 of 32,478 cells equal the direct capture where both exist (streams and rank). Only songs still on the chart the following week can be derived (178-186 of 200 in the target window).
3. `track_page` (live kworb track page, weekly table) / `track_page_archived` (Wayback copy of a track page). Exact where present: 24,923 / 24,923 (live) and 10,448 / 10,448 (archived) cells equal the direct chart rows in streams and rank. Live pages have lost many weekly rows before 2026-03 (35-83% of known rows present, by quarter); archived pages are complete up to their capture date (10,311 / 10,311).
4. `daily7_thursday_page` / `daily7_friday_page` - APPROXIMATE, backward window only. The 7Day column of a kworb DAILY chart capture whose chart date is that Thursday (or the Friday after: 7Day - 7Day+). It counts only days on which the song was in the daily Top 200, so it understates songs near the bottom. Against direct weekly charts: ranks 1-10 exact streams in 258 of 259 cells (Thursday pages) and 188 of 190 (Friday pages); ranks 11-50 1,008 / 1,014 and 720 / 725; ranks 51-100 1,236 / 1,253 (Thursday); ranks 101-200 only 1,531 / 2,100 exact, errors down to -74%. Ranks are estimated (`rank_is_estimated`). Use for "who was near the top", not for exact totals below rank 50.
- suffix `_rank_conflict`: an estimated rank collided with an exact row or with another estimate; rank left empty, streams kept (46 Global, 66 US rows).
- suffix `_suspect_rank_order`: streams higher than the row ranked above (4 daily7 rows; 2 live track-page rows where kworb's own page looks wrong: US 2023-11-02 Ghostbusters rank 100 with 4,956,255 and US 2024-07-11 Pink Skies rank 14 with 9,995,682).

**Coverage**

Target window, week ending 2025-10-02 .. 2026-11-26 = 61 weeks per region:

| | Global | US |
|---|---|---|
| weeks with all 200 ranks, exact streams | 61 / 61 | 61 / 61 |
| of which a direct capture of that week | 59 | 58 |
| of which rebuilt from the next week's page + track pages | 2 (2026-03-05, 2026-10-08) | 3 (2026-03-05, 2026-08-13, 2026-10-08) |
| #1-#10 exact | 61 / 61 | 61 / 61 |

Backward window, 2023-01-05 .. 2025-09-25 = 143 weeks per region (no week is empty):

| | Global | US |
|---|---|---|
| direct capture, all 200 exact | 54 (2023: 6, 2024: 13, 2025: 35) | 48 (2023: 6, 2024: 7, 2025: 35) |
| exact rows + daily-7Day estimates (`daily7_estimated_ranks`) | 49 weeks, median 184 ranked (min 153), median 110 exact | 60 weeks, median 180 ranked (min 158), median 115 exact |
| exact rows only, partial (`reconstructed_exact_partial`) | 40 weeks, median 108 rows (min 90) | 35 weeks, median 117 rows (min 94) |
| weeks with >= 150 ranked rows | 111 | 115 |
| #1-#10 all exact | 133 | 128 |
| #1-#10 all present (incl. estimates) | 139 | 138 |
| #1 and #2 present | 142 | 143 |
| ranks 1-50 all present | 105 | 105 |

**Known holes**
- Backward top-10 cells still missing (9): Global 2023-05-04 #1, 2023-06-15 #6, 2023-06-29 #4, 2023-07-06 #7; US 2023-05-25 #4, 2023-06-15 #9, 2023-06-29 #9, 2023-07-06 #9, 2024-06-13 #8. These weeks have no weekly-page and no Thursday/Friday daily-page capture, and no track page on disk has the row.
- The Wayback Machine holds only 120 (Global) / 116 (US) distinct versions of the weekly pages since 2022-12 (2023: 6-7 captures, 2024: 13 / 8); every one is downloaded. Backward weeks without a capture cannot reach 200 exact rows from free sources; see `weekly_top200_coverage.csv` per week. In those weeks rows below about rank 50 are either absent (missing, not zero) or approximate.
- `streams_change` is empty where neither a Streams+ value nor the previous week's row exists.
- Track-page crawling for the backward window covered tracks with an all-time weekly peak <= 10 (archived copies where the Wayback Machine has one; live pages for tracks already seen in a backward week). 808 peak <= 10 tracks never seen in any assembled backward week were not fetched (mostly pre-2023 songs). Tracks that never reached the top 10 come only from chart pages / daily pages.
- `title` / `artist` come from the most recent chart page that shows the id; `artist` is the first credited artist only.
- Publication times are not in this table.

**Validation**
- Polymarket, non-holdout (title date <= 2026-11-13): 126 resolved Spotify events (122 from `audit/tables_00/events_mapping.csv`, 4 of 2026-11-13 from `pm/event_master.csv`); 122 named winners, 122 agree with the chart row at that rank (Global #1 46/46, #2 16/16; US #1 44/44, #2 16/16); 116 on `direct` rows, 6 on `derived_next_week` rows. The 4 "Other" events are in the check file with the chart song for reference. Holdout events were not compared.
- 3,567 cells seen in more than one capture of the same week: 0 conflicts. kworb Streams+ equals our own week-over-week difference in 38,921 / 38,921 cells. 0 duplicate (week, rank), 0 duplicate (week, track_id); every week key is a Thursday.
- Christmas week 2025-12-25 Global (direct capture): Last Christmas 85,802,156, All I Want for Christmas Is You 85,249,591 - the audit's figures.

**Raw files** `raw/` (359 MB): `cdx/` CDX listings; `wb/{global,us}_weekly/` weekly-page captures not already in `../probe_spotify/wb/`; `wb/{global,us}_daily/` Thursday/Friday daily-page captures; `kworb_live/` live weekly pages; `kworb_track/<id>.html` live track pages; `wb_track/<id>_<ts>.html` archived track pages. Also read (read-only): `../probe_spotify/wb/`, `../probe_spotify/tracks/`, `raw_kworb/` (G02), `../holiday/raw/` (G12).

**Refresh** (run from `scripts/gapfill/`; every step caches raw responses and skips what is on disk; kworb 2.6 s and web.archive.org 6.5 s spacing, exponential back-off)
- Weekly, after kworb shows the new week: `g03_a_cdx.py` (fresh CDX list), `g03_b_fetch.py` (new Wayback captures + live weekly pages), `g03_c_parse.py`, `g03_d_trackfill.py`, `g03_e_build.py`. A new page also gives the previous week exactly for the ~180 songs still charting, so one missed week is recoverable with track pages.
- If a target week still misses a rank: `g03_d2_oneweek_fill.py`, then d and e again.
- Backward window: `g03_f_daily_cdx.py`, `g03_g_daily_fetch.py`, `g03_h_daily_parse.py` (daily 7Day route); `g03_i_trackpage_cdx.py`, `g03_j_trackpage_archive.py [PEAK]` (archived track pages); `g03_l_live_trackpages_peak.py [seenonly] [PEAK]` (live track pages); then d and e.
- `g03_k_diag.py` prints integrity checks. `g03_m_readme.py` re-inserts this section from `g03_m_readme_section.md` (numbers are static text: update them from `logs/g03_e_build.log` after a rebuild).

<!-- G04:BEGIN (generated by scripts/gapfill/g04_g_readme.py - do not edit by hand) -->
## G04 - Spotify GLOBAL daily panel, merged and repaired (`global_daily_patched.parquet`, `global_daily_song.parquet`, `global_contender_completeness.csv`)

Built 2026-12-07 03:47 UTC by `scripts/gapfill/g04_run_all.py` (steps `g04_b` .. `g04_g`; fetchers `g04_a`, `g04_a2`, `g04_f`).
Window 2025-09-19 .. 2026-12-04 (442 days). Nothing outside `strategy/` was changed.

**Inputs merged** (priority when one cell has several values, top wins)
1. `official/raw/regional-global-daily_<date>.json.gz` - charts.spotify.com Top 200 with streams (G20). 99 days, 2026-07-23 .. 2026-11-29; 31 days inside that range have no file yet. Flag `official`. The folder is re-scanned on every run.
2. kworb `global_daily.html` chart pages: 304 Wayback captures + live copies = 301 distinct chart days (day D rows, flag `observed`).
3. kworb track pages (31-row daily table, Global column): 1940 files, archived and live (`observed`).
4. G02 `daily_recent_global_us.parquet` and the team file `YoutubeSpotify-data/spotify_daily.csv` (read-only) rows read from a page (`observed`).
5. Derived from a chart page of day D: D-1 = Streams - Streams+, D-7 = Streams - 7Day+ ; the team file's `derived_*` rows (`derived_exact`).
6. Constraint solves, iterated: kworb 7Day total minus 6 known days; difference of kworb Total between two captures minus the known days; **weekly chart total (G03) minus 6 known days** (`derived_exact`).
7. Song-weeks of weekly rank <= 50 or of a Polymarket contender with 2-6 unknown days: the exact weekly remainder is spread over the unknown days by log-linear interpolation of the song's own series times a market day factor (median, over songs known on that day, of actual / interpolated), capped at the Top-200 cut-off on days the song is known to be off the chart (`derived_approx`; the SUM over the week is exact, the split is not).

**Files**
- `global_daily_patched.parquet` - one row per stream_date x track id. 84,680 rows, 1,497 track ids, 1,310 songs.
- `global_daily_song.parquet` - one row per stream_date x song (the view to use for week-to-date sums). 82,632 rows, of which 188 explicit `missing` rows for contender song-days inside their tracking weeks.
- `global_contender_completeness.csv` - one row per Polymarket spotify_global market (event x listed song): the 7 tracking days by flag. 653 rows, 74 events.
- `g04_tables/` - `weekly_recon_{before,after}_repair.csv`, `weekly_recon_summary.csv`, `weekly_recon_mismatches_after.csv`, `weekly_recon_top2_after.csv`, `contender_weeks_incomplete.csv`, `approx_filled_song_weeks.csv`, `source_conflicts.csv`, `suspect_kworb_merged_cells.csv`, `weekly_solve_rejected.csv`, `track_id_aliases_kworb_vs_official.csv`, `trackpage_fill_plan.csv`, `validation_*.csv`.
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

| flag | cells | share |
|---|---|---|
| observed | 43197 | 51.0% |
| derived_exact | 20560 | 24.3% |
| official | 19800 | 23.4% |
| derived_approx | 1123 | 1.3% |

- Days with a complete Top 200 on disk: 255 of 442; days with official ranks 1-10 all present: 298 of 442; rows per day: median 201, min 63.
- 206 of 206 distinct Wayback versions of `global_daily.html` (2025-09-24 ..) are on disk
- Track ids: 174 songs have more than one track id in the panel. Per-id rows are kept; the song view takes the per-day maximum over the ids of the named version (an id switch never puts two ids on one day, so max = sum there).

**Polymarket contender completeness** (72 non-void spotify_global events of 74; 637 listed contender-weeks; 4333 contender-days due)

| contender-week status | n | holdout |
|---|---|---|
| complete_exact | 571 | 70 |
| complete_with_approx_days | 32 | 0 |
| incomplete_song_outside_weekly_top200 | 20 | 0 |
| complete_approx_only_on_days_below_top200 | 11 | 0 |
| incomplete_unknown_days | 3 | 0 |

- Contender-days: official 1337, observed 2445, derived_exact 266, derived_approx 131 (of which 38 are days on which the song was below the daily Top 200, where no daily value exists anywhere), known off chart without a value 140, unknown 14.
- Events with every listed contender complete (value on all due days): 56 / 72; with exact cells only: 40; events where every contender is either exact or only lacks days on which it was off the Top 200: 57; events with a contender that has an unknown day: 3.
- Holdout events (title date after 2026-11-13): 70 of 70 contender-weeks complete with exact cells (days not yet published are not counted as due).

Still NOT exact (target was: every listed contender complete in every non-void week):

1. Unknown days (`?`) - 3 contender-weeks, 14 contender-days. No chart page, track page or official file covers the day and the song is not on a complete chart:
  - 2026-03-27 | Lemon Pound Cake - Afroman | `x|x|?|?|?|?|?` | markets: #1
  - 2026-06-12 | Hit The Wall - Gracie Abrams | `x|?|?|?|?|?|x` | markets: #1
  - 2026-06-19 | Hit The Wall - Gracie Abrams | `x|?|x|x|?|?|?` | markets: #1
2. Approximate days on which the song WAS on the daily chart but no source has the day (`A`) - 32 contender-weeks. The week total is exact, the day split is interpolated:
  - 2025-12-11 | The Fate of Ophelia - Taylor Swift | `O|O|A|A|A|A|E`, weekly #1 | markets: #1
  - 2026-01-02 | Rockin' Around The Christmas Tree - Brenda Lee | `O|O|O|A|a|a|a`, weekly #67 | markets: #1
  - 2026-01-09 | CHANEL - Tyla | `O|O|O|A|A|A|A`, weekly #12 | markets: #1
  - 2026-01-09 | Every Breath You Take - The Police | `O|O|O|A|A|A|A`, weekly #8 | markets: #1
  - 2026-01-09 | Golden - HUNTR/X | `O|O|O|A|A|A|A`, weekly #3 | markets: #1
  - 2026-01-09 | Man I Need - Olivia Dean | `O|O|O|A|A|A|A`, weekly #4 | markets: #1
  - 2026-01-09 | Ordinary - Alex Warren | `O|O|O|A|A|A|A`, weekly #9 | markets: #1
  - 2026-01-09 | So Easy (To Fall In Love) - Olivia Dean | `O|O|O|A|A|A|A`, weekly #7 | markets: #1
  - 2026-01-09 | The Fate of Ophelia - Taylor Swift | `O|O|O|A|A|A|A`, weekly #2 | markets: #1
  - 2026-01-23 | Golden - HUNTR/X | `O|A|A|E|O|O|E`, weekly #5 | markets: #1
  - 2026-01-23 | Lush Life - Zara Larsson | `O|A|A|E|O|O|E`, weekly #7 | markets: #1
  - 2026-01-23 | So Easy (To Fall In Love) - Olivia Dean | `O|A|A|E|O|O|E`, weekly #10 | markets: #1
  - 2026-01-23 | The Fate of Ophelia - Taylor Swift | `O|A|A|E|O|O|E`, weekly #2 | markets: #1
  - 2026-01-23 | WHERE IS MY HUSBAND! - RAYE | `O|A|A|E|O|O|E`, weekly #8 | markets: #1
  - 2026-03-13 | BAILE INoLVIDABLE - Bad Bunny | `O|O|E|A|A|A|E`, weekly #12 | markets: #1
  - 2026-03-13 | NUEVAYoL - Bad Bunny | `O|E|E|A|A|O|O`, weekly #13 | markets: #1
  - 2026-03-13 | So Easy (To Fall In Love) - Olivia Dean | `O|E|E|A|A|A|E`, weekly #8 | markets: #1
  - 2026-03-13 | Stateside + Zara Larsson - PinkPantheress, Zara Larsson | `O|E|E|A|A|A|E`, weekly #2 | markets: #1
  - 2026-03-13 | The Fate of Ophelia - Taylor Swift | `O|E|E|A|A|A|E`, weekly #9 | markets: #1
  - 2026-03-20 | BAILE INoLVIDABLE - Bad Bunny | `E|O|O|A|A|E|O`, weekly #13 | markets: #1
  - 2026-03-20 | So Easy (To Fall In Love) - Olivia Dean | `E|O|O|A|A|E|O`, weekly #7 | markets: #1
  - 2026-03-20 | The Fate of Ophelia - Taylor Swift | `E|O|O|A|A|E|O`, weekly #9 | markets: #1
  - 2026-03-27 | So Easy (To Fall In Love) - Olivia Dean | `O|O|E|A|E|A|A`, weekly #21 | markets: #1
  - 2026-03-27 | The Fate of Ophelia - Taylor Swift | `O|O|E|A|E|A|A`, weekly #24 | markets: #1
  - 2026-04-03 | Like Animals - BTS | `O|E|O|E|O|A|A`, weekly #17 | markets: #1
  - 2026-05-01 | End of Beginning - Djo | `O|O|A|A|A|E|O`, weekly #12 | markets: #1
  - 2026-05-08 | Beauty and a Beat - Justin Bieber, Nicki Minaj | `O|O|O|A|A|E|O`, weekly #1 | markets: #1
  - 2026-05-29 | Hit The Wall - Gracie Abrams | `O|O|A|A|A|E|E`, weekly #111 | markets: #1
  - 2026-05-29 | Make Them Cry - Drake | `O|O|A|A|A|A|A`, weekly #168 | markets: #1
  - 2026-05-29 | The Cure - Olivia Rodrigo | `O|O|A|A|A|E|E`, weekly #3 | markets: #1
  - 2026-08-07 | Beauty and a Beat - Justin Bieber ft. Nicki Minaj | `S|S|A|A|A|S|S`, weekly #4 | markets: #1, #2
3. Approximate days below the daily Top 200 only (`a`) - 11 contender-weeks. Not observable from any chart source; weekly remainder is exact:
  - 2026-01-02 | All I Want For Christmas Is You - Mariah Carey | `O|O|O|O|a|O|a`, weekly #37 | markets: #1
  - 2026-01-02 | Jingle Bell Rock - Bobby Helms | `O|O|O|a|a|a|a`, weekly #92 | markets: #1
  - 2026-01-02 | Santa Tell Me - Ariana Grande | `O|O|O|a|a|a|a`, weekly #103 | markets: #1
  - 2026-04-24 | Potential - sombr | `O|a|a|a|O|O|O`, weekly #172 | markets: #1
  - 2026-04-24 | She Did It Again - Tyla, Zara Larsson | `O|O|a|a|O|O|O`, weekly #145 | markets: #1
  - 2026-07-17 | MORNING DEW (DONK) - Beyonce | `O|a|a|a|a|a|a`, weekly #193 | markets: #1
  - 2026-09-11 | Bass Persuades - Miley Cyrus | `S|S|a|a|S|S|a`, weekly #115 | markets: #1, #2
  - 2026-10-09 | Cleveland! - Taylor Swift | `O|O|O|S|S|a|a`, weekly #122 | markets: #2
  - 2026-11-13 | take me home (4 christmas) - Olivia Rodrigo | `S|S|S|O|a|a|a`, weekly #161 | markets: #1, #2
4. Song outside the weekly Top 200, missing days are known off-chart days (`x`, upper bound = that day's #200 where a full chart exists) - 20 contender-weeks. These contenders could not win; no value exists:
  - 2026-05-01 | Potential - sombr | `O|x|x|x|x|x|x` | markets: #1
  - 2026-05-08 | Potential - sombr | `x|x|x|x|x|x|x` | markets: #1
  - 2026-05-15 | Potential - sombr | `x|x|x|x|x|x|x` | markets: #1
  - 2026-05-22 | Potential - sombr | `x|x|x|x|x|x|x` | markets: #1
  - 2026-05-29 | Potential - sombr | `x|x|x|x|x|x|x` | markets: #1
  - 2026-06-12 | Make Them Cry - Drake | `x|x|x|x|x|x|x` | markets: #1
  - 2026-06-12 | Potential - sombr | `x|x|x|x|x|x|x` | markets: #1
  - 2026-06-19 | Make Them Cry - Drake | `x|x|x|x|x|x|x` | markets: #1
  - 2026-06-26 | Make Them Cry - Drake | `x|x|x|x|x|x|x` | markets: #1
  - 2026-07-03 | Make Them Cry - Drake | `x|x|x|x|x|x|x` | markets: #1
  - 2026-09-18 | Bass Persuades - Miley Cyrus | `S|x|x|x|x|x|x` | markets: #1, #2
  - 2026-09-25 | Bass Persuades - Miley Cyrus | `S|x|x|x|x|x|x` | markets: #1, #2
  - 2026-10-16 | Babylon - Taylor Swift | `S|x|x|x|x|x|x` | markets: #1, #2
  - 2026-10-16 | Cleveland! - Taylor Swift | `x|x|x|x|x|x|x` | markets: #1, #2
  - 2026-10-16 | Don't Chart (from GTAVI: The Album) - Cardi B, Grand Theft Auto VI | `x|x|x|x|x|x|x` | markets: #1, #2

Why the `A` cells cannot be closed from free sources: the Wayback Machine has no `global_daily.html` capture for those chart days nor for D+1 / D+7, and no archived track page whose 31-row window contains them (`g04_tables/trackpage_fill_plan.csv`: captures found per id). They close automatically when G20 delivers the official files for those dates (only a fresh charts.spotify.com token is needed; the current pull stops at 2026-07-23).

**Weekly reconstruction check** (sum of the 7 dailies vs the G03 weekly chart, 61 chart weeks 2025-10-09 .. 2026-12-03; "before" = team file + G02 only)

| panel | ranks | song_weeks | with_7_days | exact | within_0_01pct | within_1pct | max_abs_rel |
|---|---|---|---|---|---|---|---|
| before (team csv + G02) | #1 | 61 | 59 | 57 | 58 | 58 | 0.0213 |
| before (team csv + G02) | #2 | 61 | 56 | 56 | 56 | 56 | 0 |
| before (team csv + G02) | top 10 | 610 | 570 | 559 | 565 | 568 | 0.0213 |
| before (team csv + G02) | top 50 | 3050 | 2585 | 2558 | 2569 | 2580 | 0.0689 |
| before (team csv + G02) | top 200 | 12200 | 6608 | 6541 | 6571 | 6600 | 0.0689 |
| after (patched) | #1 | 61 | 61 | 60 | 61 | 61 | 0.0000 |
| after (patched) | #2 | 61 | 61 | 61 | 61 | 61 | 0 |
| after (patched) | top 10 | 610 | 610 | 595 | 606 | 609 | 0.0167 |
| after (patched) | top 50 | 3050 | 3049 | 2976 | 3031 | 3043 | 0.1696 |
| after (patched) | top 200 | 12200 | 9130 | 8989 | 9088 | 9120 | 0.1696 |

- Independent subset after repair (all 7 days `official` or `observed`, no solved cell): 4245 song-weeks, exact 4195, within 0.01% 4214, within 1% 4239. Weeks solved from the weekly total are exact by construction and are not evidence.
- 42 song-weeks with 7 days still differ by more than 0.01% (4 in the weekly top 10): `g04_tables/weekly_recon_mismatches_after.csv`. The large ones are Spotify-side: NORMAL (2026-07-23 / 07-30), expectations (2026-10-22 and 2026-11-05, two track ids charting at once) and about a dozen songs in the week ending 2026-09-10 whose weekly total is 0.07-0.12% above the seven official dailies.

**Validation against the official files** (`logs/g04_e_validate.log`)
- Same (stream_date, track id), every non-official source value vs official: 46,838 of 46,899 source values equal (99.8699%); per source family:

| fam | n_cells | n_exact | n_days | agreement_rate | max_abs_rel |
|---|---|---|---|---|---|
| g02_kworb_recent | 4452 | 4450 | 25 | 0.99955 | 0.72001 |
| kworb_daily_chart_live | 172 | 172 | 1 | 1 | 0 |
| kworb_daily_chart_live_next_day | 156 | 156 | 1 | 1 | 0 |
| kworb_daily_chart_live_next_week | 280 | 280 | 2 | 1 | 0 |
| kworb_daily_chart_wayback | 8580 | 8566 | 48 | 0.99837 | 0.00605 |
| kworb_daily_chart_wayback_next_day | 8105 | 8090 | 48 | 0.99815 | 0.72001 |
| kworb_daily_chart_wayback_next_week | 7657 | 7644 | 48 | 0.99830 | 0.72001 |
| kworb_track_page_live | 4762 | 4760 | 97 | 0.99958 | 0.72001 |
| kworb_track_page_wayback | 3 | 3 | 3 | 1 | 0 |
| team_csv:archived_track_page | 2256 | 2253 | 60 | 0.99867 | 0.00261 |
| team_csv:chart_snapshot | 4593 | 4582 | 38 | 0.99761 | 0.00605 |
| team_csv:derived_7day_total | 143 | 143 | 5 | 1 | 0 |
| team_csv:derived_prev_day | 2161 | 2161 | 20 | 1 | 0 |
| team_csv:derived_prev_week | 793 | 793 | 15 | 1 | 0 |
| team_csv:track_page | 2786 | 2785 | 77 | 0.99964 | 0.72001 |

- Disagreeing (cell, source) pairs: 61 in 16 cells (`g04_tables/validation_official_vs_source_disagreements.csv`). Two kinds: (a) kworb's own day-D page of 2026-08-24 (13 of 200 rows, differences up to 0.6%) and of 2026-08-17 (1 row) against the official file pulled on 2026-12-01 - kworb printed a first version that Spotify later restated, and the team file copied kworb; (b) kworb values of 2026-10-31 for `expectations` and `Somebody's Watching Me`, where kworb added two track ids of the song (+72% / +35%). On the kworb day-D pages that overlap official days, 8,566 of 8,580 rows are identical.
- Panel rebuilt WITHOUT the official files, compared with official on the official days (this is the expected accuracy on days that have no official file):

| flag | method | n_cells | n_exact | agreement_rate | within_1pct | within_5pct | median_abs_rel | p90_abs_rel | max_abs_rel |
|---|---|---|---|---|---|---|---|---|---|
| derived_approx | weekly_remainder_spread_by_interpolation_x_market_day_factor | 133 | 0 | 0 | 80 | 125 | 0.00864 | 0.03357 | 0.72854 |
| derived_exact | derived_7day_total | 76 | 76 | 1 | 76 | 76 | 0 | 0 | 0 |
| derived_exact | kworb_7day_total_minus_6_days | 216 | 215 | 0.99537 | 215 | 215 | 0 | 0 | 0.72001 |
| derived_exact | kworb_total_difference_minus_known_days | 50 | 50 | 1 | 50 | 50 | 0 | 0 | 0 |
| derived_exact | next_day_page_minus_change | 1714 | 1714 | 1 | 1714 | 1714 | 0 | 0 | 0 |
| derived_exact | next_week_page_minus_7day_change | 751 | 751 | 1 | 751 | 751 | 0 | 0 | 0 |
| derived_exact | weekly_total_minus_6_days | 227 | 227 | 1 | 227 | 227 | 0 | 0 | 0 |
| observed | observed | 13603 | 13588 | 0.99890 | 13602 | 13602 | 0 | 0 | 0.35354 |

- Off-chart rules (kworb track page shows `--` for Global, or has no row for the day) checked at SONG level on official days in the no-official panel: 54,642 song-days declared off chart, 4 of them were in fact on the official Top 200. At track-id level the rules are often "wrong" because another id of the song is charting (1687 id-days), which is why a song-day is only called off chart when no other id of the song has values within 14 days.

**Track ids and the weekly chart** (weeks whose 7 days are all official; section C of the validation log)
- Spotify's files have one row per track URI per day. When a song changes URI during a week (never two URIs on one day) the weekly chart row equals the sum over the URIs (3 of 4 such song-weeks exact, the 4th within 0.03%) - it is neither "primary id only" nor a per-id split. kworb already folds such switches into one canonical id (its weekly row carries a different id than the official files in about 10% of rows, with identical streams).
- When two URIs of one song chart on the same day (1 song-week: expectations, week ending 2026-11-05) the weekly row equals none of own-id sum / sum of ids / per-day max: Spotify keeps them as separate entries and counts days below the daily Top 200 that the daily files do not show.
- kworb occasionally ADDS a second chart entry of a song into the song's main daily row. On the chart page the second entry is still printed, at its own rank, with the same name and EMPTY numbers, and the main row shows a value above what its rank allows. Found on 2025-12-24 (below) and, on track pages, on 2026-10-31 (expectations, Somebody's Watching Me; official values used there). Section E of the validation log scans every kworb page for such rows.

**The 2025-12-25 week, Last Christmas (+2.13%) - cause found**
- The team file / kworb show 24,488,959 for Wham! - Last Christmas on 2025-12-24 at official rank 2, more than a rank-2 song can have that day. The kworb page of 2025-12-24 (Wayback capture 20251226015334) prints `Wham! - Last Christmas` TWICE: at #2 with that value and again at #160 with empty stream cells (neighbours: #159 1,834,519 and #161 1,821,594 streams). So Spotify's daily chart of that day had two separate Wham! Last Christmas entries (two track URIs / recordings) and kworb folded the #160 entry into the #2 row.
- Sum of the seven kworb dailies 87,626,874 minus the weekly chart 85,802,156 = 1,824,718, exactly inside the #159..#161 bracket: the excess IS the #160 entry. The weekly chart counts only the main entry. The other six days agree with the weekly total; All I Want for Christmas Is You reconstructs exactly (85,249,591). The Ariana Grande version is a separate row (#66) and is not involved.
- Repair: 2025-12-24 = weekly total minus the six other days = 22,664,241 (`derived_exact`, quality `repaired_kworb_merged_ids`, original kept in `streams_kworb_published`). The true weekly margin was 0.64%. Cause: two chart entries of the same song on one day merged by kworb - one bad cell in the source, not a bad derived day in the team file, not a Spotify filter and not a different week definition. For Polymarket the main entry alone is what the weekly chart ranks.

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
