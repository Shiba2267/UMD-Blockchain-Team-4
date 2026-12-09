p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/README.md"
L = open(p, encoding="utf-8").read().split("\n")
i16 = next(i for i, x in enumerate(L) if x.startswith("| command (cwd"))
i25 = next(i for i, x in enumerate(L) if x.startswith("## 0. Rules"))
i177 = next(i for i, x in enumerate(L) if x.startswith("Fallback spread table"))
head = r'''| command (cwd = `strategy/`) | what it does | time |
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
'''.split("\n")
tail = r'''Cost table (`out/spread_table.csv`, FROZEN: built once, `grid.spread_table(force=True)` to rebuild). Books of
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
'''.split("\n")
out = L[:i16] + head + L[i25:i177] + tail
open(p, "w", encoding="utf-8", newline="\n").write("\n".join(out))
print(len(out))
