
## 7. Is there evidence of an edge? (blunt)

**No.** On the rows that matter (coherent books) the model is statistically indistinguishable from the market mid:
log loss 0.0476 vs 0.0557 on the fast feed (difference -0.0081, 95% CI -0.033..+0.011, 2,430 rows, 48 weeks) and
0.0533 vs 0.0521 on the kworb feed (+0.0012, CI -0.019..+0.018, 2,668 rows). With the 1.4% of stream cells that are
not strictly point-in-time masked, the fast-feed difference shrinks to -0.0024 and the kworb one worsens to +0.0065,
so even the sign is not established. The simulated P&L is positive at every threshold (+2.5c to +6.3c per share)
but **every one of the 16 confidence intervals spans zero**, the dollar intervals span zero, the positions are tiny
(total stake $500-1,100 over 27-65 trades in 19-32 weeks), 75-90% of them are priced with the fallback spread and not
with a real fill, and on tape fills only the result is +0.0c to +14.1c on 3-13 trades, every interval spanning zero
(lower bounds -3c to -20c). The naive rank-rule baseline of the harness earns as much or more (+7.6c fast, +11.1c kworb) with the same
caveats, so the dynamics model adds no demonstrable trading value over "buy the leader". After the two largest
events are removed the fast-feed 0.05 result falls from +6.2c to +4.5c; after 2026-04-10 (fees on, thin books) the
dollar P&L is about zero or negative at thresholds 0.03 and 0.05.

What the model does show, without reaching significance:
- It is a competent probability model: unlike the rank rule (log loss +0.045 worse than the mid, CI excluding
  zero) it is on a par with the mid, and its stream forecasts are well calibrated (p10-p90 interval covers 80-87%
  of realised weekly totals for incumbent, catalyst and debut songs).
- On **all priced rows** (incoherent books included) it beats the mid clearly on the fast feed (-0.037, CI
  -0.060..-0.015) and marginally on kworb (-0.019, CI -0.038..+0.000). That mostly says that mids of empty books
  are bad probabilities (audit row 10), not that the difference can be traded: convention 8.3 excludes those rows.
- **Holiday weeks** (6 events, Dec 2025 season): log loss 0.078 vs 0.114 (fast, CI -0.105..+0.030); the model's top
  pick won at 86% of decision points against 67% for the market favourite (CI of the difference -6..+51 points).
  This is the audit's December 2025 observation again, on the same six weeks, one season. It is the only regime
  where H4 looks promising and it cannot be confirmed on this sample.
- **Release weeks** (17 events, 13 weeks): the model is *worse* than the mid (fast +0.014, CI -0.016..+0.045; kworb
  +0.022, CI +0.001..+0.048). Debut decay curves fitted on earlier debuts do not beat the crowd; the crowd prices
  debut decay better than a pooled multiplier does (example: week of 2026-01-23, Aperture opened with 12.5M on
  Friday, the model gave "Other" 0.90 after one day, End of Beginning won).
- **Close weeks** (decisive margin under 5%, 19 events): fast -0.015 (CI -0.056..+0.026), kworb +0.002. Nothing.
- By days_known nothing is significant; days_known 0 is worse than the mid (+0.033), days 1-3 slightly better on
  the fast feed, and the kworb feed loses the small late-week advantage the fast feed has (days 5-6).

H4 as stated ("decay curves predict crossovers better than the market") is **not supported** on the training
events. The fast-feed point estimate is favourable, the kworb one is zero, and a 48-week sample cannot separate
either from no edge. If anything is carried forward it should be the holiday-ramp engine as a pre-registered
hypothesis for the December holdout weeks, not the model as a whole.

## 8. Development log, assumptions and known problems

Development (all before the first `evaluate()` call; no model-vs-price number existed while the model changed):
- Three full "keep" prediction runs and one "mask" run. Between runs I inspected stream-forecast coverage (realised
  weekly totals vs the simulated interval) and the model's "Other" probability per event next to the outcome
  labels (winner, `other_won`, listing times). Outcome labels of training events were therefore seen during
  debugging; prices and mids were not.
- Fixes made after those inspections (structural, not parameter tuning): (1) debut detection bug (almost no debuts
  were found); (2) error scales of the seasonal engine measured as residual changes over 1-7 days with a robust
  scale; (3) unlisted songs absent on a full-Top-200 day are bounded by that day's #200 instead of imputed at their
  run-rate; (4) songs trending more than 25% away from the chart's median week-over-week change use the run-rate
  engine instead of the week-over-week baseline (the baseline double-counts growth); (5) a song back on the chart
  after 28+ days away is treated like a debut. Thresholds such as 25%, 28 days and all inflation factors were set
  once and not searched.
