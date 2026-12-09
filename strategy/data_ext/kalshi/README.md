# Kalshi music-chart markets (G11)

Second price source for the weekly chart markets, with historical bid/ask and a longer sample than Polymarket.
Source: public Kalshi API `https://api.elections.kalshi.com/trade-api/v2` (no key, read only).
Snapshot: lists pulled 2026-12-01 ~14:35 UTC, candles finished 2026-12-01 ~15:00 UTC. All numbers below come from
`logs/g11_e_report.txt` and `tables/` (written by `g11_kalshi_e_candles_build.py`).

## Files

| file | rows | grain |
|---|---|---|
| `events.parquet` | 3,774 | one Kalshi event (46 series with at least one event; 1,905 core, 1,869 adjacent; 3,710 settled, 64 open/unsettled; 50 holdout) |
| `markets.parquet` | 55,123 | one Kalshi market (= one song/outcome in an event), with result, rules text, volume, times |
| `candles.parquet` | 953,660 | one hourly candle per market, for all 18,573 markets with volume > 0 |
| `event_map.csv` | 3,755 | one Kalshi event with a chart-week key, plus the matching Polymarket `event_id` |
| `polymarket_event_weeks.csv` | 208 | the Polymarket side of the join (from `data_ext/pm/event_master.csv`) |
| `mapping_validation.csv` | 352 | Kalshi winner vs independent chart #1/#2 for the mapped week and for week -1 / +1 |
| `tables/g11_*.csv` | - | series summary, volume by year, spread by price level, weeks predating Polymarket, candle/volume reconciliation |
| `raw/lists/<YYYYMMDD>/` | - | raw API pages: `series_all`, `events_<SERIES>`, `markets_hist_<SERIES>`, `markets_live_<SERIES>`, `historical_cutoff` |
| `raw/candles/<SERIES>/<ticker>.json.gz` | 18,573 files | raw candlestick response per market, with endpoint, fetch time and market status at fetch |

### Series pulled

