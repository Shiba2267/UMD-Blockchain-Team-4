# pm/ - canonical Polymarket dataset (worklist G01, G09, G10, G19)

First built 2026-12-01 09:32-09:45 UTC. **Refreshed 2026-12-07 02:59-03:03 UTC** (local 2026-12-06 evening; 344 + 13 + 260 requests,
no errors). Public endpoints only (Gamma, CLOB, Data API v2), generic User-Agent, no keys.
All times are UTC. Numbers below were printed by the scripts in `strategy/scripts/gapfill/` on the refresh run unless a line says
"2026-12-01 run" (G19 wallet files and the 182-event team-cache comparison were not re-run). Run logs: `logs/*_20261206.log`.
Refresh check (`g01_c_snapshot.py before|after`, `g01_d_verify.py`): all 208 earlier events kept; for every one of them the market count,
10-minute rows, tape rows, taker rows and 1-minute rows are equal or larger (0 shrank; 6 grew = the events open on 2026-12-01).
The 2026-12-01 versions of the small tables are in `raw/backup_before_refresh/`, per-event before/after counts in `raw/refresh_compare.csv`.

## How to refresh (about 5 minutes, about 2,700 requests on a cold cache, far fewer on a re-run)

```
cd strategy/scripts/gapfill
python g01_a_pull.py        # discovery + 10-min mids + trades (both feeds). Closed events/markets cached as final are skipped; open ones re-pulled
python g01_b_build.py       # markets_all, prices_10m_all, tape_all_roles, event_master, market_master
python g10_resolutions.py   # resolutions.csv (needs markets_all)
python g01_b_build.py       # again: adds the oracle columns to event_master
python g09_a_pull_1m.py     # 1-minute mids, raw cache (open markets re-pulled in full)
python g09_b_build_1m.py    # prices_1m/<family>.parquet + availability tables
python g19_wallet_oos.py    # wallet_followup_oos*.csv
python g01_c_snapshot.py before   # (run FIRST, before g01_a) per-event row counts + backup of the small tables
python g01_c_snapshot.py after    # (run last) old events must not shrink; lists new events and status changes
python g01_d_verify.py            # coverage numbers used in this README
```

Raw responses: `raw/gamma/event_<id>.json`, `raw/prices_10m/<market_id>.json`, `raw/trades/<event_id>_{all,taker}.json.gz`,
`raw/resolutions/<event_id>.json`, `raw/prices_1m/<market_id>.json.gz` (each with `fetched_at` and a `final` flag).
Markets that were already final in `polymarket-history/cache/prices` (1,581 named markets) are read from that team cache, not re-pulled.

## Coverage

