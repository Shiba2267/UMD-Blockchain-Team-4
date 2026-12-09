# 06 - liveFetcher audit

Audit date: 2026-11-30 (local) / 2026-12-01 04:48 UTC for the live rerun.
Scope: `liveFetcher/` (notes, requirements.txt, `charts/` code, tests, `charts/output/`).
Scripts: `strategy/scripts/06_livefetcher_snapshots.py`, `strategy/scripts/06_livefetcher_xcheck.py`.
Live rerun copy (code + fresh output): `strategy/data_ext/livefetch_test/charts/`. The original `liveFetcher/charts/output/` was not touched (`git status` shows only `?? strategy/`).

## 1. Bottom line

- liveFetcher is a working **snapshot collector with no history**. The repo holds exactly one snapshot per chart (2026-11-15 18:28-18:30 UTC); every `*_history.csv` contains a single `fetched_at`. It cannot feed a backtest today. Its value is entirely forward-looking, and only once it is scheduled.
- Rerun today: **6 of 7 "working" platforms still work** (Spotify-via-kworb, Apple Music, Deezer, Tencent, Melon, JioSaavn). **YouTube Music now fails with HTTP 403** on `charts.youtube.com/youtubei/v1/browse`. KKBOX and TikTok are unavailable for setup reasons (no keys, Playwright not installed), exactly as on 11-15.
- Of 17 charts collected, **only 3 are directly relevant to the Polymarket markets**: `spotify/global_daily`, `spotify/global_weekly` (both scraped from kworb.net, not Spotify) and `appleMusic/us_top_songs`. The other 14 (Deezer, Melon, Tencent, JioSaavn, YouTube global) are regional or low-overlap and are unlikely to move a Spotify Global/US or Hot 100 winner probability.
- **Not collected at all**: Spotify US daily/weekly, Billboard Hot 100 and its component inputs (radio airplay, digital sales, streaming songs), Shazam, working TikTok, Apple Music global, iTunes sales. These are the inputs that matter most for 2 of the 3 market families.
- No scheduler exists: no `.github/` directory, no workflow file. The `notes` file only says "github actions prob best" and suggests polling every 30 minutes.
- I could not test any replacement source. My probe script (kworb US pages, Shazam, Billboard, Apple feeds, a YouTube 403 diagnosis) was blocked by the session's permission system, so every "possible source" below is **untested**.

## 2. Inventory

| Item | Finding |
|---|---|
| `liveFetcher/notes` | 3 lines: needs something to keep it running (poll every 30 min); GitHub Actions "prob best". |
| `liveFetcher/requirements.txt` | `requests`, `beautifulsoup4`, `playwright` - all unpinned. |
| `charts/common.py` | HTTP with retries, `make_row`, `save` (latest.json + append-on-change history.csv), logging. `OUTPUT_DIR = Path(__file__).parent / "output"` - hard-wired, no env/CLI override. |
| `charts/run_all.py` | Runs 15 platform modules in order; `--only`, `--every N --hours H` loop mode. |
| `charts/platforms/` | 15 modules: 7 keyless fetchers, 2 needing setup, 6 stubs. |
| `charts/tests/test_offline.py` | Script (not pytest) with fake responses. All checks pass, but see 6.9. |
| `charts/output/` | 17 charts x (`_latest.json` + `_history.csv`) + `charts.log`. One snapshot. |
| git | Single commit `52fe8ad` (2026-11-15 13:36 -0500). 74 tracked files, including 35 output files and **17 `__pycache__/*.pyc` files** (no `.gitignore`). |

## 3. Platform-by-platform

Status "today" is from the single rerun at 2026-12-01 04:47-04:48 UTC from a residential Windows machine.

