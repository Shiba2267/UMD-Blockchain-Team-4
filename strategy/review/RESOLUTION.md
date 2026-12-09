# Review resolution - harness version 2 and re-run of all models (training events only)

Written 2026-12-08 02:00 UTC (2026-12-07 local). Scope: `strategy/backtest/` and `strategy/models/`. The holdout
(8 events, weeks after 2026-11-13) stayed sealed: nothing was predicted, scored, fitted on or looked at, and the open
`spotify_global` order books (which belong to holdout events) are no longer read by the cost table.

## 1. Outcome in five lines

1. All 23 findings were real. 21 are fixed at the root (harness first, models second); 2 cannot be fixed with the
   data that exists (the two feed release times were never observed) and are handled by labelling and by a timing
   sensitivity that every model now has to pass.
2. **No model has a tradable edge on the training events.** Neither pre-declared primary cell is distinguishable
   from zero for any model, and no secondary trading cell survives the Holm adjustment.
3. The version-1 dollar results came from three mechanisms that no longer exist: fallback fills without a print
   (one $3.10 position at 1c was worth about +$300 by itself), a 60-minute VWAP that handed the simulation the average
   price of the move it was supposed to predict, and 100% participation.
4. What the tape would actually have filled is small: $33 to $237 of total stake per model and feed over the whole
   training year under the primary rule.
5. Leakage tests: 12 of 12 pass (`strategy/review/resolution/logs/tests_final.log`).

## 2. What was pre-declared before any version-2 number existed

Fixed in `backtest/evaluate.py` (`PRIMARY_RULE`, `PRIMARY_FEED_TRADING`) and in `backtest/report.py` (the list of
`evaluate()` calls, identical for every model) before the first version-2 run:

- **Primary forecast cell:** log-loss difference model - mid, coherent rows, both feeds pooled as one weekly cluster.
- **Primary trading cell:** P&L per dollar staked, kworb feed, threshold 0.05, quote trigger, tape fills only, 25%
  participation, $100 stake.
- Everything else is secondary and carries a Holm-adjusted p. The fast feed is an upper bound and is never primary.
- Suite per model: 16 base cells (4 thresholds x 4 rules), masked cells (2), three later decision times (9), fills
  only after the first post-release print (2), nested variants.

One smoke run was made before the suite: the old rank-rule predictions through the new harness on the fast feed
(not logged; its numbers equal the logged rank-rule run).

## 3. Before / after headline numbers

"Before" = version 1 as reported to the reviewers (files in `strategy/review/before/`), threshold 0.05, quote
trigger, fallback fills allowed, 100% participation, percentile-bootstrap intervals. "After" = version 2, threshold
0.05. Log-loss difference is model - mid on coherent rows (negative = model better). Intervals are 95%; after: week-
cluster t intervals, none below 10 weeks. 64 events, 48 weeks, 2,430 fast + 2,668 kworb coherent rows in both.

### Forecast

| model | before, fast | before, kworb | after, both feeds pooled (PRIMARY) | after, fast (upper bound) | after, kworb |
|---|---|---|---|---|---|
| baseline_mid | 0 | 0 | 0 (log loss 0.0539) | 0 (0.0557) | 0 (0.0521) |
| baseline_rank_rule | +0.0453 (+0.0226..+0.0654) | +0.0535 (+0.0327..+0.0747) | +0.0496 (+0.0285..+0.0707), p 0.0002: worse than the mid | +0.0453 (+0.0236..+0.0670) | +0.0535 (+0.0317..+0.0754) |
| m1_projection | -0.0019 (-0.0232..+0.0148) | +0.0108 (-0.0060..+0.0263) | +0.0047 (-0.0129..+0.0224), p 0.61 | -0.0019 (-0.0214..+0.0176) | +0.0108 (-0.0060..+0.0276) |
| m2_dynamics | -0.0081 (-0.0326..+0.0110) | +0.0012 (-0.0185..+0.0175) | -0.0033 (-0.0237..+0.0172), p 0.78 | -0.0081 (-0.0308..+0.0145) | +0.0012 (-0.0175..+0.0199) |
| m3_market_blend | -0.0049 (-0.0072..-0.0022) | -0.0011 (-0.0066..+0.0080) | -0.0029 (-0.0081..+0.0023), p 0.32 | -0.0049 (-0.0074..-0.0023) | -0.0011 (-0.0091..+0.0070) |

