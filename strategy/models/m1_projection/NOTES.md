### Model notes (m1_projection)

Week-to-date projection with a simulated remainder (20,000 joint draws, walk-forward residual pools, walk-forward
temperature calibration); method in `README.md`. Stream-only: it never reads a price.

Changes made in the review resolution (2026-12-07): none to the model logic. The raw-prediction cache is now one
file per timing scenario and cell policy (`raw_train[_<timing>][_mask].parquet`). All inputs come through
`backtest.pit`, so the model inherits the pit fixes (weekly chart of a late-published week, recent `derived_approx`
history cells, the restated 2025-12-24 cell, no rows revealing a later listing).

Known problems carried over from version 1 (unchanged, not tuned after seeing outcomes):
- The holdout path of `predict()` has never been run.
- days_known 0 is a persistence model; it misses level jumps (End of Beginning, week of 2026-01-02, got 0.000).
- Crude holiday profile from seasons 2023 (sparse) and 2024; non-holiday songs get only widened residuals around
  Christmas.
- A leader that Polymarket has not listed yet counts as "Other"; a re-entering catalogue song is classed as a debut
  when it first appears in the daily panel (which starts 2025-09-19).
- The model was inspected against outcomes (no prices) on the training set before its first evaluation.
