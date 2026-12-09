# m1_projection - results on the TRAINING events (harness version 2, after the review)

Generated 2026-12-08 01:52 UTC by `python -m backtest.report m1_projection`. 7311 grid rows, 64 events, 48 tracking weeks, both feeds. Holdout events (title date after 2026-11-13) were not predicted, scored or looked at. The version-1 results (before the review) are in `strategy/review/before/`; what changed and why is in `strategy/review/RESOLUTION.md`.

Reading rules for every table: intervals are week-cluster t intervals and are printed only for cells with at least 10 tracking weeks; p = two-sided sign-flip test over weeks; Holm = adjusted over all secondary cells of the same evaluate() call. The fast feed is an UPPER BOUND: its 14:15 UTC release time has never been observed. Dollar P&L per dollar staked leads; per-share numbers weight a $2 position like a $100 one. The per-dollar interval is a linearised ratio interval: when one week holds most of the stake it is too narrow, so read it together with the interval of total P&L and the leave-out rows of section 5.

## 1. Verdict and pre-declared primary cells

- **Forecast (primary):** log loss on coherent rows, both feeds pooled and clustered by week: model 0.0586, mid 0.0539, difference +0.0047 (-0.0129..+0.0224) over 48 weeks, sign-flip p 0.61; the model is not distinguishable from the market mid. Leave-one-week-out range +0.0020..+0.0096; the model was better in 19 of 48 weeks.
- Without its two most influential weeks (2026-10-08,2025-12-11): +0.0133 (+0.0002..+0.0265).
- **Trading (primary: kworb feed, threshold 0.05, quote trigger, tape fills only, 25% participation, $100 stake):** 11 trades in 8 weeks, 5 wins, $33 staked in total, P&L $+15, per dollar staked +0.47 (no CI: <10 weeks), sign-flip p 0.32. This is not distinguishable from zero. Median stake obtained per trade $1.9.
- **All 36 pooled trading cells of the base timing** (4 thresholds x 4 rules x 2 feeds, cells with trades): 28 have at least 10 weeks and an interval, 8 of those exclude zero. Smallest sign-flip p: 0.0200 (fast, primary, threshold 0.05), Holm-adjusted over these 36 cells 0.72. Total stake per configuration $24 to $524 over the whole training year.
- **Fast feed, same rule (upper bound, not a result):** 16 trades, $+344 on $206, per dollar +1.67 (+0.77..+2.56), p 0.0200, 12 wins. Without its largest market: 15 trades, $+161 on $136, per dollar +1.19 (+0.48..+1.89), p 0.0400. Without decisions that were followed the same day by the market's main repricing: 12 trades, $+48 on $57, per dollar +0.84 (-0.25..+1.93), p 0.13. Decision at 15:00 UTC: 11 trades, $+120 on $203, per dollar +0.59 (+0.05..+1.14), p 0.15. Decision at 15:30 UTC: 10 trades, $+32 on $120, per dollar +0.27 (-0.12..+0.66), p 0.20. Decision at 17:00 UTC: 13 trades, $+25 on $90, per dollar +0.27 (+0.00..+0.55), p 0.0557.
- **Conclusion: no evidence of a tradable edge.** Neither pre-declared primary cell is distinguishable from zero and no secondary trading cell survives the Holm adjustment. Positive fast-feed cells need the unobserved 14:15 UTC release and shrink when the decision is delayed; the stake that the tape would actually have filled is a few hundred dollars over the whole year. Sections 3-6 show how each dollar number depends on the decision time and on single positions.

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

## 2. Probability metrics, model vs market mid on identical rows (base timing)

Difference = model - mid; negative = model better.