| Platform | Module | 11-15 | Today | Charts and rows per snapshot | Metric | Native update cadence (not verified from data) | Relevance to markets |
|---|---|---|---|---|---|---|---|
| Spotify | spotifyLiveFetch | OK (after bs4 install) | OK | `global_daily` 200, `global_weekly` 200 | streams (200/200) | daily; weekly | **High** - but global only, and via kworb |
| Apple Music | appleMusicLiveFetch | OK | OK | `us_top_songs` 100 | none (rank only) | roughly daily | **High** for Spotify US / Hot 100 |
| YouTube Music | youtubeMusicLiveFetch | OK | **ERROR 403** | `global_tracks_weekly` 100, `global_videos_daily` 100, `global_artists_weekly` 100 | views | daily / weekly | Low-medium (global chart dominated by Indian music) |
| Deezer | deezerLiveFetch | OK | OK | `top_worldwide` 100, `top_tracks` 100 | "popularity" score, not streams | unknown | Low |
| Tencent QQ | tencentLiveFetch | OK | OK | `hot_songs` 50, `new_songs` 50, `rising` 50 | none | unknown | None |
| Melon | melonLiveFetch | OK (after bs4) | OK | `top100_realtime` 100, `daily` 100, `weekly` 100 | none | hourly / daily / weekly | Very low (K-pop releases only) |
| JioSaavn | jiosaavnLiveFetch | OK | OK | first 3 charts returned by the API: 47, 44-47, 28-29 rows | plays | unknown | None |
| KKBOX | kkboxLiveFetch | UNAVAILABLE | UNAVAILABLE | needs `KKBOX_CLIENT_ID` / `KKBOX_CLIENT_SECRET` | none | - | None |
| TikTok | tiktokLiveFetch | UNAVAILABLE | UNAVAILABLE | needs Playwright + Chromium; never run successfully in this repo | none for songs; posts for hashtags | - | Potentially high, unproven |
| Amazon Music, TIDAL, Instagram, iHeartRadio, Anghami, LINE MUSIC | 6 stubs | UNAVAILABLE | not run | `fetch()` only raises `PlatformUnavailable` | - | - | - |

### Why the stubs are stubs (as stated in each module)
- **Amazon Music**: official API is invite-only; web charts use session-token internal requests; ToS forbids scraping.
- **TIDAL**: official API has no charts endpoint; charts are editorial playlists needing a logged-in user.
- **Instagram**: no chart exists; trending audio is in-app and personalised.
- **iHeartRadio**: no live song chart published.
- **Anghami**: chart API needs a partner key.
- **LINE MUSIC**: rankings only inside the logged-in app.

None of the six would matter for these markets even if they worked, with the partial exception of iHeartRadio as a radio-airplay proxy.

### Platform-specific observations (all from the two snapshots)