- The constants at the top of `model.py` (model-error floor, late-chart prior, inflation factors, shrinkage
  counts, phantom-debut thinning, seasonal floors) are judgement calls fixed before the evaluation. They were not
  optimised, and they are not validated either.

Deviations from the task's approach text:
- Debut decay multipliers are computed from `pit.daily_history` (earlier top-50 debuts, walk-forward), not from
  `calendar/debuts_daily_first14.csv`: same underlying panel, but point-in-time and with the repaired cells.
- Incumbent decay comes from daily analog weeks of the panel (2025-10 onward), not from the weekly charts. The
  weekly history 2023+ is used only for the prior on a listed song that has never charted and for the "unseen new
  release" outcome at days_known 0.
- `calendar/catalysts.csv`: artist-level match only, 11 event types, usable from min(first_listed_snapshot, date).
  Analog weeks use every catalyst that happened (hindsight-free for the past, but an unannounced catalyst is a
  feature the target week cannot have at days_known 0). `releases.csv` is used only for the catalogue flag.
- No separate "catalyst bump" trajectory: a catalyst song gets a shrunk mean shift (which came out within +-3%)
  and 25% wider residuals. The calendar adds almost nothing measurable.

Known weaknesses:
- No Halloween (or other one-day holiday) seasonality: in the week of 2026-10-30 the model projected Thriller's
  31 October spike through the week ("Other" 0.64 / 0.52 at days_known 2).
- Debut pool is thin and clustered early on (8 complete Friday debuts in December 2025, most from one album);
  early debut forecasts are over-confident.
- Holiday engine: fitted on two prior seasons (three for the holdout); realised totals were never above the
  model's p90 and below p10 in 16% of 140 rows (20 song-weeks), i.e. a mild upward bias.
- Post-debut week 2 songs (5 song-weeks) fell below p10 in 32% of rows.
- New-release prior is very wide (median absolute log error 0.66 on 14 song-weeks).
- Songs listed later in the week are "Other" until listed; at those decision times the model correctly puts little
  on the listed songs, which helps log loss on rows the market also prices low.
- The feed times, the weekly-chart knowability lag and the final-print assumption are the harness's assumptions.
- `derived_approx` cells: 100 of 7,311 predictions (9 events) move by more than 0.01 when they are masked.

Harness notes (nothing in `strategy/backtest/` was edited):
- `backtest/evaluate.py` lines 285-293 (`_append_log`): the comparison number is "rows in the file + 1" read
  before the append; several model agents write the same log concurrently (it held 50 rows when this model started
  and 68 when it finished), so numbers can collide or interleave. Counts in section 6 are this model's own rows.
- `pit.streams_known` adds explicit `missing` rows only for listed songs; an unlisted song that is absent on a
  knowable day has no row. Worked around in `model.py` (bounded by that day's #200 when `day_has_full_top200`).

## 9. Files and how to run

- `model.py`: `predict(event_ids, holdout_unlock=None, approx_policy="keep")`. For the holdout phase call it
  unchanged with the harness unlock phrase; analog pools, debut pools, the seasonal fit and the label-based rates
  stop at `TRAIN_END = 2026-11-12`, the event's own features use everything knowable at the decision time.
- `run_predict.py [keep|mask]` writes `preds.parquet` / `preds_mask.parquet` (about 5 minutes each).
- `run_eval.py` runs the fixed evaluation list and writes `RESULTS_auto.md` and `out/` (prob_metrics.csv,
  calibration.csv, segment_metrics.csv, favourite_accuracy.csv, stream_forecast_by_regime.csv, trade_table.csv,
  trades_<trigger>_<threshold>.csv, trade_summary_*.csv, event_pnl_exec_05.csv, scored_rows.parquet).
  Re-running it appends 18 more rows to the comparisons log.
- `preds.parquet` columns: event_id, market_id, feed, days_known, p_model, plus p_sim, p_other, p_late, lam,
  engine, regime, wtd_known, total_p10/p50/p90, seg_release, seg_holiday, sim_top_p, top_unlisted_key/p.
- `dev/`: exploration and debugging scripts used during development.
