# m2_dynamics - results on the TRAINING events (harness version 2, after the review)

Generated 2026-12-08 01:52 UTC by `python -m backtest.report m2_dynamics`. 7311 grid rows, 64 events, 48 tracking weeks, both feeds. Holdout events (title date after 2026-11-13) were not predicted, scored or looked at. The version-1 results (before the review) are in `strategy/review/before/`; what changed and why is in `strategy/review/RESOLUTION.md`.

Reading rules for every table: intervals are week-cluster t intervals and are printed only for cells with at least 10 tracking weeks; p = two-sided sign-flip test over weeks; Holm = adjusted over all secondary cells of the same evaluate() call. The fast feed is an UPPER BOUND: its 14:15 UTC release time has never been observed. Dollar P&L per dollar staked leads; per-share numbers weight a $2 position like a $100 one. The per-dollar interval is a linearised ratio interval: when one week holds most of the stake it is too narrow, so read it together with the interval of total P&L and the leave-out rows of section 5.

## 1. Verdict and pre-declared primary cells

- **Forecast (primary):** log loss on coherent rows, both feeds pooled and clustered by week: model 0.0506, mid 0.0539, difference -0.0033 (-0.0237..+0.0172) over 48 weeks, sign-flip p 0.78; the model is not distinguishable from the market mid. Leave-one-week-out range -0.0068..+0.0043; the model was better in 23 of 48 weeks.
- Without its two most influential weeks (2026-10-08,2025-12-11): +0.0081 (-0.0036..+0.0198).
- **Trading (primary: kworb feed, threshold 0.05, quote trigger, tape fills only, 25% participation, $100 stake):** 10 trades in 9 weeks, 5 wins, $38 staked in total, P&L $+12, per dollar staked +0.31 (no CI: <10 weeks), sign-flip p 0.50. This is not distinguishable from zero. Median stake obtained per trade $3.7.
- **All 36 pooled trading cells of the base timing** (4 thresholds x 4 rules x 2 feeds, cells with trades): 27 have at least 10 weeks and an interval, 1 of those exclude zero. Smallest sign-flip p: 0.0176 (fast, primary, threshold 0.08), Holm-adjusted over these 36 cells 0.63. Total stake per configuration $23 to $714 over the whole training year.
- **Fast feed, same rule (upper bound, not a result):** 12 trades, $+263 on $237, per dollar +1.11 (-0.07..+2.29), p 0.0342, 10 wins. Without its largest market: 11 trades, $+174 on $185, per dollar +0.95 (-0.41..+2.30), p 0.0684. Without decisions that were followed the same day by the market's main repricing: 9 trades, $+86 on $174, per dollar +0.50 (no CI: <10 weeks), p 0.15. Decision at 15:00 UTC: 12 trades, $+179 on $189, per dollar +0.95 (-0.32..+2.22), p 0.0190. Decision at 15:30 UTC: 9 trades, $+51 on $74, per dollar +0.69 (no CI: <10 weeks), p 0.12. Decision at 17:00 UTC: 14 trades, $+24 on $145, per dollar +0.16 (+0.01..+0.32), p 0.21.
- **Conclusion: no evidence of a tradable edge.** Neither pre-declared primary cell is distinguishable from zero and no secondary trading cell survives the Holm adjustment. Positive fast-feed cells need the unobserved 14:15 UTC release and shrink when the decision is delayed; the stake that the tape would actually have filled is a few hundred dollars over the whole year. Sections 3-6 show how each dollar number depends on the decision time and on single positions.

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

## 2. Probability metrics, model vs market mid on identical rows (base timing)

Difference = model - mid; negative = model better.