214 events = 188 in `polymarket-history/data/markets.csv` + 24 newer ones + 2 stubs that the `tag_id=100` listing does not return.
204 resolved, 8 open (Spotify "(December 11)" x4, Billboard "Week of December 12" x2 and "Week of December 19" x2), 2 stubs (86363
"November 28" 2025, closed with no winner and no trades; 612701 "June 26" 2026, never activated). Discovery also walked the six Gamma
series; it found no further event. Since the 2026-12-01 build: the four Spotify "(December 4)" events resolved (Global #1 2026-12-04 16:38,
Global #2 2026-12-05 13:32 = `late_resolution_flag`, US #1 2026-12-04 19:47, US #2 2026-12-04 17:45; none resolved "Other"), and six events
opened on 2026-12-06 20:06 UTC (ids 1519084-1519089; the Spotify ones 68 hours into their tracking week Fri 2026-12-04..Thu 2026-12-10).

| family | rank | events | resolved | open | stub | holdout | title dates | taker USD |
|---|---|---|---|---|---|---|---|---|
| billboard_hot100 | 1 | 47 | 45 | 2 | 0 | 6 | 2026-01-17..2026-12-19 | 1,365,660 |
| billboard_hot100 | 2 | 23 | 21 | 2 | 0 | 6 | 2026-04-25..2026-12-19 | 203,940 |
| spotify_global | 1 | 54 | 51 | 1 | 2 | 4 | 2025-11-20..2026-12-11 | 1,609,250 |
| spotify_global | 2 | 20 | 19 | 1 | 0 | 4 | 2026-07-24..2026-12-11 | 121,495 |
| spotify_us | 1 | 50 | 49 | 1 | 0 | 4 | 2025-12-18..2026-12-11 | 1,304,891 |
| spotify_us | 2 | 20 | 19 | 1 | 0 | 4 | 2026-07-24..2026-12-11 | 171,958 |

- Markets: 3,894 (1,847 named, 1,833 placeholders, 214 Other). 1,831 named markets have a price history.
- 10-minute mids: 1,792,797 rows, 2025-11-15 01:30 to 2026-12-07 02:59.
- Tape: 277,453 fill rows, 110,529 transactions, 2025-11-15 to 2026-12-07 02:29. Taker USD 4,777,195; all-rows USD 6,942,448.
  On the 182 events of the team cache the fresh pull has 256,137 rows, identical in count for every event; taker USD 4,544,456.
- **HOLDOUT**: `is_holdout` = title date > 2026-11-13: 28 events (20 resolved, all 20 with a `winner_label`; 8 open; includes Billboard
  "Week of November 14" and "November 21", which are in the team's 188). Spotify Global: 8 holdout events (title dates Nov 20, Nov 27,
  Dec 4, Dec 11; #1 and #2), 6 resolved with a `winner_label`, 2 open. Holdout taker USD 227,239. Data is collected; nothing here compares
  prices with outcomes.

## Files and schemas

Common keys: `event_id`, `market_id`, `family`, `rank`, `title_date` (date printed in the title), `tracking_week_fri` / `tracking_week_thu`
(chart tracking week; verified mapping of `scripts/c00_common.py`: Spotify = Fri..Thu ending the last Thursday on or before the title date;
Billboard title Saturday S = Fri S-15..Thu S-9), `is_holdout`, `source`.

**markets_all.parquet** - one row per Gamma market. `label, song, artist` (team puller's split rule), `is_named / is_placeholder / is_other`,
`yes_token_id, no_token_id, condition_id, question_id`, `active, closed, won` (null while open), `last_yes_price`,
`market_start_utc, market_close_utc, accepting_orders_utc, event_start_utc, event_end_utc, event_closed_utc`, `gamma_volume_shares`
(null on 79 traded March-2026 markets: never filter on it), `fees_enabled, fee_type, fee_rate, tick_size, min_order_size`,
`uma_resolution_status`, `series_slug, found_by, in_team_markets_csv, event_in_team_set, fetched_at_utc`.

**prices_10m_all.parquet** - `market_id, ts, ts_utc, price_date, yes_mid` (order-book midpoint, not a trade price), `after_market_close`
(quality flag: point is later than the market's closedTime), `source` (team cache or own pull).

**tape_all_roles.parquet** - one row per fill row (maker and taker rows). `ts, ts_utc, trade_date, tx_hash, wallet, name, pseudonym, side,
outcome, outcome_index, token_id, size_shares, price_token` (price of the token traded), `price_yes` (Yes-equivalent = 1 - price for No tokens),
`usd` (= size_shares x price_token), `yes_dir` (+1 adds Yes exposure), `is_taker` (exact: row is present in the `taker_only=true` feed, matched on
tx, wallet, token, side, size, price with multiplicity), `taker_flag_quality`, `tx_rows, tx_taker_rows`, `contested` (0.10 <= price_yes <= 0.90),
`fees_enabled`, `fee_usd_formula` (DERIVED: shares x 0.01 x p x (1-p) on taker rows of fee-flagged markets; not an observed charge).
Every one of the 110,529 transactions has exactly one taker row.

**event_master.csv** - one row per event. `status` (resolved / open / stub_*), `open_time_utc` (Gamma event startDate), `first_price_time_utc`
(earliest 10-minute mid of any named market), `first_trade_time_utc`, `resolution_time_utc` (winner market closedTime), `event_closed_time_utc`,
`winner_oracle_last_update_utc` (from resolutions), `hours_open_after_week_start`, `open_after_day4` (opened more than 96h after tracking Friday
00:00 UTC), `open_after_week_end`, `res_hours_after_week_end`, `other_won`, `late_chart_flag` (Other won AND resolution at or after the rule
deadline `other_deadline_utc`), `other_cause`, `late_resolution_flag` (Spotify: resolved on/after Saturday 00:00 UTC following the tracking week;
Billboard: on/after Wednesday 00:00 UTC), `fee_flag, n_named_fee_markets, fee_rate`, `n_named_markets, n_named_with_prices,
n_late_listed_markets, n_placeholders`, `winner_label, winner_market_id, winner_late_listed`, `taker_usd, taker_shares, n_taker_fills,
n_taker_wallets, contested_taker_usd` (taker fills at Yes price 0.10-0.90), `allrows_usd, n_fill_rows, n_tx, n_wallets`,
`taker_fee_usd_formula` (derived), `n_markets_disputed, n_markets_extended_review`, `tape_final, tape_fetched_at_utc`.
Counts on this build: fee_flag 156 events (155 non-stub); Other won 5; late_chart_flag 2 (Spotify Global and US "March 6"); late_resolution_flag 8
(new: Spotify Global #2 "December 4", resolved 37.5 h after the tracking week ended, a named song won);
open_after_day4 21 (20 Billboard, 1 Spotify Global "January 23"); open_after_week_end 3.

**market_master.csv** - one row per named market. `tradable_from_utc` (first 10-minute mid; resolution 10 minutes), `first_yes_mid`,
`hours_after_event_first_price`, `late_listed` (> 1h after the event's first price; also `_6h`, `_24h`), `has_price_history`, `last_price_utc`,
`n_price_points_10m`, `first_trade_utc`, `n_taker_fills, taker_shares, taker_usd, contested_taker_usd`, `won`, market times, fee and tick fields.
Late-listed: 39 markets (> 1h), 32 (> 6h), 20 (> 24h) in 18 events.

**resolutions.csv** (G10) - one row per market (3,894 of 3,894 returned; all 20 resolved holdout events have a winner oracle timestamp). `uma_status, proposed_price, reproposed_price, uma_price`
(1e18 = Yes, 0 = No, 69 = placeholder value on unresolved rows), `was_disputed, extended_review, new_version_q, last_update_tx_hash, log_index,
last_update_utc`, `close_minus_last_update_s` (DERIVED: Gamma closedTime minus last oracle update; median 69 s on the 1,751 closed named markets, max 4,714 s).
1 disputed market (Billboard #1 "February 21", DtMF, resolved Yes). `extended_review` is true only on the 21 markets of stub 612701.

**prices_1m/<family>.parquet** (G09) - `market_id, event_id, ts, ts_utc, price_date, yes_mid, after_event_resolution` (flag: later than the event's
resolution time; 266,382 Billboard rows are straggler losing markets that closed weeks late), `is_holdout, source`.
18,295,472 rows: billboard_hot100 6,959,017; spotify_global 5,741,643; spotify_us 5,594,812 (last point 2026-12-07 03:02). 1,831 markets =
every market that has 10-minute data. `prices_1m/availability_by_market.csv` and `availability_by_event_month.csv` record what the endpoint
returned (HTTP status per window, points, spacing). The endpoint served 1-minute history for every age back to November 2025: 1,983 windows
in the raw cache, 0 non-200. The refresh re-pulled only the 134 markets that were not final (260 requests); every closed market is final.

**wallet_followup_oos.csv** (G19) - fills of the candidate wallets of `03_wallet_leaderboard.csv` that are not in the 182-event in-sample tape
(last in-sample fill 2026-11-09 18:59:33). `candidate_tier` (1_primary = KimchiCapital, macrosteaks; 2_report03_table = the other six wallets in
report 03's table; 3_events20plus = other wallets with 20+ in-sample events), `oos_basis` (after the cutoff, or before it but in an event
that was open on 2026-11-13 and therefore not in the in-sample tape), `role`. 7,564 rows, 94 of 202 candidates active, 24 events.
`wallet_followup_oos_counts.csv` - one row per candidate (zeros included). No PnL and no outcome columns: 6,693 of the rows are in holdout events.
(2026-12-01 run: these two files were NOT rebuilt in the 2026-12-07 refresh and stop at the 2026-12-01 tape.)

## Known holes and caveats

1. Open events (8) are a snapshot as of the pull (2026-12-07 02:59); re-run to refresh. Their tape and prices are not final (`tape_final` = False).
2. `tradable_from_utc` has 10-minute resolution. Use the 1-minute file if a finer first-price time is needed.
3. 16 named markets have no price history: 6 in stub 86363, 9 in stub 612701, and "Body to Body - BTS" (market 1693784, event 300613).
4. 1-minute series are not gap-free in recent weeks: the share of consecutive points at most 90 s apart is 0.998-0.9997 (median by event month)
   through September 2026, 0.935-0.975 (median by title date) for closed events titled 2026-10-30 to 2026-12-05 except "December 4" (0.897),
   and 0.90-0.97 for the eight open events. The share is the same for all
   markets of a week, so the gaps are on the endpoint side. Largest gap per market is typically 5-14 minutes in those weeks.
5. Prices are midpoints. There is no historical bid/ask anywhere; empty-book mids (0.5 at open) are in the data unfiltered.
6. `fee_usd_formula` and `fee_flag` reflect today's Gamma flags; whether fees were charged on each historical fill is unverified.
7. `resolutions.csv` exposes only the last oracle update per market. There is no separate proposal timestamp, so it does not give an
   earlier information cutoff than closedTime (it precedes closedTime by a median 73 s; about 66 minutes on January-February 2026 Billboard events).
8. `other_cause` separates only "resolved at or after the late-chart deadline" from the rest; the three other "Other" wins are labelled
   `unlisted_winner_or_other` and were not checked against chart data here.
9. `late_resolution_flag` thresholds are my own definition (documented above), not a Polymarket field.
10. Wallet names in the tape are the display names at pull time; join on `wallet`, not `name`.
