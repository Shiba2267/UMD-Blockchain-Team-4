# data_ext/apple - Apple Music Top 100 (USA, Global) and iTunes US top songs, daily history (worklist G17)

Built 2026-12-01 from Wayback Machine captures only. Window 2025-10-01 .. 2026-12-01 (427 days).
All numbers below come from `coverage_by_month.csv` / `coverage_summary.json`, written by `g17_build.py`.

Events with a title date after 2026-11-13 are the sealed holdout. Their days are collected here
(17 Apple chart dates per chart and 13 iTunes chart dates after 2026-11-13) - do not use them for model-vs-price work.

## Files

| file | rows | what |
|---|---|---|
| `top100_daily.parquet` | 99,200 | Apple Music "Top 100: USA" and "Top 100: Global" playlists, one row per capture x rank |
| `itunes_us_daily.parquet` | 48,746 | iTunes US top songs (sales chart): popvortex top 100 + kworb top 200 |
| `kworb_apple_us_daily.parquet` | 15,400 | kworb mirror of the Apple Music US top 200 songs chart, 77 capture days (ranks only) |
| `captures.csv` | 1,508 captures | one row per cached capture, including the 13 popvortex captures that did not parse (7 bot-challenge pages, 6 zstd) |
| `coverage_by_month.csv`, `coverage_summary.json` | | coverage report |
| `raw/<area>/<wayback_ts>.html.gz` | | cached raw responses; `raw/cdx/*.json` cached CDX listings |
| `logs/` | | crawl logs |

## top100_daily.parquet

Key: (`chart`, `wayback_ts`, `rank`). A chart version (`chart_date`) can appear in several captures; for one row
per version use `is_first_capture_of_version == True`.

| column | meaning |
|---|---|
| `capture_ts_utc` | Wayback capture time (UTC). The list was publicly visible no later than this |
| `chart` | `usa` or `global` |
| `rank` | 1..100, position in the JSON-LD `track[]` list |
| `title`, `artist` | from JSON-LD; artist falls back to the page's `serialized-server-data` (0 rows missing artist) |
| `apple_id` | Apple song id (last URL segment), string |
| `chart_date` | UTC date of the playlist version = date part of `playlist_updated_utc` |
| `playlist_updated_utc` | JSON-LD `datePublished`; Apple republishes once a day at 07:00 or 08:00 UTC (midnight US Pacific) |
| `capture_date_utc` | date part of `capture_ts_utc` |
| `staleness_hours` | capture time minus playlist publish time |
| `is_first_capture_of_version` | earliest capture carrying this `chart_date` for this chart |
| `duration_iso`, `storefront`, `n_tracks`, `wayback_ts`, `source` | track duration; storefront of the captured URL; rows in the capture; Wayback timestamp; `wayback:music.apple.com/<sf>/playlist/top-100-<chart>` |
| `quality` | `ok`; `stale_version` (capture more than 30 h after publish - list is right for `chart_date`, but a newer version existed that we did not get); `non_us_storefront` (same playlist id captured under another country URL; track list is the same playlist, titles may be localised) |

NOT verified: which listening day a version covers. A version published on D 07:00 UTC is assumed to reflect plays
up to the end of D-1 US Pacific; treat `chart_date` as "known from this UTC date", and `capture_ts_utc` as the
strict point-in-time stamp.

Coverage (chart dates = distinct playlist versions inside the window; all are full 100-track lists):