| feed | rows | segment | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p | weeks model better | leave-one-week-out range | Brier diff (95% CI) | dropped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | coherent | all | 2430 | 48 | 0.0476 | 0.0557 | -0.0081 (-0.0308..+0.0145) | 0.53 | 1.00 | 27/48 | -0.0123..+0.0005 | -0.0011 (-0.0074..+0.0051) |  |
| fast | coherent | ex_top2_events | 2320 | 46 | 0.0479 | 0.0531 | -0.0051 (-0.0280..+0.0177) | 0.72 | 1.00 | 25/46 | -0.0093..+0.0041 | +0.0004 (-0.0054..+0.0061) | two largest events by taker volume |
| fast | coherent | pre_2026-04-10 | 967 | 20 | 0.0427 | 0.0574 | -0.0147 (-0.0426..+0.0132) | 0.27 | 1.00 | 15/20 | -0.0213..-0.0056 | -0.0059 (-0.0167..+0.0048) |  |
| fast | coherent | post_2026-04-10 | 1463 | 28 | 0.0508 | 0.0546 | -0.0038 (-0.0379..+0.0302) | 0.92 | 1.00 | 12/28 | -0.0105..+0.0111 | +0.0020 (-0.0057..+0.0097) |  |
| fast | coherent | ex_2_most_influential_weeks | 2320 | 46 | 0.0422 | 0.0377 | +0.0045 (-0.0080..+0.0169) | 0.49 | 1.00 | 25/46 | +0.0007..+0.0081 | +0.0015 (-0.0037..+0.0067) | 2026-10-08,2025-12-11 |
| fast | coherent | ex_week_2026-10-08 | 2370 | 47 | 0.0425 | 0.0420 | +0.0005 (-0.0141..+0.0152) | 0.94 | 1.00 | 26/47 | -0.0033..+0.0045 | +0.0001 (-0.0057..+0.0060) | 2026-10-08 |
| fast | coherent | ex_holiday_2025 | 2152 | 43 | 0.0461 | 0.0473 | -0.0012 (-0.0243..+0.0219) | 0.95 | 1.00 | 23/43 | -0.0056..+0.0088 | +0.0019 (-0.0034..+0.0072) | weeks ending 2025-12-04..2026-01-01 |
| fast | coherent | repricing_after_decision | 232 | 17 | 0.1037 | 0.1558 | -0.0521 (-0.1641..+0.0599) | 0.45 | 1.00 | 9/17 | -0.0761..-0.0057 | -0.0103 (-0.0386..+0.0180) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | coherent | ex_repricing_after_decision | 2198 | 48 | 0.0417 | 0.0452 | -0.0035 (-0.0195..+0.0125) | 0.67 | 1.00 | 28/48 | -0.0062..+0.0012 | -0.0002 (-0.0050..+0.0047) | those decisions removed |
| fast | all_priced | all | 3623 | 48 | 0.0815 | 0.1188 | -0.0373 (-0.0610..-0.0136) | 0.0020 | 0.21 | 34/48 | -0.0414..-0.0321 | -0.0101 (-0.0177..-0.0025) |  |
| fast | all_priced | ex_top2_events | 3483 | 46 | 0.0827 | 0.1185 | -0.0359 (-0.0604..-0.0113) | 0.0030 | 0.31 | 32/46 | -0.0401..-0.0304 | -0.0092 (-0.0170..-0.0014) | two largest events by taker volume |
| fast | all_priced | pre_2026-04-10 | 1315 | 20 | 0.0527 | 0.0736 | -0.0208 (-0.0486..+0.0069) | 0.14 | 1.00 | 13/20 | -0.0259..-0.0099 | -0.0068 (-0.0176..+0.0040) |  |
| fast | all_priced | post_2026-04-10 | 2308 | 28 | 0.0979 | 0.1445 | -0.0466 (-0.0809..-0.0123) | 0.0097 | 0.97 | 21/28 | -0.0536..-0.0387 | -0.0120 (-0.0226..-0.0014) |  |
| fast | all_priced | ex_2_most_influential_weeks | 3413 | 46 | 0.0714 | 0.0982 | -0.0268 (-0.0469..-0.0067) | 0.0127 | 1.00 | 32/46 | -0.0309..-0.0229 | -0.0077 (-0.0147..-0.0006) | 2026-07-23,2026-10-08 |
| fast | all_priced | ex_week_2026-10-08 | 3553 | 47 | 0.0767 | 0.1087 | -0.0321 (-0.0539..-0.0102) | 0.0062 | 0.64 | 33/47 | -0.0361..-0.0268 | -0.0095 (-0.0172..-0.0018) | 2026-10-08 |
| fast | all_priced | ex_holiday_2025 | 3294 | 43 | 0.0832 | 0.1168 | -0.0336 (-0.0584..-0.0088) | 0.0102 | 0.99 | 29/43 | -0.0380..-0.0278 | -0.0082 (-0.0158..-0.0005) | weeks ending 2025-12-04..2026-01-01 |
| fast | all_priced | repricing_after_decision | 642 | 29 | 0.1269 | 0.2366 | -0.1097 (-0.1635..-0.0560) | 0.0007 | 0.0795 | 22/29 | -0.1205..-0.0944 | -0.0319 (-0.0470..-0.0169) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | all_priced | ex_repricing_after_decision | 2981 | 48 | 0.0718 | 0.0934 | -0.0217 (-0.0404..-0.0029) | 0.0247 | 1.00 | 33/48 | -0.0247..-0.0170 | -0.0054 (-0.0119..+0.0011) | those decisions removed |
| kworb | coherent | all | 2668 | 48 | 0.0533 | 0.0521 | +0.0012 (-0.0175..+0.0199) | 0.90 | 1.00 | 21/48 | -0.0019..+0.0076 | +0.0016 (-0.0039..+0.0071) |  |
| kworb | coherent | ex_top2_events | 2558 | 46 | 0.0540 | 0.0499 | +0.0041 (-0.0146..+0.0227) | 0.69 | 1.00 | 19/46 | +0.0010..+0.0109 | +0.0029 (-0.0022..+0.0079) | two largest events by taker volume |
| kworb | coherent | pre_2026-04-10 | 1028 | 20 | 0.0458 | 0.0549 | -0.0091 (-0.0364..+0.0181) | 0.48 | 1.00 | 12/20 | -0.0155..-0.0000 | -0.0039 (-0.0144..+0.0066) |  |
| kworb | coherent | post_2026-04-10 | 1640 | 28 | 0.0581 | 0.0504 | +0.0077 (-0.0184..+0.0338) | 0.62 | 1.00 | 9/28 | +0.0029..+0.0186 | +0.0050 (-0.0011..+0.0111) |  |
| kworb | coherent | ex_2_most_influential_weeks | 2548 | 46 | 0.0456 | 0.0341 | +0.0115 (-0.0000..+0.0230) | 0.0562 | 1.00 | 19/46 | +0.0086..+0.0147 | +0.0038 (-0.0009..+0.0084) | 2026-10-08,2025-12-11 |
| kworb | coherent | ex_week_2026-10-08 | 2598 | 47 | 0.0458 | 0.0382 | +0.0076 (-0.0061..+0.0214) | 0.30 | 1.00 | 20/47 | +0.0047..+0.0115 | +0.0023 (-0.0031..+0.0077) | 2026-10-08 |
| kworb | coherent | ex_holiday_2025 | 2390 | 43 | 0.0528 | 0.0453 | +0.0075 (-0.0106..+0.0256) | 0.48 | 1.00 | 17/43 | +0.0043..+0.0149 | +0.0043 (-0.0001..+0.0086) | weeks ending 2025-12-04..2026-01-01 |
| kworb | coherent | repricing_after_decision | 55 | 6 | 0.0537 | 0.0322 | +0.0216 (no CI: <10 weeks) | 0.22 | 1.00 | 2/6 | +0.0151..+0.0273 | +0.0083 | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | coherent | ex_repricing_after_decision | 2613 | 48 | 0.0533 | 0.0526 | +0.0008 (-0.0182..+0.0198) | 0.94 | 1.00 | 21/48 | -0.0024..+0.0073 | +0.0014 (-0.0041..+0.0070) | those decisions removed |
| kworb | all_priced | all | 3688 | 48 | 0.0819 | 0.1005 | -0.0186 (-0.0386..+0.0013) | 0.0670 | 1.00 | 28/48 | -0.0222..-0.0144 | -0.0043 (-0.0108..+0.0022) |  |
| kworb | all_priced | ex_top2_events | 3548 | 46 | 0.0831 | 0.1001 | -0.0171 (-0.0375..+0.0034) | 0.11 | 1.00 | 26/46 | -0.0207..-0.0126 | -0.0035 (-0.0101..+0.0031) | two largest events by taker volume |
| kworb | all_priced | pre_2026-04-10 | 1326 | 20 | 0.0521 | 0.0676 | -0.0155 (-0.0437..+0.0127) | 0.29 | 1.00 | 12/20 | -0.0207..-0.0041 | -0.0053 (-0.0164..+0.0057) |  |
| kworb | all_priced | post_2026-04-10 | 2362 | 28 | 0.0986 | 0.1190 | -0.0204 (-0.0484..+0.0076) | 0.15 | 1.00 | 16/28 | -0.0262..-0.0138 | -0.0037 (-0.0123..+0.0049) |  |
| kworb | all_priced | ex_2_most_influential_weeks | 3548 | 46 | 0.0772 | 0.0875 | -0.0103 (-0.0272..+0.0065) | 0.22 | 1.00 | 26/46 | -0.0138..-0.0067 | -0.0023 (-0.0082..+0.0036) | 2026-10-08,2025-12-11 |
| kworb | all_priced | ex_week_2026-10-08 | 3618 | 47 | 0.0770 | 0.0914 | -0.0144 (-0.0328..+0.0040) | 0.12 | 1.00 | 27/47 | -0.0179..-0.0103 | -0.0039 (-0.0105..+0.0027) | 2026-10-08 |
| kworb | all_priced | ex_holiday_2025 | 3359 | 43 | 0.0836 | 0.0976 | -0.0140 (-0.0338..+0.0059) | 0.17 | 1.00 | 24/43 | -0.0177..-0.0092 | -0.0021 (-0.0082..+0.0039) | weeks ending 2025-12-04..2026-01-01 |
| kworb | all_priced | repricing_after_decision | 191 | 14 | 0.1162 | 0.2144 | -0.0982 (-0.1724..-0.0240) | 0.0385 | 1.00 | 8/14 | -0.1129..-0.0798 | -0.0246 (-0.0479..-0.0014) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | all_priced | ex_repricing_after_decision | 3497 | 48 | 0.0800 | 0.0943 | -0.0143 (-0.0341..+0.0055) | 0.16 | 1.00 | 27/48 | -0.0180..-0.0097 | -0.0032 (-0.0097..+0.0033) | those decisions removed |
| both | coherent | all | 5098 | 48 | 0.0506 | 0.0539 | -0.0033 (-0.0237..+0.0172) | 0.78 | primary | 23/48 | -0.0068..+0.0043 | +0.0003 (-0.0055..+0.0060) |  |
| both | coherent | ex_top2_events | 4878 | 46 | 0.0511 | 0.0514 | -0.0003 (-0.0207..+0.0201) | 0.98 | 1.00 | 21/46 | -0.0039..+0.0076 | +0.0017 (-0.0036..+0.0070) | two largest events by taker volume |
| both | coherent | pre_2026-04-10 | 1995 | 20 | 0.0443 | 0.0561 | -0.0118 (-0.0393..+0.0156) | 0.36 | 1.00 | 13/20 | -0.0183..-0.0027 | -0.0049 (-0.0154..+0.0057) |  |
| both | coherent | post_2026-04-10 | 3103 | 28 | 0.0546 | 0.0524 | +0.0023 (-0.0273..+0.0318) | 0.92 | 1.00 | 10/28 | -0.0034..+0.0151 | +0.0036 (-0.0031..+0.0103) |  |
| both | coherent | ex_2_most_influential_weeks | 4868 | 46 | 0.0440 | 0.0358 | +0.0081 (-0.0036..+0.0198) | 0.19 | 1.00 | 21/46 | +0.0048..+0.0115 | +0.0027 (-0.0021..+0.0075) | 2026-10-08,2025-12-11 |
| both | coherent | ex_week_2026-10-08 | 4968 | 47 | 0.0442 | 0.0400 | +0.0043 (-0.0097..+0.0182) | 0.56 | 1.00 | 22/47 | +0.0009..+0.0081 | +0.0013 (-0.0043..+0.0068) | 2026-10-08 |
| both | coherent | ex_holiday_2025 | 4542 | 43 | 0.0496 | 0.0463 | +0.0034 (-0.0169..+0.0236) | 0.81 | 1.00 | 19/43 | -0.0004..+0.0120 | +0.0032 (-0.0015..+0.0078) | weeks ending 2025-12-04..2026-01-01 |
| both | coherent | repricing_after_decision | 287 | 17 | 0.0941 | 0.1321 | -0.0380 (-0.1296..+0.0536) | 0.51 | 1.00 | 9/17 | -0.0552..-0.0003 | -0.0067 (-0.0299..+0.0164) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | coherent | ex_repricing_after_decision | 4811 | 48 | 0.0480 | 0.0492 | -0.0012 (-0.0187..+0.0163) | 0.90 | 1.00 | 23/48 | -0.0041..+0.0045 | +0.0007 (-0.0045..+0.0059) | those decisions removed |
| both | all_priced | all | 7311 | 48 | 0.0817 | 0.1096 | -0.0279 (-0.0494..-0.0064) | 0.0097 | 0.97 | 31/48 | -0.0317..-0.0232 | -0.0072 (-0.0141..-0.0002) |  |
| both | all_priced | ex_top2_events | 7031 | 46 | 0.0829 | 0.1093 | -0.0264 (-0.0485..-0.0042) | 0.0205 | 1.00 | 29/46 | -0.0303..-0.0214 | -0.0063 (-0.0133..+0.0007) | two largest events by taker volume |
| both | all_priced | pre_2026-04-10 | 2641 | 20 | 0.0524 | 0.0706 | -0.0182 (-0.0461..+0.0098) | 0.23 | 1.00 | 12/20 | -0.0233..-0.0070 | -0.0061 (-0.0169..+0.0048) |  |
| both | all_priced | post_2026-04-10 | 4670 | 28 | 0.0982 | 0.1316 | -0.0334 (-0.0641..-0.0027) | 0.0342 | 1.00 | 19/28 | -0.0397..-0.0261 | -0.0078 (-0.0172..+0.0016) |  |
| both | all_priced | ex_2_most_influential_weeks | 6891 | 46 | 0.0717 | 0.0905 | -0.0188 (-0.0374..-0.0003) | 0.0492 | 1.00 | 29/46 | -0.0227..-0.0147 | -0.0051 (-0.0117..+0.0014) | 2026-10-08,2026-07-23 |
| both | all_priced | ex_week_2026-10-08 | 7171 | 47 | 0.0768 | 0.1000 | -0.0232 (-0.0429..-0.0034) | 0.0247 | 1.00 | 30/47 | -0.0269..-0.0188 | -0.0067 (-0.0137..+0.0003) | 2026-10-08 |
| both | all_priced | ex_holiday_2025 | 6653 | 43 | 0.0834 | 0.1071 | -0.0237 (-0.0456..-0.0017) | 0.0430 | 1.00 | 27/43 | -0.0278..-0.0184 | -0.0051 (-0.0118..+0.0016) | weeks ending 2025-12-04..2026-01-01 |
| both | all_priced | repricing_after_decision | 833 | 29 | 0.1244 | 0.2315 | -0.1071 (-0.1570..-0.0572) | 0.0002 | 0.0267 | 21/29 | -0.1160..-0.0953 | -0.0303 (-0.0443..-0.0162) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | all_priced | ex_repricing_after_decision | 6478 | 48 | 0.0762 | 0.0939 | -0.0177 (-0.0367..+0.0013) | 0.0632 | 1.00 | 28/48 | -0.0211..-0.0133 | -0.0042 (-0.0106..+0.0022) | those decisions removed |

By market rank and by days_known (coherent rows):

| feed | slice | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p |
|---|---|---|---|---|---|---|---|---|
| fast | rank=1 | 2020 | 48 | 0.0365 | 0.0407 | -0.0041 (-0.0193..+0.0111) | 0.60 | 1.00 |
| fast | rank=2 | 410 | 15 | 0.1020 | 0.1299 | -0.0279 (-0.1466..+0.0909) | 0.95 | 1.00 |
| fast | days_known=0 | 134 | 14 | 0.1716 | 0.1391 | +0.0325 (-0.0734..+0.1385) | 0.52 | 1.00 |
| fast | days_known=1 | 160 | 18 | 0.0859 | 0.1060 | -0.0200 (-0.0842..+0.0442) | 0.48 | 1.00 |
| fast | days_known=2 | 276 | 27 | 0.0741 | 0.0837 | -0.0096 (-0.0500..+0.0307) | 0.74 | 1.00 |
| fast | days_known=3 | 371 | 36 | 0.0691 | 0.0926 | -0.0235 (-0.0662..+0.0192) | 0.29 | 1.00 |
| fast | days_known=4 | 460 | 41 | 0.0312 | 0.0299 | +0.0014 (-0.0117..+0.0145) | 0.84 | 1.00 |
| fast | days_known=5 | 518 | 45 | 0.0255 | 0.0392 | -0.0138 (-0.0452..+0.0176) | 0.67 | 1.00 |
| fast | days_known=6 | 511 | 45 | 0.0102 | 0.0162 | -0.0060 (-0.0183..+0.0064) | 0.43 | 1.00 |
| kworb | rank=1 | 2210 | 48 | 0.0400 | 0.0373 | +0.0027 (-0.0117..+0.0170) | 0.72 | 1.00 |
| kworb | rank=2 | 458 | 15 | 0.1178 | 0.1238 | -0.0059 (-0.0941..+0.0823) | 0.99 | 1.00 |
| kworb | days_known=0 | 134 | 14 | 0.1714 | 0.1391 | +0.0323 (-0.0738..+0.1384) | 0.52 | 1.00 |
| kworb | days_known=1 | 238 | 24 | 0.1068 | 0.1221 | -0.0153 (-0.0661..+0.0354) | 0.54 | 1.00 |
| kworb | days_known=2 | 344 | 33 | 0.0741 | 0.0795 | -0.0054 (-0.0421..+0.0313) | 0.82 | 1.00 |
| kworb | days_known=3 | 422 | 39 | 0.0684 | 0.0612 | +0.0072 (-0.0308..+0.0452) | 0.76 | 1.00 |
| kworb | days_known=4 | 491 | 45 | 0.0385 | 0.0422 | -0.0037 (-0.0259..+0.0185) | 0.77 | 1.00 |
| kworb | days_known=5 | 521 | 46 | 0.0244 | 0.0226 | +0.0018 (-0.0050..+0.0087) | 0.64 | 1.00 |
| kworb | days_known=6 | 518 | 45 | 0.0153 | 0.0111 | +0.0042 (-0.0060..+0.0144) | 0.41 | 1.00 |
| both | rank=1 | 4230 | 48 | 0.0383 | 0.0389 | -0.0006 (-0.0152..+0.0140) | 0.94 | 1.00 |
| both | rank=2 | 868 | 15 | 0.1104 | 0.1267 | -0.0163 (-0.1184..+0.0858) | 0.98 | 1.00 |
| both | days_known=0 | 268 | 14 | 0.1715 | 0.1391 | +0.0324 (-0.0736..+0.1385) | 0.52 | 1.00 |
| both | days_known=1 | 398 | 24 | 0.0984 | 0.1156 | -0.0172 (-0.0694..+0.0350) | 0.51 | 1.00 |
| both | days_known=2 | 620 | 33 | 0.0741 | 0.0814 | -0.0073 (-0.0446..+0.0300) | 0.79 | 1.00 |
| both | days_known=3 | 793 | 41 | 0.0688 | 0.0759 | -0.0072 (-0.0464..+0.0321) | 0.79 | 1.00 |
| both | days_known=4 | 951 | 46 | 0.0350 | 0.0362 | -0.0012 (-0.0169..+0.0144) | 0.88 | 1.00 |
| both | days_known=5 | 1039 | 46 | 0.0249 | 0.0309 | -0.0059 (-0.0225..+0.0106) | 0.71 | 1.00 |
| both | days_known=6 | 1029 | 47 | 0.0128 | 0.0136 | -0.0008 (-0.0099..+0.0082) | 0.91 | 1.00 |

