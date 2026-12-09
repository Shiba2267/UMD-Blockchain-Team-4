# 10 - Gap probe: other leading indicators and event data

Run date: 2026-11-30 / 2026-12-01 (local). Every number below came from scripts in `strategy/scripts/p10_*.py`; samples are in `strategy/data_ext/probe_leading/`. Nothing outside `strategy/` was modified.

## 1. Bottom line

1. **The most valuable missing signals are not "more popularity feeds"; they are (a) the holiday-season regime, (b) the release calendar, and (c) the non-Spotify components of the Billboard Hot 100 (Apple Music rank, radio audience, sales).**
2. **Holiday weeks were the most mispriced weeks in the repo, and the 2026 holiday season has already started.** In Dec 2025 the market priced "All I Want for Christmas Is You" at 0.86 (5 days before close) for the week ending 12-12 and at 0.655 for 12-18; it lost both to "The Fate of Ophelia". For the week ending 12-26, "Last Christmas" won while priced at 0.285 one day before close. Our Spotify file ends 2026-11-07, so we are blind going into the same regime now.
3. **Apple Music daily Top 100 (USA and Global) is recoverable for about 370 of the last 426 days from the Wayback Machine**, with all 100 tracks in machine-readable JSON-LD. I fetched 39 of 39 weekly samples successfully. This is the best new history source found.
4. **Wikipedia pageviews are trivially available but do not lead Spotify day to day** (t = 0.40). Streams lead pageviews, not the reverse. Low priority.
5. **TikTok, Last.fm, Google Trends and Spotify editorial playlists have no usable free history.** Collect forward only, or drop.
6. **A data-quality trap surfaced while testing:** `spotify_daily.csv` has missing days for actual contenders inside contested weeks, which flips the reconstructed weekly #1 in 2 of 45 Polymarket weeks.

## 2. What was tested and how

| Script | Purpose |
|---|---|
| `p10_cdx.py` + `p10_cdx_urls.txt` | Wayback CDX day-counts (status 200, 2025-10-01..2026-11-30) per candidate URL -> `cdx_availability.json` |
| `p10_fetch.py`, `p10_parse.py`, `p10_misc.py` | Download one archived snapshot per source and confirm the chart data is really in the HTML |
| `p10_live.py` | Hit each live API/endpoint once |
| `p10_weekly_snaps.py` | One Apple Music Top 100 USA + one kworb radio snapshot per Billboard tracking week (39 weeks) |
| `p10_apple_radio_test.py` | Those snapshots vs Billboard / Spotify US winners |
| `p10_wiki_pv.py`, `p10_wiki_test.py` | Wikipedia pageviews for 125 contender songs and 64 artists; lead-lag tests |
| `p10_local.py`, `p10_check.py`, `p10_holiday_px.py` | Seasonality, release timing, and Dec 2025 Polymarket prices, from repo data only |

## 3. Availability matrix (verified)

"Days" = distinct days with an archived HTTP-200 copy between 2025-10-01 and 2026-11-30 (426 days possible).