| feed | rows | segment | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p | weeks model better | leave-one-week-out range | Brier diff (95% CI) | dropped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | coherent | all | 2430 | 48 | 0.0538 | 0.0557 | -0.0019 (-0.0214..+0.0176) | 0.85 | 1.00 | 19/48 | -0.0048..+0.0045 | -0.0005 (-0.0062..+0.0052) |  |
| fast | coherent | ex_top2_events | 2320 | 46 | 0.0541 | 0.0531 | +0.0010 (-0.0185..+0.0205) | 0.92 | 1.00 | 18/46 | -0.0019..+0.0078 | +0.0009 (-0.0043..+0.0061) | two largest events by taker volume |
| fast | coherent | pre_2026-04-10 | 967 | 20 | 0.0473 | 0.0574 | -0.0101 (-0.0382..+0.0180) | 0.48 | 1.00 | 12/20 | -0.0165..-0.0013 | -0.0067 (-0.0165..+0.0031) |  |
| fast | coherent | post_2026-04-10 | 1463 | 28 | 0.0581 | 0.0546 | +0.0035 (-0.0241..+0.0311) | 0.84 | 1.00 | 7/28 | -0.0011..+0.0146 | +0.0036 (-0.0030..+0.0102) |  |
| fast | coherent | ex_2_most_influential_weeks | 2320 | 46 | 0.0460 | 0.0377 | +0.0083 (-0.0047..+0.0213) | 0.21 | 1.00 | 17/46 | +0.0056..+0.0117 | +0.0016 (-0.0034..+0.0067) | 2026-10-08,2025-12-11 |
| fast | coherent | ex_week_2026-10-08 | 2370 | 47 | 0.0465 | 0.0420 | +0.0045 (-0.0104..+0.0194) | 0.56 | 1.00 | 18/47 | +0.0017..+0.0083 | +0.0003 (-0.0053..+0.0059) | 2026-10-08 |
| fast | coherent | ex_holiday_2025 | 2152 | 43 | 0.0537 | 0.0473 | +0.0064 (-0.0127..+0.0255) | 0.56 | 1.00 | 14/43 | +0.0034..+0.0139 | +0.0031 (-0.0014..+0.0075) | weeks ending 2025-12-04..2026-01-01 |
| fast | coherent | repricing_after_decision | 232 | 17 | 0.0944 | 0.1558 | -0.0614 (-0.1572..+0.0344) | 0.22 | 1.00 | 8/17 | -0.0731..-0.0212 | -0.0148 (-0.0377..+0.0080) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | coherent | ex_repricing_after_decision | 2198 | 48 | 0.0495 | 0.0452 | +0.0044 (-0.0106..+0.0193) | 0.57 | 1.00 | 20/48 | +0.0013..+0.0084 | +0.0010 (-0.0039..+0.0060) | those decisions removed |
| fast | all_priced | all | 3623 | 48 | 0.0920 | 0.1188 | -0.0267 (-0.0541..+0.0006) | 0.0567 | 1.00 | 26/48 | -0.0311..-0.0178 | -0.0081 (-0.0170..+0.0009) |  |
| fast | all_priced | ex_top2_events | 3483 | 46 | 0.0938 | 0.1185 | -0.0247 (-0.0531..+0.0037) | 0.0927 | 1.00 | 24/46 | -0.0292..-0.0153 | -0.0070 (-0.0162..+0.0022) | two largest events by taker volume |
| fast | all_priced | pre_2026-04-10 | 1315 | 20 | 0.0623 | 0.0736 | -0.0113 (-0.0446..+0.0219) | 0.51 | 1.00 | 11/20 | -0.0177..-0.0003 | -0.0061 (-0.0177..+0.0055) |  |
| fast | all_priced | post_2026-04-10 | 2308 | 28 | 0.1090 | 0.1445 | -0.0355 (-0.0751..+0.0040) | 0.0740 | 1.00 | 15/28 | -0.0429..-0.0217 | -0.0092 (-0.0220..+0.0037) |  |
| fast | all_priced | ex_2_most_influential_weeks | 3413 | 46 | 0.0914 | 0.1053 | -0.0139 (-0.0347..+0.0069) | 0.19 | 1.00 | 24/46 | -0.0182..-0.0101 | -0.0036 (-0.0100..+0.0029) | 2026-07-23,2025-12-11 |
| fast | all_priced | ex_week_2026-10-08 | 3553 | 47 | 0.0848 | 0.1087 | -0.0239 (-0.0513..+0.0035) | 0.0897 | 1.00 | 25/47 | -0.0282..-0.0146 | -0.0079 (-0.0170..+0.0012) | 2026-10-08 |
| fast | all_priced | ex_holiday_2025 | 3294 | 43 | 0.0949 | 0.1168 | -0.0219 (-0.0509..+0.0072) | 0.14 | 1.00 | 22/43 | -0.0265..-0.0118 | -0.0058 (-0.0151..+0.0035) | weeks ending 2025-12-04..2026-01-01 |
| fast | all_priced | repricing_after_decision | 642 | 29 | 0.1189 | 0.2366 | -0.1177 (-0.1743..-0.0611) | 0.0005 | 0.0535 | 21/29 | -0.1284..-0.1019 | -0.0342 (-0.0518..-0.0167) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | all_priced | ex_repricing_after_decision | 2981 | 48 | 0.0862 | 0.0934 | -0.0072 (-0.0295..+0.0152) | 0.52 | 1.00 | 25/48 | -0.0118..-0.0006 | -0.0024 (-0.0100..+0.0052) | those decisions removed |
| kworb | coherent | all | 2668 | 48 | 0.0629 | 0.0521 | +0.0108 (-0.0060..+0.0276) | 0.22 | 1.00 | 19/48 | +0.0079..+0.0144 | +0.0034 (-0.0024..+0.0091) |  |
| kworb | coherent | ex_top2_events | 2558 | 46 | 0.0637 | 0.0499 | +0.0137 (-0.0028..+0.0303) | 0.10 | 1.00 | 17/46 | +0.0108..+0.0176 | +0.0046 (-0.0008..+0.0100) | two largest events by taker volume |
| kworb | coherent | pre_2026-04-10 | 1028 | 20 | 0.0532 | 0.0549 | -0.0017 (-0.0318..+0.0283) | 0.87 | 1.00 | 13/20 | -0.0089..+0.0073 | -0.0038 (-0.0140..+0.0065) |  |
| kworb | coherent | post_2026-04-10 | 1640 | 28 | 0.0690 | 0.0504 | +0.0186 (-0.0019..+0.0391) | 0.0840 | 1.00 | 6/28 | +0.0142..+0.0246 | +0.0078 (+0.0014..+0.0142) |  |
| kworb | coherent | ex_2_most_influential_weeks | 2537 | 46 | 0.0598 | 0.0482 | +0.0116 (-0.0033..+0.0264) | 0.13 | 1.00 | 18/46 | +0.0089..+0.0152 | +0.0037 (-0.0011..+0.0085) | 2025-12-11,2026-08-27 |
| kworb | coherent | ex_week_2026-10-08 | 2598 | 47 | 0.0524 | 0.0382 | +0.0142 (-0.0016..+0.0299) | 0.0850 | 1.00 | 18/47 | +0.0113..+0.0180 | +0.0035 (-0.0023..+0.0094) | 2026-10-08 |
| kworb | coherent | ex_holiday_2025 | 2390 | 43 | 0.0640 | 0.0453 | +0.0187 (+0.0032..+0.0342) | 0.0220 | 1.00 | 14/43 | +0.0158..+0.0228 | +0.0066 (+0.0019..+0.0113) | weeks ending 2025-12-04..2026-01-01 |
| kworb | coherent | repricing_after_decision | 55 | 6 | 0.0769 | 0.0322 | +0.0448 (no CI: <10 weeks) | 0.25 | 1.00 | 3/6 | +0.0063..+0.0550 | +0.0185 | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | coherent | ex_repricing_after_decision | 2613 | 48 | 0.0626 | 0.0526 | +0.0101 (-0.0067..+0.0268) | 0.24 | 1.00 | 18/48 | +0.0074..+0.0137 | +0.0030 (-0.0026..+0.0087) | those decisions removed |
| kworb | all_priced | all | 3688 | 48 | 0.0913 | 0.1005 | -0.0092 (-0.0333..+0.0149) | 0.46 | 1.00 | 26/48 | -0.0130..-0.0021 | -0.0027 (-0.0107..+0.0054) |  |
| kworb | all_priced | ex_top2_events | 3548 | 46 | 0.0931 | 0.1001 | -0.0070 (-0.0319..+0.0179) | 0.60 | 1.00 | 24/46 | -0.0109..+0.0005 | -0.0017 (-0.0099..+0.0065) | two largest events by taker volume |
| kworb | all_priced | pre_2026-04-10 | 1326 | 20 | 0.0614 | 0.0676 | -0.0062 (-0.0391..+0.0267) | 0.72 | 1.00 | 13/20 | -0.0124..+0.0054 | -0.0047 (-0.0162..+0.0068) |  |
| kworb | all_priced | post_2026-04-10 | 2362 | 28 | 0.1081 | 0.1190 | -0.0109 (-0.0451..+0.0234) | 0.55 | 1.00 | 13/28 | -0.0169..+0.0004 | -0.0015 (-0.0128..+0.0097) |  |
| kworb | all_priced | ex_2_most_influential_weeks | 3478 | 46 | 0.0908 | 0.0886 | +0.0022 (-0.0166..+0.0209) | 0.81 | 1.00 | 24/46 | -0.0015..+0.0048 | +0.0014 (-0.0046..+0.0073) | 2026-07-23,2025-12-11 |
| kworb | all_priced | ex_week_2026-10-08 | 3618 | 47 | 0.0843 | 0.0914 | -0.0071 (-0.0314..+0.0171) | 0.58 | 1.00 | 25/47 | -0.0109..+0.0002 | -0.0026 (-0.0109..+0.0056) | 2026-10-08 |
| kworb | all_priced | ex_holiday_2025 | 3359 | 43 | 0.0942 | 0.0976 | -0.0034 (-0.0283..+0.0215) | 0.80 | 1.00 | 22/43 | -0.0074..+0.0047 | -0.0002 (-0.0082..+0.0078) | weeks ending 2025-12-04..2026-01-01 |
| kworb | all_priced | repricing_after_decision | 191 | 14 | 0.0993 | 0.2144 | -0.1151 (-0.1971..-0.0331) | 0.0300 | 1.00 | 10/14 | -0.1327..-0.0971 | -0.0309 (-0.0598..-0.0020) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | all_priced | ex_repricing_after_decision | 3497 | 48 | 0.0909 | 0.0943 | -0.0034 (-0.0265..+0.0197) | 0.78 | 1.00 | 24/48 | -0.0072..+0.0032 | -0.0011 (-0.0089..+0.0066) | those decisions removed |
| both | coherent | all | 5098 | 48 | 0.0586 | 0.0539 | +0.0047 (-0.0129..+0.0224) | 0.61 | primary | 19/48 | +0.0020..+0.0096 | +0.0015 (-0.0040..+0.0071) |  |
| both | coherent | ex_top2_events | 4878 | 46 | 0.0591 | 0.0514 | +0.0077 (-0.0098..+0.0251) | 0.40 | 1.00 | 18/46 | +0.0049..+0.0128 | +0.0029 (-0.0023..+0.0080) | two largest events by taker volume |
| both | coherent | pre_2026-04-10 | 1995 | 20 | 0.0504 | 0.0561 | -0.0058 (-0.0345..+0.0230) | 0.68 | 1.00 | 12/20 | -0.0120..+0.0031 | -0.0052 (-0.0150..+0.0047) |  |
| both | coherent | post_2026-04-10 | 3103 | 28 | 0.0639 | 0.0524 | +0.0115 (-0.0116..+0.0346) | 0.33 | 1.00 | 7/28 | +0.0073..+0.0199 | +0.0058 (-0.0004..+0.0121) |  |
| both | coherent | ex_2_most_influential_weeks | 4868 | 46 | 0.0492 | 0.0358 | +0.0133 (+0.0002..+0.0265) | 0.0497 | 1.00 | 17/46 | +0.0108..+0.0166 | +0.0034 (-0.0016..+0.0083) | 2026-10-08,2025-12-11 |
| both | coherent | ex_week_2026-10-08 | 4968 | 47 | 0.0495 | 0.0400 | +0.0096 (-0.0055..+0.0246) | 0.22 | 1.00 | 18/47 | +0.0069..+0.0133 | +0.0020 (-0.0036..+0.0076) | 2026-10-08 |
| both | coherent | ex_holiday_2025 | 4542 | 43 | 0.0591 | 0.0463 | +0.0129 (-0.0037..+0.0295) | 0.13 | 1.00 | 14/43 | +0.0101..+0.0186 | +0.0049 (+0.0005..+0.0093) | weeks ending 2025-12-04..2026-01-01 |
| both | coherent | repricing_after_decision | 287 | 17 | 0.0911 | 0.1321 | -0.0410 (-0.1243..+0.0422) | 0.39 | 1.00 | 8/17 | -0.0556..-0.0081 | -0.0085 (-0.0300..+0.0131) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | coherent | ex_repricing_after_decision | 4811 | 48 | 0.0566 | 0.0492 | +0.0075 (-0.0082..+0.0231) | 0.35 | 1.00 | 19/48 | +0.0046..+0.0113 | +0.0021 (-0.0030..+0.0073) | those decisions removed |
| both | all_priced | all | 7311 | 48 | 0.0917 | 0.1096 | -0.0179 (-0.0433..+0.0075) | 0.17 | 1.00 | 26/48 | -0.0219..-0.0099 | -0.0053 (-0.0137..+0.0030) |  |
| both | all_priced | ex_top2_events | 7031 | 46 | 0.0935 | 0.1093 | -0.0158 (-0.0421..+0.0105) | 0.25 | 1.00 | 24/46 | -0.0199..-0.0073 | -0.0043 (-0.0129..+0.0042) | two largest events by taker volume |
| both | all_priced | pre_2026-04-10 | 2641 | 20 | 0.0618 | 0.0706 | -0.0088 (-0.0417..+0.0242) | 0.62 | 1.00 | 11/20 | -0.0150..+0.0026 | -0.0054 (-0.0169..+0.0061) |  |
| both | all_priced | post_2026-04-10 | 4670 | 28 | 0.1085 | 0.1316 | -0.0231 (-0.0595..+0.0134) | 0.23 | 1.00 | 15/28 | -0.0297..-0.0106 | -0.0053 (-0.0172..+0.0066) |  |
| both | all_priced | ex_2_most_influential_weeks | 6891 | 46 | 0.0911 | 0.0969 | -0.0058 (-0.0251..+0.0135) | 0.55 | 1.00 | 24/46 | -0.0097..-0.0025 | -0.0011 (-0.0071..+0.0049) | 2026-07-23,2025-12-11 |
| both | all_priced | ex_week_2026-10-08 | 7171 | 47 | 0.0846 | 0.1000 | -0.0154 (-0.0409..+0.0101) | 0.24 | 1.00 | 25/47 | -0.0195..-0.0072 | -0.0053 (-0.0138..+0.0033) | 2026-10-08 |
| both | all_priced | ex_holiday_2025 | 6653 | 43 | 0.0945 | 0.1071 | -0.0125 (-0.0392..+0.0141) | 0.38 | 1.00 | 22/43 | -0.0168..-0.0035 | -0.0030 (-0.0115..+0.0055) | weeks ending 2025-12-04..2026-01-01 |
| both | all_priced | repricing_after_decision | 833 | 29 | 0.1144 | 0.2315 | -0.1171 (-0.1713..-0.0629) | 0.0007 | 0.0795 | 23/29 | -0.1294..-0.1016 | -0.0335 (-0.0509..-0.0160) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | all_priced | ex_repricing_after_decision | 6478 | 48 | 0.0887 | 0.0939 | -0.0051 (-0.0276..+0.0173) | 0.66 | 1.00 | 24/48 | -0.0093..+0.0014 | -0.0017 (-0.0093..+0.0058) | those decisions removed |

By market rank and by days_known (coherent rows):