## 3. Does the result depend on acting before the market reprices?

Neither publication time is observed. The same information set (same days_known) is scored at later decision times; the model is re-run on each grid. Log-loss difference on coherent rows:

| timing | decision time (days_known >= 1) | fast | kworb | both feeds |
|---|---|---|---|---|
| base | fast 14:30 / kworb 20:15 | -0.0081 (-0.0308..+0.0145) | +0.0012 (-0.0175..+0.0199) | -0.0033 (-0.0237..+0.0172) |
| d30 | fast 15:00 / kworb 20:45 | -0.0064 (-0.0300..+0.0172) | -0.0004 (-0.0204..+0.0195) | -0.0033 (-0.0249..+0.0182) |
| d60 | fast 15:30 / kworb 21:15 | -0.0002 (-0.0181..+0.0176) | +0.0014 (-0.0171..+0.0199) | +0.0006 (-0.0174..+0.0185) |
| late | fast 17:00 / kworb D+2 02:00 | -0.0016 (-0.0209..+0.0177) | +0.0053 (-0.0136..+0.0242) | +0.0020 (-0.0167..+0.0206) |

Base timing, split by whether the day's largest 5-minute repricing (at least 10c, 12:00-24:00 UTC) came AFTER the decision time (hindsight split, reporting only):

| feed | rows | n rows | weeks | diff (95% CI) | p |
|---|---|---|---|---|---|
| fast | repricing_after_decision | 232 | 17 | -0.0521 (-0.1641..+0.0599) | 0.45 |
| fast | ex_repricing_after_decision | 2198 | 48 | -0.0035 (-0.0195..+0.0125) | 0.67 |
| kworb | repricing_after_decision | 55 | 6 | +0.0216 (no CI: <10 weeks) | 0.22 |
| kworb | ex_repricing_after_decision | 2613 | 48 | +0.0008 (-0.0182..+0.0198) | 0.94 |
| both | repricing_after_decision | 287 | 17 | -0.0380 (-0.1296..+0.0536) | 0.51 |
| both | ex_repricing_after_decision | 4811 | 48 | -0.0012 (-0.0187..+0.0163) | 0.90 |

Fast-feed prediction against the mid 5.75 hours later (kworb decision time, same days_known), rows coherent at both times:

| comparison | n rows | weeks | log-loss diff (95% CI) | p |
|---|---|---|---|---|
| model(fast time) - mid(kworb time) | 2212 | 47 | +0.0005 (-0.0147..+0.0156) | 0.95 |
| mid(fast time) - mid(kworb time) | 2212 | 47 | +0.0115 (+0.0017..+0.0213) | 0.0002 |
| model(fast time) - mid(fast time), same rows | 2212 | 47 | -0.0111 (-0.0325..+0.0104) | 0.36 |

Trading at later decision times (threshold 0.05):

| rule | feed | timing | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | base | 12 | 12 | 10 | 12 | $237 | +263 (+7..+519) | +1.11 (-0.07..+2.29) | 0.0342 | +32.1c (+1.9c..+62.3c) | 0.51 / 8% | $9.5 |
| primary | fast | d30 | 12 | 12 | 9 | 12 | $189 | +179 (-16..+374) | +0.95 (-0.32..+2.22) | 0.0190 | +31.3c (+4.2c..+58.5c) | 0.44 / 0% | $4.3 |
| primary | fast | d60 | 9 | 8 | 5 | 9 | $74 | +51 (no CI: <10 weeks) | +0.69 | 0.12 | +13.7c | 0.42 / 22% | $3.3 |
| primary | fast | late | 14 | 14 | 8 | 14 | $145 | +24 (-15..+62) | +0.16 (+0.01..+0.32) | 0.21 | +18.8c (-2.7c..+40.3c) | 0.38 / 36% | $2.7 |
| primary | kworb | base | 10 | 9 | 5 | 10 | $38 | +12 (no CI: <10 weeks) | +0.31 | 0.50 | +17.2c | 0.33 / 40% | $3.7 |
| primary | kworb | d30 | 9 | 8 | 4 | 9 | $34 | +7 (no CI: <10 weeks) | +0.20 | 0.72 | +11.3c | 0.33 / 22% | $4.1 |
| primary | kworb | d60 | 7 | 7 | 3 | 7 | $43 | +273 (no CI: <10 weeks) | +6.34 | 0.50 | +13.7c | 0.29 / 29% | $3.0 |
| primary | kworb | late | 6 | 6 | 2 | 6 | $18 | -0 (no CI: <10 weeks) | -0.01 | 1.00 | -1.6c | 0.35 / 17% | $1.5 |
| exec | fast | base | 17 | 16 | 11 | 17 | $258 | +246 (-20..+511) | +0.95 (-0.05..+1.95) | 0.0552 | +19.2c (-3.4c..+41.8c) | 0.45 / 18% | $5.4 |
| exec | fast | d30 | 15 | 15 | 12 | 15 | $342 | +231 (+37..+425) | +0.67 (+0.02..+1.33) | 0.0047 | +29.3c (+8.1c..+50.5c) | 0.51 / 0% | $5.3 |
| exec | fast | d60 | 11 | 10 | 7 | 11 | $177 | +78 (-15..+171) | +0.44 (+0.01..+0.88) | 0.0527 | +14.0c (-4.8c..+32.9c) | 0.50 / 18% | $3.3 |
| exec | fast | late | 15 | 15 | 8 | 15 | $146 | +23 (-15..+62) | +0.16 (+0.01..+0.31) | 0.24 | +17.0c (-3.2c..+37.2c) | 0.36 / 40% | $2.6 |
| exec | kworb | base | 14 | 12 | 7 | 14 | $42 | +12 (-20..+43) | +0.28 (-0.41..+0.98) | 0.49 | +12.9c (-4.6c..+30.5c) | 0.37 / 36% | $2.2 |
| exec | kworb | d30 | 10 | 9 | 5 | 10 | $36 | +7 (no CI: <10 weeks) | +0.19 | 0.70 | +11.2c | 0.39 / 20% | $2.8 |
| exec | kworb | d60 | 11 | 11 | 6 | 11 | $48 | +275 (-326..+877) | +5.76 (-2.86..+14.38) | 0.40 | +15.1c (-13.4c..+43.5c) | 0.39 / 27% | $1.5 |
| exec | kworb | late | 8 | 8 | 3 | 8 | $35 | +17 (no CI: <10 weeks) | +0.49 | 0.60 | +5.1c | 0.32 / 25% | $1.6 |
| quote_fallback | fast | base | 22 | 20 | 12 | 10 | $508 | +183 (-144..+510) | +0.36 (-0.25..+0.97) | 0.25 | +10.9c (-5.5c..+27.3c) | 0.44 / 5% | $23.8 |
| quote_fallback | fast | d30 | 23 | 18 | 11 | 10 | $471 | +91 (-182..+365) | +0.19 (-0.37..+0.76) | 0.50 | +7.9c (-7.3c..+23.1c) | 0.40 / 4% | $24.0 |
| quote_fallback | fast | d60 | 23 | 20 | 8 | 7 | $423 | -66 (-351..+220) | -0.16 (-0.82..+0.51) | 0.64 | +0.4c (-14.3c..+15.1c) | 0.34 / 9% | $25.0 |
| quote_fallback | fast | late | 26 | 19 | 10 | 12 | $454 | +107 (-294..+509) | +0.24 (-0.63..+1.10) | 0.60 | +7.2c (-10.1c..+24.5c) | 0.31 / 27% | $16.0 |
| quote_fallback | kworb | base | 27 | 21 | 9 | 7 | $485 | +33 (-339..+405) | +0.07 (-0.70..+0.84) | 0.86 | +2.8c (-12.1c..+17.8c) | 0.30 / 11% | $25.0 |
| quote_fallback | kworb | d30 | 22 | 18 | 8 | 6 | $398 | +136 (-225..+498) | +0.34 (-0.59..+1.27) | 0.45 | +5.5c (-12.8c..+23.9c) | 0.31 / 9% | $25.0 |
| quote_fallback | kworb | d60 | 26 | 19 | 8 | 5 | $491 | -17 (-361..+328) | -0.03 (-0.73..+0.67) | 0.92 | +0.1c (-14.4c..+14.6c) | 0.31 / 8% | $25.0 |
| quote_fallback | kworb | late | 21 | 18 | 8 | 5 | $390 | +34 (-282..+350) | +0.09 (-0.72..+0.89) | 0.83 | -0.4c (-15.8c..+15.0c) | 0.38 / 10% | $25.0 |

Only fills after the first taker fill that follows the assumed release (base timing, threshold 0.05):

