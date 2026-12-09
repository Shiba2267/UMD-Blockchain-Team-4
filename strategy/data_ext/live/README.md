# data_ext/live - forward-only collectors (G05, G06, G18)

Written by `strategy/collectors/` (see its README and SCHEDULING.md). **Nothing is scheduled.** The only data here
comes from the test runs on 2026-12-01 between 09:37 and 09:47 UTC (two `--once` passes and one 2.2-minute loop).
All timestamps are UTC. To refresh: `python strategy/collectors/run_collectors.py --once`
(or `--only books|publication|daily`).

All currently open events have title dates after 2026-11-13, so every book row is in the sealed holdout
(`is_holdout = True`). Spread and depth statistics are fine; do not compare model output with these prices.

## books/<UTC date>.parquet  (G06)

One row per Yes token per snapshot. Key: (`ts_utc`, `token_id`). On disk: `2026-12-01.parquet`, 535 rows =
5 snapshots x 107 tokens (6 open events). 62 tokens have a book (all two-sided); 45 return no book: the 39 unnamed
"Song X" placeholder markets and the 6 "Other" markets.

| column | meaning |
|---|---|
| `ts_utc` | snapshot start (local clock, UTC); `request_seconds` = time for all book + midpoint calls |
| `event_id`, `event_title`, `family` (`spotify_global` / `spotify_us` / `billboard_hot100`), `rank` (1/2) | Gamma event, classified by title (report 09 rule) with series slug as fallback |
| `title_date`, `tracking_week_start`, `tracking_week_end` | date in the event title; tracking week by audit convention 2 (Spotify: Fri..Thu ending the last Thursday on/before the title date; Billboard: title Saturday -15 .. -9 days) |
| `is_holdout` | title date after 2026-11-13 |
| `market_id`, `condition_id`, `label`, `is_other`, `is_placeholder`, `token_id` (Yes), `no_token_id` | market identity |
| `accepting_orders`, `active`, `fees_enabled`, `fee_rate`, `gamma_volume_shares` | Gamma flags as of `discovered_at_utc` (discovery is cached up to 15 min) |
| `best_bid`, `best_ask`, `bid_size`, `ask_size`, `spread`, `mid_book` | touch (prices in dollars, sizes in shares) |
| `bid_px_1..5`, `bid_sz_1..5`, `ask_px_1..5`, `ask_sz_1..5` | top 5 levels each side, best first |
| `bid_depth_2c_shares/usd`, `ask_depth_2c_shares/usd` | resting size within 2 cents of the best price on that side (inclusive); usd = sum(price x size) |
| `bid_depth_mid2c_shares`, `ask_depth_mid2c_shares` | resting size within 2 cents of the book mid |
| `bid_depth_total_usd`, `ask_depth_total_shares`, `n_bid_levels`, `n_ask_levels` | whole-book totals |
| `book_ts_utc`, `book_hash`, `tick_size`, `min_order_size`, `neg_risk`, `last_trade_price` | fields returned by the CLOB book |
| `midpoint_api` | `POST /midpoints` value for the same token |
| `book_state` | `two_sided`, `bid_only`, `ask_only`, `empty`, `no_book` |
| `event_sum_mid`, `event_coherent` | sum of `mid_book` over the event's tokens; coherent = 0.90-1.10 (audit convention 3) |
| `quality` | `ok`; `event_incoherent`; `placeholder_quotes` (spread > 0.50); or the `book_state` when not two-sided |
| `source` | `clob.polymarket.com/books+midpoints` |

Raw: `raw/books/books_<ts>.json.gz`, one full-depth copy per UTC hour (levels beyond 5 are otherwise not kept).
Summary script: `scripts/gapfill/G06_book_summary.py` -> `book_summary/<ts>_{songs,events,by_price,by_price_family,by_family_rank}.csv`.

Known holes: no history before 2026-12-01T09:37Z; only 5 snapshots, all taken around 04:40 US Eastern on a Tuesday
(quiet hours). Events not carrying Gamma tag 100 and not in one of the six series would be missed.

## publication_log.csv and publication_first_seen.csv  (G05)

`publication_log.csv`: one row per source per poll (36 rows = 3 polls x 12 sources, 0 errors).

| column | meaning |
|---|---|
| `polled_at_utc` | when the response was received |
| `source` | `kworb_spotify_{global,us}_{daily,weekly}`, `spotify_public_{regional,album,artist}_global_weekly`, `spotify_embed_{top50_global_daily,top50_usa_daily,top_songs_global_weekly,top_songs_usa_weekly}`, `billboard_hot100` |
| `url`, `method`, `http_status` | `HEAD` = kworb page unchanged since the last GET (values carried from state) |
| `last_modified`, `etag` | response headers (kworb only; Spotify and Billboard send none) |
| `source_updated_at_utc` | the source's own stamp: kworb `Last-Modified`; Spotify playlist `last_updated` attribute |
| `chart_date`, `chart_date_quality` | `page_header_date` (kworb, printed on the page), `page_header_date_carried` (HEAD row), `api_date_field` (Spotify public API), `page_week_of` (Billboard), `derived_from_last_updated` (embed playlists: daily = UTC day before the stamp, weekly = last Thursday before the stamp) |
| `top1`, `top1_value` | first row of the chart (and its streams for kworb) |
| `content_hash` | hash of the page (kworb) or of the ordered track list (others) |
| `is_new_chart_date`, `is_new_content`, `first_seen_utc` | change flags against `state/publication_state.json` |
| `error` | exception text when the source failed in that poll |

