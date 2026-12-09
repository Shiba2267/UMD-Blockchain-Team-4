# FREEZE - final strategy specification, written before the holdout was opened

Frozen 2026-12-08 02:05 UTC. Inputs: `strategy/backtest/out/train_scoreboard.csv`, `train_scoreboard_pooled.csv`,
`strategy/models/*/RESULTS.md`, `strategy/review/RESOLUTION.md`. Training set: 64 events (48 #1, 16 #2), 48 tracking
weeks. At this point no holdout event has been predicted or scored: `backtest/out/comparisons_log.csv` has 356 rows,
0 with `holdout_run`, and no `decision_grid_HOLDOUT*.parquet` exists. Exact parameters: `frozen_spec.json`.
SHA-256 of every harness and model file at this moment: `_hashes_at_freeze.json`. From here on nothing in
`strategy/models/` or `strategy/backtest/` code changes (the holdout run writes only new output files:
`backtest/out/decision_grid_HOLDOUT*.parquet` and five rows per feed in `comparisons_log.csv`).

## 1. Primary conclusion: no trade

**The frozen primary conclusion is "do not trade: the market is efficient to our data".**

| evidence (training, harness v2) | number |
|---|---|
| Forecast, log loss model - mid, coherent rows, feeds pooled, 48 weeks | m1 +0.0047 (-0.0129..+0.0224); m2 -0.0033 (-0.0237..+0.0172); m3 -0.0029 (-0.0081..+0.0023); rank rule +0.0496 (+0.0285..+0.0707) |
| Trading, pre-declared primary cell (kworb, threshold 0.05, tape fills only) | m1 11 trades, +$15 on $33; m2 10 trades, +$12 on $38; m3 4 trades, +$159 on $118 (+$7 on $18 without one market); rank rule -$37 on $72 |
| Secondary cells surviving Holm | none |
| Search size | 144 `evaluate()` calls, 36,660 intervals in v2, plus 68 logged v1 rows |
| Capacity | $33-$237 of total stake per model and feed over the whole year; median stake per trade $2-$9 |

No interval of a pre-declared cell excludes zero. Even if an edge of the measured size were real it would be worth
tens of dollars a year at the fills the tape shows.

## 2. Exploratory candidate rule (unproven)

One rule is frozen so that the holdout has something to score. **Its training interval includes zero. It is a
candidate, not a result.**

| item | frozen value |
|---|---|
| Model | `m3_market_blend`, `predict(ids, variant="full", lam=10.0, approx_policy="keep")`, unchanged code |
| Fitting | walk-forward on training events only; for the holdout every parameter comes from the 64 training events |
| Markets | #1 and #2 events, every named market with a price |
| Feed for the verdict | kworb (day D streams usable from D+1 20:15 UTC). Fast feed reported as an upper bound only |
| Decision times | every grid point, days_known 0..6; base timing for the verdict, `late` (kworb D+2 02:00) as sensitivity |
| Rule | `PRIMARY_RULE`: buy Yes when p_model - (mid + half spread) > 0.05 on a coherent book (sum of mids 0.90-1.10) |
| Sides | Yes only (the No path was never used by a model result) |
| Fill | marketable limit at p_model - 0.05; 25% of each taker fill inside the limit in the next 60 minutes; no print, no trade |
| Stake and caps | at most $100 cost per market per event; one position per market; held to resolution |
| Fees | `shares * 0.01 * p * (1-p)` on fee-flagged events |

Why this rule and not another:

- **Simplest and most conservative.** m3 is a ridge-shrunk logistic blend of the mid with seven features; with no
  information it returns the mid. Its pooled forecast interval is 3-4 times narrower than m1's or m2's, so it is
  the least able to hurt.
- **Not the best cell.** The best trading cell of the grid is m1 on the fast feed (+$344 on $206, Holm p 0.72). It
  is rejected: fast release time unobserved, falls to +$32 at 15:30 UTC, one dominant week. The threshold (0.05),
  trigger, fill rule and stake are the values pre-declared before any v2 number existed; no threshold was picked
  from the 4-value grid.
- **Shrinkage for the search.** m3's kworb cell (+$1.34 per dollar, 4 trades, sign-flip p 0.125) rests on one
  market; without it, +$7 on $18. After 144 calls the shrunk expectation for this rule is zero P&L. The expected
  number of holdout positions is about 0.25 (4 in 48 weeks, 3 holdout weeks).
- No equal-weight average: the three models were never scored as an average on training, so an average would be a
  new, untested rule.
- m1 and m2 are scored on the holdout as references under the same rule. They are not part of the verdict.

## 3. The one holdout run (fixed list, nothing else is run)

Events: every `is_holdout` spotify_global event resolved at run time (expected: title dates November 20, November
27, December 4, #1 and #2 = 6 events, 3 weeks; the two "December 11" events are open and cannot be scored).

| call | model | timing | role |
|---|---|---|---|
| 1 | m3_market_blend | base | verdict |
| 2 | m3_market_blend | late | timing sensitivity (enters the support test) |
| 3 | m1_projection | base | reference |
| 4 | m2_dynamics | base | reference |
| 5 | baseline_mid (p = mid) | base | sanity |

All with `Rule()` = `PRIMARY_RULE` and `holdout_unlock="I_AM_THE_FROZEN_HOLDOUT_RUN"`. No re-tuning and no extra
cells afterwards, whatever the result.

## 4. What the holdout result will mean (written before looking)

Definitions: **D** = log loss(m3) - log loss(mid) on coherent rows, both feeds pooled, base timing. **PNL** = total
dollars, kworb feed, base timing, primary rule.

| verdict on the candidate | condition |
|---|---|
| Supported | all of: D < 0 overall; D < 0 in every scored week; PNL > 0 with at least 3 positions in at least 2 weeks; PNL > 0 without the largest market; kworb `late` P&L >= 0 |
| Contradicted | any of: D > 0 overall with D > 0 in at least 2 weeks; PNL < 0 with at least 3 positions |
| Inconclusive | everything else, including fewer than 3 kworb positions |

- The primary conclusion (no trade) is contradicted only if the candidate is "supported". Otherwise it stands.
- "Stands" is not "proven": three weeks cannot prove efficiency.
- With 3 weeks the harness prints no interval (it needs 10) and the smallest possible two-sided sign-flip p is
  0.25. **No holdout outcome can be statistically significant.** "Supported" would mean "worth collecting more
  weeks", not "trade it".
- The most likely outcome, stated in advance, is "inconclusive, zero or one position".
- Fast-feed, m1 and m2 numbers are reported and do not enter the verdict.