| rule | feed | fills | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all fills | 12 | 12 | 10 | 12 | $237 | +263 (+7..+519) | +1.11 (-0.07..+2.29) | 0.0342 | +32.1c (+1.9c..+62.3c) | 0.51 / 8% | $9.5 |
| primary | fast | after first post-print fill | 9 | 9 | 8 | 9 | $150 | +231 (no CI: <10 weeks) | +1.54 | 0.0391 | +34.2c | 0.55 / 0% | $11.3 |
| primary | kworb | all fills | 10 | 9 | 5 | 10 | $38 | +12 (no CI: <10 weeks) | +0.31 | 0.50 | +17.2c | 0.33 / 40% | $3.7 |
| primary | kworb | after first post-print fill | 7 | 7 | 4 | 7 | $28 | +16 (no CI: <10 weeks) | +0.59 | 0.31 | +25.0c | 0.32 / 43% | $2.5 |
| exec | fast | all fills | 17 | 16 | 11 | 17 | $258 | +246 (-20..+511) | +0.95 (-0.05..+1.95) | 0.0552 | +19.2c (-3.4c..+41.8c) | 0.45 / 18% | $5.4 |
| exec | fast | after first post-print fill | 14 | 13 | 9 | 14 | $171 | +214 (-188..+616) | +1.25 (-0.07..+2.57) | 0.19 | +17.7c (-3.3c..+38.8c) | 0.47 / 14% | $6.6 |
| exec | kworb | all fills | 14 | 12 | 7 | 14 | $42 | +12 (-20..+43) | +0.28 (-0.41..+0.98) | 0.49 | +12.9c (-4.6c..+30.5c) | 0.37 / 36% | $2.2 |
| exec | kworb | after first post-print fill | 10 | 9 | 6 | 10 | $31 | +16 (no CI: <10 weeks) | +0.53 | 0.29 | +19.6c | 0.40 / 40% | $2.0 |

## 4. Trading simulation (base timing)

Buy Yes when the edge exceeds the threshold; marketable limit at p_model - threshold; the order takes 25% of each taker fill of the next 60 minutes whose price is still below the limit, in time order, up to $100; held to resolution; taker fee included; "Other" and late-chart resolutions are losses. `primary` / `exec` need a tape print. `*_fallback` also allow a fill at mid + half spread when the window has no print, only on markets with taker fills on both sides in the previous 24 hours and a mid of at least 0.05, capped at the touch size of the cost table.

| rule | threshold | feed | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | 0.03 | fast | 14 | 14 | 11 | 14 | $346 | +276 (+5..+547) | +0.80 (-0.08..+1.68) | 0.0356 | +30.1c (+4.1c..+56.1c) | 0.48 / 14% | $7.5 |
| primary | 0.03 | kworb | 13 | 11 | 6 | 13 | $42 | +12 (-20..+44) | +0.28 (-0.43..+0.99) | 0.49 | +13.0c (-6.2c..+32.2c) | 0.33 / 38% | $3.0 |
| primary | 0.05 | fast | 12 | 12 | 10 | 12 | $237 | +263 (+7..+519) | +1.11 (-0.07..+2.29) | 0.0342 | +32.1c (+1.9c..+62.3c) | 0.51 / 8% | $9.5 |
| primary (primary) | 0.05 | kworb | 10 | 9 | 5 | 10 | $38 | +12 (no CI: <10 weeks) | +0.31 | 0.50 | +17.2c | 0.33 / 40% | $3.7 |
| primary | 0.08 | fast | 10 | 10 | 9 | 10 | $209 | +269 (+20..+517) | +1.29 (-0.18..+2.75) | 0.0176 | +42.6c (+12.9c..+72.4c) | 0.47 / 10% | $7.5 |
| primary | 0.08 | kworb | 7 | 6 | 3 | 7 | $24 | +13 (no CI: <10 weeks) | +0.53 | 0.47 | +22.4c | 0.20 / 43% | $1.5 |
| primary | 0.12 | fast | 7 | 7 | 6 | 7 | $143 | +300 (no CI: <10 weeks) | +2.09 | 0.0781 | +43.7c | 0.42 / 14% | $5.4 |
| primary | 0.12 | kworb | 6 | 5 | 3 | 6 | $23 | +13 (no CI: <10 weeks) | +0.56 | 0.44 | +29.5c | 0.20 / 50% | $2.9 |
| exec | 0.03 | fast | 20 | 17 | 13 | 20 | $468 | +271 (-6..+548) | +0.58 (-0.05..+1.21) | 0.0445 | +18.7c (-0.2c..+37.7c) | 0.46 / 20% | $4.7 |
| exec | 0.03 | kworb | 17 | 15 | 9 | 17 | $45 | +11 (-19..+42) | +0.25 (-0.37..+0.88) | 0.49 | +10.9c (-3.5c..+25.2c) | 0.42 / 35% | $1.5 |
| exec | 0.05 | fast | 17 | 16 | 11 | 17 | $258 | +246 (-20..+511) | +0.95 (-0.05..+1.95) | 0.0552 | +19.2c (-3.4c..+41.8c) | 0.45 / 18% | $5.4 |
| exec | 0.05 | kworb | 14 | 12 | 7 | 14 | $42 | +12 (-20..+43) | +0.28 (-0.41..+0.98) | 0.49 | +12.9c (-4.6c..+30.5c) | 0.37 / 36% | $2.2 |
| exec | 0.08 | fast | 14 | 14 | 10 | 14 | $244 | +256 (-6..+517) | +1.05 (-0.05..+2.14) | 0.0430 | +26.9c (+1.3c..+52.5c) | 0.44 / 14% | $7.5 |
| exec | 0.08 | kworb | 9 | 8 | 4 | 9 | $30 | +14 (no CI: <10 weeks) | +0.45 | 0.40 | +17.9c | 0.27 / 33% | $1.5 |
| exec | 0.12 | fast | 13 | 13 | 9 | 13 | $291 | +337 (-86..+761) | +1.16 (+0.05..+2.27) | 0.0444 | +26.3c (-0.6c..+53.1c) | 0.43 / 15% | $11.3 |
| exec | 0.12 | kworb | 8 | 7 | 4 | 8 | $28 | +13 (no CI: <10 weeks) | +0.46 | 0.41 | +22.1c | 0.28 / 38% | $2.8 |
| quote_fallback | 0.03 | fast | 24 | 22 | 13 | 12 | $617 | +196 (-141..+532) | +0.32 (-0.21..+0.84) | 0.23 | +11.5c (-3.7c..+26.8c) | 0.43 / 8% | $25.0 |
| quote_fallback | 0.03 | kworb | 31 | 23 | 11 | 10 | $514 | +35 (-333..+403) | +0.07 (-0.65..+0.79) | 0.85 | +2.6c (-9.8c..+15.1c) | 0.33 / 13% | $25.0 |
| quote_fallback | 0.05 | fast | 22 | 20 | 12 | 10 | $508 | +183 (-144..+510) | +0.36 (-0.25..+0.97) | 0.25 | +10.9c (-5.5c..+27.3c) | 0.44 / 5% | $23.8 |
| quote_fallback | 0.05 | kworb | 27 | 21 | 9 | 7 | $485 | +33 (-339..+405) | +0.07 (-0.70..+0.84) | 0.86 | +2.8c (-12.1c..+17.8c) | 0.30 / 11% | $25.0 |
| quote_fallback | 0.08 | fast | 18 | 16 | 10 | 8 | $439 | +202 (-124..+528) | +0.46 (-0.25..+1.17) | 0.21 | +13.5c (-7.2c..+34.2c) | 0.42 / 0% | $25.0 |
| quote_fallback | 0.08 | kworb | 21 | 18 | 6 | 4 | $414 | +49 (-343..+442) | +0.12 (-0.83..+1.07) | 0.79 | +2.2c (-18.2c..+22.6c) | 0.26 / 10% | $25.0 |
| quote_fallback | 0.12 | fast | 14 | 12 | 6 | 5 | $348 | +229 (-226..+685) | +0.66 (-0.41..+1.73) | 0.31 | +7.9c (-17.7c..+33.4c) | 0.35 / 0% | $25.0 |
| quote_fallback | 0.12 | kworb | 18 | 16 | 6 | 4 | $349 | +115 (-261..+491) | +0.33 (-0.76..+1.41) | 0.53 | +8.2c (-14.1c..+30.5c) | 0.25 / 17% | $25.0 |
| exec_fallback | 0.03 | fast | 29 | 23 | 15 | 18 | $714 | +216 (-113..+545) | +0.30 (-0.14..+0.74) | 0.19 | +8.5c (-3.9c..+21.0c) | 0.43 / 14% | $16.0 |
| exec_fallback | 0.03 | kworb | 35 | 25 | 14 | 14 | $518 | +35 (-331..+401) | +0.07 (-0.64..+0.78) | 0.85 | +2.8c (-8.2c..+13.7c) | 0.37 / 14% | $16.0 |
| exec_fallback | 0.05 | fast | 26 | 22 | 13 | 15 | $503 | +191 (-129..+511) | +0.38 (-0.22..+0.97) | 0.23 | +7.7c (-6.3c..+21.6c) | 0.42 / 12% | $16.0 |
| exec_fallback | 0.05 | kworb | 31 | 22 | 11 | 11 | $489 | +33 (-337..+403) | +0.07 (-0.69..+0.83) | 0.86 | +2.8c (-9.5c..+15.1c) | 0.33 / 13% | $16.0 |
| exec_fallback | 0.08 | fast | 21 | 19 | 11 | 12 | $449 | +214 (-104..+531) | +0.48 (-0.18..+1.14) | 0.18 | +10.1c (-8.0c..+28.2c) | 0.42 / 5% | $18.9 |
| exec_fallback | 0.08 | kworb | 23 | 19 | 7 | 6 | $421 | +50 (-340..+440) | +0.12 (-0.81..+1.05) | 0.80 | +2.2c (-16.0c..+20.3c) | 0.28 / 9% | $25.0 |
| exec_fallback | 0.12 | fast | 19 | 17 | 9 | 11 | $471 | +292 (-142..+726) | +0.62 (-0.14..+1.38) | 0.19 | +8.7c (-11.2c..+28.5c) | 0.39 / 5% | $18.9 |
| exec_fallback | 0.12 | kworb | 20 | 18 | 7 | 6 | $354 | +115 (-257..+486) | +0.32 (-0.73..+1.38) | 0.51 | +7.4c (-12.6c..+27.3c) | 0.28 / 15% | $25.0 |

## 5. How much rests on single positions, markets and weeks (threshold 0.05, base timing)

`ex_top2_events` removes the two largest events by taker volume (convention 8.10); the other rows remove what drives THIS result (largest |P&L|). Last column: range of total P&L when any one week is left out.

