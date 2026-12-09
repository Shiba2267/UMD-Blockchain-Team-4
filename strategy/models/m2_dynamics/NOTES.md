### Model notes (m2_dynamics)

Regime model: each contender is classified (debut, re-entry spike, post-debut week 2 / weeks 3-4, incumbent,
catalyst, holiday, unseen new release, off chart) and weekly totals are simulated with 20,000 joint draws; pools are
walk-forward and frozen at 2026-11-12. Stream-only: it never reads a price. Columns `seg_release` / `seg_holiday`
flag release and holiday weeks (section 8b).

Changes made in the review resolution (2026-12-07):
- `_pm_debut_samples` iterated a Python set of song keys to build the sample that seeded draws pick from, so
  predictions depended on PYTHONHASHSEED. It now iterates `sorted(listed)`, and `backtest.run_model` pins
  PYTHONHASHSEED=0. Verified: two processes with seeds 1 and 12345 reproduce the stored predictions exactly
  (`review/resolution/t03_m2_repro.py`).
- No other logic change. Inputs come through `backtest.pit`, so the model inherits the pit fixes.

Known problems carried over from version 1 (unchanged):
- All constants at the top of `model.py` are a-priori judgement calls, not validated. Five structural fixes were
  made during development after looking at stream-forecast coverage and outcome labels (no prices).
- Catalyst regime is weak; analog weeks use every catalyst that happened, the target week only rows knowable at t.
- No one-day-holiday seasonality (Halloween week 2026-10-30: Thriller's spike projected through the week).
- Thin debut pool; the holiday engine rests on two prior seasons; post-debut week-2 forecasts are biased upward.
- Songs Polymarket lists later in the week count as "Other" until listed.
- The holdout path of `predict()` has never been run.