| feed | slice | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p |
|---|---|---|---|---|---|---|---|---|
| fast | rank=1 | 2020 | 48 | 0.0399 | 0.0407 | -0.0008 (-0.0162..+0.0146) | 0.91 | 1.00 |
| fast | rank=2 | 410 | 15 | 0.1225 | 0.1299 | -0.0073 (-0.1009..+0.0863) | 1.00 | 1.00 |
| fast | days_known=0 | 134 | 14 | 0.2350 | 0.1391 | +0.0959 (-0.0368..+0.2286) | 0.16 | 1.00 |
| fast | days_known=1 | 160 | 18 | 0.0720 | 0.1060 | -0.0340 (-0.0840..+0.0160) | 0.18 | 1.00 |
| fast | days_known=2 | 276 | 27 | 0.0793 | 0.0837 | -0.0044 (-0.0391..+0.0303) | 0.81 | 1.00 |
| fast | days_known=3 | 371 | 36 | 0.0654 | 0.0926 | -0.0273 (-0.0644..+0.0098) | 0.12 | 1.00 |
| fast | days_known=4 | 460 | 41 | 0.0318 | 0.0299 | +0.0020 (-0.0146..+0.0185) | 0.79 | 1.00 |
| fast | days_known=5 | 518 | 45 | 0.0383 | 0.0392 | -0.0009 (-0.0311..+0.0292) | 0.98 | 1.00 |
| fast | days_known=6 | 511 | 45 | 0.0140 | 0.0162 | -0.0022 (-0.0143..+0.0098) | 0.89 | 1.00 |
| kworb | rank=1 | 2210 | 48 | 0.0462 | 0.0373 | +0.0089 (-0.0075..+0.0254) | 0.30 | 1.00 |
| kworb | rank=2 | 458 | 15 | 0.1435 | 0.1238 | +0.0198 (-0.0393..+0.0788) | 0.48 | 1.00 |
| kworb | days_known=0 | 134 | 14 | 0.2349 | 0.1391 | +0.0958 (-0.0366..+0.2283) | 0.15 | 1.00 |
| kworb | days_known=1 | 238 | 24 | 0.1142 | 0.1221 | -0.0079 (-0.0472..+0.0313) | 0.69 | 1.00 |
| kworb | days_known=2 | 344 | 33 | 0.0870 | 0.0795 | +0.0075 (-0.0284..+0.0434) | 0.69 | 1.00 |
| kworb | days_known=3 | 422 | 39 | 0.0615 | 0.0612 | +0.0003 (-0.0296..+0.0303) | 0.99 | 1.00 |
| kworb | days_known=4 | 491 | 45 | 0.0415 | 0.0422 | -0.0008 (-0.0206..+0.0190) | 0.92 | 1.00 |
| kworb | days_known=5 | 521 | 46 | 0.0378 | 0.0226 | +0.0152 (-0.0007..+0.0312) | 0.0380 | 1.00 |
| kworb | days_known=6 | 518 | 45 | 0.0256 | 0.0111 | +0.0146 (-0.0054..+0.0345) | 0.16 | 1.00 |
| both | rank=1 | 4230 | 48 | 0.0432 | 0.0389 | +0.0043 (-0.0114..+0.0199) | 0.59 | 1.00 |
| both | rank=2 | 868 | 15 | 0.1336 | 0.1267 | +0.0070 (-0.0669..+0.0808) | 0.85 | 1.00 |
| both | days_known=0 | 268 | 14 | 0.2350 | 0.1391 | +0.0959 (-0.0367..+0.2284) | 0.15 | 1.00 |
| both | days_known=1 | 398 | 24 | 0.0972 | 0.1156 | -0.0184 (-0.0566..+0.0198) | 0.36 | 1.00 |
| both | days_known=2 | 620 | 33 | 0.0836 | 0.0814 | +0.0022 (-0.0314..+0.0357) | 0.91 | 1.00 |
| both | days_known=3 | 793 | 41 | 0.0633 | 0.0759 | -0.0126 (-0.0452..+0.0200) | 0.53 | 1.00 |
| both | days_known=4 | 951 | 46 | 0.0368 | 0.0362 | +0.0006 (-0.0163..+0.0174) | 0.95 | 1.00 |
| both | days_known=5 | 1039 | 46 | 0.0380 | 0.0309 | +0.0072 (-0.0117..+0.0260) | 0.46 | 1.00 |
| both | days_known=6 | 1029 | 47 | 0.0199 | 0.0136 | +0.0062 (-0.0063..+0.0188) | 0.37 | 1.00 |

## 3. Does the result depend on acting before the market reprices?

Neither publication time is observed. The same information set (same days_known) is scored at later decision times; the model is re-run on each grid. Log-loss difference on coherent rows:

| timing | decision time (days_known >= 1) | fast | kworb | both feeds |
|---|---|---|---|---|
| base | fast 14:30 / kworb 20:15 | -0.0019 (-0.0214..+0.0176) | +0.0108 (-0.0060..+0.0276) | +0.0047 (-0.0129..+0.0224) |
| d30 | fast 15:00 / kworb 20:45 | +0.0024 (-0.0180..+0.0228) | +0.0093 (-0.0088..+0.0274) | +0.0059 (-0.0129..+0.0248) |
| d60 | fast 15:30 / kworb 21:15 | +0.0081 (-0.0075..+0.0238) | +0.0122 (-0.0043..+0.0288) | +0.0102 (-0.0056..+0.0261) |
| late | fast 17:00 / kworb D+2 02:00 | +0.0079 (-0.0106..+0.0264) | +0.0139 (-0.0026..+0.0304) | +0.0110 (-0.0060..+0.0280) |

Base timing, split by whether the day's largest 5-minute repricing (at least 10c, 12:00-24:00 UTC) came AFTER the decision time (hindsight split, reporting only):

| feed | rows | n rows | weeks | diff (95% CI) | p |
|---|---|---|---|---|---|
| fast | repricing_after_decision | 232 | 17 | -0.0614 (-0.1572..+0.0344) | 0.22 |
| fast | ex_repricing_after_decision | 2198 | 48 | +0.0044 (-0.0106..+0.0193) | 0.57 |
| kworb | repricing_after_decision | 55 | 6 | +0.0448 (no CI: <10 weeks) | 0.25 |
| kworb | ex_repricing_after_decision | 2613 | 48 | +0.0101 (-0.0067..+0.0268) | 0.24 |
| both | repricing_after_decision | 287 | 17 | -0.0410 (-0.1243..+0.0422) | 0.39 |
| both | ex_repricing_after_decision | 4811 | 48 | +0.0075 (-0.0082..+0.0231) | 0.35 |

Fast-feed prediction against the mid 5.75 hours later (kworb decision time, same days_known), rows coherent at both times:

| comparison | n rows | weeks | log-loss diff (95% CI) | p |
|---|---|---|---|---|
| model(fast time) - mid(kworb time) | 2212 | 47 | +0.0033 (-0.0102..+0.0167) | 0.65 |
| mid(fast time) - mid(kworb time) | 2212 | 47 | +0.0115 (+0.0017..+0.0213) | 0.0002 |
| model(fast time) - mid(fast time), same rows | 2212 | 47 | -0.0083 (-0.0268..+0.0103) | 0.41 |

Trading at later decision times (threshold 0.05):

| rule | feed | timing | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | base | 16 | 14 | 12 | 16 | $206 | +344 (-77..+765) | +1.67 (+0.77..+2.56) | 0.0200 | +30.0c (+7.9c..+52.1c) | 0.45 / 12% | $2.0 |
| primary | fast | d30 | 11 | 11 | 7 | 11 | $203 | +120 (-95..+335) | +0.59 (+0.05..+1.14) | 0.15 | +16.9c (-10.6c..+44.5c) | 0.47 / 0% | $5.3 |
| primary | fast | d60 | 10 | 10 | 7 | 10 | $120 | +32 (-20..+85) | +0.27 (-0.12..+0.66) | 0.20 | +15.9c (-12.0c..+43.7c) | 0.54 / 0% | $7.5 |
| primary | fast | late | 13 | 12 | 8 | 13 | $90 | +25 (-0..+50) | +0.27 (+0.00..+0.55) | 0.0557 | +21.1c (-4.5c..+46.7c) | 0.40 / 23% | $2.7 |
| primary | kworb | base | 11 | 8 | 5 | 11 | $33 | +15 (no CI: <10 weeks) | +0.47 | 0.32 | +20.1c | 0.25 / 55% | $1.9 |
| primary | kworb | d30 | 10 | 8 | 6 | 10 | $27 | +24 (no CI: <10 weeks) | +0.87 | 0.0312 | +27.3c | 0.33 / 40% | $1.1 |
| primary | kworb | d60 | 5 | 5 | 4 | 5 | $40 | +286 (no CI: <10 weeks) | +7.19 | 0.12 | +42.3c | 0.38 / 20% | $5.4 |
| primary | kworb | late | 7 | 7 | 4 | 7 | $54 | +22 (no CI: <10 weeks) | +0.41 | 0.38 | +16.7c | 0.40 / 29% | $3.0 |
| exec | fast | base | 21 | 17 | 13 | 21 | $247 | +327 (-97..+751) | +1.32 (+0.37..+2.28) | 0.0687 | +18.0c (-1.5c..+37.6c) | 0.44 / 19% | $2.5 |
| exec | fast | d30 | 14 | 14 | 8 | 14 | $156 | +47 (-20..+115) | +0.30 (-0.03..+0.64) | 0.16 | +10.9c (-16.9c..+38.7c) | 0.46 / 7% | $2.8 |
| exec | fast | d60 | 14 | 13 | 8 | 14 | $131 | +34 (-26..+93) | +0.26 (-0.11..+0.63) | 0.25 | +6.1c (-20.9c..+33.0c) | 0.51 / 7% | $4.4 |
| exec | fast | late | 14 | 13 | 8 | 14 | $99 | +15 (-19..+50) | +0.16 (-0.17..+0.48) | 0.35 | +13.1c (-16.2c..+42.4c) | 0.44 / 21% | $2.8 |
| exec | kworb | base | 14 | 11 | 6 | 14 | $38 | +10 (-22..+42) | +0.26 (-0.52..+1.04) | 0.56 | +9.6c (-14.4c..+33.6c) | 0.33 / 43% | $1.7 |
| exec | kworb | d30 | 12 | 10 | 6 | 12 | $32 | +18 (-12..+49) | +0.56 (-0.26..+1.39) | 0.22 | +14.7c (-14.3c..+43.6c) | 0.35 / 33% | $1.5 |
| exec | kworb | d60 | 7 | 7 | 4 | 7 | $41 | +285 (no CI: <10 weeks) | +6.98 | 0.12 | +17.7c | 0.39 / 29% | $3.0 |
| exec | kworb | late | 11 | 10 | 6 | 11 | $75 | +37 (-19..+93) | +0.50 (+0.11..+0.88) | 0.19 | +10.7c (-22.9c..+44.2c) | 0.44 / 27% | $3.0 |
| quote_fallback | fast | base | 26 | 20 | 14 | 15 | $462 | +234 (-148..+617) | +0.51 (-0.14..+1.16) | 0.22 | +13.6c (-1.9c..+29.1c) | 0.40 / 8% | $18.0 |
| quote_fallback | fast | d30 | 25 | 19 | 11 | 9 | $470 | -57 (-324..+211) | -0.12 (-0.68..+0.44) | 0.66 | +3.6c (-13.2c..+20.5c) | 0.40 / 0% | $25.0 |
| quote_fallback | fast | d60 | 21 | 19 | 10 | 9 | $396 | -12 (-283..+260) | -0.03 (-0.71..+0.65) | 0.93 | +5.8c (-12.1c..+23.6c) | 0.42 / 0% | $25.0 |
| quote_fallback | fast | late | 22 | 16 | 10 | 10 | $363 | +143 (-297..+582) | +0.39 (-0.81..+1.60) | 0.53 | +11.3c (-12.0c..+34.5c) | 0.34 / 14% | $20.5 |
| quote_fallback | kworb | base | 26 | 18 | 10 | 8 | $449 | +110 (-287..+507) | +0.25 (-0.65..+1.14) | 0.57 | +8.5c (-9.1c..+26.1c) | 0.30 / 15% | $25.0 |
| quote_fallback | kworb | d30 | 25 | 17 | 11 | 6 | $465 | +121 (-277..+519) | +0.26 (-0.61..+1.13) | 0.54 | +10.6c (-8.2c..+29.4c) | 0.33 / 8% | $25.0 |
| quote_fallback | kworb | d60 | 24 | 17 | 11 | 3 | $497 | +68 (-290..+426) | +0.14 (-0.59..+0.87) | 0.70 | +8.3c (-10.1c..+26.8c) | 0.37 / 0% | $25.0 |
| quote_fallback | kworb | late | 25 | 19 | 12 | 6 | $484 | +91 (-255..+438) | +0.19 (-0.53..+0.90) | 0.61 | +9.4c (-7.6c..+26.5c) | 0.38 / 8% | $25.0 |

Only fills after the first taker fill that follows the assumed release (base timing, threshold 0.05):