| month | days | USA capture days | USA chart dates | Global capture days | Global chart dates |
|---|---|---|---|---|---|
| 2025-10 | 31 | 27 | 29 | 27 | 28 |
| 2025-11 | 30 | 28 | 27 | 28 | 28 |
| 2025-12 | 31 | 24 | 21 | 22 | 19 |
| 2026-01 | 31 | 29 | 28 | 29 | 29 |
| 2026-02 | 28 | 27 | 20 | 27 | 21 |
| 2026-03 | 31 | 29 | 25 | 29 | 24 |
| 2026-04 | 30 | 30 | 23 | 30 | 24 |
| 2026-05 | 31 | 26 | 23 | 27 | 23 |
| 2026-06 | 30 | 28 | 23 | 28 | 25 |
| 2026-07 | 31 | 27 | 27 | 29 | 28 |
| 2026-08 | 31 | 27 | 29 | 27 | 28 |
| 2026-09 | 30 | 22 | 24 | 25 | 26 |
| 2026-10 | 31 | 23 | 24 | 21 | 23 |
| 2026-11 | 30 | 29 | 29 | 29 | 29 |
| 2026-12 | 1 | 0 | 0 | 0 | 0 |
| TOTAL | 427 | 376 | 352 | 378 | 355 |

(One extra version dated 2025-09-30 is in the file, outside the window: 353 / 356 versions in total.)

Capture time of day (UTC): median over all captures 08:55 (USA) / 09:06 (Global); median of the first capture
of each calendar day 06:26 (both); median of the first capture of each playlist version 09:54 (USA) / 09:57 (Global).
Playlist publish time: 07:00 UTC on 204 USA versions, 08:00 UTC on 147 (US daylight / standard time), 2 outliers.
Median lag from publish to the first capture of a version: 14.5 h USA, 14.3 h Global (max 45 h / 46 h).

Known holes
- 75 USA and 72 Global version dates in 2025-10-01..2026-12-01 are missing. About 35 of them have no Wayback
  capture at all in the version's live window (any of 15 storefront URLs); for the rest every capture in the
  window was fetched and carried a neighbouring version. Nothing more is recoverable from Wayback.
- Longest runs without a version: USA 4 days (ending 2026-05-19), Global 6 days (ending 2025-12-15) - December 2025
  (the holiday season) is the weakest month: 21 / 19 versions.
- Ranks only. No stream counts.
- CDX listings for storefronts nz, za, kr, ph, ng were not obtained (web.archive.org CDX returned 503/504
  repeatedly on 2026-12-01; stopped). The other 15 storefronts are listed and used.

## itunes_us_daily.parquet

Key: (`source`, `wayback_ts`, `rank`). Two sources, do not mix without filtering on `source`.

| column | meaning |
|---|---|
| `capture_ts_utc` | Wayback capture time (UTC) |
| `rank`, `title`, `artist` | chart position 1..100 (popvortex) or 1..200 (kworb) |
| `apple_id` | iTunes id from the buy link (popvortex only; null for kworb) |
| `chart_date` | US Eastern calendar date of the page's own "last updated" time (popvortex); for kworb, the US Eastern date of the capture |
| `page_updated_utc` | popvortex "last updated" stamp converted to UTC; null for kworb |
| `staleness_hours` | capture minus page update |
| `release_date`, `genre` | popvortex only |
| `kworb_pos_change` | kworb only: position change column as printed |
| `n_tracks`, `wayback_ts`, `capture_date_utc`, `source` | rows in capture; Wayback timestamp; UTC capture date; `wayback:popvortex.com/music/charts/top-100-songs.php` or `wayback:kworb.net/charts/itunes/us.html` |
| `quality` | `ok`; `partial_list` (2 popvortex captures with 92-93 rows); `stale_page` (1 capture, page 50 h old); `chart_date_from_capture_time` (all kworb rows) |

kworb's archived iTunes US page is thin (62 capture days), so the main source is popvortex.com, which mirrors the
iTunes US top-100 songs feed and is archived almost daily.

