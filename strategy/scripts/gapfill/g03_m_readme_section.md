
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