| rule | feed | fills | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all fills | 16 | 14 | 12 | 16 | $206 | +344 (-77..+765) | +1.67 (+0.77..+2.56) | 0.0200 | +30.0c (+7.9c..+52.1c) | 0.45 / 12% | $2.0 |
| primary | fast | after first post-print fill | 10 | 10 | 8 | 10 | $112 | +207 (-203..+617) | +1.84 (+0.57..+3.12) | 0.0547 | +28.8c (-4.4c..+62.0c) | 0.51 / 0% | $2.4 |
| primary | kworb | all fills | 11 | 8 | 5 | 11 | $33 | +15 (no CI: <10 weeks) | +0.47 | 0.32 | +20.1c | 0.25 / 55% | $1.9 |
| primary | kworb | after first post-print fill | 9 | 7 | 5 | 9 | $29 | +17 (no CI: <10 weeks) | +0.59 | 0.23 | +26.0c | 0.30 / 44% | $1.5 |
| exec | fast | all fills | 21 | 17 | 13 | 21 | $247 | +327 (-97..+751) | +1.32 (+0.37..+2.28) | 0.0687 | +18.0c (-1.5c..+37.6c) | 0.44 / 19% | $2.5 |
| exec | fast | after first post-print fill | 15 | 13 | 9 | 15 | $151 | +192 (-209..+593) | +1.27 (-0.27..+2.81) | 0.33 | +12.4c (-12.1c..+37.0c) | 0.48 / 13% | $2.5 |
| exec | kworb | all fills | 14 | 11 | 6 | 14 | $38 | +10 (-22..+42) | +0.26 (-0.52..+1.04) | 0.56 | +9.6c (-14.4c..+33.6c) | 0.33 / 43% | $1.7 |
| exec | kworb | after first post-print fill | 11 | 9 | 6 | 11 | $30 | +16 (no CI: <10 weeks) | +0.53 | 0.29 | +14.4c | 0.40 / 36% | $1.2 |

## 4. Trading simulation (base timing)

Buy Yes when the edge exceeds the threshold; marketable limit at p_model - threshold; the order takes 25% of each taker fill of the next 60 minutes whose price is still below the limit, in time order, up to $100; held to resolution; taker fee included; "Other" and late-chart resolutions are losses. `primary` / `exec` need a tape print. `*_fallback` also allow a fill at mid + half spread when the window has no print, only on markets with taker fills on both sides in the previous 24 hours and a mid of at least 0.05, capped at the touch size of the cost table.

| rule | threshold | feed | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | 0.03 | fast | 19 | 16 | 13 | 19 | $210 | +344 (-76..+763) | +1.63 (+0.76..+2.51) | 0.0225 | +21.2c (-0.4c..+42.8c) | 0.47 / 16% | $1.8 |
| primary | 0.03 | kworb | 17 | 14 | 8 | 17 | $57 | +11 (-20..+43) | +0.20 (-0.32..+0.72) | 0.50 | +8.5c (-10.7c..+27.7c) | 0.39 / 41% | $1.9 |
| primary | 0.05 | fast | 16 | 14 | 12 | 16 | $206 | +344 (-77..+765) | +1.67 (+0.77..+2.56) | 0.0200 | +30.0c (+7.9c..+52.1c) | 0.45 / 12% | $2.0 |
| primary (primary) | 0.05 | kworb | 11 | 8 | 5 | 11 | $33 | +15 (no CI: <10 weeks) | +0.47 | 0.32 | +20.1c | 0.25 / 55% | $1.9 |
| primary | 0.08 | fast | 13 | 11 | 10 | 13 | $190 | +343 (-81..+768) | +1.81 (+0.88..+2.74) | 0.0225 | +37.1c (+12.2c..+62.0c) | 0.40 / 15% | $2.3 |
| primary | 0.08 | kworb | 10 | 8 | 4 | 10 | $31 | +13 (no CI: <10 weeks) | +0.42 | 0.44 | +16.7c | 0.23 / 60% | $1.7 |
| primary | 0.12 | fast | 9 | 8 | 7 | 9 | $164 | +325 (no CI: <10 weeks) | +1.98 | 0.0234 | +42.9c | 0.35 / 22% | $2.3 |
| primary | 0.12 | kworb | 7 | 6 | 3 | 7 | $24 | +12 (no CI: <10 weeks) | +0.52 | 0.44 | +22.1c | 0.21 / 57% | $2.0 |
| exec | 0.03 | fast | 23 | 19 | 14 | 23 | $248 | +312 (-115..+738) | +1.26 (+0.25..+2.26) | 0.12 | +16.5c (-1.2c..+34.2c) | 0.44 / 22% | $2.5 |
| exec | 0.03 | kworb | 19 | 15 | 9 | 19 | $57 | +11 (-20..+42) | +0.20 (-0.31..+0.71) | 0.51 | +8.0c (-8.4c..+24.5c) | 0.39 / 42% | $1.5 |
| exec | 0.05 | fast | 21 | 17 | 13 | 21 | $247 | +327 (-97..+751) | +1.32 (+0.37..+2.28) | 0.0687 | +18.0c (-1.5c..+37.6c) | 0.44 / 19% | $2.5 |
| exec | 0.05 | kworb | 14 | 11 | 6 | 14 | $38 | +10 (-22..+42) | +0.26 (-0.52..+1.04) | 0.56 | +9.6c (-14.4c..+33.6c) | 0.33 / 43% | $1.7 |
| exec | 0.08 | fast | 19 | 16 | 12 | 19 | $236 | +335 (-87..+757) | +1.42 (+0.50..+2.33) | 0.0717 | +23.3c (+4.2c..+42.5c) | 0.40 / 21% | $2.5 |
| exec | 0.08 | kworb | 11 | 8 | 5 | 11 | $33 | +15 (no CI: <10 weeks) | +0.47 | 0.32 | +20.1c | 0.25 / 55% | $1.9 |
| exec | 0.12 | fast | 14 | 12 | 9 | 14 | $203 | +329 (-100..+758) | +1.62 (+0.64..+2.61) | 0.0811 | +29.3c (+2.4c..+56.2c) | 0.35 / 21% | $2.5 |
| exec | 0.12 | kworb | 8 | 7 | 4 | 8 | $28 | +13 (no CI: <10 weeks) | +0.48 | 0.41 | +21.6c | 0.28 / 50% | $2.5 |
| quote_fallback | 0.03 | fast | 29 | 22 | 15 | 18 | $466 | +234 (-146..+614) | +0.50 (-0.14..+1.14) | 0.23 | +9.6c (-4.9c..+24.0c) | 0.42 / 10% | $16.0 |
| quote_fallback | 0.03 | kworb | 34 | 25 | 14 | 14 | $523 | +83 (-315..+482) | +0.16 (-0.61..+0.93) | 0.67 | +3.6c (-11.2c..+18.4c) | 0.37 / 15% | $20.5 |
| quote_fallback | 0.05 | fast | 26 | 20 | 14 | 15 | $462 | +234 (-148..+617) | +0.51 (-0.14..+1.16) | 0.22 | +13.6c (-1.9c..+29.1c) | 0.40 / 8% | $18.0 |
| quote_fallback | 0.05 | kworb | 26 | 18 | 10 | 8 | $449 | +110 (-287..+507) | +0.25 (-0.65..+1.14) | 0.57 | +8.5c (-9.1c..+26.1c) | 0.30 / 15% | $25.0 |
| quote_fallback | 0.08 | fast | 22 | 17 | 11 | 12 | $421 | +231 (-163..+625) | +0.55 (-0.18..+1.27) | 0.25 | +16.1c (-2.7c..+34.8c) | 0.34 / 9% | $22.5 |
| quote_fallback | 0.08 | kworb | 23 | 18 | 8 | 7 | $397 | +116 (-269..+500) | +0.29 (-0.70..+1.28) | 0.53 | +6.4c (-12.4c..+25.3c) | 0.28 / 17% | $25.0 |
| quote_fallback | 0.12 | fast | 17 | 13 | 7 | 8 | $370 | +209 (-191..+610) | +0.57 (-0.28..+1.41) | 0.28 | +14.4c (-9.1c..+37.9c) | 0.27 / 12% | $25.0 |
| quote_fallback | 0.12 | kworb | 20 | 16 | 7 | 5 | $366 | +140 (-243..+523) | +0.38 (-0.70..+1.46) | 0.44 | +7.9c (-14.2c..+30.0c) | 0.27 / 15% | $25.0 |
| exec_fallback | 0.03 | fast | 33 | 23 | 16 | 22 | $504 | +202 (-174..+579) | +0.40 (-0.21..+1.01) | 0.31 | +7.7c (-5.1c..+20.4c) | 0.41 / 15% | $13.1 |
| exec_fallback | 0.03 | kworb | 36 | 25 | 15 | 16 | $524 | +83 (-315..+481) | +0.16 (-0.61..+0.93) | 0.67 | +3.6c (-10.1c..+17.3c) | 0.38 / 17% | $16.0 |
| exec_fallback | 0.05 | fast | 31 | 22 | 15 | 20 | $503 | +218 (-165..+600) | +0.43 (-0.18..+1.05) | 0.27 | +8.2c (-5.6c..+21.9c) | 0.40 / 13% | $16.0 |
| exec_fallback | 0.05 | kworb | 29 | 20 | 11 | 11 | $455 | +105 (-288..+499) | +0.23 (-0.64..+1.10) | 0.59 | +4.7c (-12.4c..+21.7c) | 0.33 / 14% | $25.0 |
| exec_fallback | 0.08 | fast | 27 | 20 | 13 | 18 | $442 | +247 (-136..+631) | +0.56 (-0.09..+1.21) | 0.20 | +12.4c (-3.1c..+27.9c) | 0.36 / 15% | $16.0 |
| exec_fallback | 0.08 | kworb | 24 | 18 | 9 | 8 | $399 | +118 (-266..+502) | +0.30 (-0.69..+1.28) | 0.53 | +8.4c (-9.7c..+26.5c) | 0.29 / 17% | $25.0 |
| exec_fallback | 0.12 | fast | 21 | 15 | 9 | 13 | $383 | +238 (-156..+632) | +0.62 (-0.14..+1.38) | 0.23 | +13.7c (-7.3c..+34.7c) | 0.29 / 14% | $16.0 |
| exec_fallback | 0.12 | kworb | 21 | 17 | 8 | 6 | $370 | +141 (-240..+521) | +0.38 (-0.68..+1.44) | 0.44 | +8.4c (-12.6c..+29.4c) | 0.30 / 14% | $25.0 |

## 5. How much rests on single positions, markets and weeks (threshold 0.05, base timing)

`ex_top2_events` removes the two largest events by taker volume (convention 8.10); the other rows remove what drives THIS result (largest |P&L|). Last column: range of total P&L when any one week is left out.