- **core** (same kind of question as Polymarket: which song is #N): `KXTOPSONG` (Hot 100 #1 weekly, includes legacy `TOPSONG-*` tickers),
  `KXHOT100` (2022 predecessor, legacy `HOT100-*`), `KXBILLBOARDRUNNERUPSONG` (Hot 100 #2 weekly), `KXSPOTIFYW` (Spotify Weekly Top Songs USA #1),
  `KXSPOTIFYD` / `KXSPOTIFY2D` (Spotify US daily #1 / #2), `KXSPOTIFYGLOBALD` (Spotify global daily #1), `KXGLOBAL200` (2 events).
- **adjacent** (other music-chart series found by searching the 17,261-series list; pulled for context, no Polymarket equivalent):
  Billboard 200 (`KXTOPALBUM`, `KXBILLBOARDRUNNERUPALBUM`, `KXBBCHARTPOSITIONALBUM`, `KXALBUMDEBUT`), Hot 100 variants (`KXRANKLISTSONGTOP10`,
  `KXBBSINGLE`, `KXBBCHARTPOSITIONSONG`, `KXRANKLISTSONGBBH100`, `KXRANKLISTBB100ARTIST`, `KXDEBUTSONG`, `KXRANKLISTSONGOPHELIA`), Spotify variants
  (`KXSPOTSTREAMSUSA`, `KXSPOTSTREAMGLOBAL`, `KXSPOTIFYXMAS`, `KXSPOTIFYALBUMW`, `KXSPOTIFYARTISTW`, `KXSPOTIFYARTISTD`, `KXSPOTIFYVIRALD`,
  country dailies UK/CA/AU/BR/CR, seven `KXSPOTIFYSONGCITY*W`, `KXRANKLISTSONGSPOTUSA/GLOBAL`, `KXTOPSONGRUNNERUPUSA`, `KXTOPSONGTHIRDUSA`),
  YouTube (`KXYTTOPSONGW`, `KXYTTOPSONGGW`, `KXYTDAILYTOPVIDEO`), `KXSOTW` (2021).
- Kalshi has **no weekly Spotify Global market and no Spotify weekly #2 market**. Tickers that exist in the series list but return 0 events:
  `KXBILLBOARDRUNNERUP`, `KXSPOTIFYD2`, `KXSPOTIFY3D/4D/5D`, `KXCOSTARICAD`, `KXYOUTUBEW`, `KXSPOTIFYGLOBAL2D`, `KXSPOTIFYGLOBALDRUNNERUP`,
  `KXSPOTIFYCHARTRANKGLOBAL2D`, `KXSPOTIFYALBUMD`, `KXSPOTIFYARTIST`, `KXDEBUTSONGRANK`, `KXGOLDENNUM1`, `KXBBCHARTPOSITION`.

## Schema

### events.parquet
`event_ticker`, `series_ticker`, `event_title`, `event_sub_title`, `mutually_exclusive`, `settlement_source`, `event_last_updated`,
`family` (billboard_hot100 / spotify_us / spotify_global / ...), `chart_rank` (1, 2, or null when the question is not "which song is #N"),
`frequency` (weekly / daily / monthly / other), `scope` (core / adjacent),
`n_markets`, `n_markets_traded`, `volume_contracts` (sum of market lifetime volume), `open_time` (min), `close_time` (max), `settle_time` (max), all UTC,
`n_yes`, `winner_ticker`, `winner_label`, `winner_artist`, `status` (settled / open_or_unsettled),
`date_rules`, `date_title`, `date_ticker` (the three places the event date can be read from), `event_date`, `date_source`,
`chart_date`, `stream_date`, `tracking_week_thu`, `tracking_week_fri`, `week_key_convention`, `quality`, `holdout`, `source`.

`quality` values (semicolon-joined): `ok`; `no_listed_winner` (settled, mutually exclusive, every listed market resolved No - Kalshi's
equivalent of Polymarket "Other"); `n_yes=K` (more than one Yes in a mutually exclusive event); `date_sources_disagree`;
`date_not_thursday` / `date_not_saturday`; `legacy_thursday_dated` (four Jun-Jul 2023 `TOPSONG-*` events dated by the tracking-week Thursday);
`variant_question` (`KXTOPSONG-26OCT10B`, an artist head-to-head, excluded from the Polymarket match); `date_unparsed` (yearly events).

### markets.parquet
`ticker`, `event_ticker`, `series_ticker`, `family`, `chart_rank`, `frequency`, `scope`, `label` (song / outcome), `artist`, `market_title`,
`rules_primary`, `rules_secondary`, `custom_strike`, `strike_type`, `floor_strike`, `cap_strike`, `status`, `result` (yes / no / ""), `won` (1 / 0 / NaN),
`expiration_value`, `settlement_value_dollars`, `volume_contracts`, `open_interest_contracts`, `last_price`, `yes_bid_at_pull`, `yes_ask_at_pull`,
`created_time`, `open_time`, `close_time`, `settle_time`, `expected_expiration_time` (UTC), `can_close_early`,
`listing` (hist / live / hist+live: which endpoint listed it), the event's date keys, `holdout`, `source`, `quality`.

### candles.parquet
Key: `ticker` + `end_period_ts` (UTC, end of the hour). Also `event_ticker`, `series_ticker`, `family`, `chart_rank`, `frequency`, `scope`, `label`, `won`,
`event_date`, `chart_date`, `stream_date`, `tracking_week_thu`, `holdout`.
Values in dollars per contract (0-1): `price_open/high/low/close/mean/previous` (trades; null when no trade in the hour),
`yes_bid_open/high/low/close`, `yes_ask_open/high/low/close`, `volume_contracts`, `open_interest_contracts`.
Derived: `two_sided` (bid > 0 and ask < 1 at the bar close), `mid_close`, `spread_close` (both only when two-sided), `after_close` (bar starts at or after market close).
`quality`: `ok` (two-sided quote at the close), `one_sided_quote` (bid 0.00 = no bid, or ask 1.00 = no ask), `empty_book`, `crossed_quote`, `no_quote`.
`source`: `kalshi_api_v2:historical_candlesticks_60m` or `kalshi_api_v2:series_candlesticks_60m`.

**The candle series is sparse.** Kalshi only returns an hour when something happened; the median market has 22 bars and bars cover
about 43% of the hours between a market's first and last bar (median over markets). Forward-fill the last `yes_bid_close` / `yes_ask_close`
per ticker to build an hourly grid, and stop at `close_time`.

### event_map.csv
`event_ticker`, `series_ticker`, `family`, `chart_rank`, `frequency`, `scope`, `event_title`, `event_date`, `chart_date`, `stream_date`,
`tracking_week_fri`, `tracking_week_thu`, `week_key_convention`, `status`, `n_markets`, `n_markets_traded`, `volume_contracts`, `open_time`, `close_time`,
`settle_time`, `winner_label`, `holdout`, `quality`, `source`,
`pm_event_id`, `pm_title`, `pm_title_date` (same question, same week; only for `KXTOPSONG`, `KXHOT100`, `KXBILLBOARDRUNNERUPSONG`, `KXSPOTIFYW`),
`pm_related_weekly_rank1_event_id` (daily Kalshi series only: the Polymarket weekly #1 event of the same family whose Fri-Thu week contains the stream date; a different question),
`pm_first_week_thu`, `match_type`, `predates_polymarket`.

`match_type`: `same_question_same_week` (95 events: 46 `KXTOPSONG`, 22 `KXBILLBOARDRUNNERUPSONG`, 27 `KXSPOTIFYW`; 10 of them holdout),
`daily_within_pm_week` (696), `no_polymarket_event` (258; same question type but Polymarket had no event that week), `no_polymarket_equivalent` (2,706).

## Week key (same convention as Polymarket, audit section 8.2)

- Billboard weekly: the Kalshi event date is the chart Saturday S; `tracking_week_thu` = S - 9 days, `chart_date` = S.
  Four Jun-Jul 2023 events are dated by the tracking Thursday itself; there the key is that Thursday and `chart_date` = +9 days.
- Spotify weekly: `tracking_week_thu` = last Thursday on or before the event date (early-2025 events are dated on the Friday after).
- Daily series: `stream_date` = event date; `tracking_week_thu` = the Thursday ending the Fri-Thu week that contains it.
- The Polymarket key recomputed here agrees with `data_ext/pm/event_master.csv` on all 208 events.
- `holdout` = event date after 2026-11-13 (50 events). The spread table excludes holdout bars; no model-vs-price analysis was run.

Validation of the key (`mapping_validation.csv`, Kalshi winner vs `data_ext/billboard/hot100_weekly.parquet` and the kworb weekly #1 in `audit/tables_00`):

| series | match | mismatch | no listed winner | no truth available |
|---|---|---|---|---|
| KXTOPSONG | 177 | 1 (the `variant_question` event) | 3 | 0 |
| KXBILLBOARDRUNNERUPSONG | 79 | 1 | 1 | 0 |
| KXHOT100 | 11 | 0 | 7 (single-song events whose song lost) | 0 |
| KXSPOTIFYW | 33 | 0 | 1 | 38 (truth table only covers the Polymarket era) |

Shifting the key by one week either way drops Hot 100 #2 to 36/35 matches and Spotify US to 12/14, so the key is not off by a week.

## Coverage

| series | events | settled | event date span | median event volume (contracts) | median event volume (USD, contracts x mean trade price) |
|---|---|---|---|---|---|
| KXTOPSONG | 182 | 181 | 2023-06-10 to 2026-12-12 | 7,760 | 3,147 |
| KXHOT100 | 18 | 18 | 2022-02-12 to 2022-06-11 | 2,313 | 1,173 |
| KXBILLBOARDRUNNERUPSONG | 82 | 81 | 2025-05-24 to 2026-12-12 | 8,544 | 2,444 |
| KXSPOTIFYW | 72 | 72 | 2025-01-31 to 2026-07-02 | 2,031 | 427 |
| KXSPOTIFYD | 592 | 592 | 2024-10-28 to 2026-07-01 | 8,862 | 3,176 |
| KXSPOTIFY2D | 447 | 445 | 2025-03-20 to 2026-07-01 | 2,484 | 713 |
| KXSPOTIFYGLOBALD | 510 | 510 | 2025-01-11 to 2026-07-01 | 861 | 366 |

Full list (46 series) in `tables/g11_series_summary.csv`; by year in `tables/g11_weekly_core_by_year.csv`
(KXTOPSONG median USD per event: 444 in 2023, 2,861 in 2024, 2,973 in 2025, 16,884 in 2026; KXSPOTIFYW: 32 in 2025, 7,013 in 2026).

Chart weeks that predate Polymarket's first market of the same kind (`tables/g11_weeks_predating_polymarket.csv`):

| question | Kalshi weeks | first week (Thu) | Polymarket first week | matched to Polymarket | predate Polymarket | of those, settled with a listed winner |
|---|---|---|---|---|---|---|
| Hot 100 #1 | 199 | 2022-02-03 | 2026-01-08 | 46 | 151 (133 `KXTOPSONG` from 2023-06-01, 18 `KXHOT100` in 2022) | 148 |
| Hot 100 #2 | 82 | 2025-05-15 | 2026-04-16 | 22 | 48 | 47 |
| Spotify US weekly #1 | 72 | 2025-01-30 | 2025-12-18 | 27 | 44 | 37 |

243 (question, week) pairs, 209 distinct chart weeks.

Median quoted spread by price level for the weekly series: `tables/g11_spread_by_price_level.csv`, four bases
(`two_sided_bars_by_mid`, `all_bars_by_last_trade`, `two_sided_bars_by_last_trade`, `traded_two_sided_bars_by_trade_price`).
Prefer the last two: bucketing by quote mid puts empty 0.01/0.99 books in the 0.40-0.60 bucket (median "spread" 0.85 there).

## Known holes and caveats

- **Kalshi stopped listing its Spotify markets after 2026-07-02** (`KXSPOTIFYW`, `KXSPOTIFYD`, `KXSPOTIFY2D`, `KXSPOTIFYGLOBALD`): no cross-venue Spotify prices from July 2026 on.
  Only the two Billboard series are still live.
- No Kalshi market for Spotify Global weekly (#1 or #2) or Spotify US weekly #2. The daily series are a different question.
- `KXHOT100` (2022) events hold a single song each ("Will X be #1?"), not a full field. The 18 weeks count as extra calibration points for a favourite, not as full events.
- Weekly gaps: `KXTOPSONG` has no event for tracking weeks ending 2023-06-08 / 06-15 and 2023-10-05; `KXSPOTIFYW` none for 2025-02-20, 2025-03-13, 2026-04-02. Nothing exists between `KXHOT100` (ends June 2022) and `KXTOPSONG` (starts June 2023).
- 15 Kalshi weekly events inside the Polymarket era have no Polymarket event (11 consecutive Hot 100 #2 weeks 2026-04-23 to 2026-07-02, plus 4 singles); listed in `logs/g11_e_report.txt`.
- `KXBILLBOARDRUNNERUPSONG-25AUG23` settled on 2025-08-12, at the publication of the previous week's chart, on "Ordinary"; the independent chart has "Golden" at #2 for Aug 23. Treat its result as unreliable.
- `KXSPOTIFY2D-25APR04` has 16 Yes results and `KXSPOTIFYALBUMW-25APR17` has 14 (flag `n_yes=`).
- 2025 `KXSPOTIFYW` events are thin (median 184 contracts per event; 12 of the 72 events never traded), so only 32 of the 44 pre-Polymarket Spotify weeks have any volume.
- Quotes are often one-sided: 37% of pre-close Hot 100 #1 bars are two-sided, 43% for #2, 19% for Spotify weekly.
- Candle volume matches market lifetime volume within 1% for 18,567 of 18,573 markets (3 higher, 3 lower).
- Hourly bars only. Trades (`/markets/trades`, `/historical/trades`) and order-book depth were not pulled. Kalshi has no historical depth, only top-of-book in the candles.
- Fees are not in the data. The series fee type reported by the API is quadratic (report 09); apply it in the backtest.
- Not pulled: stream-count and album-sales series (`KXARTISTSTREAMS*`, `KXALBUMEQUIV`, `KXSPOTIFYSONGS*`, per-artist `KX<ARTIST>` series), awards, one-off "peak position" series, Netflix / streaming-TV charts.
- 38 `KXSPOTIFYW` events before 2025-12-18 have no independent weekly #1 to check the week key against.

## Refresh

```
cd strategy/scripts/gapfill
PY="C:\Users\Sheam\Blockchain Project\.venv-quant\Scripts\python.exe"
$PY g11_kalshi_a_lists.py --refresh    # ~210 requests; new raw/lists/<UTC date>/ snapshot (without --refresh a same-day snapshot is reused)
$PY g11_kalshi_b_candles.py            # skips markets whose cached file was fetched after they were finalized; re-fetches open ones
$PY g11_kalshi_c_build.py              # events.parquet, markets.parquet, event_map.csv (no requests)
$PY g11_kalshi_d_validate.py           # mapping_validation.csv (no requests)
$PY g11_kalshi_e_candles_build.py > ../../data_ext/kalshi/logs/g11_e_report.txt   # candles.parquet + tables/ (no requests)
```

Rate: 0.25 s minimum gap (4 requests/s), exponential back-off on 429/5xx. Full cold run = about 18,800 requests, about 90 minutes; no 429 or 5xx was seen.
A weekly refresh costs about 210 list requests plus one candle request per market that was open at the previous run.
Markets settled before the historical cutoff (2026-10-02 at this snapshot) are served by `/historical/markets` and
`/historical/markets/{ticker}/candlesticks`; newer ones by `/markets` and `/series/{series}/markets/{ticker}/candlesticks`. The scripts try both.
To add a series, add it to `CORE` or `ADJACENT` in `g11_kalshi_common.py`.
