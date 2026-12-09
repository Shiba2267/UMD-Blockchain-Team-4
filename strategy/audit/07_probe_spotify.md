# 07 - Gap probe: Spotify data (Global daily, US daily, weekly ground truth, intraday)

Probe run 2026-11-30 / 2026-12-01 UTC. Every number below came from code in `strategy/scripts/probe07_*.py`
run against real HTTP responses saved in `strategy/data_ext/probe_spotify/` (43 MB).
Request etiquette used: generic UA `Mozilla/5.0 (compatible; research-probe/1.0)`, 2.5 s between kworb requests, 3 s between Wayback requests.

## 0. Bottom line

| Need | Best source | Proven? | Coverage we can get | Blocker |
|---|---|---|---|---|
| (a) Global daily Top 200, 2026-11-08 -> today | live kworb track pages (31-day daily table) + live `global_daily.html` | YES | exact official rank + streams for every crawled track, 2026-10-30 .. 2026-11-29 | **rolling 31-day window - crawl now** |
| (b1) US daily, 2026-10-30 -> today | same track pages (US column) + live `us_daily.html` | YES | same as (a) | same rolling window |
| (b2) US daily, 2025-12 -> 2026-10-29 | Wayback copies of `us_daily.html` + archived track pages + weekly-sum constraint | PARTIAL | est. 86 of 333 days direct, 193 of 333 direct-or-derived; only 4 of 48 chart weeks have all 7 days | no free complete source; official charts.spotify.com needs a logged-in token |
| (c) Weekly #1/#2 + streams, Global and US, every week since 2025-11 | Wayback copies of `global_weekly.html` / `us_weekly.html`, gaps filled by track pages | YES - **already built** | 56/56 weeks, both regions, #1 and #2 with stream totals (`weekly_truth_probe.csv`) | none |
| (d) Intraday Spotify signal | none found | NO | Spotify publishes daily totals only; kworb refreshes once a day (~19:00 UTC) | - |

## 1. What was tested

### 1.1 kworb.net live pages (all HTTP 200, no login, robots.txt = `Allow: /`)

| URL | Result |
|---|---|
| `https://kworb.net/spotify/country/global_daily.html` | 200 rows, chart date 2026/11/29. Columns: Pos, P+, Artist and Title, Days, Pk, (x?), Streams, Streams+, 7Day, 7Day+, Total |
| `https://kworb.net/spotify/country/us_daily.html` | 200 rows, chart date 2026/11/29, same columns |
| `https://kworb.net/spotify/country/global_weekly.html` | 200 rows, week 2026/11/26 (a Thursday = last day of the Fri-Thu chart week). Columns: Pos, P+, Artist and Title, Wks, Pk, (x?), Streams, Streams+, Total |
| `https://kworb.net/spotify/country/us_weekly.html` | 200 rows, week 2026/11/26 |
| `.../us_weekly_totals.html`, `.../global_weekly_totals.html` | 9,849 / 8,165 songs with all-time Wks, T10, Pk, PkStreams, Total and a track link. 425 distinct tracks have weekly peak <= 2 in either region |
| `https://kworb.net/spotify/track/<track_id>.html` | Two tables (`div.weekly`, `div.daily`), one column per country (Global, US, GB, ... ~50), each cell `pos (streams)` |

`Last-Modified` headers on 2026-12-01: daily and weekly chart pages were last written **Mon 30 Nov 2026 19:03-19:07 UTC** while showing chart date 11/29.
So day D's Spotify chart reaches kworb at about **19:00 UTC on D+1** (one live observation; the 12 archived US daily captures I parsed all have capture time >= 44.7 h after D 00:00, consistent with it).

### 1.2 kworb track pages - what they really contain

- **Daily table = last 31 days only** (2026-10-30 .. 2026-11-29 on every live page checked), with official rank and streams for Global and US in the same row.
- **Weekly table = long history, but not reliably complete before 2026-03-05.** `Choosin' Texas` has 58 consecutive US weeks back to 2025-10-23; but `The Fate of Ophelia`, `DtMF`, `End of Beginning` are missing most weeks between 2025-11 and 2026-02 (e.g. Ophelia shows only 10/09, 10/23, 10/30, 11/27, 12/25, 01/29, 02/26 before going weekly from 03/05). First pass using track pages alone matched only 32/47 Global #1 Polymarket winners for that reason.
- **Track IDs are not stable.** `The Fate of Ophelia` exists under 3 IDs (`53iuhJlw...`, `1dosSsKw...`, `31TXxq8g...`); dead IDs keep a frozen page (the `1dosSsKw` page still shows daily data for 2025-10-03..10-15). Across sources, the #1/#2 song had the same streams in 156/156 comparable cells but a *different track id* in 28 of them.
- Values agree with the repo file: on 524 overlapping (date, track_id) rows Global streams match `spotify_daily.csv` 100.0%, official rank 99.2%; on 486 US rows `us_streams` and `us_rank` match 100%.