| rule | feed | segment | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | dropped | leave-one-week-out P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all | 16 | 14 | 12 | 16 | $206 | +344 (-77..+765) | +1.67 (+0.77..+2.56) | 0.0200 |  | +161..+346 |
| primary | fast | ex_top2_events | 15 | 13 | 11 | 15 | $205 | +342 (-81..+764) | +1.67 (+0.75..+2.58) | 0.0315 | two largest events by taker volume | +158..+344 |
| primary | fast | ex_largest_position | 15 | 13 | 11 | 15 | $136 | +161 (-43..+365) | +1.19 (+0.48..+1.89) | 0.0400 | market 5219996 dk6 pnl $+183 | +72..+163 |
| primary | fast | ex_largest_market | 15 | 13 | 11 | 15 | $136 | +161 (-43..+365) | +1.19 (+0.48..+1.89) | 0.0400 | market 5219996 | +72..+163 |
| primary | fast | ex_largest_week | 15 | 13 | 11 | 15 | $136 | +161 (-43..+365) | +1.19 (+0.48..+1.89) | 0.0400 | 2026-10-08 | +72..+163 |
| primary | fast | ex_2_most_influential_events | 14 | 12 | 10 | 14 | $83 | +72 (-25..+169) | +0.87 (+0.12..+1.61) | 0.0801 | 1121443,1325775 | +33..+74 |
| primary | fast | ex_2_most_influential_weeks | 14 | 12 | 10 | 14 | $83 | +72 (-25..+169) | +0.87 (+0.12..+1.61) | 0.0801 | 2026-10-08,2026-11-12 | +33..+74 |
| primary | fast | ex_week_2026-10-08 | 15 | 13 | 11 | 15 | $136 | +161 (-43..+365) | +1.19 (+0.48..+1.89) | 0.0400 | 2026-10-08 | +72..+163 |
| primary | fast | ex_holiday_2025 | 12 | 11 | 9 | 12 | $203 | +316 (-115..+746) | +1.55 (+0.59..+2.51) | 0.0693 | weeks ending 2025-12-04..2026-01-01 | +132..+318 |
| primary | fast | pre_2026-04-10 | 10 | 9 | 7 | 10 | $35 | +34 (no CI: <10 weeks) | +0.97 | 0.12 |  | +9..+36 |
| primary | fast | post_2026-04-10 | 6 | 5 | 5 | 6 | $171 | +310 (no CI: <10 weeks) | +1.81 | 0.19 |  | +127..+311 |
| primary | fast | tape_fills_only | 16 | 14 | 12 | 16 | $206 | +344 (-77..+765) | +1.67 (+0.77..+2.56) | 0.0200 |  | +161..+346 |
| primary | fast | repricing_after_decision | 4 | 4 | 4 | 4 | $149 | +296 (no CI: <10 weeks) | +1.98 | 0.12 | decisions followed by the day's largest repricing | +113..+294 |
| primary | fast | ex_repricing_after_decision | 12 | 11 | 8 | 12 | $57 | +48 (-17..+113) | +0.84 (-0.25..+1.93) | 0.13 |  | +23..+50 |
| primary | fast | rank=1 | 13 | 12 | 10 | 13 | $109 | +141 (-54..+336) | +1.29 (+0.50..+2.08) | 0.0259 |  | +52..+143 |
| primary | fast | rank=2 | 3 | 3 | 2 | 3 | $97 | +203 (no CI: <10 weeks) | +2.10 | 0.50 |  | +20..+205 |
| primary | kworb | all | 11 | 8 | 5 | 11 | $33 | +15 (no CI: <10 weeks) | +0.47 | 0.32 |  | +4..+18 |
| primary | kworb | ex_top2_events | 10 | 7 | 4 | 10 | $27 | +4 (no CI: <10 weeks) | +0.15 | 0.64 | two largest events by taker volume | -2..+7 |
| primary | kworb | ex_largest_position | 10 | 7 | 4 | 10 | $27 | +4 (no CI: <10 weeks) | +0.15 | 0.64 | market 972970 dk1 pnl $+11 | -2..+7 |
| primary | kworb | ex_largest_market | 10 | 7 | 4 | 10 | $27 | +4 (no CI: <10 weeks) | +0.15 | 0.64 | market 972970 | -2..+7 |
| primary | kworb | ex_largest_week | 10 | 7 | 4 | 10 | $27 | +4 (no CI: <10 weeks) | +0.15 | 0.64 | 2025-12-25 | -2..+7 |
| primary | kworb | ex_2_most_influential_events | 9 | 6 | 3 | 9 | $16 | -2 (no CI: <10 weeks) | -0.10 | 0.75 | 111963,153446 | -4..+1 |
| primary | kworb | ex_2_most_influential_weeks | 9 | 6 | 3 | 9 | $16 | -2 (no CI: <10 weeks) | -0.10 | 0.75 | 2025-12-25,2026-01-15 | -4..+1 |
| primary | kworb | ex_week_2026-10-08 | 10 | 7 | 5 | 10 | $32 | +16 (no CI: <10 weeks) | +0.49 | 0.31 | 2026-10-08 | +4..+19 |
| primary | kworb | ex_holiday_2025 | 5 | 5 | 2 | 5 | $23 | +1 (no CI: <10 weeks) | +0.05 | 0.88 | weeks ending 2025-12-04..2026-01-01 | -4..+4 |
| primary | kworb | pre_2026-04-10 | 8 | 5 | 5 | 8 | $27 | +21 (no CI: <10 weeks) | +0.77 | 0.0625 |  | +9..+20 |
| primary | kworb | post_2026-04-10 | 3 | 3 | 0 | 3 | $5 | -5 (no CI: <10 weeks) | -1.00 | 0.25 |  | -5..-2 |
| primary | kworb | tape_fills_only | 11 | 8 | 5 | 11 | $33 | +15 (no CI: <10 weeks) | +0.47 | 0.32 |  | +4..+18 |
| primary | kworb | ex_repricing_after_decision | 11 | 8 | 5 | 11 | $33 | +15 (no CI: <10 weeks) | +0.47 | 0.32 |  | +4..+18 |
| primary | kworb | rank=1 | 9 | 6 | 5 | 9 | $30 | +18 (no CI: <10 weeks) | +0.59 | 0.22 |  | +6..+21 |
| primary | kworb | rank=2 | 2 | 2 | 0 | 2 | $2 | -2 (no CI: <10 weeks) | -1.01 | 0.50 |  | -2..-0 |
| exec | fast | all | 21 | 17 | 13 | 21 | $247 | +327 (-97..+751) | +1.32 (+0.37..+2.28) | 0.0687 |  | +144..+343 |
| exec | fast | ex_top2_events | 19 | 16 | 12 | 19 | $244 | +327 (-97..+752) | +1.34 (+0.38..+2.31) | 0.0670 | two largest events by taker volume | +144..+343 |
| exec | fast | ex_largest_position | 20 | 16 | 12 | 20 | $177 | +144 (-65..+353) | +0.81 (+0.04..+1.58) | 0.15 | market 5219996 dk6 pnl $+183 | +55..+160 |
| exec | fast | ex_largest_market | 20 | 16 | 12 | 20 | $177 | +144 (-65..+353) | +0.81 (+0.04..+1.58) | 0.16 | market 5219996 | +55..+160 |
| exec | fast | ex_largest_week | 20 | 16 | 12 | 20 | $177 | +144 (-65..+353) | +0.81 (+0.04..+1.58) | 0.15 | 2026-10-08 | +55..+160 |
| exec | fast | ex_2_most_influential_events | 19 | 15 | 11 | 19 | $124 | +55 (-51..+161) | +0.44 (-0.26..+1.15) | 0.29 | 1121443,1325775 | +16..+71 |
| exec | fast | ex_2_most_influential_weeks | 19 | 15 | 11 | 19 | $124 | +55 (-51..+161) | +0.44 (-0.26..+1.15) | 0.29 | 2026-10-08,2026-11-12 | +16..+71 |
| exec | fast | ex_week_2026-10-08 | 20 | 16 | 12 | 20 | $177 | +144 (-65..+353) | +0.81 (+0.04..+1.58) | 0.14 | 2026-10-08 | +55..+160 |
| exec | fast | ex_holiday_2025 | 15 | 13 | 9 | 15 | $223 | +296 (-138..+730) | +1.33 (+0.28..+2.38) | 0.18 | weeks ending 2025-12-04..2026-01-01 | +113..+312 |
| exec | fast | pre_2026-04-10 | 13 | 10 | 8 | 13 | $58 | +36 (-21..+92) | +0.62 (-0.49..+1.73) | 0.0977 |  | +11..+38 |
| exec | fast | post_2026-04-10 | 8 | 7 | 5 | 8 | $189 | +291 (no CI: <10 weeks) | +1.54 | 0.23 |  | +108..+307 |
| exec | fast | tape_fills_only | 21 | 17 | 13 | 21 | $247 | +327 (-97..+751) | +1.32 (+0.37..+2.28) | 0.0777 |  | +144..+343 |
| exec | fast | repricing_after_decision | 5 | 5 | 4 | 5 | $152 | +294 (no CI: <10 weeks) | +1.94 | 0.19 | decisions followed by the day's largest repricing | +110..+296 |
| exec | fast | ex_repricing_after_decision | 16 | 14 | 9 | 16 | $96 | +34 (-43..+111) | +0.35 (-0.47..+1.17) | 0.33 |  | +9..+50 |
| exec | fast | rank=1 | 17 | 14 | 11 | 17 | $148 | +126 (-74..+327) | +0.85 (-0.06..+1.77) | 0.14 |  | +38..+142 |
| exec | fast | rank=2 | 4 | 4 | 2 | 4 | $100 | +201 (no CI: <10 weeks) | +2.02 | 0.50 |  | +18..+203 |
| exec | kworb | all | 14 | 11 | 6 | 14 | $38 | +10 (-22..+42) | +0.26 (-0.52..+1.04) | 0.56 |  | -1..+14 |
| exec | kworb | ex_top2_events | 13 | 10 | 5 | 13 | $33 | -1 (-21..+18) | -0.05 (-0.68..+0.58) | 0.88 | two largest events by taker volume | -7..+3 |
| exec | kworb | ex_largest_position | 13 | 10 | 5 | 13 | $33 | -1 (-21..+18) | -0.05 (-0.68..+0.58) | 0.88 | market 972970 dk1 pnl $+11 | -7..+3 |
| exec | kworb | ex_largest_market | 13 | 10 | 5 | 13 | $33 | -1 (-21..+18) | -0.05 (-0.68..+0.58) | 0.88 | market 972970 | -7..+3 |
| exec | kworb | ex_largest_week | 13 | 10 | 5 | 13 | $33 | -1 (-21..+18) | -0.05 (-0.68..+0.58) | 0.88 | 2025-12-25 | -7..+3 |
| exec | kworb | ex_2_most_influential_events | 12 | 9 | 4 | 12 | $21 | -7 (no CI: <10 weeks) | -0.33 | 0.30 | 111963,153446 | -9..-3 |
| exec | kworb | ex_2_most_influential_weeks | 12 | 9 | 4 | 12 | $21 | -7 (no CI: <10 weeks) | -0.33 | 0.30 | 2025-12-25,2026-01-15 | -9..-3 |
| exec | kworb | ex_week_2026-10-08 | 13 | 10 | 6 | 13 | $38 | +10 (-22..+43) | +0.28 (-0.53..+1.08) | 0.54 | 2026-10-08 | -1..+15 |
| exec | kworb | ex_holiday_2025 | 8 | 8 | 3 | 8 | $29 | -4 (no CI: <10 weeks) | -0.15 | 0.66 | weeks ending 2025-12-04..2026-01-01 | -10..+0 |
| exec | kworb | pre_2026-04-10 | 9 | 6 | 5 | 9 | $28 | +20 (no CI: <10 weeks) | +0.70 | 0.0938 |  | +8..+21 |
| exec | kworb | post_2026-04-10 | 5 | 5 | 1 | 5 | $10 | -10 (no CI: <10 weeks) | -0.98 | 0.12 |  | -10..-5 |
| exec | kworb | tape_fills_only | 14 | 11 | 6 | 14 | $38 | +10 (-22..+42) | +0.26 (-0.52..+1.04) | 0.56 |  | -1..+14 |
| exec | kworb | repricing_after_decision | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | decisions followed by the day's largest repricing |  |
| exec | kworb | ex_repricing_after_decision | 13 | 10 | 5 | 13 | $38 | +10 (-23..+43) | +0.26 (-0.54..+1.07) | 0.56 |  | -2..+14 |
| exec | kworb | rank=1 | 10 | 7 | 5 | 10 | $31 | +17 (no CI: <10 weeks) | +0.54 | 0.27 |  | +5..+20 |
| exec | kworb | rank=2 | 4 | 4 | 1 | 4 | $7 | -7 (no CI: <10 weeks) | -0.97 | 0.25 |  | -7..-2 |
| quote_fallback | fast | all | 26 | 20 | 14 | 15 | $462 | +234 (-148..+617) | +0.51 (-0.14..+1.16) | 0.22 |  | +102..+260 |
| quote_fallback | fast | ex_top2_events | 25 | 19 | 13 | 15 | $437 | +165 (-197..+528) | +0.38 (-0.29..+1.05) | 0.41 | two largest events by taker volume | +32..+190 |
| quote_fallback | fast | ex_largest_position | 25 | 20 | 13 | 14 | $391 | +51 (-246..+348) | +0.13 (-0.62..+0.88) | 0.72 | market 5219996 dk6 pnl $+183 | -37..+102 |
| quote_fallback | fast | ex_largest_market | 25 | 20 | 13 | 14 | $391 | +51 (-246..+348) | +0.13 (-0.62..+0.88) | 0.71 | market 5219996 | -37..+102 |
| quote_fallback | fast | ex_largest_week | 23 | 19 | 13 | 14 | $341 | +102 (-173..+376) | +0.30 (-0.47..+1.06) | 0.47 | 2026-10-08 | +13..+127 |
| quote_fallback | fast | ex_2_most_influential_events | 22 | 18 | 12 | 13 | $289 | +13 (-192..+217) | +0.04 (-0.66..+0.75) | 0.88 | 1121443,1325775 | -56..+38 |
| quote_fallback | fast | ex_2_most_influential_weeks | 22 | 18 | 12 | 13 | $289 | +13 (-192..+217) | +0.04 (-0.66..+0.75) | 0.87 | 2026-10-08,2026-11-12 | -56..+38 |
| quote_fallback | fast | ex_week_2026-10-08 | 23 | 19 | 13 | 14 | $341 | +102 (-173..+376) | +0.30 (-0.47..+1.06) | 0.44 | 2026-10-08 | +13..+127 |
| quote_fallback | fast | ex_holiday_2025 | 22 | 17 | 11 | 12 | $435 | +139 (-226..+504) | +0.32 (-0.37..+1.01) | 0.47 | weeks ending 2025-12-04..2026-01-01 | +6..+164 |
| quote_fallback | fast | pre_2026-04-10 | 12 | 10 | 8 | 9 | $100 | +88 (-81..+257) | +0.88 (-0.72..+2.48) | 0.26 |  | +19..+106 |
| quote_fallback | fast | post_2026-04-10 | 14 | 10 | 6 | 6 | $362 | +146 (-241..+534) | +0.40 (-0.45..+1.25) | 0.46 |  | +14..+172 |
| quote_fallback | fast | tape_fills_only | 15 | 13 | 11 | 15 | $205 | +342 (-81..+764) | +1.67 (+0.75..+2.58) | 0.0315 |  | +158..+344 |
| quote_fallback | fast | no_tape_fill_only | 11 | 10 | 3 | 0 | $257 | -107 (-337..+122) | -0.42 (-1.28..+0.45) | 0.34 |  | -176..-57 |
| quote_fallback | fast | repricing_after_decision | 4 | 3 | 3 | 3 | $164 | +278 (no CI: <10 weeks) | +1.69 | 0.25 | decisions followed by the day's largest repricing | +94..+272 |
| quote_fallback | fast | ex_repricing_after_decision | 22 | 19 | 11 | 12 | $298 | -43 (-271..+184) | -0.14 (-0.89..+0.60) | 0.71 |  | -112..+7 |
| quote_fallback | fast | rank=1 | 19 | 16 | 12 | 12 | $265 | +132 (-127..+391) | +0.50 (-0.40..+1.40) | 0.33 |  | +43..+157 |
| quote_fallback | fast | rank=2 | 7 | 5 | 2 | 3 | $197 | +103 (no CI: <10 weeks) | +0.52 | 0.88 |  | -30..+128 |
| quote_fallback | kworb | all | 26 | 18 | 10 | 8 | $449 | +110 (-287..+507) | +0.25 (-0.65..+1.14) | 0.57 |  | +8..+161 |
| quote_fallback | kworb | ex_top2_events | 25 | 17 | 9 | 8 | $424 | +41 (-332..+415) | +0.10 (-0.79..+0.98) | 0.82 | two largest events by taker volume | -62..+92 |
| quote_fallback | kworb | ex_largest_position | 25 | 18 | 9 | 8 | $424 | +7 (-326..+340) | +0.02 (-0.77..+0.80) | 0.96 | market 836978 dk1 pnl $+103 | -66..+58 |
| quote_fallback | kworb | ex_largest_market | 25 | 18 | 9 | 8 | $424 | +7 (-326..+340) | +0.02 (-0.77..+0.80) | 0.95 | market 836978 | -66..+58 |
| quote_fallback | kworb | ex_largest_week | 24 | 17 | 9 | 7 | $424 | +8 (-328..+343) | +0.02 (-0.77..+0.81) | 0.96 | 2025-12-11 | -65..+58 |
| quote_fallback | kworb | ex_2_most_influential_events | 23 | 16 | 8 | 7 | $399 | -62 (-361..+237) | -0.15 (-0.90..+0.59) | 0.69 | 98168,111963 | -135..-11 |
| quote_fallback | kworb | ex_2_most_influential_weeks | 22 | 16 | 7 | 7 | $374 | -65 (-360..+229) | -0.17 (-0.94..+0.59) | 0.65 | 2025-12-11,2026-11-12 | -135..-15 |
| quote_fallback | kworb | ex_week_2026-10-08 | 24 | 17 | 10 | 8 | $399 | +161 (-218..+540) | +0.40 (-0.55..+1.35) | 0.40 | 2026-10-08 | +58..+202 |
| quote_fallback | kworb | ex_holiday_2025 | 20 | 15 | 7 | 4 | $395 | -63 (-364..+239) | -0.16 (-0.92..+0.60) | 0.66 | weeks ending 2025-12-04..2026-01-01 | -136..-12 |
| quote_fallback | kworb | pre_2026-04-10 | 11 | 7 | 5 | 6 | $137 | +114 (no CI: <10 weeks) | +0.83 | 0.39 |  | +11..+155 |
| quote_fallback | kworb | post_2026-04-10 | 15 | 11 | 5 | 2 | $312 | -3 (-302..+296) | -0.01 (-0.97..+0.95) | 0.98 |  | -76..+47 |
| quote_fallback | kworb | tape_fills_only | 8 | 6 | 3 | 8 | $26 | +2 (no CI: <10 weeks) | +0.08 | 0.81 |  | -3..+5 |
| quote_fallback | kworb | no_tape_fill_only | 18 | 13 | 7 | 0 | $423 | +108 (-305..+522) | +0.26 (-0.74..+1.25) | 0.57 |  | +5..+159 |
| quote_fallback | kworb | ex_repricing_after_decision | 26 | 18 | 10 | 8 | $449 | +110 (-287..+507) | +0.25 (-0.65..+1.14) | 0.55 |  | +8..+161 |
| quote_fallback | kworb | rank=1 | 17 | 13 | 8 | 7 | $256 | +170 (-162..+501) | +0.66 (-0.64..+1.96) | 0.29 |  | +67..+211 |
| quote_fallback | kworb | rank=2 | 9 | 8 | 2 | 1 | $193 | -59 (no CI: <10 weeks) | -0.31 | 0.59 |  | -115..-9 |
| exec_fallback | fast | all | 31 | 22 | 15 | 20 | $503 | +218 (-165..+600) | +0.43 (-0.18..+1.05) | 0.27 |  | +85..+245 |
| exec_fallback | fast | ex_top2_events | 29 | 21 | 14 | 19 | $476 | +151 (-213..+515) | +0.32 (-0.33..+0.96) | 0.45 | two largest events by taker volume | +18..+179 |
| exec_fallback | fast | ex_largest_position | 30 | 22 | 14 | 19 | $433 | +34 (-261..+330) | +0.08 (-0.60..+0.76) | 0.81 | market 5219996 dk6 pnl $+183 | -54..+85 |
| exec_fallback | fast | ex_largest_market | 30 | 22 | 14 | 19 | $433 | +34 (-261..+330) | +0.08 (-0.60..+0.76) | 0.80 | market 5219996 | -54..+85 |
| exec_fallback | fast | ex_largest_week | 28 | 21 | 14 | 19 | $383 | +85 (-189..+359) | +0.22 (-0.47..+0.91) | 0.55 | 2026-10-08 | -4..+113 |
| exec_fallback | fast | ex_2_most_influential_events | 27 | 20 | 13 | 18 | $330 | -4 (-207..+199) | -0.01 (-0.63..+0.60) | 0.98 | 1121443,1325775 | -71..+24 |
| exec_fallback | fast | ex_2_most_influential_weeks | 27 | 20 | 13 | 18 | $330 | -4 (-207..+199) | -0.01 (-0.63..+0.60) | 0.98 | 2026-10-08,2026-11-12 | -71..+24 |
| exec_fallback | fast | ex_week_2026-10-08 | 28 | 21 | 14 | 19 | $383 | +85 (-189..+359) | +0.22 (-0.47..+0.91) | 0.54 | 2026-10-08 | -4..+113 |
| exec_fallback | fast | ex_holiday_2025 | 25 | 18 | 11 | 15 | $455 | +120 (-247..+487) | +0.26 (-0.43..+0.96) | 0.54 | weeks ending 2025-12-04..2026-01-01 | -13..+147 |
| exec_fallback | fast | pre_2026-04-10 | 15 | 11 | 9 | 12 | $123 | +90 (-71..+251) | +0.73 (-0.50..+1.96) | 0.25 |  | +23..+108 |
| exec_fallback | fast | post_2026-04-10 | 16 | 11 | 6 | 8 | $380 | +128 (-260..+516) | +0.34 (-0.51..+1.18) | 0.52 |  | -5..+156 |
| exec_fallback | fast | tape_fills_only | 20 | 17 | 12 | 20 | $246 | +325 (-100..+749) | +1.32 (+0.36..+2.28) | 0.0727 |  | +142..+341 |
| exec_fallback | fast | no_tape_fill_only | 11 | 10 | 3 | 0 | $257 | -107 (-337..+122) | -0.42 (-1.28..+0.45) | 0.34 |  | -176..-57 |
| exec_fallback | fast | repricing_after_decision | 5 | 4 | 3 | 4 | $167 | +275 (no CI: <10 weeks) | +1.65 | 0.25 | decisions followed by the day's largest repricing | +92..+278 |
| exec_fallback | fast | ex_repricing_after_decision | 26 | 21 | 12 | 16 | $337 | -57 (-281..+167) | -0.17 (-0.82..+0.48) | 0.60 |  | -124..-7 |
| exec_fallback | fast | rank=1 | 23 | 18 | 13 | 16 | $304 | +118 (-140..+376) | +0.39 (-0.40..+1.18) | 0.40 |  | +29..+143 |
| exec_fallback | fast | rank=2 | 8 | 5 | 2 | 4 | $200 | +100 (no CI: <10 weeks) | +0.50 | 0.88 |  | -33..+128 |
| exec_fallback | kworb | all | 29 | 20 | 11 | 11 | $455 | +105 (-288..+499) | +0.23 (-0.64..+1.10) | 0.59 |  | +2..+155 |
| exec_fallback | kworb | ex_top2_events | 28 | 19 | 10 | 11 | $430 | +36 (-333..+405) | +0.08 (-0.78..+0.94) | 0.85 | two largest events by taker volume | -67..+86 |
| exec_fallback | kworb | ex_largest_position | 28 | 20 | 10 | 11 | $430 | +2 (-328..+331) | +0.00 (-0.76..+0.77) | 0.99 | market 836978 dk1 pnl $+103 | -71..+52 |
| exec_fallback | kworb | ex_largest_market | 28 | 20 | 10 | 11 | $430 | +2 (-328..+331) | +0.00 (-0.76..+0.77) | 0.99 | market 836978 | -71..+52 |
| exec_fallback | kworb | ex_largest_week | 27 | 19 | 10 | 10 | $430 | +2 (-329..+333) | +0.00 (-0.77..+0.78) | 0.99 | 2025-12-11 | -71..+53 |
| exec_fallback | kworb | ex_2_most_influential_events | 26 | 18 | 9 | 10 | $405 | -67 (-362..+228) | -0.17 (-0.89..+0.56) | 0.64 | 98168,111963 | -140..-17 |
| exec_fallback | kworb | ex_2_most_influential_weeks | 25 | 18 | 8 | 10 | $380 | -71 (-362..+220) | -0.19 (-0.93..+0.56) | 0.62 | 2025-12-11,2026-11-12 | -140..-20 |
| exec_fallback | kworb | ex_week_2026-10-08 | 27 | 19 | 11 | 11 | $405 | +155 (-220..+531) | +0.38 (-0.54..+1.31) | 0.41 | 2026-10-08 | +53..+197 |
| exec_fallback | kworb | ex_holiday_2025 | 23 | 17 | 8 | 7 | $401 | -68 (-365..+229) | -0.17 (-0.91..+0.57) | 0.62 | weeks ending 2025-12-04..2026-01-01 | -141..-18 |
| exec_fallback | kworb | pre_2026-04-10 | 12 | 8 | 5 | 7 | $138 | +113 (no CI: <10 weeks) | +0.81 | 0.40 |  | +10..+154 |
| exec_fallback | kworb | post_2026-04-10 | 17 | 12 | 6 | 4 | $317 | -8 (-302..+287) | -0.02 (-0.95..+0.91) | 0.95 |  | -81..+43 |
| exec_fallback | kworb | tape_fills_only | 11 | 9 | 4 | 11 | $32 | -3 (no CI: <10 weeks) | -0.10 | 0.73 |  | -9..+1 |
| exec_fallback | kworb | no_tape_fill_only | 18 | 13 | 7 | 0 | $423 | +108 (-305..+522) | +0.26 (-0.74..+1.25) | 0.57 |  | +5..+159 |
| exec_fallback | kworb | repricing_after_decision | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | decisions followed by the day's largest repricing |  |
| exec_fallback | kworb | ex_repricing_after_decision | 28 | 20 | 10 | 10 | $455 | +105 (-288..+499) | +0.23 (-0.64..+1.10) | 0.60 |  | +2..+155 |
| exec_fallback | kworb | rank=1 | 18 | 14 | 8 | 8 | $257 | +169 (-160..+498) | +0.65 (-0.62..+1.93) | 0.30 |  | +66..+210 |
| exec_fallback | kworb | rank=2 | 11 | 9 | 3 | 3 | $198 | -63 (no CI: <10 weeks) | -0.32 | 0.54 |  | -119..-13 |