| rule | feed | segment | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | dropped | leave-one-week-out P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all | 12 | 12 | 10 | 12 | $237 | +263 (+7..+519) | +1.11 (-0.07..+2.29) | 0.0342 |  | +174..+272 |
| primary | fast | ex_top2_events | 11 | 11 | 9 | 11 | $236 | +261 (+5..+517) | +1.10 (-0.09..+2.30) | 0.0371 | two largest events by taker volume | +172..+270 |
| primary | fast | ex_largest_position | 11 | 11 | 9 | 11 | $185 | +174 (-29..+378) | +0.95 (-0.41..+2.30) | 0.0684 | market 6752314 dk1 pnl $+89 | +89..+184 |
| primary | fast | ex_largest_market | 11 | 11 | 9 | 11 | $185 | +174 (-29..+378) | +0.95 (-0.41..+2.30) | 0.0684 | market 6752314 | +89..+184 |
| primary | fast | ex_largest_week | 11 | 11 | 9 | 11 | $185 | +174 (-29..+378) | +0.95 (-0.41..+2.30) | 0.0684 | 2026-11-12 | +89..+184 |
| primary | fast | ex_2_most_influential_events | 10 | 10 | 8 | 10 | $175 | +89 (-22..+199) | +0.51 (-0.09..+1.10) | 0.14 | 1325775,1121443 | +53..+98 |
| primary | fast | ex_2_most_influential_weeks | 10 | 10 | 8 | 10 | $175 | +89 (-22..+199) | +0.51 (-0.09..+1.10) | 0.14 | 2026-11-12,2026-10-08 | +53..+98 |
| primary | fast | ex_week_2026-10-08 | 11 | 11 | 9 | 11 | $227 | +177 (-31..+386) | +0.78 (-0.02..+1.58) | 0.0684 | 2026-10-08 | +89..+186 |
| primary | fast | ex_holiday_2025 | 9 | 9 | 7 | 9 | $216 | +232 (no CI: <10 weeks) | +1.08 | 0.0820 | weeks ending 2025-12-04..2026-01-01 | +143..+241 |
| primary | fast | pre_2026-04-10 | 8 | 8 | 6 | 8 | $71 | +58 (no CI: <10 weeks) | +0.82 | 0.28 |  | +22..+67 |
| primary | fast | post_2026-04-10 | 4 | 4 | 4 | 4 | $166 | +205 (no CI: <10 weeks) | +1.24 | 0.12 |  | +117..+204 |
| primary | fast | tape_fills_only | 12 | 12 | 10 | 12 | $237 | +263 (+7..+519) | +1.11 (-0.07..+2.29) | 0.0342 |  | +174..+272 |
| primary | fast | repricing_after_decision | 3 | 3 | 3 | 3 | $63 | +177 (no CI: <10 weeks) | +2.80 | 0.25 | decisions followed by the day's largest repricing | +88..+175 |
| primary | fast | ex_repricing_after_decision | 9 | 9 | 7 | 9 | $174 | +86 (no CI: <10 weeks) | +0.50 | 0.15 |  | +51..+95 |
| primary | fast | rank=1 | 10 | 10 | 8 | 10 | $127 | +147 (-62..+357) | +1.16 (+0.25..+2.07) | 0.14 |  | +59..+157 |
| primary | fast | rank=2 | 2 | 2 | 2 | 2 | $110 | +116 (no CI: <10 weeks) | +1.05 | 0.50 |  | +30..+86 |
| primary | kworb | all | 10 | 9 | 5 | 10 | $38 | +12 (no CI: <10 weeks) | +0.31 | 0.50 |  | +0..+16 |
| primary | kworb | ex_top2_events | 9 | 8 | 4 | 9 | $32 | +0 (no CI: <10 weeks) | +0.00 | 1.00 | two largest events by taker volume | -5..+4 |
| primary | kworb | ex_largest_position | 9 | 8 | 4 | 9 | $32 | +0 (no CI: <10 weeks) | +0.00 | 1.00 | market 972970 dk1 pnl $+11 | -5..+4 |
| primary | kworb | ex_largest_market | 9 | 8 | 4 | 9 | $32 | +0 (no CI: <10 weeks) | +0.00 | 1.00 | market 972970 | -5..+4 |
| primary | kworb | ex_largest_week | 9 | 8 | 4 | 9 | $32 | +0 (no CI: <10 weeks) | +0.00 | 1.00 | 2025-12-25 | -5..+4 |
| primary | kworb | ex_2_most_influential_events | 8 | 7 | 3 | 8 | $21 | -5 (no CI: <10 weeks) | -0.26 | 0.42 | 111963,153446 | -8..-1 |
| primary | kworb | ex_2_most_influential_weeks | 8 | 7 | 3 | 8 | $21 | -5 (no CI: <10 weeks) | -0.26 | 0.42 | 2025-12-25,2026-01-15 | -8..-1 |
| primary | kworb | ex_week_2026-10-08 | 10 | 9 | 5 | 10 | $38 | +12 (no CI: <10 weeks) | +0.31 | 0.50 | 2026-10-08 | +0..+16 |
| primary | kworb | ex_holiday_2025 | 6 | 6 | 3 | 6 | $30 | -0 (no CI: <10 weeks) | -0.01 | 0.97 | weeks ending 2025-12-04..2026-01-01 | -6..+4 |
| primary | kworb | pre_2026-04-10 | 7 | 6 | 5 | 7 | $30 | +19 (no CI: <10 weeks) | +0.64 | 0.16 |  | +8..+21 |
| primary | kworb | post_2026-04-10 | 3 | 3 | 0 | 3 | $8 | -8 (no CI: <10 weeks) | -1.01 | 0.25 |  | -7..-3 |
| primary | kworb | tape_fills_only | 10 | 9 | 5 | 10 | $38 | +12 (no CI: <10 weeks) | +0.31 | 0.50 |  | +0..+16 |
| primary | kworb | ex_repricing_after_decision | 10 | 9 | 5 | 10 | $38 | +12 (no CI: <10 weeks) | +0.31 | 0.50 |  | +0..+16 |
| primary | kworb | rank=1 | 9 | 8 | 5 | 9 | $33 | +16 (no CI: <10 weeks) | +0.48 | 0.30 |  | +4..+19 |
| primary | kworb | rank=2 | 1 | 1 | 0 | 1 | $4 | -4 (no CI: <10 weeks) | -1.01 |  |  |  |
| exec | fast | all | 17 | 16 | 11 | 17 | $258 | +246 (-20..+511) | +0.95 (-0.05..+1.95) | 0.0552 |  | +157..+258 |
| exec | fast | ex_top2_events | 15 | 15 | 10 | 15 | $256 | +244 (-22..+510) | +0.96 (-0.06..+1.97) | 0.0602 | two largest events by taker volume | +156..+257 |
| exec | fast | ex_largest_position | 16 | 15 | 10 | 16 | $205 | +157 (-52..+366) | +0.76 (-0.33..+1.86) | 0.12 | market 6752314 dk1 pnl $+89 | +71..+169 |
| exec | fast | ex_largest_market | 16 | 15 | 10 | 16 | $205 | +157 (-52..+366) | +0.76 (-0.33..+1.86) | 0.11 | market 6752314 | +71..+169 |
| exec | fast | ex_largest_week | 16 | 15 | 10 | 16 | $205 | +157 (-52..+366) | +0.76 (-0.33..+1.86) | 0.11 | 2026-11-12 | +71..+169 |
| exec | fast | ex_2_most_influential_events | 15 | 14 | 9 | 15 | $196 | +71 (-46..+189) | +0.36 (-0.14..+0.87) | 0.22 | 1325775,1121443 | +36..+84 |
| exec | fast | ex_2_most_influential_weeks | 15 | 14 | 9 | 15 | $196 | +71 (-46..+189) | +0.36 (-0.14..+0.87) | 0.22 | 2026-11-12,2026-10-08 | +36..+84 |
| exec | fast | ex_week_2026-10-08 | 16 | 15 | 10 | 16 | $248 | +160 (-54..+374) | +0.64 (-0.05..+1.34) | 0.11 | 2026-10-08 | +71..+172 |
| exec | fast | ex_holiday_2025 | 13 | 13 | 8 | 13 | $235 | +216 (-54..+485) | +0.92 (-0.17..+2.00) | 0.12 | weeks ending 2025-12-04..2026-01-01 | +127..+228 |
| exec | fast | pre_2026-04-10 | 10 | 9 | 6 | 10 | $74 | +55 (no CI: <10 weeks) | +0.75 | 0.33 |  | +19..+64 |
| exec | fast | post_2026-04-10 | 7 | 7 | 5 | 7 | $184 | +191 (no CI: <10 weeks) | +1.04 | 0.20 |  | +102..+203 |
| exec | fast | tape_fills_only | 17 | 16 | 11 | 17 | $258 | +246 (-20..+511) | +0.95 (-0.05..+1.95) | 0.0507 |  | +157..+258 |
| exec | fast | repricing_after_decision | 5 | 5 | 3 | 5 | $78 | +162 (no CI: <10 weeks) | +2.07 | 0.44 | decisions followed by the day's largest repricing | +73..+175 |
| exec | fast | ex_repricing_after_decision | 12 | 12 | 8 | 12 | $180 | +84 (-28..+195) | +0.47 (-0.08..+1.01) | 0.17 |  | +48..+93 |
| exec | fast | rank=1 | 14 | 13 | 9 | 14 | $146 | +132 (-79..+344) | +0.91 (-0.04..+1.86) | 0.21 |  | +44..+145 |
| exec | fast | rank=2 | 3 | 3 | 2 | 3 | $112 | +113 (no CI: <10 weeks) | +1.01 | 0.50 |  | +27..+116 |
| exec | kworb | all | 14 | 12 | 7 | 14 | $42 | +12 (-20..+43) | +0.28 (-0.41..+0.98) | 0.49 |  | +0..+16 |
| exec | kworb | ex_top2_events | 13 | 11 | 6 | 13 | $36 | +0 (-19..+19) | +0.01 (-0.52..+0.54) | 0.98 | two largest events by taker volume | -5..+5 |
| exec | kworb | ex_largest_position | 13 | 11 | 6 | 13 | $36 | +0 (-19..+19) | +0.01 (-0.52..+0.54) | 0.98 | market 972970 dk1 pnl $+11 | -5..+5 |
| exec | kworb | ex_largest_market | 13 | 11 | 6 | 13 | $36 | +0 (-19..+19) | +0.01 (-0.52..+0.54) | 0.98 | market 972970 | -5..+5 |
| exec | kworb | ex_largest_week | 13 | 11 | 6 | 13 | $36 | +0 (-19..+19) | +0.01 (-0.52..+0.54) | 0.98 | 2025-12-25 | -5..+5 |
| exec | kworb | ex_2_most_influential_events | 12 | 10 | 5 | 12 | $25 | -5 (-19..+9) | -0.21 (-0.78..+0.35) | 0.43 | 111963,153446 | -7..-1 |
| exec | kworb | ex_2_most_influential_weeks | 12 | 10 | 5 | 12 | $25 | -5 (-19..+9) | -0.21 (-0.78..+0.35) | 0.43 | 2025-12-25,2026-01-15 | -7..-1 |
| exec | kworb | ex_week_2026-10-08 | 14 | 12 | 7 | 14 | $42 | +12 (-20..+43) | +0.28 (-0.41..+0.98) | 0.49 | 2026-10-08 | +0..+16 |
| exec | kworb | ex_holiday_2025 | 9 | 9 | 5 | 9 | $34 | +0 (no CI: <10 weeks) | +0.00 | 1.00 | weeks ending 2025-12-04..2026-01-01 | -5..+4 |
| exec | kworb | pre_2026-04-10 | 8 | 6 | 5 | 8 | $30 | +19 (no CI: <10 weeks) | +0.63 | 0.16 |  | +7..+21 |
| exec | kworb | post_2026-04-10 | 6 | 6 | 2 | 6 | $12 | -7 (no CI: <10 weeks) | -0.63 | 0.31 |  | -8..-3 |
| exec | kworb | tape_fills_only | 14 | 12 | 7 | 14 | $42 | +12 (-20..+43) | +0.28 (-0.41..+0.98) | 0.49 |  | +0..+16 |
| exec | kworb | repricing_after_decision | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | decisions followed by the day's largest repricing |  |
| exec | kworb | ex_repricing_after_decision | 13 | 11 | 6 | 13 | $42 | +12 (-20..+44) | +0.28 (-0.43..+0.99) | 0.49 |  | +0..+16 |
| exec | kworb | rank=1 | 12 | 10 | 6 | 12 | $37 | +16 (-14..+46) | +0.43 (-0.26..+1.12) | 0.29 |  | +5..+19 |
| exec | kworb | rank=2 | 2 | 2 | 1 | 2 | $5 | -4 (no CI: <10 weeks) | -0.95 | 1.00 |  | -4..+0 |
| quote_fallback | fast | all | 22 | 20 | 12 | 10 | $508 | +183 (-144..+510) | +0.36 (-0.25..+0.97) | 0.25 |  | +95..+225 |
| quote_fallback | fast | ex_top2_events | 21 | 19 | 11 | 10 | $483 | +114 (-187..+414) | +0.24 (-0.36..+0.83) | 0.44 | two largest events by taker volume | +25..+155 |
| quote_fallback | fast | ex_largest_position | 21 | 19 | 11 | 9 | $455 | +95 (-183..+372) | +0.21 (-0.39..+0.80) | 0.49 | market 6752314 dk1 pnl $+89 | +25..+136 |
| quote_fallback | fast | ex_largest_market | 21 | 19 | 11 | 9 | $455 | +95 (-183..+372) | +0.21 (-0.39..+0.80) | 0.48 | market 6752314 | +25..+136 |
| quote_fallback | fast | ex_largest_week | 21 | 19 | 11 | 9 | $455 | +95 (-183..+372) | +0.21 (-0.39..+0.80) | 0.50 | 2026-11-12 | +25..+136 |
| quote_fallback | fast | ex_2_most_influential_events | 20 | 18 | 10 | 9 | $430 | +25 (-214..+265) | +0.06 (-0.49..+0.61) | 0.82 | 1325775,111963 | -35..+67 |
| quote_fallback | fast | ex_2_most_influential_weeks | 20 | 18 | 10 | 9 | $430 | +25 (-214..+265) | +0.06 (-0.49..+0.61) | 0.83 | 2026-11-12,2025-12-25 | -35..+67 |
| quote_fallback | fast | ex_week_2026-10-08 | 20 | 19 | 11 | 9 | $473 | +123 (-186..+431) | +0.26 (-0.37..+0.88) | 0.42 | 2026-10-08 | +34..+164 |
| quote_fallback | fast | ex_holiday_2025 | 18 | 16 | 9 | 9 | $423 | +81 (-209..+371) | +0.19 (-0.46..+0.85) | 0.56 | weeks ending 2025-12-04..2026-01-01 | -8..+122 |
| quote_fallback | fast | pre_2026-04-10 | 11 | 11 | 7 | 6 | $185 | +107 (-104..+318) | +0.58 (-0.49..+1.65) | 0.30 |  | +38..+132 |
| quote_fallback | fast | post_2026-04-10 | 11 | 9 | 5 | 4 | $323 | +76 (no CI: <10 weeks) | +0.24 | 0.58 |  | -13..+118 |
| quote_fallback | fast | tape_fills_only | 10 | 10 | 8 | 10 | $235 | +236 (-26..+497) | +1.00 (-0.15..+2.16) | 0.0742 |  | +147..+245 |
| quote_fallback | fast | no_tape_fill_only | 12 | 11 | 4 | 0 | $273 | -52 (-302..+197) | -0.19 (-1.10..+0.72) | 0.66 |  | -122..-11 |
| quote_fallback | fast | repricing_after_decision | 4 | 3 | 2 | 2 | $103 | +133 (no CI: <10 weeks) | +1.29 | 0.50 | decisions followed by the day's largest repricing | +45..+175 |
| quote_fallback | fast | ex_repricing_after_decision | 18 | 18 | 10 | 8 | $405 | +50 (-189..+289) | +0.12 (-0.45..+0.70) | 0.67 |  | -19..+75 |
| quote_fallback | fast | rank=1 | 16 | 16 | 10 | 8 | $307 | +159 (-122..+441) | +0.52 (-0.30..+1.34) | 0.26 |  | +71..+184 |
| quote_fallback | fast | rank=2 | 6 | 5 | 2 | 2 | $201 | +24 (no CI: <10 weeks) | +0.12 | 0.81 |  | -37..+49 |
| quote_fallback | kworb | all | 27 | 21 | 9 | 7 | $485 | +33 (-339..+405) | +0.07 (-0.70..+0.84) | 0.86 |  | -70..+83 |
| quote_fallback | kworb | ex_top2_events | 26 | 20 | 8 | 7 | $460 | -36 (-379..+306) | -0.08 (-0.82..+0.66) | 0.83 | two largest events by taker volume | -140..+14 |
| quote_fallback | kworb | ex_largest_position | 26 | 20 | 8 | 7 | $460 | -70 (-369..+229) | -0.15 (-0.79..+0.49) | 0.64 | market 836978 dk1 pnl $+103 | -140..-20 |
| quote_fallback | kworb | ex_largest_market | 26 | 20 | 8 | 7 | $460 | -70 (-369..+229) | -0.15 (-0.79..+0.49) | 0.63 | market 836978 | -140..-20 |
| quote_fallback | kworb | ex_largest_week | 26 | 20 | 8 | 7 | $460 | -70 (-369..+229) | -0.15 (-0.79..+0.49) | 0.63 | 2025-12-11 | -140..-20 |
| quote_fallback | kworb | ex_2_most_influential_events | 25 | 19 | 7 | 7 | $435 | -140 (-393..+114) | -0.32 (-0.88..+0.24) | 0.27 | 98168,111963 | -195..-89 |
| quote_fallback | kworb | ex_2_most_influential_weeks | 25 | 19 | 7 | 7 | $435 | -140 (-393..+114) | -0.32 (-0.88..+0.24) | 0.27 | 2025-12-11,2025-12-25 | -195..-89 |
| quote_fallback | kworb | ex_week_2026-10-08 | 26 | 20 | 9 | 7 | $460 | +58 (-311..+427) | +0.13 (-0.68..+0.94) | 0.76 | 2026-10-08 | -45..+109 |
| quote_fallback | kworb | ex_holiday_2025 | 23 | 18 | 7 | 6 | $410 | -114 (-366..+138) | -0.28 (-0.87..+0.32) | 0.35 | weeks ending 2025-12-04..2026-01-01 | -170..-64 |
| quote_fallback | kworb | pre_2026-04-10 | 10 | 9 | 5 | 4 | $173 | +80 (no CI: <10 weeks) | +0.46 | 0.58 |  | -24..+105 |
| quote_fallback | kworb | post_2026-04-10 | 17 | 12 | 4 | 3 | $313 | -47 (-300..+206) | -0.15 (-0.94..+0.65) | 0.69 |  | -102..+4 |
| quote_fallback | kworb | tape_fills_only | 7 | 7 | 3 | 7 | $30 | -1 (no CI: <10 weeks) | -0.02 | 0.95 |  | -6..+4 |
| quote_fallback | kworb | no_tape_fill_only | 20 | 15 | 6 | 0 | $455 | +34 (-352..+419) | +0.07 (-0.78..+0.93) | 0.85 |  | -70..+84 |
| quote_fallback | kworb | repricing_after_decision | 2 | 2 | 0 | 0 | $41 | -41 (no CI: <10 weeks) | -1.01 | 0.50 | decisions followed by the day's largest repricing | -25..-16 |
| quote_fallback | kworb | ex_repricing_after_decision | 25 | 21 | 9 | 7 | $444 | +74 (-279..+428) | +0.17 (-0.63..+0.97) | 0.68 |  | -29..+108 |
| quote_fallback | kworb | rank=1 | 19 | 16 | 7 | 6 | $324 | +60 (-262..+383) | +0.19 (-0.80..+1.17) | 0.70 |  | -43..+85 |
| quote_fallback | kworb | rank=2 | 8 | 8 | 2 | 1 | $161 | -27 (no CI: <10 weeks) | -0.17 | 0.76 |  | -83..-2 |
| exec_fallback | fast | all | 26 | 22 | 13 | 15 | $503 | +191 (-129..+511) | +0.38 (-0.22..+0.97) | 0.23 |  | +102..+232 |
| exec_fallback | fast | ex_top2_events | 24 | 21 | 12 | 14 | $477 | +123 (-171..+416) | +0.26 (-0.32..+0.84) | 0.41 | two largest events by taker volume | +34..+164 |
| exec_fallback | fast | ex_largest_position | 25 | 21 | 12 | 14 | $451 | +102 (-167..+371) | +0.23 (-0.35..+0.81) | 0.44 | market 6752314 dk1 pnl $+89 | +34..+143 |
| exec_fallback | fast | ex_largest_market | 25 | 21 | 12 | 14 | $451 | +102 (-167..+371) | +0.23 (-0.35..+0.81) | 0.44 | market 6752314 | +34..+143 |
| exec_fallback | fast | ex_largest_week | 25 | 21 | 12 | 14 | $451 | +102 (-167..+371) | +0.23 (-0.35..+0.81) | 0.45 | 2026-11-12 | +34..+143 |
| exec_fallback | fast | ex_2_most_influential_events | 23 | 20 | 11 | 13 | $425 | +34 (-198..+266) | +0.08 (-0.46..+0.62) | 0.76 | 1325775,111963 | -27..+75 |
| exec_fallback | fast | ex_2_most_influential_weeks | 23 | 20 | 11 | 13 | $425 | +34 (-198..+266) | +0.08 (-0.46..+0.62) | 0.75 | 2026-11-12,2025-12-25 | -27..+75 |
| exec_fallback | fast | ex_week_2026-10-08 | 24 | 21 | 12 | 14 | $469 | +130 (-170..+430) | +0.28 (-0.33..+0.89) | 0.40 | 2026-10-08 | +41..+171 |
| exec_fallback | fast | ex_holiday_2025 | 21 | 18 | 10 | 13 | $417 | +89 (-192..+371) | +0.21 (-0.42..+0.85) | 0.52 | weeks ending 2025-12-04..2026-01-01 | +1..+131 |
| exec_fallback | fast | pre_2026-04-10 | 12 | 11 | 7 | 8 | $162 | +129 (-65..+323) | +0.80 (-0.21..+1.80) | 0.20 |  | +61..+145 |
| exec_fallback | fast | post_2026-04-10 | 14 | 11 | 6 | 7 | $341 | +62 (-229..+352) | +0.18 (-0.63..+0.99) | 0.66 |  | -27..+103 |
| exec_fallback | fast | tape_fills_only | 15 | 15 | 9 | 15 | $255 | +218 (-50..+486) | +0.85 (-0.12..+1.82) | 0.11 |  | +130..+231 |
| exec_fallback | fast | no_tape_fill_only | 11 | 10 | 4 | 0 | $248 | -27 (-277..+222) | -0.11 (-1.11..+0.89) | 0.82 |  | -97..+14 |
| exec_fallback | fast | repricing_after_decision | 6 | 5 | 2 | 4 | $118 | +118 (no CI: <10 weeks) | +1.00 | 0.50 | decisions followed by the day's largest repricing | +30..+160 |
| exec_fallback | fast | ex_repricing_after_decision | 20 | 18 | 11 | 11 | $385 | +73 (-157..+302) | +0.19 (-0.39..+0.76) | 0.52 |  | +4..+98 |
| exec_fallback | fast | rank=1 | 19 | 17 | 11 | 12 | $300 | +169 (-104..+442) | +0.56 (-0.22..+1.35) | 0.22 |  | +81..+194 |
| exec_fallback | fast | rank=2 | 7 | 6 | 2 | 3 | $203 | +22 (no CI: <10 weeks) | +0.11 | 0.81 |  | -39..+47 |
| exec_fallback | kworb | all | 31 | 22 | 11 | 11 | $489 | +33 (-337..+403) | +0.07 (-0.69..+0.83) | 0.86 |  | -70..+83 |
| exec_fallback | kworb | ex_top2_events | 30 | 21 | 10 | 11 | $464 | -36 (-376..+304) | -0.08 (-0.81..+0.65) | 0.83 | two largest events by taker volume | -139..+14 |
| exec_fallback | kworb | ex_largest_position | 30 | 22 | 10 | 11 | $464 | -70 (-366..+226) | -0.15 (-0.78..+0.48) | 0.63 | market 836978 dk1 pnl $+103 | -139..-20 |
| exec_fallback | kworb | ex_largest_market | 30 | 22 | 10 | 11 | $464 | -70 (-366..+226) | -0.15 (-0.78..+0.48) | 0.62 | market 836978 | -139..-20 |
| exec_fallback | kworb | ex_largest_week | 29 | 21 | 10 | 10 | $464 | -70 (-367..+228) | -0.15 (-0.78..+0.48) | 0.63 | 2025-12-11 | -139..-19 |
| exec_fallback | kworb | ex_2_most_influential_events | 28 | 20 | 9 | 10 | $439 | -139 (-392..+114) | -0.32 (-0.87..+0.24) | 0.26 | 98168,111963 | -194..-89 |
| exec_fallback | kworb | ex_2_most_influential_weeks | 28 | 20 | 9 | 10 | $439 | -139 (-392..+114) | -0.32 (-0.87..+0.24) | 0.26 | 2025-12-11,2025-12-25 | -194..-89 |
| exec_fallback | kworb | ex_week_2026-10-08 | 30 | 21 | 11 | 11 | $464 | +58 (-308..+425) | +0.13 (-0.67..+0.92) | 0.76 | 2026-10-08 | -45..+109 |
| exec_fallback | kworb | ex_holiday_2025 | 26 | 19 | 9 | 9 | $414 | -114 (-365..+137) | -0.28 (-0.86..+0.31) | 0.36 | weeks ending 2025-12-04..2026-01-01 | -169..-64 |
| exec_fallback | kworb | pre_2026-04-10 | 11 | 9 | 5 | 5 | $173 | +79 (no CI: <10 weeks) | +0.46 | 0.58 |  | -24..+105 |
| exec_fallback | kworb | post_2026-04-10 | 20 | 13 | 6 | 6 | $316 | -46 (-296..+203) | -0.15 (-0.92..+0.63) | 0.69 |  | -101..+4 |
| exec_fallback | kworb | tape_fills_only | 11 | 11 | 5 | 11 | $34 | -0 (-19..+18) | -0.01 (-0.55..+0.52) | 0.97 |  | -6..+4 |
| exec_fallback | kworb | no_tape_fill_only | 20 | 15 | 6 | 0 | $455 | +34 (-352..+419) | +0.07 (-0.78..+0.93) | 0.86 |  | -70..+84 |
| exec_fallback | kworb | repricing_after_decision | 3 | 2 | 1 | 1 | $41 | -41 (no CI: <10 weeks) | -1.00 | 0.50 | decisions followed by the day's largest repricing | -25..-16 |
| exec_fallback | kworb | ex_repricing_after_decision | 28 | 22 | 10 | 10 | $448 | +74 (-277..+426) | +0.17 (-0.62..+0.95) | 0.67 |  | -29..+108 |
| exec_fallback | kworb | rank=1 | 22 | 18 | 8 | 9 | $328 | +60 (-258..+378) | +0.18 (-0.78..+1.15) | 0.70 |  | -43..+86 |
| exec_fallback | kworb | rank=2 | 9 | 8 | 3 | 2 | $162 | -27 (no CI: <10 weeks) | -0.17 | 0.76 |  | -83..-2 |