The point estimates did not move: the pit fixes change almost no prediction under the default cell policy. What
changed is the primary cell (pooled) and the reading of the fast column (section 4, F01/F17/F18).

### Trading

| model | before, fast | before, kworb | after, kworb PRIMARY (tape only) | after, fast, same rule (upper bound) | after, with fallback fills (fast / kworb) |
|---|---|---|---|---|---|
| baseline_mid | 0 trades | 0 trades | 0 trades | 0 trades | 0 / 0 trades |
| baseline_rank_rule | 37 trades, +$400 on $948, per $ +0.42 (-0.25..+1.19) | 39 trades, +$326 on $785 | 6 trades, 6 weeks, 3 wins, -$37 on $72, per $ -0.51, p 0.56 | 14 trades, 12 weeks, +$65 on $150, per $ +0.43 (-0.46..+1.33); ex largest market +$9 | 22 trades, +$22 on $401 (-0.41..+0.52) / 23 trades, +$105 on $470 (-0.36..+0.81) |
| m1_projection | 50 trades, +$409 on $849, per $ +0.48 (-0.33..+1.30) | 53 trades, +$0 on $765 | 11 trades, 8 weeks, 5 wins, +$15 on $33, per $ +0.47, p 0.32; ex largest market +$4 | 16 trades, 14 weeks, +$344 on $206, $ CI -77..+765, per $ +1.67 (+0.77..+2.56), p 0.020, Holm 0.72; ex largest market +$161; decision at 15:00 / 15:30 / 17:00: +$120 / +$32 / +$25 | 26 trades, +$234 on $462 (-0.14..+1.16) / 26 trades, +$110 on $449 (-0.65..+1.14) |
| m2_dynamics | 40 trades, +$217 on $984, per $ +0.22 (-0.22..+0.60) | 49 trades, +$28 on $764 | 10 trades, 9 weeks, 5 wins, +$12 on $38, per $ +0.31, p 0.50; ex largest market +$0 | 12 trades, 12 weeks, +$263 on $237, per $ +1.11 (-0.07..+2.29), p 0.034, Holm 1.0; decision at 15:00 / 15:30 / 17:00: +$179 / +$51 / +$24 | 22 trades, +$183 on $508 (-0.25..+0.97) / 27 trades, +$33 on $485 (-0.70..+0.84) |
| m3_market_blend | 16 trades, +$193 on $616, per $ +0.31 (-0.37..+1.18) | 21 trades, +$197 on $639, per $ +0.31 (-0.06..+0.67) | 4 trades, 4 weeks, 4 wins, +$159 on $118, per $ +1.34, p 0.12; ex largest market +$7 on $18 | 5 trades, 5 weeks, +$162 on $118, p 0.56; ex largest market -$6 on $70 | 11 trades, +$214 on $268 (-0.45..+2.04) / 13 trades, +$188 on $343 (-0.18..+1.28) |

No interval is printed for the primary kworb cells because each has fewer than 10 weeks; the sign-flip p is exact.
The only cell in these tables whose interval excludes zero is m1 fast per dollar, and it is (a) on the upper-bound
feed, (b) a linearised ratio interval with one dominant week (its dollar interval is -$77..+$765), (c) not
significant after Holm, and (d) gone when the decision is 60 minutes later (+$32 on $120, per $ +0.27, -0.12..+0.66).

Full tables: `strategy/models/<model>/RESULTS.md`; one row per model x feed x threshold x rank market:
`strategy/backtest/out/train_scoreboard.csv` (80 rows); pooled and timing rows: `train_scoreboard_pooled.csv`.