By days_known of entry (threshold 0.05; trades / wins / stake / P&L $; no intervals, every cell has few weeks):

| rule | feed | dk=0 | dk=1 | dk=2 | dk=3 | dk=4 | dk=5 | dk=6 |
|---|---|---|---|---|---|---|---|---|
| primary | fast | 1 / 1 / $11 / +6 | 5 / 5 / $70 / +95 | 2 / 2 / $2 / +1 | 3 / 3 / $46 / +64 | 2 / 0 / $3 / -3 | 1 / 0 / $2 / -2 | 2 / 1 / $71 / +183 |
| primary | kworb | 1 / 1 / $11 / +6 | 3 / 1 / $9 / +8 | 3 / 2 / $10 / +2 | 1 / 1 / $0 / +2 | - | 2 / 0 / $2 / -2 | 1 / 0 / $0 / -0 |
| exec | fast | 2 / 1 / $12 / +4 | 7 / 7 / $90 / +102 | 2 / 1 / $17 / -16 | 4 / 3 / $49 / +62 | 2 / 0 / $3 / -3 | 2 / 0 / $5 / -5 | 2 / 1 / $71 / +183 |
| exec | kworb | 2 / 1 / $12 / +4 | 3 / 1 / $9 / +8 | 3 / 2 / $10 / +2 | 1 / 1 / $0 / +2 | 1 / 0 / $4 / -4 | 3 / 1 / $2 / -2 | 1 / 0 / $0 / -0 |
| quote_fallback | fast | 5 / 2 / $102 / +8 | 4 / 4 / $69 / +93 | 6 / 3 / $93 / -62 | 4 / 3 / $71 / +39 | 2 / 0 / $3 / -3 | 3 / 1 / $52 / -24 | 2 / 1 / $71 / +183 |
| quote_fallback | kworb | 5 / 2 / $102 / +8 | 6 / 3 / $103 / +148 | 6 / 3 / $76 / -23 | 3 / 0 / $75 / -76 | 1 / 1 / $25 / +66 | 5 / 1 / $68 / -13 | - |
| exec_fallback | fast | 6 / 2 / $103 / +7 | 6 / 6 / $89 / +99 | 6 / 2 / $108 / -79 | 5 / 3 / $74 / +36 | 2 / 0 / $3 / -3 | 4 / 1 / $55 / -26 | 2 / 1 / $71 / +183 |
| exec_fallback | kworb | 6 / 2 / $103 / +7 | 6 / 3 / $103 / +148 | 6 / 3 / $76 / -23 | 3 / 0 / $75 / -76 | 2 / 1 / $29 / +61 | 6 / 2 / $68 / -13 | - |