`publication_first_seen.csv`: one row per (source, chart_date) the first time it is seen, with
`last_poll_before_utc` and `bracket_minutes` (the publication happened inside that interval) and
`first_seen_quality`: `observed_transition` (a previous poll showed the older chart) or
`already_published_at_first_poll` (upper bound only). All 12 rows on disk are of the second kind; no transition has
been observed yet because the collector has not run through a publication time.

Known holes: no polling history; the embed `chart_date` is derived, not printed by Spotify (the four playlists'
ranks did equal the kworb charts of the derived dates at 50 of 50 positions, matching by track id or normalised title, on 2026-12-01; 42-48 of 50 by track id alone); Billboard is polled hourly
outside Mondays/Tuesdays (UTC); the Spotify public endpoint covers the Global weekly chart only (no US, no daily).

## charts/<source>/<UTC fetch date>.parquet  (G18)

One file per source per fetch day; rows of one snapshot share `fetched_at_utc`. Leading columns in every file:
`chart_date`, `chart_date_quality`, `fetched_at_utc`, `source`, `rank`, `title`, `artist`, then source columns and `url`.

| source | rows 2026-12-01 | chart_date (quality) | extra columns |
|---|---|---|---|
| `shazam_us`, `shazam_world` | 200, 200 | 2026-12-01 (`csv_header_date`) | `chart_window` ("performance over the past 7 days") |
| `apple_rss_us` | 100 | 2026-12-01 (`feed_updated_date_et`) | `apple_id`, `release_date`, `genres`, `feed_updated_utc` |
| `itunes_rss_us` | 92 | 2026-12-01 (`feed_updated_date_et`) | `itunes_id`, `album`, `price`, `currency`, `release_date`, `genre`, `feed_updated_utc` |
| `genius_chart` | 50 | 2026-12-01 (`fetch_date_utc`) | `genius_id`, `pageviews_total`, `concurrents`, `hot` |
| `kworb_radio` | 104 | 2026-11-30 (`page_date`) | `is_ranked`, `audience_millions`, `audience_change`, `formats`, `peak_audience`, `itunes_rank`, `spotify_rank`, `apple_music_rank`, `shazam_rank`, `days`, `peak` |
| `kworb_apple_us`, `kworb_itunes_us` | 200, 200 | 2026-12-01 (`last_modified_date_et`) | `rank_change`, `page_time_et`, `last_modified_utc` |
| `kworb_apple_worldwide` | 200 | 2026-11-30 (`page_date`) | `points`, `points_change`, `total_points_millions`, `us_rank`, `uk_rank`, `jp_rank`, `de_rank` |
| `kworb_spotify_{global,us}_daily` | 200, 200 | 2026-11-29 (`page_header_date`) | `track_id`, `streams`, `streams_change`, `streams_7day`, `streams_7day_change`, `total_streams`, `periods_on_chart`, `peak` |
| `kworb_spotify_{global,us}_weekly` | 200, 200 | 2026-11-26 (`page_header_date`) | same without the 7-day columns |
| `spotify_embed_top50_{global,usa}_daily` | 50, 50 | 2026-11-29 (`derived_from_last_updated`) | `track_id`, `track_uri`, `playlist_last_updated_utc` |
| `spotify_embed_top_songs_{global,usa}_weekly` | 50, 50 | 2026-11-26 (`derived_from_last_updated`) | same |
| `spotify_public_weekly` | 50 | 2026-11-26 (`api_date_field`) | `track_id`, `previous_rank`, `entry_status`, `chart_alias` |
| `billboard_hot100` | 100 | 2026-11-28 (`page_week_of`) | `last_week`, `peak`, `weeks` |

Quality notes: `fetch_date_utc` and the `*_et` qualities mean the source prints no chart date and the date was taken
from the fetch time, the feed's `updated` stamp or `Last-Modified`; treat those charts as "state at `fetched_at_utc`".
`kworb_radio` rows with `is_ranked = False` are songs listed below the ranked table (no position). `itunes_rss_us`
returned 92 entries for a limit of 100. Spotify embed ranks have no stream counts. Raw bodies:
`raw/charts/<source>/<fetch time>.<ext>.gz`.

Known holes: one snapshot (2026-12-01); no source here has an archive, so every day not collected is lost. Apple RSS
covers the US storefront only. After the daily sources the collector ran `scripts/gapfill/G02_daily_snapshot.py`
(exit 0 on 2026-12-01); its outputs are documented by G02, not here.

## Other files

- `collector.log` - one line per task run, source and error.
- `state/` - `open_tokens.json` (discovery cache), `publication_state.json` (last seen value per source; deleting it
  resets first-seen detection), `daily_state.json` (what was collected today), `books_raw.json`.
- `raw_probe/` - endpoint probe bodies from 2026-12-01 06:42-06:45 UTC (`scripts/gapfill/G05_G06_G18_probe.py`).
