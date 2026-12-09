# strategy/backtest - backtest harness, Polymarket "Spotify Global #1 / #2 song" weekly markets

Importable package. Applies the binding conventions of `strategy/audit/00_data_audit_summary.md` section 8.
Scope: family `spotify_global`, rank 1 ("#1 song") and rank 2 ("#2 song") events. All times are tz-naive UTC.
Every loader reads its csv/parquet at call time (cache keyed on file mtime + size), so refreshed data is picked up.

```python
import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
from backtest import data, pit, grid, baselines
from backtest.evaluate import evaluate, Rule, format_report
```

Python: `"C:\Users\Sheam\Blockchain Project\.venv-quant\Scripts\python.exe"`. Run scripts as files with `strategy/` as
the working directory (or put it on `sys.path` as above).

| command (cwd = `strategy/`) | what it does | time |
|---|---|---|
| `python -m backtest.grid` | rebuild `backtest/out/decision_grid.parquet` | 5 s |
| `python -m backtest.baselines` | both reference predictors + audit section 3 reproduction (appends 10 rows to the comparisons log) | 40 s |
| `python -m backtest.tests.test_leakage` | leakage + holdout-seal tests (7 tests; also runs under pytest) | 60 s |

State on 2026-12-07 03:30 UTC: 64 training events (48 rank-1, 16 rank-2; 20 pre-fee, 44 post-fee), 48 tracking weeks,
2 "Other" outcomes of which 1 late-chart (March 6), grid 7,311 rows, 7/7 tests pass. 8 holdout events are sealed.

## 0. Rules for model authors (binding)

1. **Holdout is sealed.** Events with `is_holdout` (title date after 2026-11-13) are removed by every loader, by
   `pit`, by the grid, and `evaluate()` raises `HoldoutSealedError` if any predicted event is sealed. The unlock phrase
   `holdout_unlock="I_AM_THE_FROZEN_HOLDOUT_RUN"` is for the one phase named "holdout" only. Do not read the raw
   files of `data_ext/` for weeks ending after 2026-11-12 to get around this.
2. **All in-week stream data comes from `pit.streams_known` / `pit.week_to_date`.** History comes from
   `pit.daily_history`, `pit.weekly_history`, `pit.long_history`, `pit.holiday_history`. Never read
   `spotify/global_daily_*.parquet` directly in a model: those files are keyed by stream date, not by knowability.
3. **Walk-forward protocol.** To predict event E at decision time t:
   - parameters may be fitted only on events whose tracking week ENDED before t and whose label was public before t:
     use `labels = data.load_outcomes()` filtered with `resolution_time_utc < t` (which implies the week ended);
     never fit on E's own week or on later weeks, and never on the other-rank event of the same week;
   - features for E: `pit.streams_known(E, t, feed)` and the history functions called with the same `t`;
   - long history 2023-2025 (`pit.long_history`) and prior holiday seasons (`pit.holiday_history`) may be used as
     priors for every event (they end before the first event);
   - hyper-parameters must be fixed a priori or chosen inside the walk-forward loop (using only past weeks), not by
     looking at the pooled backtest result. Every `evaluate()` call is counted in `out/comparisons_log.csv`.
   - calendar files (`data_ext/calendar/`) are not wrapped here: apply their own point-in-time rule (calendar README:
     do not use a row before its `first_listed_snapshot`).
4. **Both feeds.** Produce predictions for `feed in ("fast", "kworb")`; a kworb-fed model must call pit with
   `feed="kworb"`.
5. **Missing is not zero.** `streams` is NA on `flag == "missing"` rows. Do not compute a leader when a listed
   contender has an unknown day (`week_to_date.n_missing_unknown > 0`), or model the hole explicitly.
6. **"Other" is real.** Listed probabilities need not sum to 1; do not renormalise mids. If "Other" wins (unlisted
   winner or late chart) every listed Yes loses, and the evaluation counts it.
7. Output: `strategy/models/<name>/preds.parquet` with columns `[event_id, market_id, feed, days_known, p_model]`
   (one row per key; `p_model` = P(market resolves Yes), in [0, 1], no NaN; extra columns allowed). Keys must be
   grid keys: start from `grid.load_grid()[["event_id","market_id","feed","days_known"]]` (rows with `tradable`).