| month | days | popvortex capture days | popvortex chart dates | kworb capture days | kworb chart dates | any-source chart dates |
|---|---|---|---|---|---|---|
| 2025-10 | 31 | 28 | 28 | 9 | 9 | 28 |
| 2025-11 | 30 | 24 | 24 | 3 | 2 | 24 |
| 2025-12 | 31 | 26 | 24 | 2 | 2 | 25 |
| 2026-01 | 31 | 26 | 26 | 3 | 3 | 26 |
| 2026-02 | 28 | 21 | 20 | 9 | 8 | 23 |
| 2026-03 | 31 | 28 | 27 | 2 | 2 | 27 |
| 2026-04 | 30 | 27 | 28 | 4 | 4 | 29 |
| 2026-05 | 31 | 26 | 26 | 5 | 4 | 26 |
| 2026-06 | 30 | 26 | 25 | 3 | 3 | 25 |
| 2026-07 | 31 | 30 | 30 | 8 | 8 | 30 |
| 2026-08 | 31 | 22 | 21 | 4 | 4 | 21 |
| 2026-09 | 30 | 27 | 27 | 6 | 6 | 27 |
| 2026-10 | 31 | 27 | 27 | 2 | 2 | 27 |
| 2026-11 | 30 | 25 | 23 | 2 | 2 | 23 |
| 2026-12 | 1 | 0 | 0 | 0 | 0 | 0 |
| TOTAL | 427 | 363 | 356 | 62 | 59 | 361 |

Capture time of day: popvortex median 23:24 UTC (18:54 US Eastern; the last capture of each UTC day is used), the page's
own update stamp is a median 0.14 h older. kworb iTunes median 13:19 UTC.

Known holes
- 66 days of the window have no iTunes chart from either source; longest popvortex run without a chart date is 4 days (ending 2026-09-02).
- 5 popvortex days exist in Wayback only as a bot-challenge page ("One moment, please..."): 2026-05-16, 08-05,
  08-23, 11-12, 11-16. Not recoverable.
- 6 raw popvortex captures are undecoded zstd bytes (Wayback `id_` returns the origin encoding); the same days
  were recovered from another capture, the zstd files stay in `raw/popvortex/` and are listed as unparsed.
- The iTunes chart moves intraday: on the 54 dates where both sources exist, top-10 titles match position-for-position
  58% of the time (popvortex evening vs kworb midday captures). It is a snapshot, not a daily total. Ranks only, no sales units.

## kworb_apple_us_daily.parquet

`capture_ts_utc, rank (1..200), title, artist, wayback_ts, n_tracks, chart_date (= UTC capture date), source, quality`.
77 capture days (2025-10: 7, 11: 8, 12: 7, 2026-01: 3, 02: 13, 03: 3, 04: 5, 05: 4, 06: 3, 07: 6, 08: 4, 09: 2, 10: 7, 11: 5),
median capture time 13:38 UTC. This is kworb's copy of Apple's live top-songs chart, a different product from the
"Top 100: USA" playlist: top-20 positions agree with the playlist version live at capture time only 38% of the
time on average (62 comparable captures). Use it for ranks 101-200 or as a rough cross-check, not to fill playlist holes.

## How to refresh

```
PY="C:\Users\Sheam\Blockchain Project\.venv-quant\Scripts\python.exe"
# 1. new CDX listings (cached listings are skipped; force the ones that grow)
$PY strategy/scripts/gapfill/g17_cdx.py --force am_usa_us am_global_us popvortex_top100 kworb_itunes_us kworb_apple_us
# 2. fetch what is not cached (web.archive.org, 6.5 s spacing, back-off on 429/5xx, exits with code 2 if the host keeps refusing)
$PY strategy/scripts/gapfill/g17_fetch.py            # phases A B C D E; or name phases, e.g. "E C"
# 3. rebuild parquet + coverage (no network)
$PY strategy/scripts/gapfill/g17_build.py
```
Phases: A Apple playlists, first capture per day (us storefront); B popvortex (last capture per day) + kworb iTunes;
C extra captures (any storefront) for playlist version dates still missing, at most 4 new tries per date per run -
rerun until it reports 0 tried; D kworb Apple mirror; E popvortex repair for bot-challenge / zstd captures.
`--force` with several names forces all of them. Wayback cannot fill the remaining holes; a forward daily collector
(worklist G18: Apple RSS most-played, iTunes RSS top songs) is the only way to get full density from here on.