## 4. Findings

Disposition is one of: FIXED, NOT A DEFECT, CANNOT FIX (+ consequence). "Reproduced" says how the finding was
confirmed. The version-1 `pit.py` was patched before a copy was kept, so the four pit findings (F03, F04, F05, F08)
are confirmed from the reviewers' scripts and output in `strategy/review/leakage/` plus a post-fix check
(`review/resolution/t07_repro_pit.py`, log `review/resolution/logs/repro_pit.log`) rather than by a before/after run.

| # | finding | reproduced | disposition | what was done, and what it changed |
|---|---|---|---|---|
| F01 | Fast-feed release 14:15 / decision 14:30 was never observed; results are an upper bound; need 15:30 / 17:00 sensitivity, fills after the first post-print fill, split by "largest repricing after the decision" | Yes: the mid improves by 0.0115 log loss (+0.0017..+0.0213) between the fast and the kworb decision time of the same day | CANNOT FIX the missing observation; FIXED the reporting | Consequence: the fast feed is labelled an upper bound everywhere and is not a primary cell. `grid.TIMINGS` adds d30 (15:00), d60 (15:30), late (17:00); every model is re-run on each. `Rule(after_first_print_fill=True)`. Segments `repricing_after_decision` / `ex_repricing_after_decision` from `out/day_jumps.csv`. Result, fast log-loss difference base -> late: m1 -0.0019 -> +0.0079; m2 -0.0081 -> -0.0016; m3 -0.0049 (excludes zero) -> -0.0008 (-0.0059..+0.0044) |
| F02 | kworb 20:00 is optimistic; need a D+2 02:00 variant | Yes (reviewer's observed kworb update times; not re-measured, no extra requests to kworb) | CANNOT FIX the missing observation; FIXED the reporting | Timing `late` scores kworb at D+2 02:00. kworb log-loss difference base -> late: m1 +0.0108 -> +0.0139; m2 +0.0012 -> +0.0053; m3 -0.0011 -> +0.0001. Primary rule at late: m1 +$22 on $54, m2 -$0 on $18, m3 +$24 on $58 |
| F03 | `daily_history` marked `derived_approx` cells of earlier weeks `pit_safe` and exempt from the mask | Yes (reviewer file `leakage/out/history_approx_kept_under_mask.csv`) | FIXED | A `derived_approx` history cell is settled only when its week's chart is public AND week end + 14 days (the last day the interpolation used) is knowable. Check: all 1,101 such cells of the training weeks are `pit_safe` False / masked at week end + 4 days and settled at + 15 days. Effect under mask: m1 and m3 unchanged to 0.0003; m2 pooled -0.0033 -> +0.0025 (fast -0.0081 -> -0.0024, kworb +0.0012 -> +0.0071): m2's point advantage rested partly on these cells |
| F04 | Weekly chart treated as knowable at week end + 2 days even in the late-published week 2026-03-05 | Yes | FIXED | `pit.weekly_knowable_time()` = max(week end + 2 days, resolution time, + 1 day on a late-chart resolution). 2026-03-05 is now knowable from 2026-03-09 07:19 UTC; `weekly_history` at 2026-03-07 12:00 ends at 2026-02-26 |
| F05 | Restated cell (2025-12-24, Last Christmas) `pit_safe` True under the fast feed | Yes | FIXED | fast / keep: 22,664,241 with `pit_safe` False; fast / mask and kworb: the printed 24,488,959 |
| F06 | Spread table used sealed-holdout `spotify_global` books | Yes: the version-1 table had 53 tokens in the lowest bucket, the rebuilt one 36 | FIXED | Books of Billboard and Spotify US only; table frozen in `out/spread_table.csv`; test 10 asserts no holdout token and no rebuild |
| F07 | m2 `_pm_debut_samples` iterated a set: predictions depended on PYTHONHASHSEED | Yes (code reading; the pre-fix model was not re-run) | FIXED | `sorted(listed)`; `backtest.run_model` pins PYTHONHASHSEED=0. Check: processes with seeds 1 and 12345 reproduce the stored predictions with max difference 0.0 (252 rows, `t03_m2_repro.py`) |
| F08 | `streams_known` passed panel "missing" rows of songs not yet listed (event 290185): reveals the later listing | Yes | FIXED | Such rows are dropped in `streams_known` and `daily_history` until the song's first listing. Check: 0 such rows over the 14 decision times of event 290185 |
| F09 | CRITICAL: fallback fill of $3.10 at 1c on market 5219996 (event 1121443) drives the rank-rule and m2 dollars | Yes: version-1 rank rule, fast: $3.10 at 0.0105, +$292 of a total of +$400; kworb +$307 of +$326 | FIXED | Fallback is off by default; when switched on it needs a mid of at least 0.05, taker fills on both sides in the previous 24 hours, and is capped at min($25, touch size). That position cannot occur. Rank rule after: fast +$65 (tape only), +$22 (with fallback) |
| F10 | CRITICAL: 60-minute VWAP fill takes the informed sweep at 100% participation; fast results vanish at +30 / +60 minutes | Yes: m1 fast primary +$344 -> +$120 (15:00) -> +$32 (15:30) -> +$25 (17:00) | FIXED | `fills.py`: fills in time order at each fill's own price, only below the limit, 25% participation. Timing sensitivity is part of the fixed suite. The remaining fast numbers still depend on the first minutes after an unobserved release (F01) |
| F11 | Quote trigger filled at the future VWAP without re-checking the price | Yes | FIXED | The limit `p_model - threshold` is checked on every fill; test 11 reprices all 119 Yes and 97 No tape positions from the raw tape and asserts none is above its limit |
| F12 | Spread <= 0.5 filter biases the fallback spread low; need a tradability proxy, a tape taker-cost floor and a tape-only headline | Yes | FIXED | Half spread = max(book median, training-tape median taker cost by side and fee regime); proxy `n_taker_buy/sell_prior24h` (1,544 of 5,098 coherent rows qualify); headline is tape only. Fallback-only positions lose or are noise: m1 fast -$107 on $257, rank rule fast -$43 on $257 |
| F13 | One market carries everything; report ex largest market / week; lead with dollar-weighted numbers | Yes | FIXED | Segments `ex_largest_position`, `ex_largest_market`, `ex_largest_week`, leave-one-week-out range. Examples: m3 kworb primary +$159 -> +$7 without its largest market; m3 fast +$162 -> -$6; m1 fast +$344 -> +$161 |
| F14 | Day-1 first-print cell is a few December 2025 holiday rows; state capacity and pre / post | Yes | FIXED | `baseline_audit_section3.csv`: all 17 rows +18.7c; without the 2025 holiday weeks 13 rows, +6.9c (-0.3..+15.1); post-fee 6 rows, +3.0c; tape capacity $339 in total, +$37 |
| F15 | No-side buying was claimed but never exercised | Yes | FIXED | Test 11 exercises the No path (97 positions). No model result uses No positions, and the README now says so; the claim is limited to "implemented and tested" |
| F16 | "Excluding the two largest events" (by volume) does not remove the drivers; need influence-based leave-outs and ex week 2026-10-08 | Yes | FIXED | `ex_2_most_influential_events`, `ex_2_most_influential_weeks`, `ex_week_2026-10-08`, in both the probability and the trading tables; the volume-based split of convention 8.10 is kept beside them |
| F17 | m3 "works on the fast feed only" is unsupported; pooled week-clustered estimate is -0.0029 with an interval spanning zero | Yes, exactly: -0.0029 (-0.0081..+0.0023), p 0.32 | FIXED | Pooled is the primary cell; the claim is withdrawn in `m3_market_blend/NOTES.md` and `RESULTS.md`. The fast / kworb contrast is one week (2026-10-08): without it kworb is -0.0049 (-0.0072..-0.0025) |
| F18 | Fast results are conditional on an unobserved release; compare fast predictions with the later mid | Yes | CANNOT FIX the missing observation; FIXED the reporting | Table `later_mid`: against the mid 5.75 hours later no model is ahead: m1 +0.0033 (-0.0102..+0.0167), m2 +0.0005 (-0.0147..+0.0156), m3 +0.0062 (-0.0043..+0.0167). m3's fast gain sits on decisions followed the same day by the market's main repricing: -0.0251 on 232 rows against -0.0027 (-0.0062..+0.0007) on the other 2,198 |
| F19 | Percentile-bootstrap intervals are degenerate under about 10 clusters | Yes: version 1 printed intervals for cells with 3 weeks | FIXED | Week-cluster t interval only with at least 10 weeks (test 12); sign-flip p (exact up to 14 weeks); Clopper-Pearson for win rates; bootstrap kept in `*_boot_*` columns for comparison only |
| F20 | The comparison count understates the search (about 1,230 intervals against 68 logged rows) | Yes | FIXED | The log records `n_intervals`, `timing` and `harness_version`. Now: 68 version-1 rows + 288 version-2 rows (144 calls), 36,660 intervals computed in version 2. Primary cells pre-declared; Holm p on every secondary cell |
| F21 | Day-1 cell needs an ex-holiday value and a family-adjusted p | Yes | FIXED | t-test p 0.018, Bonferroni over the 18 cells 0.32; ex-holiday +6.9c (-0.3..+15.1). Not significant |
| F22 | Calibration bins count rows, not markets | Yes | FIXED | `n_markets`, `n_market_wins`, `market_binom_p` (one observation per market) in every calibration table |
| F23 | The unweighted per-share mean misleads; lead with P&L per dollar | Yes | FIXED | Tables lead with P&L per dollar and total dollars; per share is a secondary column with the median stake and the share of trades under 10c beside it |

## 5. What is still weak (not hidden by the fixes)

- The per-dollar interval is a linearised ratio interval. With one dominant week it is too narrow; the dollar
  interval and the leave-out rows are the honest reading. m1's fast cell is the example.
- 25% participation is an assumption, and so is the cost table (two days of books from other families plus a tape
  floor in buckets that rest on one or two tokens).
- Stakes are tiny. The median stake obtained per trade under the primary rule is $2 to $9. Even a real edge of this
  size would be worth tens of dollars a year at these fills.
- One week (2026-10-08, a 1-2% longshot won) moves every pooled number; both versions of each number are reported.
- The holdout path of each model's `predict()` has never been executed.
- Before-numbers were produced on a daily panel that was rebuilt once afterwards (2026-12-07 03:46 UTC); the
  unchanged log-loss point estimates show that this did not matter.
- m3 reads the mid, so it is re-fitted on each timing grid; m1 and m2 do not read prices, so their predictions
  differ across timings only through markets listed between the decision times.

## 6. Files

- Harness: `backtest/pit.py`, `grid.py`, `fills.py` (new), `evaluate.py` (rewritten), `baselines.py`, `report.py`
  (new), `run_model.py` (new), `scoreboard.py` (new), `tests/test_leakage.py` (12 tests), `README.md`.
- Models: `models/<m>/model.py` (m2: sorted iteration; m1: one raw cache per timing and policy; m3 unchanged),
  `run_predict.py`, `run_eval.py`, `NOTES.md`, `RESULTS.md`, `results/`, `preds_variants/`, `v1_archive/`.
- Outputs: `backtest/out/train_scoreboard.csv`, `train_scoreboard_pooled.csv`, `comparisons_log.csv`,
  `spread_table.csv`, `day_jumps.csv`, `decision_grid[_d30|_d60|_late].parquet`, `baseline_audit_section3*.csv`,
  `baseline_late_favourite.csv`.
- Before state: `review/before/`. Resolution scripts and logs: `review/resolution/`.