## 1. data.py - loaders

| function | returns |
|---|---|
| `load_events(include_holdout=False, holdout_unlock=None, include_unresolved=False, include_void=False)` | one row per event |
| `load_markets(include_holdout=False, holdout_unlock=None, include_unresolved=False, require_price_history=True)` | one row per NAMED market with a price history (never filtered on volume), with `song_key` |
| `load_outcomes(holdout_unlock=None)` | labels: `market_id, event_id, rank, song_key, week_key, is_holdout, won, other_won, late_chart_flag, resolution_time_utc` |
| `get_event(event_id, holdout_unlock=None)` | one event row; raises `HoldoutSealedError` on a sealed event |
| `load_prices(freq="10m"|"1m", market_ids=None, holdout_unlock=None)` | `market_id, ts_utc, yes_mid` (order-book midpoints) |
| `load_tape(taker_only=True, event_ids=None, holdout_unlock=None)` | fill rows: `event_id, market_id, ts_utc, wallet, side, outcome, size_shares, price_token, price_yes, usd, yes_dir, is_taker, contested, fees_enabled, tx_hash` |
| `load_books()` | all `live/books/*.parquet` snapshots (holdout-period books; cost statistics only) |
| `load_contender_completeness()` | diagnostic of the FINAL panel, not a point-in-time feature |
| `holdout_event_ids()`, `clear_cache()`, `PATHS`, `HOLDOUT_UNLOCK`, `FEE_REGIME_START`, `TAKER_FEE_COEF` | |

Event columns: `event_id, rank (1|2), event_title, status, is_resolved, is_void, title_date, tracking_week_fri,
tracking_week_thu, week_key (= tracking_week_thu: last Thursday on or before the title date; the CLUSTER key, shared by
the #1 and #2 event of a week), is_holdout, open_time_utc, first_price_time_utc, first_trade_time_utc,
resolution_time_utc, other_deadline_utc, open_after_day4, fee_flag (taker fee applies), fee_rate, fee_regime ("pre" /
"post": tracking Friday before / on-or-after 2026-04-10), other_won, late_chart_flag, other_cause, late_resolution_flag,
winner_label, winner_market_id, n_named_markets, n_named_with_prices, n_late_listed_markets, taker_usd,
contested_taker_usd, n_taker_fills, is_top2_by_taker_usd` (the two largest events of the returned set by taker USD:
111963 "December 26" $231k and 183450 "January 30" $156k).
Void events = `status` starting with `stub` (2 events, no winner, no trades), dropped. The March 2026 "Other" events
are kept. With `include_holdout=True` and no unlock phrase the outcome columns of holdout rows are blank.

Market columns: `market_id, event_id, rank, label, song_key (xwalk/market_to_song.csv; join key to the Spotify
panels), canonical_title, primary_artist, spotify_track_ids, xwalk_quality, xwalk_review_flag, yes_token_id,
no_token_id, has_price_history, tradable_from_utc (first price timestamp; a song is tradable from here, audit 8.4),
first_yes_mid, late_listed / _6h / _24h, market_start_utc, market_close_utc, tracking_week_fri, tracking_week_thu,
week_key, is_holdout, is_resolved, fee_flag, fee_regime, won`. "Other" and placeholder markets have no prices and are
not rows; an "Other" win shows as every named market of the event having `won == False`.

## 2. pit.py - point-in-time stream view

Knowability rule (audit 8.5): the streams of day D are knowable from **D+1 14:15 UTC under `feed="fast"`** and from
**D+1 20:00 UTC under `feed="kworb"`** (`pit.FEED_LAG`, `pit.knowable_time(date, feed)`,
`pit.days_known_at(tracking_week_fri, t, feed)`).