By days_known of entry (threshold 0.05; trades / wins / stake / P&L $; no intervals, every cell has few weeks):

| rule | feed | dk=0 | dk=1 | dk=2 | dk=3 | dk=4 | dk=5 | dk=6 |
|---|---|---|---|---|---|---|---|---|
| primary | fast | 1 / 1 / $11 / +6 | 5 / 4 / $79 / +90 | 2 / 2 / $104 / +31 | 1 / 1 / $1 / +25 | 1 / 0 / $9 / -9 | 2 / 2 / $32 / +121 | - |
| primary | kworb | 1 / 1 / $11 / +6 | 4 / 2 / $14 / +9 | 1 / 1 / $6 / +1 | 2 / 1 / $0 / +2 | 1 / 0 / $4 / -4 | 1 / 0 / $1 / -1 | - |
| exec | fast | 1 / 1 / $11 / +6 | 5 / 4 / $79 / +90 | 2 / 2 / $104 / +31 | 3 / 1 / $16 / +10 | 2 / 0 / $11 / -11 | 3 / 2 / $33 / +120 | 1 / 1 / $3 / +0 |
| exec | kworb | 1 / 1 / $11 / +6 | 4 / 2 / $14 / +9 | 2 / 2 / $10 / +2 | 3 / 1 / $1 / +2 | 1 / 0 / $4 / -4 | 3 / 1 / $2 / -2 | - |
| quote_fallback | fast | 3 / 2 / $61 / +50 | 5 / 4 / $103 / +133 | 7 / 3 / $211 / -49 | - | 3 / 0 / $50 / -51 | 4 / 3 / $82 / +100 | - |
| quote_fallback | kworb | 3 / 2 / $61 / +50 | 7 / 3 / $108 / +106 | 4 / 2 / $63 / -14 | 6 / 0 / $125 / -126 | 3 / 1 / $45 / +45 | 3 / 1 / $57 / -3 | 1 / 0 / $25 / -25 |
| exec_fallback | fast | 3 / 2 / $61 / +50 | 5 / 4 / $103 / +133 | 7 / 3 / $211 / -49 | 2 / 0 / $15 / -15 | 4 / 0 / $52 / -52 | 4 / 3 / $58 / +124 | 1 / 1 / $3 / +0 |
| exec_fallback | kworb | 3 / 2 / $61 / +50 | 7 / 3 / $108 / +106 | 5 / 3 / $67 / -14 | 7 / 0 / $125 / -126 | 3 / 1 / $45 / +45 | 5 / 2 / $57 / -3 | 1 / 0 / $25 / -25 |