## 6. Largest positions (threshold 0.05, base timing)

**Rule `primary`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 1121443 | 2026-10-08 | 2 | Nicole Kidman - ADÉLA | 6 | 0.842 | 0.196 | 0.278 | tape | 2 | 13 | 70.6 | +183.3 | yes |
| fast | 1325775 | 2026-11-12 | 1 | BbY WOW - KAROL G, Judeline, rus | 1 | 0.654 | 0.185 | 0.371 | tape | 1 | 13 | 52.5 | +88.7 | yes |
| fast | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 3 | 0.780 | 0.031 | 0.048 | tape | 1 | 44 | 1.2 | +25.0 |  |
| fast | 1082041 | 2026-10-01 | 2 | BbY WOW - KAROL G, Judeline, rus | 3 | 0.694 | 0.480 | 0.534 | tape | 1 | 5 | 25.0 | +21.7 | yes |
| fast | 1082039 | 2026-10-01 | 1 | Patient Zero - Taylor Swift | 3 | 0.696 | 0.533 | 0.534 | tape | 1 | 3 | 20.0 | +17.4 |  |
| kworb | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 1 | 0.694 | 0.315 | 0.330 | tape | 1 | 47 | 5.7 | +11.5 |  |
| fast | 153446 | 2026-01-15 | 1 | End of Beginning - Djo | 0 | 0.893 | 0.655 | 0.671 | tape | 3 | 28 | 11.3 | +5.5 |  |
| kworb | 153446 | 2026-01-15 | 1 | End of Beginning - Djo | 0 | 0.893 | 0.655 | 0.671 | tape | 3 | 28 | 11.3 | +5.5 |  |
| kworb | 103466 | 2025-12-18 | 1 | The Fate of Ophelia - Taylor Swi | 2 | 0.520 | 0.415 | 0.430 | tape | 3 | 31 | 1.9 | +2.5 |  |
| fast | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 1 | 0.697 | 0.255 | 0.309 | tape | 2 | 15 | 1.1 | +2.4 | yes |

**Rule `primary`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kworb | 365062 | 2026-04-16 | 1 | Babydoll - Dominic Fike | 1 | 0.509 | 0.160 | 0.227 | tape | 2 | 13 | 3.0 | -3.0 |  |
| fast | 250298 | 2026-03-12 | 1 | Stateside + Zara Larsson - PinkP | 5 | 0.817 | 0.615 | 0.620 | tape | 1 | 17 | 2.3 | -2.3 |  |
| kworb | 928093 | 2026-09-03 | 2 | Dai Dai - Shakira, Burna Boy | 2 | 0.301 | 0.055 | 0.099 | tape | 1 | 10 | 2.0 | -2.0 |  |
| fast | 235086 | 2026-03-05 | 1 | DtMF - Bad Bunny | 4 | 0.797 | 0.705 | 0.350 | tape | 1 | 24 | 1.8 | -1.8 |  |
| fast | 816056 | 2026-08-13 | 2 | Petal - Ariana Grande | 4 | 0.185 | 0.039 | 0.102 | tape | 1 | 47 | 1.5 | -1.5 |  |
| kworb | 103466 | 2025-12-18 | 1 | All I Want For Christmas Is You  | 5 | 0.219 | 0.004 | 0.028 | tape | 1 | 29 | 1.5 | -1.5 |  |
| kworb | 1121443 | 2026-10-08 | 2 | Patient Zero - Taylor Swift | 6 | 0.134 | 0.019 | 0.026 | tape | 2 | 24 | 0.5 | -0.5 |  |
| kworb | 103466 | 2025-12-18 | 1 | Last Christmas - Wham! | 1 | 0.185 | 0.015 | 0.039 | tape | 1 | 33 | 0.3 | -0.3 |  |
| kworb | 98168 | 2025-12-11 | 1 | All I Want For Christmas Is You  | 5 | 0.123 | 0.041 | 0.042 | tape | 2 | 11 | 0.2 | -0.2 |  |
| fast | 103466 | 2025-12-18 | 1 | All I Want For Christmas Is You  | 6 | 0.130 | 0.007 | 0.005 | tape | 1 | 17 | 0.1 | -0.1 |  |

