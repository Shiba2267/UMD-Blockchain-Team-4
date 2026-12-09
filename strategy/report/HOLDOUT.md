# HOLDOUT - the one frozen run

Run 2026-12-08 02:00-02:06 UTC under `FREEZE.md` / `frozen_spec.json` (written 01:59:48 UTC; SHA-256 `ac88524d...`
and `43a52692...`). Five `evaluate()` calls, exactly the list of FREEZE section 3, each once, all with `Rule()` =
`PRIMARY_RULE` and the unlock phrase. Nothing was re-tuned or re-run afterwards. Harness and model files are
byte-identical before and after (`_hashes_at_freeze.json` = `_hashes_before_scoring.json` =
`_hashes_after_holdout.json`). Every parameter was fitted on the 64 training events (m3: `n_train_events` = 64 on
every holdout row).

## 1. Verdict under the pre-written criteria

**Candidate rule (m3_market_blend, kworb, primary rule): INCONCLUSIVE. Primary conclusion (no trade) stands.**

| pre-written test | result | pass |
|---|---|---|
| D < 0 overall (m3 - mid log loss, coherent rows, feeds pooled, base timing) | -0.0166 (0.0566 vs 0.0731, 470 rows) | yes |
| D < 0 in every scored week | -0.0196, -0.0296, -0.0057 | yes |
| kworb P&L > 0 with at least 3 positions in at least 2 weeks | +$1.32 on $16.17, **1 position, 1 week** | **no** |
| kworb P&L > 0 without the largest market | no position left | no |
| kworb `late` P&L >= 0 | +$8.26 on $32.79, 2 positions, 1 week | yes |
| Contradiction: D > 0, or P&L < 0 with at least 3 positions | neither | - |

- "Supported" needed all five; the position-count test fails, so the verdict is "inconclusive", the outcome
  FREEZE named as most likely.
- No number here is statistically significant. With 3 weeks the harness prints no interval, and the sign-flip p of
  D is 0.25, the smallest value 3 weeks can give.
- The forecast side is the one encouraging fact: m3 had lower log loss than the mid in all 3 weeks, in all 6
  events, on both feeds and at both timings. It is 3 weeks; on training the same quantity was -0.0029
  (-0.0081..+0.0023).
- The trading side confirms the capacity finding: the frozen rule staked $16 in three weeks.

## 2. Events

| event | market | title date | tracking week | winner | scored |
|---|---|---|---|---|---|
| 1380702 | #1 | Nov 20 | Nov 13-19 | BbY WOW | yes |
| 1380701 | #2 | Nov 20 | Nov 13-19 | Stop The Wedding! | yes |
| 1434539 | #1 | Nov 27 | Nov 20-26 | Flower In A Hurricane | yes |
| 1434540 | #2 | Nov 27 | Nov 20-26 | Stop The Wedding! | yes |
| 1469979 | #1 | Dec 4 | Nov 27-Dec 3 | All I Want For Christmas Is You | yes |
| 1469996 | #2 | Dec 4 | Nov 27-Dec 3 | Last Christmas (resolved late, Dec 5 13:32 UTC; named winner, not "Other") | yes |
| 1519084 | #1 | Dec 11 | Dec 4-10 | - | **no: open, week not finished, 1 of 7 stream days on disk** |
| 1519085 | #2 | Dec 11 | Dec 4-10 | - | **no: same** |

6 events, 3 weeks, all fee-flagged, no "Other" outcome. 677 grid rows per timing; all had a prediction from every
model (0 warnings). Coherent-book events out of 6 by days_known 0..6: fast 2/2/3/6/5/5/5, kworb 2/4/4/6/5/6/6.

## 3. Probability metrics against the market mid (coherent rows)

Log loss, model vs mid; difference = model - mid, negative = model better. p = sign-flip over 3 weeks.

| model, timing | fast (upper bound) | kworb | both feeds pooled | weeks model better (pooled) | p |
|---|---|---|---|---|---|
| **m3, base (verdict)** | 0.0682 vs 0.0927, -0.0245 | 0.0469 vs 0.0569, -0.0100 | **0.0566 vs 0.0731, -0.0166** | 3 of 3 | 0.25 |
| m3, late | 0.0496 vs 0.0575, -0.0079 | 0.0422 vs 0.0503, -0.0081 | 0.0459 vs 0.0539, -0.0080 | 3 of 3 | 0.25 |
| m1, base (reference) | -0.0288 | +0.0091 | 0.0651 vs 0.0731, -0.0080 | 2 of 3 | 0.75 |
| m2, base (reference) | -0.0360 | +0.0062 | 0.0602 vs 0.0731, -0.0129 | 2 of 3 | 0.75 |
| mid, base (sanity) | 0 | 0 | 0 | - | - |

Rows: base 213 fast + 257 kworb; late 241 + 239. Brier, pooled, base: m3 0.0159, m1 0.0173, m2 0.0148, mid 0.0198.

m3 - mid by week (base, coherent rows):

| week ending | fast | kworb | pooled | #1 event, pooled | #2 event, pooled |
|---|---|---|---|---|---|
| 2026-11-19 | -0.0216 | -0.0178 | -0.0196 | -0.0261 | -0.0127 |
| 2026-11-26 | -0.0588 | -0.0102 | -0.0296 | -0.0409 | -0.0071 |
| 2026-12-03 | -0.0068 | -0.0046 | -0.0057 | -0.0034 | -0.0084 |

