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
| `python -m backtest.grid all` | rebuild the decision grid of every timing scenario (`out/decision_grid[_d30|_d60|_late].parquet`), `out/spread_table.csv` if absent, `out/day_jumps.csv` | 1 min |
| `python -m backtest.run_model <model> [timing] [keep/mask] [variant]` | walk-forward predictions of one model on the training events -> `models/<model>/preds_variants/` | 1.5-5 min |
| `python -m backtest.report <model>` | fixed suite of 29-30 `evaluate()` calls (logged) -> `models/<model>/results/*.csv` and `RESULTS.md`; `--report-only` rebuilds the report | 4-7 min |
| `python -m backtest.baselines` | reference predictors (mid, rank rule) through the same suite + audit section 3 reproduction + late-favourite reference | 25 min |
| `python -m backtest.scoreboard` | `out/train_scoreboard.csv` (model x feed x threshold x rank market) and `out/train_scoreboard_pooled.csv` | 5 s |
| `python -m backtest.tests.test_leakage` | leakage, holdout-seal, fill-engine and interval tests (12 tests; also runs under pytest) | 4 min |

State on 2026-12-08 01:50 UTC: 64 training events (48 rank-1, 16 rank-2; 20 pre-fee, 44 post-fee), 48 tracking weeks,
2 "Other" outcomes of which 1 late-chart (March 6), base grid 7,311 rows, 12/12 tests pass. 8 holdout events are sealed.

## Version 2 (2026-12-07, after the review; details in `strategy/review/RESOLUTION.md`)

- **The fast feed is an upper bound, not a result.** Its release time (14:15 UTC) has never been observed. Every
  model is also scored at decision times 30 and 60 minutes later and at "late" (fast 17:00, kworb D+2 02:00) with the
  same information set (`grid.TIMINGS`, environment variable `BT_TIMING`).
- **Fills** (`fills.py`): an order takes 25% of each taker fill that follows the decision, at that fill's own price,
  in time order, only while the price is inside the limit `p_model - threshold`. The 60-minute VWAP columns of the
  grid (`exec_*`) are reference only and are no longer used to book a position.
- **No print, no trade** by default. The fallback (quote + half spread) is an option, allowed only on markets with
  taker fills on both sides in the previous 24 hours and a mid of at least 0.05, capped at min($25, touch size).
- **Pre-declared primary cells**: (1) log-loss difference model - mid, coherent rows, both feeds as one weekly
  cluster; (2) P&L per dollar, kworb feed, `PRIMARY_RULE`. Everything else is secondary and carries a Holm p.
- **Intervals**: week-cluster t interval, never with fewer than 10 weeks; sign-flip p; Clopper-Pearson for win
  rates; leave-one-week-out range; influence-based leave-outs.
- **pit**: weekly chart of a late-published week, recent `derived_approx` history cells, the restated cell and
  rows that reveal a later listing are fixed (section 2 functions keep their signatures).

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

Cost table (`out/spread_table.csv`, FROZEN: built once, `grid.spread_table(force=True)` to rebuild). Books of
`live/books` (2026-12-01, 2026-12-07) of the Billboard and Spotify US families only: the open `spotify_global` books
belong to sealed holdout events and are not read. Two-sided books with spread <= 0.5, one observation per token.
Half spread per Yes-mid bucket = max(book median, median taker cost on the TRAINING tape for that side and fee regime
= |fill price - mid just before the fill|). Buy side, post-fee: 0.002 (mid < 0.02), 0.0245, 0.044, 0.065, 0.0722
(0.30-0.70), 0.030, 0.0322, 0.0055 (>= 0.98). The contested buckets rest on 1-2 book tokens: weak; the tape floor is
what makes them usable. `touch_ask_usd` is the fallback size cap ($0.16 under 2c, $2 at 2-5c, $16-49 in the middle).

New grid columns: `half_spread_sell_est`, `n_taker_buy_prior24h`, `n_taker_sell_prior24h` (tradability proxy, known
at t), `timing`. Timing scenarios: `base` (fast 14:30, kworb 20:15), `d30`, `d60`, `late` (fast 17:00, kworb D+2
02:00); days_known and the stream information set are identical across scenarios. `grid.day_jumps()` ->
`out/day_jumps.csv`: per market and day the largest 5-minute mid move (ex-post, reporting only, never a feature).