`pit.streams_known(event, decision_time, feed, *, holdout_unlock=None, kworb_as_published=True, approx_policy="keep")`
returns one row per (song, stream_date) inside the event's tracking week (Fri..Thu) with
`knowable_time_utc <= decision_time`: every song of the daily panel that day (the full chart, listed or not: unlisted
songs matter for "Other" and for the #2 market) plus an explicit `flag == "missing"` row for each listed contender
without a value that day. Columns:

| column | meaning |
|---|---|
| `event_id, feed, decision_time_utc` | echo of the call |
| `stream_date, day_index` | day the streams were played; 0 = Friday .. 6 = Thursday |
| `knowable_time_utc` | stream_date + feed lag; always <= decision_time |
| `song_key, title, artist` | song (max over re-issue track ids; other versions are separate songs) |
| `streams` | Int64, NA when missing |
| `flag` | quality of the cell: `official` (Spotify file), `observed` (kworb page), `derived_exact`, `derived_approx`, `missing` |
| `pit_safe` | False on kept `derived_approx` cells (see below) |
| `method, quality, official_rank` | how the value was obtained (spotify README, G04) |
| `known_off_chart, upper_bound_streams` | on missing rows: the song was below the daily Top 200 that day; that day's #200 streams where known |
| `day_has_full_top200` | False = absence of an UNLISTED song that day means "unknown", not "below #200" |
| `is_listed, market_id, label` | the song is a named market of this event that already had a price at decision_time |

- `approx_policy`: `derived_approx` cells (1.4% of the panel; 131 contender-days in 32 contender-weeks, see the
  spotify README list) have an exact weekly sum but a day split interpolated with the weekly total and the song's
  later days. The true value was public that day, but our estimate of it is not strictly point-in-time. `"keep"`
  (default) returns the value with `pit_safe == False`; `"mask"` returns the cell as `missing`. **Any result that
  moves when you switch to `"mask"` is not established.** (Rank rule: 16 of 7,311 predictions change, 2 events.)
- `kworb_as_published`: under feed "kworb" the value kworb actually printed is used where the panel later repaired
  it (one cell: 2025-12-24 Last Christmas, printed 24,488,959, true 22,664,241).
- `derived_exact` cells equal the published daily value (validated 100% against official files in the spotify
  README) and are treated as knowable at the normal time.

`pit.week_to_date(event, decision_time, feed, ...)`: per-song summary of the same view: `song_key, title, is_listed,
market_id, n_days_known, n_present, n_approx, n_missing_off_chart, n_missing_unknown, wtd_streams (sum over present
days), wtd_upper (present + upper bounds; NA if a day has no bound), complete, last_day_streams, wtd_rank_complete`
(rank among songs with a value on every knowable day; NA otherwise - an incomplete song has no rank).

History (same knowability rule; sealed weeks removed unless unlocked):

| function | content |
|---|---|
| `daily_history(decision_time, feed, *, event=None, start=None, song_keys=None, approx_policy="keep")` | `spotify/global_daily_song.parquet` (from 2025-09-19) rows with stream_date + lag <= t; with `event` only days strictly before that event's tracking Friday |
| `weekly_history(decision_time, *, event=None, region="global"|"us")` | weekly Top 200 (2022-12 onward); a week ending Thursday W is treated as knowable from Saturday 00:00 UTC (W + 2 days; the true publication time is not logged anywhere - assumption); with `event` only weeks that ended before its tracking Friday |
| `long_history(decision_time=None, region="global")` | `history/spotify_weekly_2023_2025.parquet` (weeks ending 2022-12-29 .. 2025-09-25) |
| `holiday_history(decision_time, feed, region="Global")` | `holiday/spotify_daily_prior_seasons.parquet` (read holiday/README.md for quality flags) |

## 3. grid.py - decision grid (`backtest/out/decision_grid.parquet`)

Decision times per event with tracking Friday F:

| days_known | fast | kworb |
|---|---|---|
| 0 | F+1 day 12:00 (Saturday noon, before any in-week print) | same |
| k = 1..6 | F+k days 14:30 (release 14:15 of day F+k-1, +15 min) | F+k days 20:15 (release 20:00, +15 min) |

days_known 0 is Saturday 12:00, not Friday 12:00, because most events list their first price on Friday evening UTC
(39 of 48 #1 events are listed by Saturday noon). Thursday's print (days_known 7) is not on the grid: under both feeds
it lands on the following Friday, close to resolution; use `grid.snapshot` if you need it.

One row = `(event_id, feed, days_known, market_id)` for every named market that had a first price at the decision
time. No outcome columns. `grid.load_grid()` reads the file and rebuilds it when a pm/ or xwalk/ source file is newer
(`grid.grid_is_stale()`); `grid.build_grid()` forces a rebuild; `grid.snapshot(points)` prices arbitrary
`(event_id, decision_time_utc)` rows with the same columns; `grid.coverage()` gives the share of events with a
coherent book per decision time; `grid.decision_points()` lists the times.

| column | meaning |
|---|---|
| `event_id, feed, days_known, market_id` | key |
| `rank, label, song_key, xwalk_quality, tracking_week_fri, tracking_week_thu, week_key, is_holdout, fee_flag, fee_regime, is_top2_by_taker_usd` | event / market attributes |
| `release_time_utc, decision_time_utc, window_end_utc` | feed release (NaT for days_known 0); decision time; end of the execution window = min(t + 60 min, resolution) |
| `tradable_from_utc, late_listed` | first price of the market |
| `mid, mid_ts_utc, mid_age_s, mid_source` | last 1-minute Yes mid at or before t (max age 15 min), else the 10-minute series (max age 30 min) |
| `tradable` | has a mid, t before market close and before event resolution (all 7,311 rows are tradable today) |
| `sum_mid_listed, n_listed, n_listed_with_mid` | sum / count over the event's named markets listed at t |
| `coherent` | `0.90 <= sum_mid_listed <= 1.10` (audit 8.3) |
| `mid_rank_in_event` | 1 = market favourite |
| `exec_yes_buy` | executable price to BUY YES: share-weighted Yes price of taker fills that add Yes exposure (taker BUY Yes, or the mirrored taker SELL No) in `[t, window_end)`; without fills: `mid + half_spread_est` |
| `exec_yes_buy_source` | `tape` or `no_tape_fill` |
| `cap_yes_buy_usd, cap_yes_buy_shares, n_fills_yes_buy` | traded notional / shares / fills on that side in the window = capacity bound (0 on `no_tape_fill` rows) |
| `exec_yes_sell, exec_no_buy, exec_no_buy_source, cap_no_buy_usd, cap_no_buy_shares, n_fills_no_buy` | same for the other side: takers reducing Yes exposure (SELL Yes / BUY No). `exec_no_buy = 1 - exec_yes_sell` = price to BUY NO; `cap_no_buy_usd` is in No dollars |
| `quote_yes_buy, quote_no_buy` | decision-time quote estimate: `mid + half_spread_est`, `1 - (mid - half_spread_est)` |
| `half_spread_est, half_spread_basis` | fallback half spread by Yes-mid bucket (table below) |
| `book_depth_est_yes_buy_usd, book_depth_est_no_buy_usd` | median 2-cent depth of the live books in that bucket (capacity proxy for `no_tape_fill` rows) |
| `fee_per_share_yes_buy, fee_per_share_no_buy` | `0.01 * p * (1 - p)` at the executable price on fee-flagged events, else 0 |
| `grid_built_at_utc` | build time |

Fallback spread table (`out/spread_table.csv`, from `live/books` 2026-12-01 and 2026-12-07, all three music families
pooled, one observation per token; frozen at grid build): half spread 0.002 for mids under 0.02 (53 tokens), 0.0245
for 0.02-0.05 (35), 0.044 for 0.05-0.10 (1 token), 0.065 for 0.10-0.30 (2), 0.045 for 0.30-0.70 (1), 0.011 for
0.70-0.90 (1), 0.016 for 0.90-0.98 (4), 0.0035 above 0.98 (3). The contested buckets rest on 1-2 tokens: weak.

Grid facts: `exec_yes_buy_source` tape 424 rows / no_tape_fill 6,887; `exec_no_buy_source` tape 1,194 / 6,117.
Median 60-minute Yes-buy flow on rows that have fills: $10 (75th percentile $66). Coherent share of #1 events, fast
feed: 29% (days_known 0), 35%, 56%, 75%, 85%, 94%, 94%; kworb: 29%, 48%, 69%, 81%, 94%, 96%, 94%. #2 events, fast:
13%, 13%, 38%, 44%, 69%, 88%, 81%.

## 4. evaluate.py

```python
res = evaluate(preds, Rule(threshold=0.05), model_name="my_model", notes="what was tried")
print(format_report(res))
```

`evaluate(preds, rule=None, *, model_name="unnamed", holdout_unlock=None, grid=None, n_boot=2000, seed=20261206,
log=True, notes="")` returns a dict:

- `meta`: counts, `comparisons_tried` (running total), rule, `warnings` (pred rows without a grid row; tradable grid
  rows without a prediction).
- `prob_metrics`: log loss and Brier for the model and for the market mid ON THE SAME ROWS (tradable rows with a mid;
  probabilities clipped to [0.001, 0.999] for log loss), difference model - mid with a week-clustered 95% CI
  (negative = model better). Rows: per `feed` x `rows` (`coherent` | `all_priced`) x `segment` (`all`,
  `ex_top2_events`, `pre_2026-04-10`, `post_2026-04-10`) plus slices `rank=`, `days_known=`.
- `calibration`: bins of predicted probability, n, weeks, mean p, win rate, for model and mid (coherent rows).
- `trades`: one row per simulated position (`side, price, exec_source, edge, capacity_usd, cost_usd, shares, fee_usd,
  won, pnl_usd, pnl_per_share, pnl_per_share_vs_mid, ...`).
- `trade_summary`: per feed and segment (`all`, `ex_top2_events`, `pre_2026-04-10`, `post_2026-04-10`,
  `tape_fills_only`, `no_tape_fill_only`, `rank=`, `side=`, `days_known=`): n_trades, n_events, n_weeks, n_wins,
  `pnl_per_share` (mean over trades of payoff - price - fee), `pnl_usd`, `pnl_per_dollar` (sum pnl / sum cost), each
  with a 95% CI from a bootstrap that resamples TRACKING WEEKS (`week_key`), not events.

`Rule` fields (defaults): `threshold=0.05`; `side="yes"` (`"no"`, `"both"`: buy No when
`(1 - p_model) - exec_no_buy > threshold`); `trigger_on="exec"`; `stake_usd=100`; `participation=1.0`;
`net_of_fee=False`; `allow_no_tape_fill=True`; `no_tape_fill_cap_usd=25`; `require_coherent=True`; `days_known=None`;
`feeds=None`; `min_price=0`, `max_price=1`; `one_position_per="market"` (first trigger per market per event and feed;
`"event"` = first trigger in the event).

Mechanics: buy Yes when `p_model - exec_yes_buy > threshold`; position cost = `min(stake_usd, capacity)` where
capacity = `participation x` traded notional of that side in the 60-minute window (tape rows) or
`min(no_tape_fill_cap_usd, book depth estimate)` (no-fill rows); fee = `shares x 0.01 x p x (1-p)` on fee-flagged
events; held to resolution; "Other" and late-chart resolutions count as losses of every Yes.

Read this before trusting a P&L number:
- `trigger_on="exec"` compares p_model with the average price of the NEXT 60 minutes. That is a limit order resting
  for an hour, so it also fills when the price drops to it (adverse selection). The mid baseline measures the bias:
  with p_model = mid it still "trades" 8 times on the fast feed and loses 15.2c per share. `trigger_on="quote"`
  requires the edge on the decision-time quote estimate (knowable at t); the mid baseline then never trades. Report
  both.
- Most positions are `no_tape_fill` rows (price = mid + a half spread estimated from two days of December 2026
  books). `tape_fills_only` is the hard evidence; it is usually a handful of trades.
- Real capacity is small: check `cost_usd`, not only per-share numbers.
- Each call appends one row per feed to `out/comparisons_log.csv` (`comparisons_tried`, time, model, rule as JSON,
  key numbers, notes). `evaluate.comparisons_tried()` returns the count. Do not delete the log; use `log=False`
  only for smoke tests.

## 5. baselines.py - reference numbers (training events, run 2026-12-07 03:30 UTC)

(a) **Market mid** (`market_mid_preds`): p_model = mid. Log loss of the mid, coherent rows: fast 0.0557 (2,430 rows,
48 weeks), kworb 0.0521 (2,668 rows); all priced rows 0.1188 / 0.1005. Brier 0.0148 / 0.0139. Quote trigger: 0 trades.
Exec trigger: fast 8 trades, 2 wins, -15.2c per share (CI -33.2..-0.6), -$70 on $325; kworb 1 trade.

(b) **Rank rule** (`rank_rule_preds`): the song whose week-to-date rank among complete songs equals the market rank
gets 0.85 (#1 market) or 0.70 (#2 market), fixed a priori; other listed songs share the rest minus 0.03 for "Other";
days_known 0 uses the previous seven knowable days.

| | fast | kworb |
|---|---|---|
| log loss, coherent rows (model vs mid) | 0.1011 vs 0.0557, diff +0.0453 (CI +0.0226..+0.0654) | 0.1057 vs 0.0521, diff +0.0535 (CI +0.0327..+0.0747) |
| trades, exec trigger, default Rule | 38 trades, 19 weeks, 15 wins, 13 tape fills, +7.6c/share (CI -3.8..+16.3), +$375 on $953 (CI -$206..+$1,056) | 38 trades, 21 weeks, 15 wins, 6 tape fills, +11.1c (CI +3.7..+19.2), +$341 on $770 (CI -$123..+$1,002) |
| excluding the two largest events | 36 trades, +6.1c (CI -5.6..+14.7) | 36 trades, +9.9c (CI +2.2..+17.9) |
| pre 2026-04-10 | 13 trades, +3.5c (CI -21.4..+21.8), -$40 | 12 trades, +11.6c (CI -2.1..+23.4), +$33 |
| post 2026-04-10 | 25 trades, +9.7c (CI -1.3..+17.9), +$415 | 26 trades, +10.9c (CI +1.6..+21.2), +$308 |
| tape fills only | 13 trades, +5.2c (CI -27.6..+34.9), +$95 | 6 trades, -0.9c (CI -41.6..+37.5), -$95 |
| #1 markets / #2 markets | 24 trades +5.5c (CI -7.8..+17.4) / 14 trades +11.1c (CI -2.5..+26.2) | 25 trades +9.4c (CI -0.4..+20.0) / 13 trades +14.5c (CI -1.8..+34.4) |
| quote trigger | 37 trades, +10.5c (CI -0.4..+18.9), +$400 on $948 | 39 trades, +8.6c (CI -1.0..+16.9), +$326 on $785 |
| derived_approx cells masked | 39 trades, +7.4c (CI -3.7..+16.0) | 39 trades, +10.8c (CI +3.5..+18.4) |

Reading: the rank rule is a much worse probability forecast than the mid (higher log loss, CI excludes zero). Its
positive P&L comes from 38 small positions, most of them priced with the fallback spread and not with a tape fill;
on tape fills the result is indistinguishable from zero, and the dollar CI spans zero on both feeds. The by-day
breakdown is in `out/baseline_rank_rule_trade_summary.csv` (largest: days_known 1, fast, 6 trades, +43.6c).
This is a reference, not evidence of an edge. 10 comparisons are logged by these baseline runs.

(c) **Audit section 3 reproduction** (`audit_section3`, `compare_with_audit`; #1 events, coherent books, 10-minute
mids, leader read through `pit.week_to_date`): `out/baseline_audit_section3.csv`.

| days known | D+1 15:00 ours (audit) | D+1 20:00 ours (audit) | D+2 00:00 ours (audit) |
|---|---|---|---|
| 1 | n=17, 16 won, +18.7c, CI +6.2..+32.5 (17, +18.7c) | n=23, 19 won, +5.6c (22, +8.2c) | n=25, +9.3c (24, +11.7c) |
| 2 | n=29, 24 won, +0.2c (28, -0.6c) | n=33, +0.6c (32, -0.1c) | n=31, +5.0c (30, +4.4c) |
| 3 | n=35, 30 won, -0.1c (34, -0.8c) | n=38, -1.4c (37, -1.8c) | n=37, -2.8c (36, -3.0c) |
| 4 | n=41, 37 won, +0.3c (40, +0.1c) | n=45, +2.1c (44, +2.1c) | n=45, +2.4c (44, +2.4c) |
| 5 | n=45, 43 won, +3.1c (44, +3.0c) | n=46, +3.0c (45, +2.9c) | n=46, +2.7c (45, +2.7c) |
| 6 | n=46, 46 won, +3.4c (45, +3.3c) | n=45, +1.7c (44, +1.6c) | n=44, +1.4c (44, +1.4c) |

Row-level comparison with `audit/tables_00/leader_vs_price_critic.csv` (`out/baseline_audit_section3_rowdiff.csv`):
778 rows in both; the price is identical on all 748 rows with the same leader (max difference 0.0); the coherent flag
agrees on 778 of 778. Differences, all explained:
1. One more event: 1325775 (title date November 13, resolved after the audit; not holdout) adds one row per cell.
   It accounts for the +1 in n in every cell where it has a coherent book (all but day 1 at 15:00). Its leader lost
   on day 1 at 20:00 and 00:00 (prices 0.505 and 0.475), which moves those two cells by -2.5c, and won from day 2 on
   (price 0.765 on day 2), which moves the day 2-3 cells by +0.2c to +0.8c.
2. Repaired stream panel (G04) changes the leader in two events: 438484 (week ending 2026-05-07; the audit had SWIM
   ahead of Beauty and a Beat because of a hole) on days 4-6, and 98168 (week ending 2025-12-11) on day 6. Both
   repaired leaders won. Both repairs are `derived_approx` cells; with `approx_policy="mask"` the audit's leaders come
   back. Day 6 at 15:00 is 46 of 46 here against 43 of 45 in the audit, with the same mean edge to 0.1c.
3. One song key was renamed in the crosswalk (event 263701, Stateside; same market, same price).
4. One audit row is absent here: event 365062, day 6, D+2 00:00 (price 0.9915, won): the grid marks a market
   untradable at or after the event's resolution time.
The same table at executable prices net of fees is in the csv (`edge_exec_net_c`): day 1 at 15:00 falls from +18.7c
to +16.1c (CI +5.1..+28.5; 11 of 17 rows have a tape fill); days 2-4 stay inside +-4c with intervals spanning zero;
days 5-6 fall to +0.8c..+2.9c. `out/baseline_audit_section3_strict.csv` applies convention 8.6 (rows with an
unknown-day contender dropped, leader among songs listed at t).

Baseline predictions: `strategy/models/baseline_mid/preds.parquet`, `strategy/models/baseline_rank_rule/preds.parquet`.

## 6. tests

`backtest/tests/test_leakage.py`: (1) 200 random grid points: every cell returned by `pit.streams_known` has
`stream_date + lag <= decision_time` (lag restated independently in the test), lies in the tracking week, and the
number of days equals `days_known` (120,760 cells checked); (2) 120 random off-grid times; (3) history is strictly
before the week and knowable; (4) the grid has no outcome columns, no holdout rows, mids not later than the decision
time; (5) `evaluate()` raises on holdout and on mixed predictions, also with a wrong phrase; (6) every loader, pit
function and snapshot refuses or strips holdout data; (7) p_model = mid gives zero log-loss difference and no trades
under the quote trigger.

## 7. Known limits

- Stream values are final prints keyed by stream date. Restatements between first print and final value are not
  modelled except the one kworb cell above (kworb's first print differed from the official file on 14 of 8,580
  overlapping rows).
- The two feed times are assumptions from the audit (14:15 and 20:00 UTC); neither publication time is observed
  historically.
- There is no historical bid/ask. Executable prices are tape averages over the following hour or mid plus a spread
  estimated from two days of live books; `fee_flag` reflects today's Gamma flags.
- `weekly_history` knowability (week end + 2 days) is an assumption.
- `is_top2_by_taker_usd` uses full-event volume (known only afterwards); it is a reporting split, not a feature.
- 16 rank-2 events only; rank-2 results have wide intervals.