- m1 and m2 were worse than the mid on kworb, and worse on both feeds in the holiday week 2026-12-03 (pooled
  +0.0146 and +0.0203).
- Fast-feed prediction against the mid 5.75 hours later: m3 +0.0177, m1 +0.0035, m2 +0.0059 (184 rows). No model
  beat the later mid, as on training. The mid itself improved by 0.0429 over those hours.
- On all priced rows (677, incoherent books included) m3 is -0.0200 pooled; m1 +0.0043; m2 -0.0072.

## 4. Trades under the frozen rule

Yes side, threshold 0.05, quote trigger, tape fills only, 25% participation, $100 cap, held to resolution, net of
fees. No interval: 1 or 2 weeks per cell.

**m3, base (verdict feed kworb; fast is the upper bound):**

| feed | event | market | decision (UTC) | days known | p_model | mid | fill price | cost | won | P&L |
|---|---|---|---|---|---|---|---|---|---|---|
| kworb | 1380701 (#2, Nov 20) | Stop The Wedding! | Nov 19 20:15 | 6 | 0.981 | 0.882 | 0.924 | $16.17 | yes | +$1.32 |
| fast | 1434539 (#1, Nov 27) | Flower In A Hurricane | Nov 24 14:30 | 4 | 0.439 | 0.130 | 0.331 | $10.68 | yes | +$21.50 |

**m3, late:**

| feed | event | market | decision (UTC) | days known | p_model | mid | fill price | cost | won | P&L |
|---|---|---|---|---|---|---|---|---|---|---|
| kworb | 1434539 (#1, Nov 27) | Flower In A Hurricane | Nov 25 02:00 | 4 | 0.888 | 0.760 | 0.782 | $28.28 | yes | +$7.80 |
| kworb | 1434540 (#2, Nov 27) | Stop The Wedding! | Nov 26 02:00 | 5 | 0.964 | 0.879 | 0.908 | $4.52 | yes | +$0.45 |

Fast, late: 0 trades.

**Totals, all five calls:**

| model, timing | kworb: trades / wins / stake / P&L | fast (upper bound): trades / wins / stake / P&L |
|---|---|---|
| **m3, base** | **1 / 1 / $16.17 / +$1.32 (+0.08 per $)** | 1 / 1 / $10.68 / +$21.50 |
| m3, late | 2 / 2 / $32.79 / +$8.26 (+0.25 per $) | 0 |
| m1, base | 0 | 5 / 2 / $118.68 / +$53.64 |
| m2, base | 1 / 0 / $0.90 / -$0.91 | 5 / 2 / $118.68 / +$53.64 |
| mid, base | 0 | 0 |

- m1 and m2 took the same five fast-feed fills (both models cleared the limit on the same rows; the fill is set by
  the tape). $61.55 of the +$53.64 is one position: Flower In A Hurricane #1, Nov 24 14:30, $100 at 0.618. Without
  it the other four lose $7.91 on $18.68.
- All fast-feed P&L of all models sits in week 2026-11-26, on the day-4 print of one song.

## 5. What this does and does not show

- It does not show a tradable edge. One kworb position worth +$1.32 is not evidence.
- It does not contradict the candidate either: nothing lost money on the verdict feed, and m3's forecast beat the
  mid in every week.
- The pattern matches training: any dollar result is on the unobserved fast feed, in one week, in one market.
- Recommended reading for the report: "no trade" remains the conclusion; m3's forecast gain is the only item worth
  following as more weeks resolve (a forward test of at least 10 weeks is needed before an interval exists).

## 6. Caveats specific to this run

- FREEZE.md carries the stamp "02:05 UTC"; its file time is 01:59:48 UTC. The first holdout file (grid and mid
  predictions) was written 02:00:16 UTC and the first scoring call was logged 02:05:42 UTC, so the freeze preceded
  every holdout step. FREEZE.md was not edited afterwards.
- Predictions were produced first (no outcomes read), scoring second; both stages ran once.
- Days 2026-11-30..12-03 of the last week are kworb values, not official ones (token expired). Rockin' Around The
  Christmas Tree's daily sum is 0.97% under its weekly total in that week.
- Four of the six events have little contested flow: $22-$831 of contested taker dollars in events 1380701,
  1380702, 1469979, 1469996 (the two Nov 27 events have $5,378 and $2,383).
- `comparisons_log.csv` now has 366 rows, 10 with `holdout_run` True (5 calls x 2 feeds).
- The per-week table of section 3 was computed in `holdout_b_score.py` from the same rows and the same clipping
  (EPS 0.001) as `evaluate()`; pooled values agree with `prob_metrics_*.csv`.

## 7. Files

- `strategy/report/FREEZE.md`, `frozen_spec.json`, `_hashes_at_freeze.json`, `_hashes_before_scoring.json`,
  `_hashes_after_holdout.json`
- `strategy/report/holdout_a_predict.py` (predictions), `holdout_b_score.py` (scoring)
- `strategy/report/holdout/`: `preds_<model>_<timing>.parquet`, `prob_metrics_*`, `forecast_by_week_*`,
  `trades_*`, `trade_summary_*`, `calibration_*`, `later_mid_*`, `coverage_*`, `meta_*.json`, `report_*.txt`,
  `holdout_events_scope.csv`, logs
- `strategy/backtest/out/decision_grid_HOLDOUT.parquet`, `decision_grid_HOLDOUT_late.parquet` (new output files)