Grid facts (base): 5,098 coherent rows, of which 1,544 have taker fills on both sides in the previous 24 hours.

## 4. evaluate.py (harness version 2)

```python
res = evaluate(preds, Rule(), model_name="my_model", notes="what was tried")     # Rule() = PRIMARY_RULE
```

Returns `meta`, `prob_metrics`, `later_mid`, `calibration`, `trades`, `trade_summary`.

- `prob_metrics`: log loss / Brier of model and mid on the same rows; feeds `fast`, `kworb` and `both` (both feeds
  as one weekly cluster = the primary forecast cell); segments `all`, `ex_top2_events` (by taker volume, convention
  8.10), pre/post fee, `ex_2_most_influential_weeks`, `ex_week_2026-10-08`, `ex_holiday_2025`,
  `repricing_after_decision` / `ex_repricing_after_decision` (hindsight split: the day's largest 5-minute repricing of
  at least 10c came after the decision time). Columns: t interval (`*_lo/_hi`, blank under 10 weeks), bootstrap
  interval (`*_boot_*`), `p_value` (sign-flip over weeks), `p_holm`, `n_weeks_model_better`, leave-one-week-out range.
- `later_mid`: fast-feed prediction against the mid at the kworb decision time of the same days_known.
- `calibration`: bins with `n_markets`, `n_market_wins`, `market_binom_p` (one observation per market).
- `trade_summary`: leads with `pnl_per_dollar` and `pnl_usd`; `pnl_per_share` is kept as a secondary column. Segments
  add `ex_largest_position`, `ex_largest_market`, `ex_largest_week`, `ex_2_most_influential_events/_weeks`,
  `ex_week_2026-10-08`, `ex_holiday_2025`, `repricing_after_decision`. `win_rate_cp_lo/hi` = Clopper-Pearson.

`Rule` defaults = pre-declared primary rule: `threshold=0.05`, `side="yes"`, `trigger_on="quote"` (edge on the
decision-time quote, knowable at t), `stake_usd=100`, `participation=0.25`, `allow_no_tape_fill=False`,
`no_tape_fill_cap_usd=25`, `after_first_print_fill=False`, `require_coherent=True`, `one_position_per="market"`.
`trigger_on="exec"`: a limit resting for the window without a quote check (it also fills when the price falls to it:
with p_model = mid it trades 8 times on the fast feed and loses $78 of $90). `side="no"` / `"both"` buy No from taker
fills that reduce Yes exposure at 1 - price; this path is exercised by `test_fills_reprice_from_raw_tape_yes_and_no`
(97 No positions repriced from the raw tape) but NO model result uses it.

Read this before trusting a P&L number:
- Per-dollar intervals are linearised ratio intervals; with one dominant week they are too narrow. Read the dollar
  interval and the leave-out rows with them.
- What the tape would have filled is small: $30-$240 of total stake per model, feed and year under the primary rule.
- Every call appends one row per feed to `out/comparisons_log.csv` (`harness_version`, `timing`, `n_intervals`).
  State: 68 rows of version 1 + 288 rows of version 2 (144 calls, 36,660 intervals computed).

## 5. baselines.py - reference numbers (training events, version 2, run 2026-12-08 01:50 UTC)

Full tables: `models/baseline_mid/RESULTS.md`, `models/baseline_rank_rule/RESULTS.md`.

(a) **Market mid**: log loss, coherent rows: fast 0.0557 (2,430 rows), kworb 0.0521 (2,668), both 0.0539 (48 weeks).
Primary rule: 0 trades. Exec trigger: fast 8 trades, 2 wins, -$78 on $90; kworb 2 trades, +$33 on $12.