## 6. Largest positions (threshold 0.05, base timing)

**Rule `primary`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 1325775 | 2026-11-12 | 1 | BbY WOW - KAROL G, Judeline, rus | 1 | 0.552 | 0.185 | 0.371 | tape | 1 | 13 | 52.5 | +88.7 | yes |
| fast | 1121443 | 2026-10-08 | 2 | Nicole Kidman - ADÉLA | 5 | 0.207 | 0.004 | 0.101 | tape | 1 | 38 | 9.7 | +85.9 | yes |
| fast | 250298 | 2026-03-12 | 1 | American Girls - Harry Styles | 5 | 0.507 | 0.355 | 0.388 | tape | 7 | 14 | 22.5 | +35.6 |  |
| fast | 745750 | 2026-07-30 | 2 | Beauty and a Beat - Justin Biebe | 2 | 0.900 | 0.755 | 0.769 | tape | 1 | 44 | 100.0 | +29.8 |  |
| fast | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 3 | 0.576 | 0.031 | 0.048 | tape | 1 | 44 | 1.2 | +25.0 |  |
| kworb | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 1 | 0.689 | 0.315 | 0.330 | tape | 1 | 47 | 5.7 | +11.5 |  |
| fast | 153446 | 2026-01-15 | 1 | End of Beginning - Djo | 0 | 0.944 | 0.655 | 0.671 | tape | 3 | 28 | 11.3 | +5.5 |  |
| kworb | 153446 | 2026-01-15 | 1 | End of Beginning - Djo | 0 | 0.944 | 0.655 | 0.671 | tape | 3 | 28 | 11.3 | +5.5 |  |
| fast | 119076 | 2026-01-01 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.966 | 0.870 | 0.840 | tape | 2 | 13 | 18.9 | +3.6 |  |
| fast | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 1 | 0.691 | 0.255 | 0.309 | tape | 2 | 15 | 1.1 | +2.4 | yes |

**Rule `primary`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 263701 | 2026-03-19 | 1 | Stateside + Zara Larsson - PinkP | 4 | 0.624 | 0.380 | 0.567 | tape | 1 | 24 | 9.2 | -9.2 |  |
| fast | 139458 | 2026-01-08 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.830 | 0.425 | 0.434 | tape | 3 | 7 | 5.4 | -5.4 |  |
| kworb | 966689 | 2026-09-10 | 2 | Loser - Tame Impala | 4 | 0.582 | 0.076 | 0.101 | tape | 1 | 33 | 4.4 | -4.4 |  |
| kworb | 365062 | 2026-04-16 | 1 | Babydoll - Dominic Fike | 1 | 0.311 | 0.160 | 0.227 | tape | 2 | 13 | 3.0 | -3.0 |  |
| kworb | 103466 | 2025-12-18 | 1 | All I Want For Christmas Is You  | 5 | 0.181 | 0.004 | 0.028 | tape | 1 | 29 | 1.5 | -1.5 |  |
| kworb | 489418 | 2026-05-21 | 1 | Beauty and a Beat - Justin Biebe | 3 | 0.141 | 0.036 | 0.086 | tape | 1 | 11 | 0.2 | -0.3 |  |
| kworb | 103466 | 2025-12-18 | 1 | Last Christmas - Wham! | 1 | 0.233 | 0.015 | 0.039 | tape | 1 | 33 | 0.3 | -0.3 |  |

