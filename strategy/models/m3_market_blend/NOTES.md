### Model notes (m3_market_blend)

Conditional logit over the songs listed at the decision time plus an explicit "Other": score = b x log(mid) + six
stream / book features, ridge 10 towards "normalised mid + 2.5% Other"; walk-forward fit on events resolved before t
whose week ended before the target Friday. Nothing was tuned. Because it reads the mid, it is re-fitted on every
timing scenario. `mid_only` (section 8) is the nested model with b and the Other constant only.

Changes made in the review resolution (2026-12-07): none to the model logic. The claim of version 1, "stream
features improve the forecast, on the fast feed only", is withdrawn (see section 1 and section 3 and
`review/RESOLUTION.md`, findings F17 and F01/F18):
- with both feeds pooled as one weekly cluster the difference to the mid is not distinguishable from zero;
- the fast / kworb contrast was one week (2026-10-08): the model gains about 0.005 log loss in most weeks and gives
  it back in the one week where a 1-2% longshot won;
- on the fast feed the gain sits on decisions that were followed, the same day, by the market's main repricing; the
  14:15 UTC release time is not observed, so this cannot be told apart from look-ahead relative to the market.

The former sub-hypotheses are now market-only references in the harness: (i) first print = audit section 3 day-1
cell (`backtest/out/baseline_audit_section3.csv`, with ex-holiday value, pre/post split and obtainable dollars);
(ii) late-week favourite at 0.90-0.98 = `backtest/out/baseline_late_favourite.csv` (Clopper-Pearson bound; no loss in
sample, so no bootstrap interval is quoted).

Known problems carried over from version 1 (unchanged): the first-day projection error scale is large, so the model
barely moves on first-print rows; sigma hits its floor at days_known 6; the "Other" label used for fitting includes
songs listed later in the week; the holdout path of `predict()` has never been run.