| Source | URL probed | Wayback days | Content check | Live endpoint |
|---|---|---|---|---|
| Apple Music Top 100: USA | `music.apple.com/us/playlist/top-100-usa/pl.606afcbb70264d2eb2b51d8dbcfa6a12` | **369** | 100 tracks in `application/ld+json`; 39/39 weekly fetches parsed | Apple RSS `rss.applemarketingtools.com/api/v2/us/music/most-played/100/songs.json` returns 200 (no archive: 0 days) |
| Apple Music Top 100: Global | `.../top-100-global/pl.d25f5d1181894928af76c85c967f8f31` | **370** | 100 tracks (2025-12-20 sample: AIWFCIY #1) | same RSS family |
| kworb Apple Music US | `kworb.net/charts/apple_s/us.html` | 77 (wildcard `apple_s/*`: 357 across countries) | 200 ranked rows, rank only | 200 |
| kworb worldwide Apple chart | `kworb.net/apple_songs/` | 13 | 200 rows with points + US/UK/JP/DE ranks | - |
| kworb radio (Billboard Radio Songs estimates) | `kworb.net/radio/` | **160** | ~115-130 rows: daily audience (millions), formats, plus iTunes / Spotify / Apple Music / Shazam rank columns | 200 |
| Billboard Hot 100 | `billboard.com/charts/hot-100/` | 333 | - | **dated pages live: `/charts/hot-100/2026-03-14/` returned 200** with titles |
| Billboard Radio Songs / Streaming Songs | `/charts/radio-songs/`, `/charts/streaming-songs/` | 58 / 53 | - | dated pages returned 200 (2.0 MB each); parser not built |
| Billboard Digital Song Sales / Global 200 | | 57 / 156 | not parsed | not tested |
| kworb monthly listeners | `kworb.net/spotify/listeners.html` | **285** | 2,500 artists: listeners, daily change, peak | 200 |
| kworb Spotify US daily | `kworb.net/spotify/country/us_daily.html` | 103 | sample fetch failed (Wayback throttle); not content-verified | - |
| kworb Spotify Global daily | `.../global_daily.html` | 197 | (source the team already used) | - |
| kworb iTunes US | `kworb.net/charts/itunes/us.html` | 62 (wildcard `itunes/*`: 367 across countries) | not parsed | iTunes RSS 200 (92 entries) |
| kworb `/pop/` (iTunes US bars) | `kworb.net/pop/` | 165 | **stale: shows 2022 songs in both the archive and live. Useless.** | 200 but stale |
| kworb YouTube US weekly | `kworb.net/youtube/insights/us.html` | 55 | 100 rows with US weekly YouTube streams | - |
| Genius top chart | `genius.com` homepage | **426** | top-20 chart with pageview counts in HTML | `genius.com/api/songs/chart` 200 |
| Shazam Top 200 | `shazam.com/charts/top-200/united-states` / `world` | 80 / 39 | 3.7 MB page; contender titles present, extraction not built | **CSV download live: `/services/charts/csv/top-200/world` 200** (rank, artist, title; no archive) |
| Last.fm | `last.fm/charts` | 386 | top ~20 by rank only, listener column empty | API needs a key (error 6 without); track page returns a 3 KB shell to scripts |
| Melon | `melon.com/chart/index.htm` | 390 | 100 rows | Korea only |
| Deezer | playlist `3155776842` | 7 | - | `api.deezer.com/chart` 200, current only |
| Today's Top Hits / New Music Friday | `open.spotify.com/playlist/...` | 298 / 295 | **3 KB JavaScript shell, no tracks. Useless.** | embed page `open.spotify.com/embed/playlist/<id>` returns 50 tracks live; embed archived only 64 days |
| TikTok Creative Center | `ads.tiktok.com/.../popular/music/pc/en` | 35 (none after 2026-05) | only 3 sounds per snapshot | API: `{"code":40101,"msg":"no permission"}` |
| Tokboard | `tokboard.com` | 0 | - | DNS does not resolve |
| Billboard TikTok Top 50 | | CDX failed | - | 404 |
| Google Trends | | - | - | 429 on first direct request |
| Wikipedia pageviews | Wikimedia REST | n/a (full history via API) | 398 daily points for "Choosin' Texas" | 200, but 429s after a burst; needs ~1 request per 1.6 s |
| Wikipedia album list | `List of 2026 albums (July-December)` | 62 (parent page) | 1,039 table rows; revision history available from 2026-10-19 (page was split then) | 200 |
| MusicBrainz | `/ws/2/recording?query=...` | n/a | "Janice STFU" -> first-release-date 2026-05-15 | 200 (one 503 on a browse query) |
| iTunes Search API | `itunes.apple.com/search?term=...&entity=song` | n/a | "Janice STFU" -> releaseDate 2026-05-15, album ICEMAN | 200, no key |
| HITS Daily Double | `hitsdailydouble.com` | 334 | not parsed | 200 |
| YouTube Charts | `charts.youtube.com/.../us/weekly` | 69 (none after 2026-08) | JS shell | - |

Not verified: Billboard radio/streaming page parsing, Shazam and HITS Daily Double content extraction, kworb US daily content, Google Trends via a throttled client, Last.fm with a free API key.

## 4. Empirical findings

### 4.1 Holiday seasonality (from `spotify_daily.csv`, Dec 2025)

Daily picture, Spotify Global:

| Milestone (2025 season) | Date |
|---|---|
| First holiday song in daily top 50 | 2025-11-02 |
| First in daily top 10 | 2025-11-22 |
| First daily #1 (AIWFCIY) | 2025-11-30 |
| Last daily #1 | 2025-12-25 |
| Last day in top 50 | 2025-12-28 |

- Peak on 2025-12-24: all 10 of the top 10 were holiday songs and they took 95% of top-50 streams. "Last Christmas" did 24.49M and AIWFCIY 23.34M that day, 3.9x the best non-holiday song.
- The curve is not smooth. AIWFCIY ran 3.67M (11-26) -> 5.79M (12-01) -> 7.66M (12-06) -> 5.62M (12-11) -> 8.26M (12-21) -> 23.3M (12-24) -> 4.95M (12-26). Weekend peaks and a Dec 24-25 spike dominate.
- The collapse is immediate: by 12-30 the best holiday song ranked 148.

Weekly (Fri-Thu) outcome and what the market thought:

| Polymarket week end | Winner | Runner-up gap in our data | Market price of the eventual loser/winner |
|---|---|---|---|
| 2025-12-05 | The Fate of Ophelia | 15.1% | TFOO 0.93 at T-5d (fair) |
| 2025-12-12 | The Fate of Ophelia | unknown (TFOO missing 4 days in our file) | **AIWFCIY 0.86 at T-5d, lost** |
| 2025-12-18 | The Fate of Ophelia | 3.5% over Last Christmas (44.54M) and AIWFCIY (44.51M) | **AIWFCIY 0.655 at T-5d, lost**; TFOO 0.34 |
| 2025-12-26 | Last Christmas | 2.8% (87.63M vs 85.25M) | **Last Christmas 0.285 at T-1d, won**; AIWFCIY 0.70 |
| 2026-01-01 | The Fate of Ophelia | 29.5% | TFOO 0.96 at T-5d (fair) |

The 12-26 event traded 122k-129k shares per leading market, several times the other weeks. Spotify US: "Rockin' Around the Christmas Tree" won both US weeks that had markets (12-18, 12-25) at 0.92-0.94, so the US market was not confused. Billboard had no markets in Dec 2025, so there is no Billboard holiday history at all.

2026 versus 2025 at the same date (last day in our file):

| | 2025-11-07 | 2026-11-07 |
|---|---|---|
| Best holiday song | AIWFCIY, 1.71M, rank 78 | Last Christmas, 2.33M, rank 20 |
| Best non-holiday song | The Fate of Ophelia, 7.95M | BbY WOW, 5.08M |
| Ratio | 0.21 | 0.46 |

Holiday streams are about 36% higher and the incumbent is about 36% lower than a year ago, so the holiday takeover of the weekly #1 could come earlier in 2026. I could not check where things stand today because the file stops on 2026-11-07.

Caveat: holiday titles collide across artists. "Last Christmas" is both Wham! (87.63M in the week ending 12-25) and Ariana Grande (about 1.3M a day); AIWFCIY is both Mariah Carey (85.25M) and Michael Buble. Summing by title gives a wrong 96.5M for "Last Christmas". Always aggregate by `track_id`. The true margin that week was 2.8%.

### 4.2 Release timing (Spotify Global)

- 54 complete Fri-Thu weeks reconstructed; the #1 changed in 24.
- Of those 24 changes, **5 were a brand-new release** (American Girls, hate that i made you love me, stupid song, Patient Zero, Housewife), 1 was 2-14 days old, and 18 were older songs. Most changes are an incumbent decaying under an older rival, or a holiday/catalogue surge (Billie Jean, Beauty and a Beat).
- Releases cluster on Fridays: 65 of 86 first appearances in the daily top 10 were on a Friday (169 of 233 for the top 50).
- **A Friday day-1 #1 debut wins the week only half the time: 5 of 10.** The losers were Aperture (2nd), drop dead (2nd), petal (2nd), I Knew It, I Knew You (5th), Make Them Cry (10th). No Friday debut at day-1 rank 2-5 won (0 of 19).
- Debuts decay fast: for 50 Friday top-10 debuts, week total / day-1 streams has a median of 4.33 (10th-90th percentile 2.98-5.41), and day 7 is 51% of day 1. An incumbent #1 holds 6.52x its Friday number (6.19-8.44). So a debut must open about 50% above the incumbent's Friday figure to be an even bet.
- Album drops split the vote: Drake's 2026-05-15 release put 5 tracks in the day-1 top 5 and the best finished 3rd for the week.

### 4.3 Apple Music Top 100 USA and radio vs Billboard Hot 100 (39 weeks)

Snapshot taken on the Monday of each tracking week (31 of 39 exactly; the rest within 2 days), so it is usable before the week closes.

| Rule for picking the Hot 100 #1 | Hit rate |
|---|---|
| Contender with the best Apple Music USA rank | 61.5% (24/39) |
| Last week's winner repeats | 60.5% (23/38) |
| Apple rule, weeks where the winner changed | 53.3% (8/15); persistence is 0% here by construction |
| Apple rule, weeks where the winner repeated | 69.6% (16/23) |
| Contender with the best radio rank | 2.6% (1/39) |

- The winner was always inside the Apple Top 100; median position 2, but as low as 63 (Opalite, a sales-driven week).
- Radio rank alone is useless for picking the winner (winner's median radio position is 14), but radio audience is a Hot 100 input and is slow-moving (median absolute week-over-week change 5.9%), so it belongs in a points model, not a ranking rule.
- Apple rank is a poor guide to Spotify US (43.2% over 37 weeks), as expected.
- Limits: n = 39, one song won 22 of those weeks, the mapping from Polymarket `week_end_date` to the Billboard tracking Thursday is my heuristic (last Thursday at least 4 days earlier), and a few radio snapshots are 6-9 days off target.

### 4.4 Wikipedia pageviews

125 contender song articles and 64 artist articles pulled; 92 songs matched to Spotify days (13,614 song-days).

| Test | Result |
|---|---|
| Daily cross-sectional Spearman (pageviews vs streams) | median 0.41 |
| Next-day stream change on today's pageview change (controlling for today's stream change and weekday) | beta 0.0015, **t = 0.40**, R2 unchanged at 0.304 |
| Reverse: next-day pageview change on today's stream change | beta 0.17, t = 2.57 |
| Weekly: next-week/this-week stream ratio, adding pageview momentum to stream momentum | R2 0.313 -> 0.348, beta 0.095, t = 3.01 (1,375 song-weeks, 75 songs) |
| Pre-release: artist pageviews Mon-Thu before a Friday debut vs day-1 streams | Spearman 0.29, p = 0.077, n = 38 |

Pageviews follow streams at daily frequency. There is a small weekly effect and a weak pre-release effect. 71% of new songs had an article at least a day before first charting (median 10 days), so a pre-release feature is possible, but title resolution is noisy (the "Drake" lookup landed on a 235-views/day page).

### 4.5 Data trap found on the way

Reconstructing the weekly #1 from `spotify_daily.csv` matches the Polymarket winner in 43 of 45 Spotify Global weeks (95.6%). Both misses are missing-day problems, not real disagreements: "The Fate of Ophelia" has no rows for 2025-12-07..12-10, and "Beauty And A Beat" has 5 of 7 days in the week ending 2026-05-07. A weekly sum must require 7 days for every contender, not just the leader.

## 5. Ranking: (value for WHO WINS) x (feasibility of a year of history)

| # | Candidate | Value | History feasibility | Verdict |
|---|---|---|---|---|
| 1 | Holiday regime model (prior-year curves + current daily levels) | Very high in Dec; largest observed mispricings | Have 2025 season in repo; **need Nov 8 2026 onward** | Build now |
| 2 | Release calendar + debut decay model | High in the ~20% of change weeks driven by debuts; avoids overpaying day-1 #1s | iTunes Search / MusicBrainz for past dates (verified); Wikipedia list with revision history for point-in-time | Build now |
| 3 | Apple Music Top 100 USA + Global daily ranks | High for Billboard (53% in change weeks), some for Global | ~370 days in Wayback, verified | Backfill |
| 4 | Billboard component charts (Hot 100, Radio Songs, Streaming Songs dated pages) | High for Billboard: ground truth plus last week's component ranks | Live dated pages returned 200; parser to build | Backfill |
| 5 | kworb radio audience estimates | Medium-high for Billboard as a points input | 160 days, verified; includes cross-platform ranks | Backfill |
| 6 | kworb Spotify US daily | High for Spotify US (repo has US streams for only ~21% of rows) | 103 days; content not verified | Backfill, verify |
| 7 | kworb monthly listeners (artist prior) | Medium, for sizing debuts | 285 days, verified | Backfill |
| 8 | iTunes US sales rank (kworb `charts/itunes/us.html`) | Medium for Billboard sales-driven weeks (e.g. Opalite) | 62 days; thin | Backfill opportunistically, collect forward |
| 9 | Genius top-20 with pageviews | Unknown, probably low-medium | 426 days, verified | Optional |
| 10 | Wikipedia pageviews | Low (tested) | Complete | Optional weekly feature only |
| 11 | Shazam | Unknown | 80 days US, extraction unbuilt; live CSV works | Collect forward |
| 12 | Today's Top Hits adds | Low-medium | None usable | Collect forward via embed page |
| 13 | Google Trends | Unknown | 429; relative units | Skip |
| 14 | Last.fm | Low | Rank-only snapshots; API needs key | Skip |
| 15 | TikTok | Possibly high, but | No history anywhere free | Skip |
| 16 | Melon / Deezer | Low (single-market) | Melon 390 days | Skip, except K-pop release weeks |

## 6. Recipes for the top candidates

**R1. Apple Music daily Top 100 (USA, Global)**
1. CDX list: `https://web.archive.org/cdx/search/cdx?url=music.apple.com/us/playlist/top-100-usa/pl.606afcbb70264d2eb2b51d8dbcfa6a12&output=json&fl=timestamp&filter=statuscode:200&collapse=timestamp:8&from=20251001`
2. Fetch `https://web.archive.org/web/<timestamp>id_/<url>`; read the real capture time from the final redirected URL.
3. Parse `<script type="application/ld+json">` -> `track[]` (position = list order, `name`, `url`; the Apple song ID is the last URL segment).
4. About 700 KB per page, ~740 fetches for both charts. Wayback refused connections after ~10 requests at 2 s spacing; at 5 s spacing 78 fetches completed with 3 retried errors.
5. Store capture timestamp (UTC) with every row and only use a snapshot for decisions after that time. Reference parser: `p10_weekly_snaps.py`.

**R2. Release calendar**
- Past release dates per contender: `https://itunes.apple.com/search?term=<song>+<artist>&entity=song&limit=3` -> `releaseDate`, `collectionName`. Cross-check with MusicBrainz `https://musicbrainz.org/ws/2/recording?query=recording:"<song>" AND artist:<artist>&fmt=json` -> `first-release-date` (1 request/s).
- Forward calendar: MediaWiki `action=parse&page=List of 2026 albums (July–December)&prop=wikitext`; for point-in-time use `prop=revisions` + `rvstart` and fetch that `oldid` (history starts 2026-10-19 on this page; earlier revisions live on the parent page).
- Features: is-release-week, days since release, tracks released by the same artist that day (vote splitting), artist monthly listeners (R5), day-1 streams / incumbent Friday streams against the 4.33 vs 6.52 multipliers.

**R3. Holiday model**
- Extend `spotify_daily.csv` past 2026-11-07 first.
- Per holiday track: 2025 curve of daily streams by day-of-season (`holiday_song_daily_streams_2025.csv`), scaled by the 2026/2025 level ratio observed so far; project the Fri-Thu sum and compare with the incumbent's decayed sum.
- Key every holiday series by `track_id`; several titles exist under two artists.

**R4. Billboard components**
- `https://www.billboard.com/charts/{hot-100,radio-songs,streaming-songs,digital-song-sales}/<YYYY-MM-DD>/` for each chart Saturday; build and verify a row parser (only `h3#title-of-a-story` titles were confirmed).
- kworb radio: CDX on `kworb.net/radio/`, parse the first table (`Aud` = audience in millions, plus iTunes/Spotify/Apple M/Shazam rank columns); the page prints its own data date, use that, not the capture date.
- Fit, do not assume, the weights that turn streams/radio/sales into a Hot 100 rank.

**R5. Monthly listeners**: CDX on `kworb.net/spotify/listeners.html` (285 days), `pandas.read_html` gives 2,500 artists per snapshot.

**R6. Forward collectors to start today** (no history exists): Shazam CSV, Apple RSS most-played, iTunes RSS top songs, Spotify embed playlist pages, Genius chart API, kworb radio/apple/iTunes pages. Add them to `liveFetcher/` on a daily schedule.

## 7. Pitfalls

- Wayback capture time is not chart time. Apple and kworb pages update at different hours; always carry the capture timestamp and the page's own stated date.
- Archived days are uneven (kworb radio has 4-19 days per month). Any feature built from them will be missing in some weeks; do not forward-fill across a release Friday.
- Wikipedia pageview days are UTC; Spotify chart days are not documented in the repo. Do not read a same-day correlation as a lead.
- `open.spotify.com/playlist/...` and `kworb.net/pop/` look well archived (298 and 165 days) but contain nothing usable.
- Contender song-to-external-ID matching is fuzzy (featured-artist strings, "(From ...)" suffixes, a mis-encoded apostrophe in `markets.csv`). Build one ID crosswalk and review it by hand.
- The Billboard results here rest on 39 weeks with one song winning 22. Hit rates are descriptive, not a tested edge.