**Rule `exec_fallback`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kworb | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.721 | 0.130 | 0.195 | no_tape_fill | 0 |  | 25.0 | +103.2 |  |
| fast | 1325775 | 2026-11-12 | 1 | BbY WOW - KAROL G, Judeline, rus | 1 | 0.552 | 0.185 | 0.371 | tape | 1 | 13 | 52.5 | +88.7 | yes |
| fast | 1121443 | 2026-10-08 | 2 | Nicole Kidman - ADÉLA | 5 | 0.207 | 0.004 | 0.101 | tape | 1 | 38 | 9.7 | +85.9 | yes |
| fast | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 0 | 0.623 | 0.200 | 0.265 | no_tape_fill | 0 |  | 25.0 | +69.3 |  |
| kworb | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 0 | 0.616 | 0.200 | 0.265 | no_tape_fill | 0 |  | 25.0 | +69.3 |  |
| kworb | 637598 | 2026-07-02 | 1 | Billie Jean - Michael Jackson | 4 | 0.577 | 0.210 | 0.275 | no_tape_fill | 0 |  | 25.0 | +65.7 |  |
| kworb | 1325776 | 2026-11-12 | 2 | Housewife - Tate McRae | 1 | 0.485 | 0.245 | 0.310 | no_tape_fill | 0 |  | 25.0 | +55.5 |  |
| fast | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.723 | 0.290 | 0.355 | no_tape_fill | 0 |  | 25.0 | +45.4 |  |
| fast | 250298 | 2026-03-12 | 1 | American Girls - Harry Styles | 5 | 0.507 | 0.355 | 0.388 | tape | 7 | 14 | 22.5 | +35.6 |  |
| fast | 745750 | 2026-07-30 | 2 | Beauty and a Beat - Justin Biebe | 2 | 0.900 | 0.755 | 0.769 | tape | 1 | 44 | 100.0 | +29.8 |  |

**Rule `exec_fallback`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 966689 | 2026-09-10 | 2 | Loser - Tame Impala | 4 | 0.582 | 0.120 | 0.185 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1082041 | 2026-10-01 | 2 | Patient Zero - Taylor Swift | 3 | 0.721 | 0.149 | 0.214 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| fast | 1082041 | 2026-10-01 | 2 | Patient Zero - Taylor Swift | 2 | 0.296 | 0.154 | 0.219 | no_tape_fill | 0 |  | 25.0 | -25.2 | yes |
| kworb | 1289316 | 2026-11-05 | 2 | Housewife - Tate McRae | 3 | 0.383 | 0.190 | 0.255 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1082039 | 2026-10-01 | 1 | BbY WOW - KAROL G, Judeline, rus | 3 | 0.722 | 0.207 | 0.272 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1289315 | 2026-11-05 | 1 | BbY WOW - KAROL G, Judeline, rus | 3 | 0.392 | 0.225 | 0.290 | no_tape_fill | 0 |  | 25.0 | -25.2 | yes |
| fast | 1121443 | 2026-10-08 | 2 | Patient Zero - Taylor Swift | 0 | 0.537 | 0.255 | 0.320 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1121443 | 2026-10-08 | 2 | Patient Zero - Taylor Swift | 0 | 0.536 | 0.255 | 0.320 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 235086 | 2026-03-05 | 1 | DtMF - Bad Bunny | 1 | 0.781 | 0.350 | 0.395 | no_tape_fill | 0 |  | 25.0 | -25.0 |  |
| kworb | 250298 | 2026-03-12 | 1 | Stateside + Zara Larsson - PinkP | 6 | 0.511 | 0.138 | 0.203 | no_tape_fill | 0 |  | 25.0 | -25.0 |  |

## 7. Stream cells that are not point-in-time masked

`approx_policy="mask"` now removes: in-week `derived_approx` cells; `derived_approx` cells of earlier weeks until their interpolation window (week end + 14 days) is knowable; and replaces the one restated cell (2025-12-24 Last Christmas) by the value kworb printed.

| cells | feed | log loss model | diff vs mid (95% CI) | primary rule | quote_fallback rule |
|---|---|---|---|---|---|
| keep | fast | 0.0476 | -0.0081 (-0.0308..+0.0145) | 12 trades, $+263 on $237 | 22 trades, $+183 on $508 |
| keep | kworb | 0.0533 | +0.0012 (-0.0175..+0.0199) | 10 trades, $+12 on $38 | 27 trades, $+33 on $485 |
| keep | both | 0.0506 | -0.0033 (-0.0237..+0.0172) |  |  |
| mask | fast | 0.0533 | -0.0024 (-0.0246..+0.0197) | 13 trades, $+250 on $246 | 24 trades, $+176 on $542 |
| mask | kworb | 0.0592 | +0.0071 (-0.0107..+0.0249) | 12 trades, $+12 on $41 | 30 trades, $+86 on $514 |
| mask | both | 0.0564 | +0.0025 (-0.0172..+0.0222) |  |  |

Predictions that move by more than 0.01 when masked: 524 of 7311 (46 events); largest change 0.965.

## 8b. Model-flagged regimes (coherent rows, log-loss difference vs mid)

| flag | feed | n rows | events | weeks | diff (95% CI) | p |
|---|---|---|---|---|---|---|
| seg_release | fast | 579 | 17 | 13 | +0.0142 (-0.0223..+0.0507) | 0.57 |
| seg_release | kworb | 649 | 17 | 13 | +0.0223 (-0.0063..+0.0509) | 0.11 |
| seg_release | both | 1228 | 17 | 13 | +0.0185 (-0.0134..+0.0504) | 0.27 |
| seg_holiday | fast | 348 | 6 | 6 | -0.0353 (no CI: <10 weeks) | 0.34 |
| seg_holiday | kworb | 348 | 6 | 6 | -0.0267 (no CI: <10 weeks) | 0.53 |
| seg_holiday | both | 696 | 6 | 6 | -0.0310 (no CI: <10 weeks) | 0.41 |

## 9. Calibration (coherent rows, model bins)

A market appears on up to 7 decision days: `markets` is the number of distinct markets, and the test uses one observation per market (binomial p of the number of winning markets against the mean probability).

| feed | bin | rows | weeks | events | markets | mean p | row win rate | winning markets | binomial p |
|---|---|---|---|---|---|---|---|---|---|
| fast | [0.0, 0.02) | 1987 | 48 | 63 | 476 | 0.002 | 0.000 | 0/476 | 0.63 |
| fast | [0.02, 0.05) | 60 | 26 | 32 | 44 | 0.032 | 0.017 | 1/44 | 1.00 |
| fast | [0.05, 0.1) | 30 | 19 | 22 | 28 | 0.070 | 0.100 | 3/28 | 0.44 |
| fast | [0.1, 0.2) | 31 | 17 | 20 | 25 | 0.140 | 0.129 | 3/25 | 1.00 |
| fast | [0.2, 0.3) | 28 | 12 | 15 | 22 | 0.256 | 0.250 | 5/22 | 1.00 |
| fast | [0.3, 0.4) | 17 | 10 | 10 | 13 | 0.343 | 0.294 | 4/13 | 1.00 |
| fast | [0.4, 0.5) | 8 | 6 | 7 | 8 | 0.457 | 0.500 | 4/8 | 1.00 |
| fast | [0.5, 0.6) | 11 | 9 | 9 | 10 | 0.550 | 0.636 | 7/10 | 0.53 |
| fast | [0.6, 0.7) | 20 | 12 | 13 | 14 | 0.656 | 0.750 | 10/14 | 0.78 |
| fast | [0.7, 0.8) | 20 | 14 | 17 | 17 | 0.762 | 0.650 | 12/17 | 0.57 |
| fast | [0.8, 0.9) | 33 | 24 | 27 | 27 | 0.849 | 0.879 | 24/27 | 0.79 |
| fast | [0.9, 0.95) | 44 | 22 | 28 | 28 | 0.928 | 1.000 | 28/28 | 0.26 |
| fast | [0.95, 0.98) | 119 | 40 | 48 | 48 | 0.971 | 1.000 | 48/48 | 0.65 |
| fast | [0.98, 1.0) | 22 | 11 | 11 | 11 | 0.984 | 1.000 | 11/11 | 1.00 |
| kworb | [0.0, 0.02) | 2143 | 48 | 63 | 475 | 0.002 | 0.000 | 0/475 | 0.64 |
| kworb | [0.02, 0.05) | 82 | 29 | 35 | 56 | 0.032 | 0.012 | 1/56 | 1.00 |
| kworb | [0.05, 0.1) | 43 | 21 | 27 | 37 | 0.069 | 0.116 | 3/37 | 0.74 |
| kworb | [0.1, 0.2) | 44 | 20 | 25 | 33 | 0.147 | 0.114 | 3/33 | 0.62 |
| kworb | [0.2, 0.3) | 28 | 16 | 19 | 24 | 0.258 | 0.214 | 5/24 | 0.82 |
| kworb | [0.3, 0.4) | 23 | 11 | 14 | 17 | 0.344 | 0.261 | 5/17 | 0.80 |
| kworb | [0.4, 0.5) | 11 | 6 | 7 | 10 | 0.456 | 0.636 | 6/10 | 0.36 |
| kworb | [0.5, 0.6) | 16 | 12 | 13 | 14 | 0.556 | 0.562 | 9/14 | 0.60 |
| kworb | [0.6, 0.7) | 24 | 15 | 16 | 16 | 0.657 | 0.833 | 13/16 | 0.29 |
| kworb | [0.7, 0.8) | 23 | 15 | 18 | 18 | 0.759 | 0.565 | 13/18 | 0.78 |
| kworb | [0.8, 0.9) | 35 | 24 | 27 | 27 | 0.847 | 0.857 | 24/27 | 0.79 |
| kworb | [0.9, 0.95) | 51 | 27 | 34 | 34 | 0.927 | 1.000 | 34/34 | 0.18 |
| kworb | [0.95, 0.98) | 122 | 41 | 50 | 50 | 0.971 | 1.000 | 50/50 | 0.41 |
| kworb | [0.98, 1.0) | 23 | 12 | 12 | 12 | 0.984 | 1.000 | 12/12 | 1.00 |

## 10. Comparisons counted

- 29 `evaluate()` calls in this suite (fixed list in `backtest/report.py`): family A: 16, family B: 2, family C: 9, family D: 2.
- Intervals produced by these calls: 7940 (every one is in the csv tables; the tables above show a subset).
- Rows in `backtest/out/comparisons_log.csv`: 68 before this suite, 240 after (two rows per call, one per feed; the first 68 rows are the version-1 runs made before the review).
- Primary cells were declared before the version-2 runs (`backtest/evaluate.py`, `PRIMARY_RULE`): pooled coherent log-loss difference with both feeds as one weekly cluster; P&L per dollar on the kworb feed at threshold 0.05, quote trigger, tape fills only. Everything else is secondary.

## Files

`results/prob_metrics_all.csv`, `results/trade_summary_all.csv`, `results/trades_all.csv`, `results/later_mid.csv`, `results/calibration.csv`, `results/evaluate_calls.csv`, `preds.parquet` (base timing), `preds_variants/` (other timings, masked cells, nested variants).