### 1.3 Weekly chart = sum of the seven daily charts (verified)

From 81 crawled track pages, summing Fri..Thu daily streams and comparing with the weekly chart streams:

| Region | Week ending | tracks with 7 dailies + weekly | exact matches | max relative diff |
|---|---|---|---|---|
| Global | 2026-11-12 | 40 | 37 | 0.00001 |
| Global | 2026-11-19 | 45 | 44 | 0.00001 |
| Global | 2026-11-26 | 49 | 48 | 0.00010 |
| US | 2026-11-12 | 49 | 43 | 0.00077 |
| US | 2026-11-19 | 53 | 52 | 0.00000 |
| US | 2026-11-26 | 56 | 55 | 0.00007 |

So a running Fri->today sum of daily streams is the right nowcast for the weekly winner, and the chart week is Friday..Thursday in both regions.

### 1.4 Wayback Machine (CDX API `https://web.archive.org/cdx/search/cdx`)

Captures with HTTP 200, 2025-10-01 .. 2026-11-30:

| Page | captures | notes |
|---|---|---|
| `global_daily.html` | 252 | 9-20 distinct capture days per month |
| `us_daily.html` | 120 | **only 4-15 distinct capture days per month** (table below) |
| `global_weekly.html` | 68 | 3-5 distinct page versions per month |
| `us_weekly.html` | 69 | 3-6 distinct page versions per month |
| `global_daily_totals.html` / `us_daily_totals.html` | 21 / 12 | not useful |
| track page `7scFxt9V...` (Choosin' Texas) | 7 | 2026-07-14, 08-15, 09-13, 09-30, 10-09, 10-31, 11-02 |
| track page `53iuhJlw...` (Fate of Ophelia) | 9 | 2025-10-09, 12-01, 12-07, 2026-07-05, 09-05, 09-08, 09-21, 10-27 (x2) |

US daily page, distinct capture days per month: 2025-10: 7, 11: 7, 12: 7, 2026-01: 9, 02: 15, 03: 8, 04: 5, 05: 4, 06: 7, 07: 7, 08: 8, 09: 7, 10: 6, 11: 6.

Raw fetch URL that works: `https://web.archive.org/web/<timestamp>id_/https://kworb.net/spotify/country/<page>.html` (the `id_` suffix returns the original HTML; the same parser works).
Wayback reliability: at 3 s spacing I got 41 connection-refused errors over ~140 requests and one failed CDX query in six; 116 of 123 wanted weekly captures were retrieved after retries. Use >= 5 s spacing and retries with backoff.

12 archived US daily captures (2025-12-30 .. 2026-01-31 chart dates) all parsed to 200 rows with Streams, Streams+, 7Day, 7Day+ populated. Chart date = capture date - 1 if captured after ~19:10 UTC, else capture date - 2 (correct for 12/12) - **always read the date from the page title, never from the capture timestamp.**

### 1.5 Official Spotify

| Endpoint | Result |
|---|---|
| `https://charts.spotify.com/charts/view/regional-us-weekly/latest` | 200, 8 KB JavaScript shell, no data |
| `https://charts-spotify-com-service.spotify.com/public/v0/charts` | **200 without login**: Global weekly top **50** songs (plus albums, artists), ranks only, **no stream counts, no US, no daily**. Latest week 2026-11-26, #1 = track `4HCOHRCSQelz2GPX8iTamO`, same as kworb |
| `.../auth/v0/charts/regional-us-weekly/latest`, `.../auth/v0/charts/regional-global-daily/2026-11-28` | **401** without a Bearer token |
| `.../public/v0/charts/regional-us-weekly/latest`, `?country=US`, dated variants | 404 |
| `https://spotifycharts.com/regional/us/daily/latest/download` (old CSV) | 301 to charts.spotify.com - dead |

The repo's `liveFetcher/charts/platforms/spotifyLiveFetch.py` already supports the auth endpoint through a `SPOTIFY_CHARTS_TOKEN` env var (token copied by a logged-in user from the browser). Not tested here: I have no token, and I did not attempt to obtain one.

### 1.6 Other mirrors

One web search for free daily-updated US Top 200 archives found nothing usable: GitHub `IAjimi/Spotify200` stops in 2019; Apify scrapers are paid. Kaggle datasets need a login and were not tested. No other free mirror was verified.

Not tested: anonymous Spotify web-player token / per-track playcount endpoints. My one attempt was blocked by the tool permission layer, so I have no evidence either way.

## 2. Weekly ground truth - built and validated (dataset c)

File: `strategy/data_ext/probe_spotify/weekly_truth_probe.csv` (region, week = Thursday week-end, pos 1/2, name, track_id, streams, src).

- Sources: 59 parsed captures per region (58 Wayback + live) -> **50 of 56 weeks direct** per region; the other 6 weeks per region filled from track pages (exact positions) and, for 1 Global week-pair and 2 US cells, from the next week's page (`Streams - Streams+`).
- Weeks with no direct capture - Global: 2026-01-15, 03-05, 06-04, 10-08, 10-15, 10-22. US: 2026-01-01, 03-05, 05-21, 08-13, 10-08, 10-15.
- Coverage: **56/56 weeks (2025-11-06 .. 2026-11-26) for #1 and #2 in both regions.**
- Cross-source consistency: streams identical in 156/156 (weekly page vs track page) and 178/178 (weekly page vs derived-from-next-week) cells.
- **Polymarket check:** mapping each resolved market to "the last Thursday strictly before the market close date" gives 118/118 agreement on named winners (Global #1 45, Global #2 15, US #1 43, US #2 15). The 4 remaining markets resolved "Other":
  - Global Mar 20 2026 (Dominic Fike - Babydoll), US Mar 6 2026 (Bruno Mars - Risk It All), US Oct 16 2026 (ADELA - Nicole Kidman): kworb #1 was not a listed outcome, so "Other" is right.
  - **Global "March 6" 2026: kworb #1 is DtMF, which WAS a listed outcome, yet the event resolved "Other".** Every market in that event has volume 0 and last price 0 and closed Sunday 2026-03-08 07:20 UTC. Treat as a dead/void event and exclude it from any backtest.

Descriptive stats from that file (56 weeks):

| | Global | US |
|---|---|---|
| distinct #1 songs | 17 | 21 |
| #1 same as previous week's #1 | 33/55 | 28/55 |
| #1 was previous week's #2 | 6/55 | 8/55 |
| median (#1-#2)/#1 margin | 15.7% | 13.9% |
| weeks with margin < 2% | 6 | 6 |
| weeks with margin < 5% | 13 | 13 |
| weeks with margin > 20% | 20 | 21 |
| #1 weekly streams range | 25.1M - 85.8M | 6.8M - 26.3M |

## 3. US daily history - what is achievable (dataset b2)

Using the 120 `us_daily.html` captures (chart date inferred with the rule validated in 1.4 - an estimate until every capture is downloaded):

- ~108 distinct chart days in total; for 2025-12-01 .. 2026-10-29 (333 days): **86 days direct**, **193 days direct-or-derived** (each capture also yields D-1 = Streams - Streams+ and D-7 = Streams - 7Day+ for songs on that day's chart).
- Per month direct / direct-or-derived: 2025-12 10/20, 2026-01 10/23, 02 15/24, 03 8/18, 04 6/15, 05 5/13, 06 6/14, 07 7/17, 08 7/19, 09 6/15, 10 6/15.
- Per Fri-Thu chart week (48 weeks): known days = 1 (1 week), 2 (5), 3 (13), 4 (13), 5 (8), 6 (4), 7 (4). 45 of 48 weeks have at least one in-week capture, which also carries a rolling 7-day total.
- Extra constraints: (i) weekly streams for all 200 songs from the weekly pages; (ii) weekly = exact sum of 7 dailies, so one missing day per song-week is solvable exactly; (iii) rolling 7Day totals; (iv) archived track pages (7-9 captures per track in 14 months, each with 31 days of US daily); (v) the repo's existing `us_streams` (20.7% of rows; by month 508-2,136 rows, all 31 days of 2026-10 have a US #1).
- Result will be a **patchy** US daily panel: good for top contenders in some weeks, with remaining days needing interpolation constrained to the known weekly total. Mark interpolated rows.

The only route to a complete US daily history is the official `auth/v0` API (or CSV download) with a logged-in token: about 365 requests per region.

## 4. Recipes for the follow-up agent

Parsers ready to import: `strategy/scripts/probe07_kworb_parse.py` (`parse_kworb_chart(path)` -> meta + DataFrame with track_id) and `strategy/scripts/probe07_kworb_track.py` (`parse_kworb_track(path)` -> long weekly/daily frames).

**R1 - recent daily, Global + US (run immediately; the 31-day window loses a day every day; 2026-10-30 is already the oldest day).**
1. GET the four live chart pages. Seeds = all 200 track ids from each of `global_daily`, `us_daily`, `global_weekly`, `us_weekly`, plus every Polymarket-listed song (map via the totals pages), plus track ids from November Wayback `global_daily`/`us_daily` captures.
2. GET `https://kworb.net/spotify/track/<id>.html` for each seed (2.5 s spacing; ~400-500 pages, ~20 min). Parse `div.daily`; keep Global and US columns.
3. Check per day that ranks 1..N are contiguous; when a rank is missing, find the song on a Wayback chart capture of that day and add it to the seeds. In the probe, 58 seeds (top 30 of each live page) + 31 winners gave top-5 complete on 30/31 Global days and 28/31 US days; the only days missing rank 1 were 2026-10-31 (both) and 2026-11-01 (US).
4. Append to `spotify_daily.csv` schema from 2026-11-08; `streams_source = track_page`.
5. Then schedule a daily job after 19:30 UTC that saves the four chart pages (R1 step 1 alone is enough going forward).

**R2 - weekly truth for the full Top 200.** `probe07_wayback_fetch.py global_weekly|us_weekly` already downloaded 58 captures each into `data_ext/probe_spotify/wb/`. Parse all 200 rows per capture, add the derived previous week, read the week from the page title. `probe07_weekly_truth.py` shows the pattern.

**R3 - US daily back-history.** `python probe07_wayback_fetch.py us_daily` (cached; 12 of ~110 done) with spacing raised to >= 5 s. Parse each capture: day D (all 200), D-1, D-7, rolling 7Day. Then CDX-query and fetch archived track pages for the roughly 60 songs that were ever US weekly top 5 (CDX: `url=kworb.net/spotify/track/<id>.html&from=20251001`). Stack, de-duplicate on (date, song), then fill single missing days from weekly totals.

**R4 - if the user supplies a charts.spotify.com Bearer token:** `GET https://charts-spotify-com-service.spotify.com/auth/v0/charts/regional-us-daily/<YYYY-MM-DD>` (and `regional-global-daily`, `regional-us-weekly`, `regional-global-weekly`) with header `Authorization: Bearer ...`. Untested here (401 without token). This would replace R3 entirely.

## 5. Pitfalls

1. **Publication lag / look-ahead.** Day D's chart is visible on kworb at ~19:00 UTC on D+1 (one live observation). Of 122 resolved Spotify markets, 118 closed on a Friday, at 16:03-22:53 UTC (median 17:30); **96 of those 118 closed before 19:00 UTC**, i.e. before kworb would show Thursday's data. So Spotify's own site publishes earlier than the kworb mirror (exact official time not measured), and anyone watching charts.spotify.com sees Thursday's numbers before a kworb-based collector does. During trading the latest daily usable from kworb is Wednesday's (visible Thursday ~19:00 UTC). A backtest must lag every daily row by at least 19-20 hours past the end of its date. The repo CSVs are keyed by stream date, not by publication time.
2. **Week alignment.** kworb weekly date = Thursday week-end. Polymarket `week_end_date` is a Friday for 103 of 122 winners, Saturday for 14, Thursday for 5 - do not join on it directly. Use "last Thursday strictly before close date" (validated 118/118).
3. **Track id instability.** Same song, several ids over time (album/single/re-release). Join on normalised artist+title with track id as a secondary key; the weekly truth had 28/156 id mismatches with identical streams.
4. **Track-page weekly tables have holes before 2026-03-05** for some songs. Absence of a row is not "off the chart".
5. **Derived values only exist for songs on the capture's chart.** `7Day+` equals the full `7Day` for a song with no chart presence 7 days earlier (e.g. Harry Styles - Aperture on 2026-01-23: Streams = 7Day = 7Day+ = 4,114,986); `Streams+` is blank for new/re-entries. `7Day` counts charted days only.
6. **Titles change between captures** (`Stateside + Zara Larsson` vs `... (w/ Zara Larsson )`), and some archived pages have mojibake in accented names. Normalise before matching.
7. **"Other" outcomes.** 4 of 122 resolved Spotify markets were "Other"; the model needs an explicit "unlisted song wins" probability. Exclude the zero-volume Global "March 6" 2026 event.
8. **Holiday regime.** As of 2026-11-29 Christmas catalogue songs hold US daily #1-#5 and Global daily #1-#4; the same happened in the week of 2025-12-25 (Last Christmas Global #1). Momentum features fitted on non-holiday weeks will misfire.
9. Wayback throttles: connection refusals at 3 s spacing. Cache everything, de-duplicate captures by CDX `digest` before downloading.

## 6. Files

- Scripts: `strategy/scripts/probe07_kworb_parse.py`, `probe07_kworb_track.py`, `probe07_cdx.py`, `probe07_wayback_fetch.py`, `probe07_validate_weekly.py`, `probe07_recent_daily.py`, `probe07_weekly_truth.py`, `probe07_checks.py`
- Data in `strategy/data_ext/probe_spotify/`: `kworb_*.html` (live samples), `tracks/` (81 track pages), `wb/global_weekly/` (58), `wb/us_weekly/` (58), `wb/us_daily/` (12), `cdx_*.csv`, `sp_public_v0.json`, `weekly_truth_probe.csv`, `validate_weekly_vs_polymarket.csv`, `parsed_tracks_daily_long.csv`, `parsed_tracks_weekly_long.csv`