**Spotify (kworb)**
- The data is scraped from `kworb.net/spotify/country/global_{daily,weekly}.html`, a third-party fan mirror. The official route needs a bearer token that expires in about an hour, so it is unusable on a schedule.
- `REGION = "global"` is a module constant. Spotify US is not fetched. The code comment says `us` is a valid value; I could not confirm the kworb US page works (probe blocked).
- **No chart date is stored.** A row carries only `fetched_at`. Nothing records which chart day the 200 rows represent. The 11-15 snapshot cannot be dated from repo data: `spotify_daily.csv` ends 2026-11-07, and the stream counts differ (snapshot #1 4,953,565 vs CSV 11-07 #1 5,075,633).
- Track IDs are recoverable: `url` is a relative kworb path (`../track/<22-char id>.html`), and the ID extracted for 200/200 rows in both snapshots. Of the 11-15 snapshot IDs, 193/200 appear somewhere in `spotify_daily.csv` and 171/200 on its last day.
- Titles are polluted: kworb appends featured artists to the title, e.g. `BbY WOW (w/ Judeline , rusowsky )`. 47/200 titles carry `(w/ ...)`. Raw title equals the CSV title for only 76% of ID-matched rows; 100% match after normalisation. **Join on track ID, never on title.**
- Sanity: ranks 1..200 contiguous, no duplicates, no blank titles/artists in either snapshot.

**Apple Music US**
- Official RSS feed (`rss.marketingtools.apple.com/api/v2/us/music/most-played/100/songs.json`). Rank, title, artist, URL only. URL contains the Apple song ID (`?i=...`).
- `COUNTRIES = ["us"]`. The feed's own `updated` timestamp is discarded, so the chart's as-of time is unknown.
- Featured artists are inside `artists` with `&` and `,` (`KAROL G, Judeline & rusowsky`) - a different convention from kworb.

**YouTube Music**
- 403 today on the unauthenticated `browse` POST. Cause not diagnosed (probe blocked). Could be a required header/key change or IP reputation. Either way the module is currently dead.
- `global_videos_daily` and `global_artists_weekly` have `url` null for 100/100 rows (the `encryptedVideoId` field is absent for those chart types), so the videos chart has **no stable ID**. `global_tracks_weekly` has 100/100 URLs.
- The 11-15 daily-videos snapshot has zero exact view-count matches against `youtube_daily.csv` for 11-10..11-13, so it represents a later chart day than the CSV covers; again the chart date is not stored.
- `COUNTRY = "global"`. The global top is dominated by Indian and other non-US content (11-15 #1 was a Satinder Sartaaj track). A `us` chart would be more relevant; not collected.

**Deezer**: `top_tracks` (`chart/0/tracks`) is tailored to the caller's IP country per the module docstring. From a GitHub runner this will reflect whatever datacentre region the job lands in, so the series would be inconsistent. `metric` is a popularity score.

**Tencent**: requests 100 rows, receives 50. Charts are distinct (hot vs new share 4-5 songs).

**Melon**: realtime and daily share 97-100 of 100 songs; three charts are near-duplicates in content. Realtime changes hourly, so it will generate the most history rows.

**JioSaavn**: charts are chosen as "the first 3 the API lists". If the API reorders, the chart keys and therefore file names change and history fragments. Row counts already drifted between snapshots (47 -> 44, 28 -> 29).

**TikTok**: untested. Requires a headless Chromium; the module itself anticipates captchas ("set HEADLESS = False ... solve it once"), which cannot be done on a CI runner. Song rows carry no metric and the region is whatever the Creative Center defaults to.

## 4. Snapshot schema and modelling fitness

One row format for every chart:

`fetched_at, rank, title, artists, metric_name, metric, url`

| Need for modelling | Present? | Comment |
|---|---|---|
| Collection timestamp | Yes | `fetched_at`, UTC ISO-8601 with offset. Good. |
| **Chart date / period the data refers to** | **No** | The most serious schema gap. A daily chart fetched at 04:00 UTC and at 20:00 UTC may be different chart days; a weekly chart has no week label. Any lead-lag work needs this. |
| Stable song ID | Partial | Only embedded in `url`, with a different format per platform; null for YouTube videos/artists. No ISRC anywhere. |
| Platform / chart / region / period columns | No | Encoded only in directory and file name. |
| Stream or play counts | Partial | Spotify (streams), YouTube (views), JioSaavn (plays). Apple, Melon, Tencent, KKBOX, TikTok songs are rank only. Deezer is a popularity score. |
| Artist list | Lossy | Joined with `", "`. `Tyler, The Creator` splits into two artists on re-parse (verified). Conventions differ per platform. |
| Previous rank, peak, days on chart | No | kworb exposes these columns; they are dropped. |
| Heartbeat (proof the collector ran) | No | History is appended only when rows changed. For rank-only charts, "no new rows" is indistinguishable from "collector was down" except through `charts.log`. |

Cross-platform entity resolution is not solved. Using a normalised title + first-artist key:
- Apple US top 100 found in Spotify global daily 200: 22 (11-15), 31 (12-01).
- Apple US top 10 inside Spotify global daily top 10: 2 (11-15), 4 (12-01).
- YouTube global weekly top 100 found in Spotify global weekly 200: 27; top-10 overlap: 1.
- Deezer worldwide 100 found in Spotify 200: 22, 17.

These are loose name matches, so treat them as lower bounds on true overlap. They still show that YouTube global and Deezer are poor proxies for the Spotify global top.

Snapshot-to-snapshot change over 15 days (11-15 to 12-01): Spotify global daily kept 1 of its top 10 (Christmas catalogue took over: Mariah Carey #1 at 6,194,484, Wham! #2 at 6,027,750 - a 2.8% gap); Spotify weekly kept 6 of 10; Apple US kept 4 of 10. Two snapshots cannot say anything about lead or lag.

## 5. Which charts plausibly lead the outcomes

**None of this is testable with the data in the repo.** There are two snapshots 15 days apart. The table is a prior from how the charts are constructed, to be tested once history exists.

| Candidate | Market it could inform | Mechanism | Collected now? | Prior |
|---|---|---|---|---|
| Spotify Global **daily** (kworb) | Spotify Global weekly #1/#2 | The weekly total is the sum of 7 daily totals. Not a lead indicator but the outcome accruing in real time. By day 5-6 the winner is usually arithmetically determined. | Yes (global) | Strongest input; the edge is speed and arithmetic versus the market price |
| Spotify **US** daily | Spotify US weekly; Hot 100 streaming component | Same accrual logic for the US chart | **No** (`REGION="global"`). `spotify_daily.csv` has `us_rank`/`us_streams` columns but only for some rows | Critical gap |
| Apple Music US top songs | Hot 100; Spotify US | Second-largest US on-demand platform; skews country/hip-hop relative to Spotify. Indicates whether a Spotify lead is broad. Rank only, so it cannot be converted to units | Yes | Useful as a breadth/confirmation signal for Hot 100, weak alone |
| Shazam US / global | Next-week streaming for new or breaking songs | Discovery (people identifying a song) precedes saves and streams | **No module exists** | Plausible lead of days to weeks for breakouts; irrelevant for established hits and Christmas catalogue |
| TikTok trending songs | Breakout songs | Viral use precedes streaming growth | Module exists, never run successfully | Plausible but noisy; hard to collect reliably |
| YouTube US daily / weekly | Hot 100 (YouTube streams count toward it) | Component input | Global only, and broken today | Minor component; global chart is the wrong region |
| Radio airplay (Mediabase/Luminate) | Hot 100 | Large, slow-moving component that favours incumbents over streaming-heavy debuts | **No** | Critical for Hot 100 #1 in close weeks |
| Digital sales (iTunes chart as proxy) | Hot 100 | Fan-driven sales pushes decide close #1 races | **No** | Important in close weeks |
| Deezer, Melon, Tencent, JioSaavn, KKBOX | - | Regional | Yes | Drop from modelling; keep collecting only if free |

Timing facts the modeller must pin down before using any of these (not verifiable from this folder): the exact tracking window and publication time of each target chart, and the as-of time of each collected chart.

## 6. Code-quality issues that would break or degrade scheduled collection

Ordered by impact.

1. **No persistence design for CI.** `save()` decides "changed" by reading `output/<platform>/<chart>_latest.json` from local disk. A GitHub runner starts from a fresh checkout, so output must be committed back every run (or stored elsewhere), otherwise every run looks "changed" and history is lost. No workflow exists.
2. **Exit code is always 0.** `run_platform` catches everything and `run_all.py` never returns non-zero, so a workflow would show green while every platform errors. The 403 on YouTube today would go unnoticed. Zero-row results are reported as status `OK` ("0 rows (format may have changed)").
3. **No chart date in the output** (section 4). Must be fixed before collection starts; it cannot be backfilled.
4. **Datacentre IP risk.** Tencent's docstring says its newer endpoint rejects datacentre requests; Deezer's chart is geo-tailored; YouTube already returns 403 from a residential IP; kworb and Melon are HTML scrapes that may block or throttle cloud ranges. None was tested from a runner.
5. **Single point of failure on kworb.net** for the only directly outcome-relevant series. Parsing depends on exact header names `Pos`, `Artist and Title`, `Streams`; a rename raises `KeyError` and the platform errors. A layout change with no `<table>` raises `AttributeError`. These fail loudly in the log but see item 2.
6. **`to_int` silently corrupts abbreviated numbers.** Verified: `to_int("1.2M")` returns `1`, `to_int("3.9")` returns `3`, `to_int("1 234")` returns `None`. If a site switches number format, metrics become wrong rather than missing.
7. **Change detection includes metrics**, so any chart with a metric appends a full snapshot each time counts move (fine), while rank-only charts append nothing when unchanged (no heartbeat).
8. **Log timestamps are naive local time** while `fetched_at` is UTC. Verified on the committed run: log `13:28:01` vs `fetched_at` `18:28:01+00:00`. On a UTC runner they would coincide, producing a mixed-timezone log file if the existing log is kept.
9. **Offline test crashes on a default Windows console.** Run as documented, `tests/test_offline.py` dies with `UnicodeEncodeError` (cp1252) at the Tencent check when printing a Chinese title. With `PYTHONIOENCODING=utf-8` all checks pass. It is a plain script, not a pytest suite, and it monkey-patches module globals.
10. **Unpinned dependencies; Playwright in `requirements.txt`.** Installing requirements pulls Playwright (without the browser) for every run. The committed run itself failed for Spotify and Melon with `ModuleNotFoundError: bs4` and had to be rerun 2.5 minutes later, which is why the snapshot has two timestamps.
11. **`--every/--hours` loop mode is unsuitable for CI** (job time limits, no persistence until the end). Use single-run mode under cron.
12. **Configuration is hard-coded** in module constants (`REGION`, `COUNTRIES`, `COUNTRY`, `OUTPUT_DIR`). Adding Spotify US means editing code; there is no way to redirect output without copying the package (which is what I did).
13. **Source switching changes the row format.** With `SPOTIFY_CHARTS_TOKEN` set, Spotify rows come from the official API with clean titles and `open.spotify.com` URLs; without it, from kworb with `(w/ ...)` titles and relative URLs. Mixing the two in one history file breaks joins and creates spurious "changes".
14. **JioSaavn chart identity is positional** (first 3 charts), so file names can change between runs.
15. **Repo hygiene**: 17 `.pyc` files committed; no `.gitignore`; `charts.log` committed with a contributor's local paths. Committing output every 30 minutes will grow the repo and cause merge conflicts with human commits unless output goes to a dedicated branch.
16. Requires Python 3.9+ (`str.removesuffix`). Not a problem on current runners.

Things that are fine: retry/backoff on 429/5xx with `Retry-After`; atomic `latest.json` replace; history written before latest so a failed write is retried; one platform failing does not stop the others; a single BOM in appended history files (verified: 1 BOM after 2 appends).

## 7. Scheduling plan (recommendation)

Volume per run today is small: 1,270 rows across the 14 charts that worked today, about 0.5 MB of files (JSON + CSV + log).

1. **Before first scheduled run**: add `chart_date` (parse kworb's page date, Apple's `feed.updated`, YouTube's chart end date), add explicit `platform, chart, region, period, track_id` columns, write a per-run heartbeat row (run timestamp, platform, status, row count), return a non-zero exit code when a market-relevant platform fails, and pin dependencies without Playwright.
2. **Add the missing market-relevant charts**: Spotify US daily and weekly, Apple Music global, YouTube US, plus new modules for Shazam, Hot 100 and its component charts, and an airplay source. Each needs a feasibility test first.
3. **Cadence**: every 30 minutes is unnecessary for charts that update once a day. A sensible split is hourly for Spotify/Apple (to capture the publish time accurately and survive missed runs) and every 6 hours for the rest. GitHub's scheduled workflows are best-effort: start times are commonly delayed and runs can be skipped under load, and scheduled workflows are disabled after long repository inactivity. So `fetched_at` must not be used as a proxy for publish time. (General platform behaviour, not tested here.)
4. **Storage**: commit output to a dedicated data branch, or upload to object storage, rather than to `main`.
5. **Fallback**: run the same job on a second host (the notes mention a Mac mini / Raspberry Pi) because of the datacentre-IP risk in 6.4.
6. **History cannot be recreated by this tool.** For the backtest, historical Spotify data must come from `YoutubeSpotify-data/` and any archives (kworb keeps historical pages; the Wayback Machine may hold Apple/Shazam/Billboard pages). Not tested here.

## 8. What could not be verified

- Whether the kworb US pages, Shazam, Billboard, iTunes or airplay sources are fetchable: probe script blocked by the permission system; nothing was requested.
- The cause of the YouTube 403, and whether it is permanent.
- TikTok and KKBOX modules against the live services (no Playwright/Chromium, no keys). Their parsers pass the offline test only.
- Behaviour of any fetcher from a GitHub-hosted runner IP.
- The chart date of either snapshot, and the native publish time of every chart.
- Any lead-lag relationship. Two snapshots 15 days apart support none.