**Rule `exec_fallback`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 1121443 | 2026-10-08 | 2 | Nicole Kidman - ADÉLA | 6 | 0.842 | 0.196 | 0.278 | tape | 2 | 13 | 70.6 | +183.3 | yes |
| kworb | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.336 | 0.130 | 0.195 | no_tape_fill | 0 |  | 25.0 | +103.2 |  |
| fast | 1325775 | 2026-11-12 | 1 | BbY WOW - KAROL G, Judeline, rus | 1 | 0.654 | 0.185 | 0.371 | tape | 1 | 13 | 52.5 | +88.7 | yes |
| kworb | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 0 | 0.445 | 0.200 | 0.265 | no_tape_fill | 0 |  | 25.0 | +69.3 |  |
| fast | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 0 | 0.450 | 0.200 | 0.265 | no_tape_fill | 0 |  | 25.0 | +69.3 |  |
| kworb | 637598 | 2026-07-02 | 1 | Billie Jean - Michael Jackson | 4 | 0.648 | 0.210 | 0.275 | no_tape_fill | 0 |  | 25.0 | +65.7 |  |
| kworb | 1325776 | 2026-11-12 | 2 | Housewife - Tate McRae | 1 | 0.494 | 0.245 | 0.310 | no_tape_fill | 0 |  | 25.0 | +55.5 |  |
| kworb | 816056 | 2026-08-13 | 2 | hate that i made you love me - A | 5 | 0.641 | 0.385 | 0.457 | no_tape_fill | 0 |  | 25.0 | +29.5 |  |
| fast | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 3 | 0.780 | 0.031 | 0.048 | tape | 1 | 44 | 1.2 | +25.0 |  |
| fast | 1082041 | 2026-10-01 | 2 | BbY WOW - KAROL G, Judeline, rus | 3 | 0.694 | 0.480 | 0.534 | tape | 1 | 5 | 25.0 | +21.7 | yes |

**Rule `exec_fallback`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 1121443 | 2026-10-08 | 2 | BbY WOW - KAROL G, Judeline, rus | 0 | 0.365 | 0.100 | 0.165 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1121443 | 2026-10-08 | 2 | BbY WOW - KAROL G, Judeline, rus | 0 | 0.364 | 0.100 | 0.165 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| fast | 887100 | 2026-08-27 | 2 | Dai Dai - Shakira, Burna Boy | 5 | 0.319 | 0.110 | 0.175 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1045128 | 2026-09-24 | 2 | Ain't in LA - ADELA | 2 | 0.331 | 0.125 | 0.190 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| fast | 563394 | 2026-06-11 | 1 | Billie Jean - Michael Jackson | 3 | 0.328 | 0.136 | 0.201 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1082041 | 2026-10-01 | 2 | Patient Zero - Taylor Swift | 3 | 0.279 | 0.149 | 0.214 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1289316 | 2026-11-05 | 2 | Housewife - Tate McRae | 3 | 0.343 | 0.190 | 0.255 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 887096 | 2026-08-27 | 1 | Dai Dai - Shakira, Burna Boy | 3 | 0.525 | 0.199 | 0.264 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| fast | 1045128 | 2026-09-24 | 2 | Ain't in LA - ADELA | 2 | 0.329 | 0.205 | 0.270 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| fast | 1121443 | 2026-10-08 | 2 | Patient Zero - Taylor Swift | 0 | 0.442 | 0.255 | 0.320 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |

## 7. Stream cells that are not point-in-time masked

`approx_policy="mask"` now removes: in-week `derived_approx` cells; `derived_approx` cells of earlier weeks until their interpolation window (week end + 14 days) is knowable; and replaces the one restated cell (2025-12-24 Last Christmas) by the value kworb printed.

| cells | feed | log loss model | diff vs mid (95% CI) | primary rule | quote_fallback rule |
|---|---|---|---|---|---|
| keep | fast | 0.0538 | -0.0019 (-0.0214..+0.0176) | 16 trades, $+344 on $206 | 26 trades, $+234 on $462 |
| keep | kworb | 0.0629 | +0.0108 (-0.0060..+0.0276) | 11 trades, $+15 on $33 | 26 trades, $+110 on $449 |
| keep | both | 0.0586 | +0.0047 (-0.0129..+0.0224) |  |  |
| mask | fast | 0.0538 | -0.0019 (-0.0213..+0.0174) | 16 trades, $+344 on $206 | 27 trades, $+218 on $478 |
| mask | kworb | 0.0632 | +0.0110 (-0.0056..+0.0277) | 12 trades, $+11 on $37 | 27 trades, $+106 on $454 |
| mask | both | 0.0587 | +0.0048 (-0.0126..+0.0223) |  |  |

Predictions that move by more than 0.01 when masked: 318 of 7311 (43 events); largest change 0.165.

## 9. Calibration (coherent rows, model bins)

A market appears on up to 7 decision days: `markets` is the number of distinct markets, and the test uses one observation per market (binomial p of the number of winning markets against the mean probability).

| feed | bin | rows | weeks | events | markets | mean p | row win rate | winning markets | binomial p |
|---|---|---|---|---|---|---|---|---|---|
| fast | [0.0, 0.02) | 1954 | 48 | 63 | 473 | 0.002 | 0.001 | 1/473 | 1.00 |
| fast | [0.02, 0.05) | 82 | 32 | 37 | 59 | 0.032 | 0.049 | 3/59 | 0.45 |
| fast | [0.05, 0.1) | 43 | 21 | 26 | 35 | 0.070 | 0.047 | 2/35 | 1.00 |
| fast | [0.1, 0.2) | 35 | 18 | 21 | 28 | 0.152 | 0.171 | 6/28 | 0.43 |
| fast | [0.2, 0.3) | 20 | 12 | 13 | 14 | 0.252 | 0.050 | 1/14 | 0.14 |
| fast | [0.3, 0.4) | 21 | 11 | 12 | 18 | 0.335 | 0.333 | 7/18 | 0.63 |
| fast | [0.4, 0.5) | 13 | 9 | 10 | 13 | 0.450 | 0.385 | 5/13 | 0.78 |
| fast | [0.5, 0.6) | 9 | 8 | 9 | 9 | 0.558 | 0.667 | 6/9 | 0.74 |
| fast | [0.6, 0.7) | 18 | 13 | 14 | 14 | 0.661 | 0.889 | 12/14 | 0.16 |
| fast | [0.7, 0.8) | 20 | 14 | 15 | 16 | 0.754 | 0.750 | 14/16 | 0.39 |
| fast | [0.8, 0.9) | 41 | 26 | 29 | 30 | 0.861 | 0.927 | 28/30 | 0.42 |
| fast | [0.9, 0.95) | 61 | 30 | 34 | 35 | 0.928 | 0.967 | 33/35 | 1.00 |
| fast | [0.95, 0.98) | 100 | 30 | 39 | 39 | 0.968 | 1.000 | 39/39 | 0.64 |
| fast | [0.98, 1.0) | 13 | 4 | 4 | 4 | 0.985 | 1.000 | 4/4 | 1.00 |
| kworb | [0.0, 0.02) | 2105 | 48 | 63 | 469 | 0.002 | 0.000 | 1/469 | 1.00 |
| kworb | [0.02, 0.05) | 108 | 32 | 37 | 74 | 0.030 | 0.056 | 3/74 | 0.49 |
| kworb | [0.05, 0.1) | 57 | 23 | 28 | 44 | 0.070 | 0.053 | 3/44 | 1.00 |
| kworb | [0.1, 0.2) | 41 | 18 | 20 | 31 | 0.144 | 0.146 | 6/31 | 0.44 |
| kworb | [0.2, 0.3) | 29 | 16 | 20 | 22 | 0.248 | 0.069 | 2/22 | 0.13 |
| kworb | [0.3, 0.4) | 28 | 13 | 16 | 24 | 0.340 | 0.321 | 9/24 | 0.83 |
| kworb | [0.4, 0.5) | 15 | 12 | 12 | 15 | 0.450 | 0.467 | 7/15 | 1.00 |
| kworb | [0.5, 0.6) | 11 | 9 | 10 | 11 | 0.539 | 0.727 | 8/11 | 0.24 |
| kworb | [0.6, 0.7) | 26 | 18 | 19 | 19 | 0.656 | 0.846 | 15/19 | 0.33 |
| kworb | [0.7, 0.8) | 19 | 15 | 15 | 16 | 0.754 | 0.789 | 14/16 | 0.39 |
| kworb | [0.8, 0.9) | 46 | 29 | 32 | 33 | 0.859 | 0.848 | 30/33 | 0.61 |
| kworb | [0.9, 0.95) | 65 | 32 | 36 | 37 | 0.927 | 0.954 | 35/37 | 1.00 |
| kworb | [0.95, 0.98) | 105 | 31 | 41 | 41 | 0.968 | 1.000 | 41/41 | 0.40 |
| kworb | [0.98, 1.0) | 13 | 4 | 4 | 4 | 0.985 | 1.000 | 4/4 | 1.00 |

## 10. Comparisons counted

- 29 `evaluate()` calls in this suite (fixed list in `backtest/report.py`): family A: 16, family B: 2, family C: 9, family D: 2.
- Intervals produced by these calls: 7985 (every one is in the csv tables; the tables above show a subset).
- Rows in `backtest/out/comparisons_log.csv`: 68 before this suite, 244 after (two rows per call, one per feed; the first 68 rows are the version-1 runs made before the review).
- Primary cells were declared before the version-2 runs (`backtest/evaluate.py`, `PRIMARY_RULE`): pooled coherent log-loss difference with both feeds as one weekly cluster; P&L per dollar on the kworb feed at threshold 0.05, quote trigger, tape fills only. Everything else is secondary.

## Files

`results/prob_metrics_all.csv`, `results/trade_summary_all.csv`, `results/trades_all.csv`, `results/later_mid.csv`, `results/calibration.csv`, `results/evaluate_calls.csv`, `preds.parquet` (base timing), `preds_variants/` (other timings, masked cells, nested variants).