(b) **Rank rule** (0.85 / 0.70 on the week-to-date song of the market's rank, fixed a priori):

| | fast (upper bound) | kworb |
|---|---|---|
| log loss vs mid, coherent | 0.1011 vs 0.0557, +0.0453 (+0.0236..+0.0670) | 0.1057 vs 0.0521, +0.0535 (+0.0317..+0.0754) |
| both feeds pooled (primary) | 0.1035 vs 0.0539, +0.0496 (+0.0285..+0.0707), p 0.0002 | |
| primary rule (tape only) | 14 trades, 12 weeks, 8 wins, +$65 on $150, per $ +0.43 (-0.46..+1.33) | 6 trades, 3 wins, -$37 on $72 (no interval: 6 weeks) |
| without its largest market | 13 trades, +$9 on $110 | 5 trades, +$1 on $34 |
| with fallback fills | 22 trades, +$22 on $401, per $ +0.06 (-0.41..+0.52) | 23 trades, +$105 on $470, per $ +0.22 (-0.36..+0.81) |
| fallback, without largest market | -$34 on $361 | +$2 on $445 |

Reading: the rank rule is a much worse forecast than the mid and has no P&L distinguishable from zero under any
rule. The version-1 number (+$375 / +$341) came mostly from a $3.10 fallback position at 1c on market 5219996 that
no longer exists (mid under 0.05, no prior two-sided flow).

(c) **Audit section 3 reproduction** (`out/baseline_audit_section3.csv`; #1 events, coherent books, leader through
`pit.week_to_date`). The day-1 first-print cell is the only cell of 18 that looked large:

| cell | n | won | edge vs mid | note |
|---|---|---|---|---|
| day 1, D+1 15:00, all | 17 | 16 | +18.7c (bootstrap +6.2..+32.5), t-test p 0.018, Bonferroni over 18 cells 0.32 | |
| same, without the 2025 holiday weeks | 13 | | +6.9c (-0.3..+15.1) | four December 2025 rows carry the cell |
| same, post 2026-04-10 | 6 | | +3.0c | |
| same, at tape prices (25% participation, $100) | 11 fills | | $339 staked in total, +$37 ($110 staked post-fee) | |

It does not survive the multiplicity adjustment or the removal of the holiday weeks. Other cells: see the csv
(`p_t`, `p_bonferroni_18_cells`, `edge_ex_holiday_c`, `edge_post_c`, `tape_walk_*`). Row-level agreement with the
audit table is unchanged from version 1 (`out/baseline_audit_section3_rowdiff.csv`).

(d) **Late favourite** (`out/baseline_late_favourite.csv`; favourite at 0.90-0.98 on days_known 5-6): fast 15 of 15
won, kworb 11 of 11; Clopper-Pearson lower bound of the win rate 0.78 / 0.72 against a break-even of 0.99 / 0.98 at
the quote; tape walk $267 / $152 staked, +$12 / +$2. No loss in sample, so no edge can be claimed.

## 6. tests

`backtest/tests/test_leakage.py`, 12 tests: (1-3) no future stream cell at 200 grid points and 120 random times,
history strictly before the week (120,772 cells); (4) grid has no outcome columns / holdout rows / late mids;
(5-6) holdout sealed in evaluate, loaders, pit, snapshot; (7) p_model = mid gives zero difference and no primary-rule
trade; (8) pit review fixes (late-chart week, recent derived_approx history, restated cell, no rows revealing a later
listing); (9) timing scenarios keep days_known and the information set; (10) cost table has no holdout books and is
frozen; (11) every tape position, Yes and No, is repriced from the raw tape (119 Yes, 97 No) and never above its
limit; (12) no interval is produced with fewer than 10 weeks.

## 7. Known limits

- Neither feed publication time is observed historically. The fast feed is an upper bound; the kworb base time
  (20:00) is also optimistic (observed kworb updates run to about 01:30 UTC), hence the `late` scenario.
- Stream values are final prints keyed by stream date; restatements are not modelled except the one kworb cell.
- No historical bid/ask. The cost table is two days of December 2026 books of other families plus a tape floor.
- 25% participation is an assumption. `fee_flag` reflects today's Gamma flags.
- `weekly_history` knowability (week end + 2 days, or resolution + 1 day for a late chart) is an assumption.
- `is_top2_by_taker_usd` and the repricing split use hindsight: reporting splits only.
- 16 rank-2 events; 48 weeks; one week (2026-10-08, a 1-2% longshot won) moves most pooled numbers.
