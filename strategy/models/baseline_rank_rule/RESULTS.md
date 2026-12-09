# baseline_rank_rule - results on the TRAINING events (harness version 2, after the review)

Generated 2026-12-08 01:52 UTC by `python -m backtest.report baseline_rank_rule`. 7311 grid rows, 64 events, 48 tracking weeks, both feeds. Holdout events (title date after 2026-11-13) were not predicted, scored or looked at. The version-1 results (before the review) are in `strategy/review/before/`; what changed and why is in `strategy/review/RESOLUTION.md`.

Reading rules for every table: intervals are week-cluster t intervals and are printed only for cells with at least 10 tracking weeks; p = two-sided sign-flip test over weeks; Holm = adjusted over all secondary cells of the same evaluate() call. The fast feed is an UPPER BOUND: its 14:15 UTC release time has never been observed. Dollar P&L per dollar staked leads; per-share numbers weight a $2 position like a $100 one. The per-dollar interval is a linearised ratio interval: when one week holds most of the stake it is too narrow, so read it together with the interval of total P&L and the leave-out rows of section 5.

## 1. Verdict and pre-declared primary cells

- **Forecast (primary):** log loss on coherent rows, both feeds pooled and clustered by week: model 0.1035, mid 0.0539, difference +0.0496 (+0.0285..+0.0707) over 48 weeks, sign-flip p 0.0002; the model is worse than the market mid. Leave-one-week-out range +0.0454..+0.0545; the model was better in 4 of 48 weeks.
- Without its two most influential weeks (2026-08-27,2025-12-18): +0.0413 (+0.0225..+0.0601).
- **Trading (primary: kworb feed, threshold 0.05, quote trigger, tape fills only, 25% participation, $100 stake):** 6 trades in 6 weeks, 3 wins, $72 staked in total, P&L $-37, per dollar staked -0.51 (no CI: <10 weeks), sign-flip p 0.56. This is not distinguishable from zero. Median stake obtained per trade $8.5.
- **All 36 pooled trading cells of the base timing** (4 thresholds x 4 rules x 2 feeds, cells with trades): 25 have at least 10 weeks and an interval, 0 of those exclude zero. Smallest sign-flip p: 0.30 (fast, primary, threshold 0.12), Holm-adjusted over these 36 cells 1.00. Total stake per configuration $55 to $495 over the whole training year.
- **Fast feed, same rule (upper bound, not a result):** 14 trades, $+65 on $150, per dollar +0.43 (-0.46..+1.33), p 0.41, 8 wins. Without its largest market: 13 trades, $+9 on $110, per dollar +0.08 (-0.91..+1.07), p 0.81. Without decisions that were followed the same day by the market's main repricing: 9 trades, $+42 on $117, per dollar +0.36 (no CI: <10 weeks), p 0.62. Decision at 15:00 UTC: 11 trades, $+36 on $154, per dollar +0.23 (no CI: <10 weeks), p 0.37. Decision at 15:30 UTC: 12 trades, $+55 on $158, per dollar +0.35 (+0.04..+0.65), p 0.13. Decision at 17:00 UTC: 12 trades, $-18 on $123, per dollar -0.14 (-1.03..+0.74), p 0.96.
- **Conclusion: no evidence of a tradable edge.** Neither pre-declared primary cell is distinguishable from zero and no secondary trading cell survives the Holm adjustment. Positive fast-feed cells need the unobserved 14:15 UTC release and shrink when the decision is delayed; the stake that the tape would actually have filled is a few hundred dollars over the whole year. Sections 3-6 show how each dollar number depends on the decision time and on single positions.

## 2. Probability metrics, model vs market mid on identical rows (base timing)

Difference = model - mid; negative = model better.

| feed | rows | segment | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p | weeks model better | leave-one-week-out range | Brier diff (95% CI) | dropped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | coherent | all | 2430 | 48 | 0.1011 | 0.0557 | +0.0453 (+0.0236..+0.0670) | 0.0002 | 0.0267 | 6/48 | +0.0413..+0.0511 | +0.0083 (+0.0028..+0.0137) |  |
| fast | coherent | ex_top2_events | 2320 | 46 | 0.1005 | 0.0531 | +0.0475 (+0.0258..+0.0692) | 0.0002 | 0.0267 | 5/46 | +0.0434..+0.0536 | +0.0094 (+0.0046..+0.0142) | two largest events by taker volume |
| fast | coherent | pre_2026-04-10 | 967 | 20 | 0.0993 | 0.0574 | +0.0418 (+0.0100..+0.0737) | 0.0062 | 0.36 | 2/20 | +0.0317..+0.0496 | +0.0049 (-0.0044..+0.0142) |  |
| fast | coherent | post_2026-04-10 | 1463 | 28 | 0.1023 | 0.0546 | +0.0476 (+0.0169..+0.0784) | 0.0062 | 0.36 | 4/28 | +0.0410..+0.0575 | +0.0105 (+0.0037..+0.0172) |  |
| fast | coherent | ex_2_most_influential_weeks | 2256 | 46 | 0.0921 | 0.0546 | +0.0376 (+0.0171..+0.0581) | 0.0005 | 0.0400 | 6/46 | +0.0333..+0.0436 | +0.0061 (+0.0012..+0.0111) | 2026-10-01,2026-08-27 |
| fast | coherent | ex_week_2026-10-08 | 2370 | 47 | 0.0931 | 0.0420 | +0.0511 (+0.0325..+0.0698) | 0.0002 | 0.0267 | 5/47 | +0.0473..+0.0545 | +0.0087 (+0.0032..+0.0142) | 2026-10-08 |
| fast | coherent | ex_holiday_2025 | 2152 | 43 | 0.0878 | 0.0473 | +0.0405 (+0.0193..+0.0618) | 0.0002 | 0.0267 | 5/43 | +0.0358..+0.0470 | +0.0082 (+0.0033..+0.0131) | weeks ending 2025-12-04..2026-01-01 |
| fast | coherent | repricing_after_decision | 232 | 17 | 0.1939 | 0.1558 | +0.0381 (-0.0638..+0.1401) | 0.46 | 1.00 | 5/17 | +0.0139..+0.0659 | +0.0077 (-0.0196..+0.0350) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | coherent | ex_repricing_after_decision | 2198 | 48 | 0.0913 | 0.0452 | +0.0461 (+0.0288..+0.0634) | 0.0002 | 0.0267 | 6/48 | +0.0424..+0.0496 | +0.0083 (+0.0039..+0.0128) | those decisions removed |
| fast | all_priced | all | 3623 | 48 | 0.1435 | 0.1188 | +0.0247 (-0.0073..+0.0567) | 0.13 | 1.00 | 12/48 | +0.0190..+0.0344 | +0.0017 (-0.0080..+0.0114) |  |
| fast | all_priced | ex_top2_events | 3483 | 46 | 0.1437 | 0.1185 | +0.0252 (-0.0079..+0.0582) | 0.13 | 1.00 | 11/46 | +0.0192..+0.0352 | +0.0023 (-0.0077..+0.0123) | two largest events by taker volume |
| fast | all_priced | pre_2026-04-10 | 1315 | 20 | 0.1092 | 0.0736 | +0.0356 (+0.0119..+0.0593) | 0.0050 | 0.31 | 2/20 | +0.0305..+0.0409 | +0.0043 (-0.0036..+0.0122) |  |
| fast | all_priced | post_2026-04-10 | 2308 | 28 | 0.1631 | 0.1445 | +0.0186 (-0.0311..+0.0682) | 0.44 | 1.00 | 10/28 | +0.0090..+0.0336 | +0.0002 (-0.0148..+0.0152) |  |
| fast | all_priced | ex_2_most_influential_weeks | 3357 | 46 | 0.1359 | 0.1072 | +0.0288 (+0.0036..+0.0539) | 0.0195 | 0.99 | 11/46 | +0.0237..+0.0331 | +0.0035 (-0.0039..+0.0109) | 2026-07-23,2026-08-27 |
| fast | all_priced | ex_week_2026-10-08 | 3553 | 47 | 0.1370 | 0.1087 | +0.0283 (-0.0036..+0.0602) | 0.0702 | 1.00 | 11/47 | +0.0226..+0.0383 | +0.0018 (-0.0081..+0.0118) | 2026-10-08 |
| fast | all_priced | ex_holiday_2025 | 3294 | 43 | 0.1384 | 0.1168 | +0.0216 (-0.0130..+0.0561) | 0.22 | 1.00 | 11/43 | +0.0151..+0.0321 | +0.0019 (-0.0087..+0.0124) | weeks ending 2025-12-04..2026-01-01 |
| fast | all_priced | repricing_after_decision | 642 | 29 | 0.2084 | 0.2366 | -0.0282 (-0.1116..+0.0551) | 0.51 | 1.00 | 15/29 | -0.0442..-0.0069 | -0.0163 (-0.0408..+0.0082) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | all_priced | ex_repricing_after_decision | 2981 | 48 | 0.1296 | 0.0934 | +0.0362 (+0.0120..+0.0603) | 0.0042 | 0.27 | 10/48 | +0.0313..+0.0428 | +0.0056 (-0.0018..+0.0130) | those decisions removed |
| kworb | coherent | all | 2668 | 48 | 0.1057 | 0.0521 | +0.0535 (+0.0317..+0.0754) | 0.0002 | 0.0267 | 5/48 | +0.0487..+0.0575 | +0.0107 (+0.0048..+0.0165) |  |
| kworb | coherent | ex_top2_events | 2558 | 46 | 0.1054 | 0.0499 | +0.0554 (+0.0333..+0.0775) | 0.0002 | 0.0267 | 4/46 | +0.0504..+0.0597 | +0.0116 (+0.0060..+0.0172) | two largest events by taker volume |
| kworb | coherent | pre_2026-04-10 | 1028 | 20 | 0.0986 | 0.0549 | +0.0437 (+0.0116..+0.0758) | 0.0032 | 0.22 | 2/20 | +0.0323..+0.0501 | +0.0058 (-0.0033..+0.0149) |  |
| kworb | coherent | post_2026-04-10 | 1640 | 28 | 0.1101 | 0.0504 | +0.0597 (+0.0291..+0.0902) | 0.0007 | 0.0585 | 3/28 | +0.0519..+0.0666 | +0.0137 (+0.0059..+0.0215) |  |
| kworb | coherent | ex_2_most_influential_weeks | 2527 | 46 | 0.0953 | 0.0508 | +0.0444 (+0.0256..+0.0632) | 0.0002 | 0.0267 | 5/46 | +0.0402..+0.0484 | +0.0083 (+0.0032..+0.0134) | 2026-08-27,2025-12-18 |
| kworb | coherent | ex_week_2026-10-08 | 2598 | 47 | 0.0957 | 0.0382 | +0.0575 (+0.0367..+0.0784) | 0.0002 | 0.0267 | 4/47 | +0.0527..+0.0604 | +0.0107 (+0.0047..+0.0168) | 2026-10-08 |
| kworb | coherent | ex_holiday_2025 | 2390 | 43 | 0.0943 | 0.0453 | +0.0490 (+0.0275..+0.0705) | 0.0002 | 0.0267 | 4/43 | +0.0434..+0.0533 | +0.0105 (+0.0049..+0.0161) | weeks ending 2025-12-04..2026-01-01 |
| kworb | coherent | repricing_after_decision | 55 | 6 | 0.2078 | 0.0322 | +0.1756 (no CI: <10 weeks) | 0.0312 | 1.00 | 0/6 | +0.0940..+0.2186 | +0.0448 | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | coherent | ex_repricing_after_decision | 2613 | 48 | 0.1035 | 0.0526 | +0.0509 (+0.0301..+0.0718) | 0.0002 | 0.0267 | 5/48 | +0.0468..+0.0550 | +0.0099 (+0.0044..+0.0155) | those decisions removed |
| kworb | all_priced | all | 3688 | 48 | 0.1422 | 0.1005 | +0.0417 (+0.0115..+0.0719) | 0.0050 | 0.31 | 10/48 | +0.0350..+0.0493 | +0.0070 (-0.0021..+0.0160) |  |
| kworb | all_priced | ex_top2_events | 3548 | 46 | 0.1423 | 0.1001 | +0.0422 (+0.0110..+0.0733) | 0.0077 | 0.43 | 9/46 | +0.0352..+0.0501 | +0.0075 (-0.0018..+0.0167) | two largest events by taker volume |
| kworb | all_priced | pre_2026-04-10 | 1326 | 20 | 0.1085 | 0.0676 | +0.0409 (+0.0163..+0.0654) | 0.0027 | 0.19 | 2/20 | +0.0346..+0.0456 | +0.0057 (-0.0020..+0.0135) |  |
| kworb | all_priced | post_2026-04-10 | 2362 | 28 | 0.1611 | 0.1190 | +0.0421 (-0.0044..+0.0887) | 0.0702 | 1.00 | 8/28 | +0.0315..+0.0544 | +0.0077 (-0.0062..+0.0216) |  |
| kworb | all_priced | ex_2_most_influential_weeks | 3492 | 46 | 0.1287 | 0.0996 | +0.0291 (+0.0033..+0.0549) | 0.0190 | 0.99 | 10/46 | +0.0245..+0.0367 | +0.0035 (-0.0045..+0.0114) | 2026-08-27,2026-05-21 |
| kworb | all_priced | ex_week_2026-10-08 | 3618 | 47 | 0.1358 | 0.0914 | +0.0443 (+0.0140..+0.0747) | 0.0022 | 0.16 | 9/47 | +0.0376..+0.0522 | +0.0070 (-0.0023..+0.0162) | 2026-10-08 |
| kworb | all_priced | ex_holiday_2025 | 3359 | 43 | 0.1370 | 0.0976 | +0.0394 (+0.0069..+0.0720) | 0.0177 | 0.98 | 9/43 | +0.0319..+0.0477 | +0.0074 (-0.0024..+0.0171) | weeks ending 2025-12-04..2026-01-01 |
| kworb | all_priced | repricing_after_decision | 191 | 14 | 0.2035 | 0.2144 | -0.0108 (-0.1561..+0.1344) | 0.87 | 1.00 | 6/14 | -0.0407..+0.0310 | -0.0117 (-0.0540..+0.0306) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | all_priced | ex_repricing_after_decision | 3497 | 48 | 0.1388 | 0.0943 | +0.0446 (+0.0171..+0.0720) | 0.0017 | 0.12 | 9/48 | +0.0388..+0.0514 | +0.0080 (-0.0002..+0.0162) | those decisions removed |
| both | coherent | all | 5098 | 48 | 0.1035 | 0.0539 | +0.0496 (+0.0285..+0.0707) | 0.0002 | primary | 4/48 | +0.0454..+0.0545 | +0.0095 (+0.0041..+0.0149) |  |
| both | coherent | ex_top2_events | 4878 | 46 | 0.1031 | 0.0514 | +0.0516 (+0.0305..+0.0728) | 0.0002 | 0.0267 | 3/46 | +0.0473..+0.0568 | +0.0106 (+0.0056..+0.0155) | two largest events by taker volume |
| both | coherent | pre_2026-04-10 | 1995 | 20 | 0.0989 | 0.0561 | +0.0428 (+0.0109..+0.0746) | 0.0035 | 0.23 | 2/20 | +0.0320..+0.0499 | +0.0054 (-0.0037..+0.0145) |  |
| both | coherent | post_2026-04-10 | 3103 | 28 | 0.1064 | 0.0524 | +0.0540 (+0.0247..+0.0833) | 0.0012 | 0.0962 | 2/28 | +0.0472..+0.0623 | +0.0122 (+0.0054..+0.0190) |  |
| both | coherent | ex_2_most_influential_weeks | 4816 | 46 | 0.0927 | 0.0514 | +0.0413 (+0.0225..+0.0601) | 0.0002 | 0.0267 | 4/46 | +0.0380..+0.0462 | +0.0075 (+0.0026..+0.0125) | 2026-08-27,2025-12-18 |
| both | coherent | ex_week_2026-10-08 | 4968 | 47 | 0.0945 | 0.0400 | +0.0545 (+0.0353..+0.0736) | 0.0002 | 0.0267 | 3/47 | +0.0503..+0.0575 | +0.0098 (+0.0042..+0.0153) | 2026-10-08 |
| both | coherent | ex_holiday_2025 | 4542 | 43 | 0.0912 | 0.0463 | +0.0450 (+0.0245..+0.0655) | 0.0005 | 0.0400 | 3/43 | +0.0401..+0.0503 | +0.0094 (+0.0044..+0.0143) | weeks ending 2025-12-04..2026-01-01 |
| both | coherent | repricing_after_decision | 287 | 17 | 0.1966 | 0.1321 | +0.0645 (-0.0322..+0.1612) | 0.21 | 1.00 | 5/17 | +0.0441..+0.0877 | +0.0148 (-0.0113..+0.0409) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | coherent | ex_repricing_after_decision | 4811 | 48 | 0.0979 | 0.0492 | +0.0487 (+0.0300..+0.0674) | 0.0002 | 0.0267 | 4/48 | +0.0453..+0.0525 | +0.0092 (+0.0044..+0.0141) | those decisions removed |
| both | all_priced | all | 7311 | 48 | 0.1429 | 0.1096 | +0.0333 (+0.0025..+0.0641) | 0.0315 | 1.00 | 12/48 | +0.0271..+0.0419 | +0.0044 (-0.0049..+0.0136) |  |
| both | all_priced | ex_top2_events | 7031 | 46 | 0.1430 | 0.1093 | +0.0337 (+0.0020..+0.0655) | 0.0332 | 1.00 | 11/46 | +0.0273..+0.0427 | +0.0049 (-0.0046..+0.0144) | two largest events by taker volume |
| both | all_priced | pre_2026-04-10 | 2641 | 20 | 0.1088 | 0.0706 | +0.0382 (+0.0142..+0.0623) | 0.0042 | 0.27 | 2/20 | +0.0326..+0.0433 | +0.0050 (-0.0027..+0.0128) |  |
| both | all_priced | post_2026-04-10 | 4670 | 28 | 0.1621 | 0.1316 | +0.0305 (-0.0171..+0.0781) | 0.20 | 1.00 | 10/28 | +0.0204..+0.0441 | +0.0040 (-0.0103..+0.0183) |  |
| both | all_priced | ex_2_most_influential_weeks | 6779 | 46 | 0.1353 | 0.0995 | +0.0358 (+0.0113..+0.0602) | 0.0050 | 0.31 | 11/46 | +0.0303..+0.0394 | +0.0055 (-0.0015..+0.0126) | 2026-08-27,2026-07-23 |
| both | all_priced | ex_week_2026-10-08 | 7171 | 47 | 0.1364 | 0.1000 | +0.0364 (+0.0056..+0.0672) | 0.0190 | 0.99 | 11/47 | +0.0301..+0.0453 | +0.0044 (-0.0050..+0.0139) | 2026-10-08 |
| both | all_priced | ex_holiday_2025 | 6653 | 43 | 0.1377 | 0.1071 | +0.0306 (-0.0026..+0.0638) | 0.0695 | 1.00 | 11/43 | +0.0236..+0.0400 | +0.0046 (-0.0054..+0.0146) | weeks ending 2025-12-04..2026-01-01 |
| both | all_priced | repricing_after_decision | 833 | 29 | 0.2073 | 0.2315 | -0.0242 (-0.1124..+0.0639) | 0.58 | 1.00 | 16/29 | -0.0434..-0.0030 | -0.0153 (-0.0410..+0.0105) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | all_priced | ex_repricing_after_decision | 6478 | 48 | 0.1346 | 0.0939 | +0.0407 (+0.0151..+0.0663) | 0.0012 | 0.0962 | 9/48 | +0.0356..+0.0475 | +0.0069 (-0.0008..+0.0146) | those decisions removed |

By market rank and by days_known (coherent rows):

| feed | slice | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p |
|---|---|---|---|---|---|---|---|---|
| fast | rank=1 | 2020 | 48 | 0.0866 | 0.0407 | +0.0459 (+0.0265..+0.0653) | 0.0002 | 0.0267 |
| fast | rank=2 | 410 | 15 | 0.1723 | 0.1299 | +0.0425 (-0.0591..+0.1440) | 0.41 | 1.00 |
| fast | days_known=0 | 134 | 14 | 0.3567 | 0.1391 | +0.2176 (+0.0654..+0.3699) | 0.0013 | 0.0994 |
| fast | days_known=1 | 160 | 18 | 0.0863 | 0.1060 | -0.0197 (-0.0968..+0.0575) | 0.61 | 1.00 |
| fast | days_known=2 | 276 | 27 | 0.1116 | 0.0837 | +0.0279 (-0.0328..+0.0885) | 0.38 | 1.00 |
| fast | days_known=3 | 371 | 36 | 0.1396 | 0.0926 | +0.0469 (-0.0151..+0.1090) | 0.15 | 1.00 |
| fast | days_known=4 | 460 | 41 | 0.0958 | 0.0299 | +0.0659 (+0.0261..+0.1058) | 0.0002 | 0.0267 |
| fast | days_known=5 | 518 | 45 | 0.0634 | 0.0392 | +0.0242 (-0.0124..+0.0608) | 0.25 | 1.00 |
| fast | days_known=6 | 511 | 45 | 0.0479 | 0.0162 | +0.0316 (+0.0224..+0.0408) | 0.0002 | 0.0267 |
| kworb | rank=1 | 2210 | 48 | 0.0915 | 0.0373 | +0.0542 (+0.0298..+0.0787) | 0.0002 | 0.0267 |
| kworb | rank=2 | 458 | 15 | 0.1738 | 0.1238 | +0.0501 (-0.0243..+0.1244) | 0.18 | 1.00 |
| kworb | days_known=0 | 134 | 14 | 0.3567 | 0.1391 | +0.2176 (+0.0654..+0.3699) | 0.0013 | 0.0994 |
| kworb | days_known=1 | 238 | 24 | 0.1274 | 0.1221 | +0.0053 (-0.0731..+0.0836) | 0.90 | 1.00 |
| kworb | days_known=2 | 344 | 33 | 0.1221 | 0.0795 | +0.0426 (-0.0236..+0.1088) | 0.22 | 1.00 |
| kworb | days_known=3 | 422 | 39 | 0.1315 | 0.0612 | +0.0703 (+0.0116..+0.1290) | 0.0222 | 1.00 |
| kworb | days_known=4 | 491 | 45 | 0.0956 | 0.0422 | +0.0534 (+0.0085..+0.0983) | 0.0177 | 0.98 |
| kworb | days_known=5 | 521 | 46 | 0.0624 | 0.0226 | +0.0398 (+0.0146..+0.0651) | 0.0002 | 0.0267 |
| kworb | days_known=6 | 518 | 45 | 0.0518 | 0.0111 | +0.0407 (+0.0228..+0.0587) | 0.0002 | 0.0267 |
| both | rank=1 | 4230 | 48 | 0.0892 | 0.0389 | +0.0503 (+0.0287..+0.0718) | 0.0002 | 0.0267 |
| both | rank=2 | 868 | 15 | 0.1731 | 0.1267 | +0.0465 (-0.0388..+0.1317) | 0.30 | 1.00 |
| both | days_known=0 | 268 | 14 | 0.3567 | 0.1391 | +0.2176 (+0.0654..+0.3699) | 0.0013 | 0.0994 |
| both | days_known=1 | 398 | 24 | 0.1109 | 0.1156 | -0.0048 (-0.0771..+0.0676) | 0.89 | 1.00 |
| both | days_known=2 | 620 | 33 | 0.1174 | 0.0814 | +0.0360 (-0.0202..+0.0922) | 0.21 | 1.00 |
| both | days_known=3 | 793 | 41 | 0.1353 | 0.0759 | +0.0594 (+0.0014..+0.1173) | 0.0482 | 1.00 |
| both | days_known=4 | 951 | 46 | 0.0957 | 0.0362 | +0.0595 (+0.0187..+0.1002) | 0.0012 | 0.0962 |
| both | days_known=5 | 1039 | 46 | 0.0629 | 0.0309 | +0.0320 (+0.0045..+0.0595) | 0.0032 | 0.22 |
| both | days_known=6 | 1029 | 47 | 0.0498 | 0.0136 | +0.0362 (+0.0235..+0.0489) | 0.0002 | 0.0267 |

## 3. Does the result depend on acting before the market reprices?

Neither publication time is observed. The same information set (same days_known) is scored at later decision times; the model is re-run on each grid. Log-loss difference on coherent rows:

| timing | decision time (days_known >= 1) | fast | kworb | both feeds |
|---|---|---|---|---|
| base | fast 14:30 / kworb 20:15 | +0.0453 (+0.0236..+0.0670) | +0.0535 (+0.0317..+0.0754) | +0.0496 (+0.0285..+0.0707) |
| d30 | fast 15:00 / kworb 20:45 | +0.0487 (+0.0252..+0.0723) | +0.0529 (+0.0305..+0.0752) | +0.0508 (+0.0284..+0.0733) |
| d60 | fast 15:30 / kworb 21:15 | +0.0522 (+0.0319..+0.0725) | +0.0543 (+0.0320..+0.0765) | +0.0533 (+0.0325..+0.0740) |
| late | fast 17:00 / kworb D+2 02:00 | +0.0584 (+0.0358..+0.0811) | +0.0599 (+0.0350..+0.0849) | +0.0592 (+0.0358..+0.0826) |

Base timing, split by whether the day's largest 5-minute repricing (at least 10c, 12:00-24:00 UTC) came AFTER the decision time (hindsight split, reporting only):

| feed | rows | n rows | weeks | diff (95% CI) | p |
|---|---|---|---|---|---|
| fast | repricing_after_decision | 232 | 17 | +0.0381 (-0.0638..+0.1401) | 0.46 |
| fast | ex_repricing_after_decision | 2198 | 48 | +0.0461 (+0.0288..+0.0634) | 0.0002 |
| kworb | repricing_after_decision | 55 | 6 | +0.1756 (no CI: <10 weeks) | 0.0312 |
| kworb | ex_repricing_after_decision | 2613 | 48 | +0.0509 (+0.0301..+0.0718) | 0.0002 |
| both | repricing_after_decision | 287 | 17 | +0.0645 (-0.0322..+0.1612) | 0.21 |
| both | ex_repricing_after_decision | 4811 | 48 | +0.0487 (+0.0300..+0.0674) | 0.0002 |

Fast-feed prediction against the mid 5.75 hours later (kworb decision time, same days_known), rows coherent at both times:

| comparison | n rows | weeks | log-loss diff (95% CI) | p |
|---|---|---|---|---|
| model(fast time) - mid(kworb time) | 2212 | 47 | +0.0436 (+0.0246..+0.0627) | 0.0002 |
| mid(fast time) - mid(kworb time) | 2212 | 47 | +0.0115 (+0.0017..+0.0213) | 0.0002 |
| model(fast time) - mid(fast time), same rows | 2212 | 47 | +0.0321 (+0.0098..+0.0544) | 0.0060 |

Trading at later decision times (threshold 0.05):

| rule | feed | timing | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | base | 14 | 12 | 8 | 14 | $150 | +65 (-99..+229) | +0.43 (-0.46..+1.33) | 0.41 | +11.1c (-15.9c..+38.1c) | 0.46 / 14% | $3.8 |
| primary | fast | d30 | 11 | 9 | 6 | 11 | $154 | +36 (no CI: <10 weeks) | +0.23 | 0.37 | +11.1c | 0.43 / 18% | $4.6 |
| primary | fast | d60 | 12 | 10 | 6 | 12 | $158 | +55 (-18..+128) | +0.35 (+0.04..+0.65) | 0.13 | +6.1c (-18.0c..+30.3c) | 0.44 / 8% | $3.6 |
| primary | fast | late | 12 | 12 | 7 | 12 | $123 | -18 (-134..+98) | -0.14 (-1.03..+0.74) | 0.96 | +2.8c (-24.9c..+30.6c) | 0.55 / 8% | $3.9 |
| primary | kworb | base | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| primary | kworb | d30 | 7 | 7 | 4 | 7 | $81 | -40 (no CI: <10 weeks) | -0.50 | 0.61 | +2.6c | 0.54 / 14% | $5.7 |
| primary | kworb | d60 | 6 | 6 | 4 | 6 | $83 | -4 (no CI: <10 weeks) | -0.05 | 0.88 | +5.8c | 0.61 / 0% | $9.8 |
| primary | kworb | late | 8 | 7 | 5 | 8 | $66 | +24 (no CI: <10 weeks) | +0.37 | 0.22 | +17.7c | 0.45 / 25% | $3.8 |
| exec | fast | base | 16 | 13 | 8 | 16 | $155 | +60 (-104..+223) | +0.38 (-0.49..+1.26) | 0.46 | +4.7c (-21.2c..+30.6c) | 0.45 / 12% | $3.8 |
| exec | fast | d30 | 11 | 9 | 6 | 11 | $154 | +36 (no CI: <10 weeks) | +0.23 | 0.37 | +11.1c | 0.43 / 18% | $4.6 |
| exec | fast | d60 | 13 | 10 | 7 | 13 | $166 | +60 (-18..+138) | +0.36 (+0.05..+0.67) | 0.13 | +8.5c (-16.0c..+33.1c) | 0.45 / 8% | $4.0 |
| exec | fast | late | 13 | 13 | 7 | 13 | $164 | -59 (-202..+85) | -0.36 (-1.08..+0.36) | 0.48 | -3.5c (-32.3c..+25.3c) | 0.57 / 8% | $4.9 |
| exec | kworb | base | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| exec | kworb | d30 | 7 | 7 | 4 | 7 | $81 | -40 (no CI: <10 weeks) | -0.50 | 0.61 | +2.6c | 0.54 / 14% | $5.7 |
| exec | kworb | d60 | 6 | 6 | 4 | 6 | $83 | -4 (no CI: <10 weeks) | -0.05 | 0.88 | +5.8c | 0.61 / 0% | $9.8 |
| exec | kworb | late | 10 | 9 | 7 | 10 | $118 | +66 (no CI: <10 weeks) | +0.56 | 0.0547 | +23.1c | 0.47 / 20% | $7.7 |
| quote_fallback | fast | base | 22 | 16 | 12 | 11 | $401 | +22 (-168..+213) | +0.06 (-0.41..+0.52) | 0.81 | +7.6c (-9.8c..+25.0c) | 0.47 / 5% | $22.9 |
| quote_fallback | fast | d30 | 21 | 14 | 11 | 9 | $443 | -37 (-192..+118) | -0.08 (-0.43..+0.26) | 0.61 | +4.5c (-12.3c..+21.3c) | 0.48 / 5% | $25.0 |
| quote_fallback | fast | d60 | 20 | 15 | 11 | 11 | $374 | +77 (-97..+251) | +0.21 (-0.24..+0.65) | 0.39 | +8.9c (-3.7c..+21.4c) | 0.46 / 5% | $18.2 |
| quote_fallback | fast | late | 21 | 16 | 10 | 11 | $344 | -24 (-183..+135) | -0.07 (-0.55..+0.41) | 0.75 | +2.3c (-10.0c..+14.7c) | 0.45 / 10% | $16.0 |
| quote_fallback | kworb | base | 23 | 18 | 12 | 6 | $470 | +105 (-174..+385) | +0.22 (-0.36..+0.81) | 0.45 | +10.3c (-3.8c..+24.4c) | 0.42 / 9% | $25.0 |
| quote_fallback | kworb | d30 | 23 | 18 | 12 | 6 | $475 | +102 (-178..+381) | +0.21 (-0.37..+0.80) | 0.48 | +10.3c (-3.8c..+24.5c) | 0.42 / 9% | $25.0 |
| quote_fallback | kworb | d60 | 23 | 20 | 13 | 5 | $461 | +101 (-154..+356) | +0.22 (-0.32..+0.76) | 0.45 | +11.4c (-3.4c..+26.3c) | 0.45 / 9% | $25.0 |
| quote_fallback | kworb | late | 22 | 17 | 10 | 6 | $428 | -1 (-228..+227) | -0.00 (-0.53..+0.53) | 1.00 | +4.6c (-11.8c..+20.9c) | 0.41 / 14% | $25.0 |

Only fills after the first taker fill that follows the assumed release (base timing, threshold 0.05):

| rule | feed | fills | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all fills | 14 | 12 | 8 | 14 | $150 | +65 (-99..+229) | +0.43 (-0.46..+1.33) | 0.41 | +11.1c (-15.9c..+38.1c) | 0.46 / 14% | $3.8 |
| primary | fast | after first post-print fill | 11 | 10 | 6 | 11 | $87 | +21 (-93..+136) | +0.24 (-0.97..+1.46) | 0.79 | +5.6c (-26.2c..+37.4c) | 0.49 / 9% | $2.6 |
| primary | kworb | all fills | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| primary | kworb | after first post-print fill | 5 | 5 | 2 | 5 | $71 | -37 (no CI: <10 weeks) | -0.52 | 0.56 | -6.7c | 0.47 / 20% | $11.3 |
| exec | fast | all fills | 16 | 13 | 8 | 16 | $155 | +60 (-104..+223) | +0.38 (-0.49..+1.26) | 0.46 | +4.7c (-21.2c..+30.6c) | 0.45 / 12% | $3.8 |
| exec | fast | after first post-print fill | 13 | 12 | 6 | 13 | $93 | +16 (-96..+128) | +0.17 (-0.96..+1.31) | 0.85 | -1.5c (-29.9c..+26.9c) | 0.48 / 8% | $2.6 |
| exec | kworb | all fills | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| exec | kworb | after first post-print fill | 5 | 5 | 2 | 5 | $71 | -37 (no CI: <10 weeks) | -0.52 | 0.56 | -6.7c | 0.47 / 20% | $11.3 |

## 4. Trading simulation (base timing)

Buy Yes when the edge exceeds the threshold; marketable limit at p_model - threshold; the order takes 25% of each taker fill of the next 60 minutes whose price is still below the limit, in time order, up to $100; held to resolution; taker fee included; "Other" and late-chart resolutions are losses. `primary` / `exec` need a tape print. `*_fallback` also allow a fill at mid + half spread when the window has no print, only on markets with taker fills on both sides in the previous 24 hours and a mid of at least 0.05, capped at the touch size of the cost table.

| rule | threshold | feed | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | 0.03 | fast | 16 | 14 | 9 | 16 | $251 | +69 (-102..+239) | +0.27 (-0.32..+0.87) | 0.39 | +7.9c (-17.8c..+33.6c) | 0.48 / 19% | $7.6 |
| primary | 0.03 | kworb | 8 | 7 | 3 | 8 | $72 | -37 (no CI: <10 weeks) | -0.52 | 0.53 | -1.2c | 0.39 / 38% | $3.2 |
| primary | 0.05 | fast | 14 | 12 | 8 | 14 | $150 | +65 (-99..+229) | +0.43 (-0.46..+1.33) | 0.41 | +11.1c (-15.9c..+38.1c) | 0.46 / 14% | $3.8 |
| primary (primary) | 0.05 | kworb | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| primary | 0.08 | fast | 12 | 10 | 7 | 12 | $138 | +70 (-94..+235) | +0.51 (-0.40..+1.42) | 0.40 | +11.3c (-21.0c..+43.7c) | 0.47 / 8% | $6.8 |
| primary | 0.08 | kworb | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| primary | 0.12 | fast | 11 | 9 | 7 | 11 | $127 | +81 (no CI: <10 weeks) | +0.64 | 0.30 | +19.1c | 0.44 / 9% | $2.6 |
| primary | 0.12 | kworb | 5 | 5 | 2 | 5 | $55 | -22 (no CI: <10 weeks) | -0.39 | 0.81 | +6.8c | 0.33 / 40% | $5.7 |
| exec | 0.03 | fast | 18 | 15 | 9 | 18 | $256 | +64 (-107..+234) | +0.25 (-0.34..+0.83) | 0.44 | +2.5c (-21.9c..+27.0c) | 0.47 / 17% | $4.5 |
| exec | 0.03 | kworb | 8 | 7 | 3 | 8 | $72 | -37 (no CI: <10 weeks) | -0.52 | 0.53 | -1.2c | 0.39 / 38% | $3.2 |
| exec | 0.05 | fast | 16 | 13 | 8 | 16 | $155 | +60 (-104..+223) | +0.38 (-0.49..+1.26) | 0.46 | +4.7c (-21.2c..+30.6c) | 0.45 / 12% | $3.8 |
| exec | 0.05 | kworb | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| exec | 0.08 | fast | 14 | 12 | 7 | 14 | $144 | +65 (-96..+227) | +0.45 (-0.43..+1.33) | 0.43 | +4.0c (-25.8c..+33.7c) | 0.46 / 7% | $3.8 |
| exec | 0.08 | kworb | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| exec | 0.12 | fast | 13 | 11 | 7 | 13 | $133 | +76 (-83..+235) | +0.57 (-0.29..+1.44) | 0.36 | +9.9c (-18.6c..+38.5c) | 0.44 / 8% | $2.6 |
| exec | 0.12 | kworb | 6 | 6 | 3 | 6 | $70 | -35 (no CI: <10 weeks) | -0.50 | 0.56 | -0.9c | 0.51 / 17% | $8.5 |
| quote_fallback | 0.03 | fast | 24 | 18 | 13 | 13 | $420 | +8 (-184..+200) | +0.02 (-0.44..+0.47) | 0.92 | +5.9c (-11.3c..+23.0c) | 0.48 / 8% | $20.4 |
| quote_fallback | 0.03 | kworb | 25 | 18 | 13 | 7 | $495 | +117 (-159..+392) | +0.24 (-0.31..+0.79) | 0.40 | +10.7c (-1.6c..+22.9c) | 0.41 / 12% | $25.0 |
| quote_fallback | 0.05 | fast | 22 | 16 | 12 | 11 | $401 | +22 (-168..+213) | +0.06 (-0.41..+0.52) | 0.81 | +7.6c (-9.8c..+25.0c) | 0.47 / 5% | $22.9 |
| quote_fallback | 0.05 | kworb | 23 | 18 | 12 | 6 | $470 | +105 (-174..+385) | +0.22 (-0.36..+0.81) | 0.45 | +10.3c (-3.8c..+24.4c) | 0.42 / 9% | $25.0 |
| quote_fallback | 0.08 | fast | 19 | 14 | 9 | 11 | $319 | +9 (-194..+211) | +0.03 (-0.60..+0.66) | 0.93 | +5.6c (-15.6c..+26.7c) | 0.42 / 5% | $20.0 |
| quote_fallback | 0.08 | kworb | 21 | 17 | 10 | 6 | $420 | +92 (-192..+376) | +0.22 (-0.44..+0.88) | 0.51 | +9.3c (-6.6c..+25.2c) | 0.38 / 10% | $25.0 |
| quote_fallback | 0.12 | fast | 19 | 14 | 9 | 10 | $324 | +4 (-195..+202) | +0.01 (-0.60..+0.62) | 0.96 | +8.7c (-12.6c..+30.1c) | 0.39 / 5% | $20.0 |
| quote_fallback | 0.12 | kworb | 20 | 16 | 9 | 5 | $403 | +107 (-201..+416) | +0.27 (-0.49..+1.03) | 0.49 | +11.7c (-6.0c..+29.5c) | 0.33 / 15% | $25.0 |
| exec_fallback | 0.03 | fast | 26 | 18 | 13 | 15 | $425 | +3 (-192..+198) | +0.01 (-0.45..+0.46) | 0.98 | +2.3c (-14.2c..+18.8c) | 0.48 / 8% | $18.9 |
| exec_fallback | 0.03 | kworb | 25 | 18 | 13 | 7 | $495 | +117 (-159..+392) | +0.24 (-0.31..+0.79) | 0.40 | +10.7c (-1.6c..+22.9c) | 0.41 / 12% | $25.0 |
| exec_fallback | 0.05 | fast | 24 | 16 | 12 | 13 | $406 | +17 (-177..+211) | +0.04 (-0.43..+0.52) | 0.86 | +3.6c (-13.2c..+20.5c) | 0.46 / 4% | $20.4 |
| exec_fallback | 0.05 | kworb | 23 | 18 | 12 | 6 | $470 | +105 (-174..+385) | +0.22 (-0.36..+0.81) | 0.44 | +10.3c (-3.8c..+24.4c) | 0.42 / 9% | $25.0 |
| exec_fallback | 0.08 | fast | 21 | 15 | 9 | 13 | $324 | +4 (-200..+207) | +0.01 (-0.62..+0.64) | 0.97 | +1.2c (-19.3c..+21.6c) | 0.42 / 5% | $16.0 |
| exec_fallback | 0.08 | kworb | 21 | 17 | 10 | 6 | $420 | +92 (-192..+376) | +0.22 (-0.44..+0.88) | 0.51 | +9.3c (-6.6c..+25.2c) | 0.38 / 10% | $25.0 |
| exec_fallback | 0.12 | fast | 21 | 15 | 9 | 12 | $329 | -1 (-201..+198) | -0.00 (-0.61..+0.60) | 0.99 | +4.1c (-16.9c..+25.0c) | 0.39 / 5% | $16.0 |
| exec_fallback | 0.12 | kworb | 21 | 17 | 10 | 6 | $418 | +94 (-193..+381) | +0.23 (-0.45..+0.90) | 0.50 | +9.3c (-6.6c..+25.2c) | 0.38 / 10% | $25.0 |

## 5. How much rests on single positions, markets and weeks (threshold 0.05, base timing)

`ex_top2_events` removes the two largest events by taker volume (convention 8.10); the other rows remove what drives THIS result (largest |P&L|). Last column: range of total P&L when any one week is left out.

| rule | feed | segment | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | dropped | leave-one-week-out P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all | 14 | 12 | 8 | 14 | $150 | +65 (-99..+229) | +0.43 (-0.46..+1.33) | 0.41 |  | +9..+86 |
| primary | fast | ex_top2_events | 13 | 11 | 7 | 13 | $149 | +62 (-104..+229) | +0.42 (-0.50..+1.34) | 0.43 | two largest events by taker volume | +6..+83 |
| primary | fast | ex_largest_position | 13 | 11 | 7 | 13 | $110 | +9 (-104..+121) | +0.08 (-0.91..+1.07) | 0.81 | market 1516231 dk5 pnl $+56 | -30..+30 |
| primary | fast | ex_largest_market | 13 | 11 | 7 | 13 | $110 | +9 (-104..+121) | +0.08 (-0.91..+1.07) | 0.81 | market 1516231 | -30..+30 |
| primary | fast | ex_largest_week | 13 | 11 | 7 | 13 | $110 | +9 (-104..+121) | +0.08 (-0.91..+1.07) | 0.81 | 2026-03-12 | -30..+30 |
| primary | fast | ex_2_most_influential_events | 12 | 11 | 6 | 12 | $85 | -13 (-90..+64) | -0.15 (-1.03..+0.73) | 0.81 | 250298,1082041 | -30..+8 |
| primary | fast | ex_2_most_influential_weeks | 11 | 10 | 5 | 11 | $65 | -30 (-94..+33) | -0.46 (-1.17..+0.24) | 0.43 | 2026-03-12,2026-10-01 | -36..-9 |
| primary | fast | ex_week_2026-10-08 | 13 | 11 | 8 | 13 | $150 | +65 (-102..+231) | +0.43 (-0.48..+1.34) | 0.41 | 2026-10-08 | +9..+86 |
| primary | fast | ex_holiday_2025 | 10 | 9 | 6 | 10 | $129 | +79 (no CI: <10 weeks) | +0.61 | 0.33 | weeks ending 2025-12-04..2026-01-01 | +23..+100 |
| primary | fast | pre_2026-04-10 | 9 | 8 | 5 | 9 | $98 | +27 (no CI: <10 weeks) | +0.28 | 0.77 |  | -29..+48 |
| primary | fast | post_2026-04-10 | 5 | 4 | 3 | 5 | $52 | +38 (no CI: <10 weeks) | +0.72 | 0.75 |  | -1..+40 |
| primary | fast | tape_fills_only | 14 | 12 | 8 | 14 | $150 | +65 (-99..+229) | +0.43 (-0.46..+1.33) | 0.41 |  | +9..+86 |
| primary | fast | repricing_after_decision | 5 | 5 | 3 | 5 | $34 | +23 (no CI: <10 weeks) | +0.68 | 0.50 | decisions followed by the day's largest repricing | +1..+25 |
| primary | fast | ex_repricing_after_decision | 9 | 8 | 5 | 9 | $117 | +42 (no CI: <10 weeks) | +0.36 | 0.62 |  | -14..+63 |
| primary | fast | rank=1 | 11 | 10 | 7 | 11 | $123 | +46 (-105..+197) | +0.37 (-0.73..+1.47) | 0.56 |  | -10..+66 |
| primary | fast | rank=2 | 3 | 3 | 1 | 3 | $28 | +19 (no CI: <10 weeks) | +0.69 | 1.00 |  | -3..+22 |
| primary | kworb | all | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 |  | -48..+1 |
| primary | kworb | ex_top2_events | 5 | 5 | 2 | 5 | $66 | -48 (no CI: <10 weeks) | -0.73 | 0.38 | two largest events by taker volume | -54..-10 |
| primary | kworb | ex_largest_position | 5 | 5 | 3 | 5 | $34 | +1 (no CI: <10 weeks) | +0.04 | 0.94 | market 920359 dk2 pnl $-38 | -10..+17 |
| primary | kworb | ex_largest_market | 5 | 5 | 3 | 5 | $34 | +1 (no CI: <10 weeks) | +0.04 | 0.94 | market 920359 | -10..+17 |
| primary | kworb | ex_largest_week | 5 | 5 | 3 | 5 | $34 | +1 (no CI: <10 weeks) | +0.04 | 0.94 | 2025-12-18 | -10..+17 |
| primary | kworb | ex_2_most_influential_events | 4 | 4 | 3 | 4 | $18 | +17 (no CI: <10 weeks) | +0.93 | 0.38 | 103466,98168 | +5..+17 |
| primary | kworb | ex_2_most_influential_weeks | 4 | 4 | 3 | 4 | $18 | +17 (no CI: <10 weeks) | +0.93 | 0.38 | 2025-12-18,2025-12-11 | +5..+17 |
| primary | kworb | ex_week_2026-10-08 | 5 | 5 | 3 | 5 | $71 | -36 (no CI: <10 weeks) | -0.51 | 0.62 | 2026-10-08 | -48..+2 |
| primary | kworb | ex_holiday_2025 | 3 | 3 | 2 | 3 | $12 | +5 (no CI: <10 weeks) | +0.43 | 0.75 | weeks ending 2025-12-04..2026-01-01 | -0..+6 |
| primary | kworb | pre_2026-04-10 | 5 | 5 | 3 | 5 | $71 | -36 (no CI: <10 weeks) | -0.51 | 0.62 |  | -48..+2 |
| primary | kworb | post_2026-04-10 | 1 | 1 | 0 | 1 | $0 | -0 (no CI: <10 weeks) | -1.01 |  |  |  |
| primary | kworb | tape_fills_only | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 |  | -48..+1 |
| primary | kworb | ex_repricing_after_decision | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 |  | -48..+1 |
| primary | kworb | rank=1 | 5 | 5 | 3 | 5 | $71 | -36 (no CI: <10 weeks) | -0.51 | 0.62 |  | -48..+2 |
| primary | kworb | rank=2 | 1 | 1 | 0 | 1 | $0 | -0 (no CI: <10 weeks) | -1.01 |  |  |  |
| exec | fast | all | 16 | 13 | 8 | 16 | $155 | +60 (-104..+223) | +0.38 (-0.49..+1.26) | 0.46 |  | +4..+80 |
| exec | fast | ex_top2_events | 15 | 12 | 7 | 15 | $154 | +57 (-109..+223) | +0.37 (-0.53..+1.27) | 0.49 | two largest events by taker volume | +1..+78 |
| exec | fast | ex_largest_position | 15 | 12 | 7 | 15 | $115 | +4 (-108..+115) | +0.03 (-0.92..+0.98) | 0.93 | market 1516231 dk5 pnl $+56 | -35..+24 |
| exec | fast | ex_largest_market | 15 | 12 | 7 | 15 | $115 | +4 (-108..+115) | +0.03 (-0.92..+0.98) | 0.93 | market 1516231 | -35..+24 |
| exec | fast | ex_largest_week | 15 | 12 | 7 | 15 | $115 | +4 (-108..+115) | +0.03 (-0.92..+0.98) | 0.93 | 2026-03-12 | -35..+24 |
| exec | fast | ex_2_most_influential_events | 14 | 12 | 6 | 14 | $90 | -18 (-94..+58) | -0.20 (-1.02..+0.62) | 0.64 | 250298,1082041 | -35..+3 |
| exec | fast | ex_2_most_influential_weeks | 13 | 11 | 5 | 13 | $70 | -35 (-98..+27) | -0.50 (-1.13..+0.12) | 0.31 | 2026-03-12,2026-10-01 | -41..-15 |
| exec | fast | ex_week_2026-10-08 | 14 | 12 | 8 | 14 | $150 | +65 (-100..+229) | +0.43 (-0.47..+1.33) | 0.41 | 2026-10-08 | +9..+85 |
| exec | fast | ex_holiday_2025 | 12 | 10 | 6 | 12 | $134 | +74 (-89..+236) | +0.55 (-0.34..+1.43) | 0.39 | weeks ending 2025-12-04..2026-01-01 | +18..+94 |
| exec | fast | pre_2026-04-10 | 9 | 8 | 5 | 9 | $98 | +27 (no CI: <10 weeks) | +0.28 | 0.77 |  | -29..+48 |
| exec | fast | post_2026-04-10 | 7 | 5 | 3 | 7 | $58 | +33 (no CI: <10 weeks) | +0.56 | 0.88 |  | -7..+38 |
| exec | fast | tape_fills_only | 16 | 13 | 8 | 16 | $155 | +60 (-104..+223) | +0.38 (-0.49..+1.26) | 0.46 |  | +4..+80 |
| exec | fast | repricing_after_decision | 7 | 6 | 3 | 7 | $39 | +18 (no CI: <10 weeks) | +0.45 | 0.75 | decisions followed by the day's largest repricing | -4..+23 |
| exec | fast | ex_repricing_after_decision | 9 | 8 | 5 | 9 | $117 | +42 (no CI: <10 weeks) | +0.36 | 0.62 |  | -14..+63 |
| exec | fast | rank=1 | 12 | 11 | 7 | 12 | $123 | +45 (-103..+194) | +0.37 (-0.71..+1.45) | 0.56 |  | -10..+66 |
| exec | fast | rank=2 | 4 | 3 | 1 | 4 | $32 | +14 (no CI: <10 weeks) | +0.43 | 1.00 |  | -8..+19 |
| exec | kworb | all | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 |  | -48..+1 |
| exec | kworb | ex_top2_events | 5 | 5 | 2 | 5 | $66 | -48 (no CI: <10 weeks) | -0.73 | 0.38 | two largest events by taker volume | -54..-10 |
| exec | kworb | ex_largest_position | 5 | 5 | 3 | 5 | $34 | +1 (no CI: <10 weeks) | +0.04 | 0.94 | market 920359 dk2 pnl $-38 | -10..+17 |
| exec | kworb | ex_largest_market | 5 | 5 | 3 | 5 | $34 | +1 (no CI: <10 weeks) | +0.04 | 0.94 | market 920359 | -10..+17 |
| exec | kworb | ex_largest_week | 5 | 5 | 3 | 5 | $34 | +1 (no CI: <10 weeks) | +0.04 | 0.94 | 2025-12-18 | -10..+17 |
| exec | kworb | ex_2_most_influential_events | 4 | 4 | 3 | 4 | $18 | +17 (no CI: <10 weeks) | +0.93 | 0.38 | 103466,98168 | +5..+17 |
| exec | kworb | ex_2_most_influential_weeks | 4 | 4 | 3 | 4 | $18 | +17 (no CI: <10 weeks) | +0.93 | 0.38 | 2025-12-18,2025-12-11 | +5..+17 |
| exec | kworb | ex_week_2026-10-08 | 5 | 5 | 3 | 5 | $71 | -36 (no CI: <10 weeks) | -0.51 | 0.62 | 2026-10-08 | -48..+2 |
| exec | kworb | ex_holiday_2025 | 3 | 3 | 2 | 3 | $12 | +5 (no CI: <10 weeks) | +0.43 | 0.75 | weeks ending 2025-12-04..2026-01-01 | -0..+6 |
| exec | kworb | pre_2026-04-10 | 5 | 5 | 3 | 5 | $71 | -36 (no CI: <10 weeks) | -0.51 | 0.62 |  | -48..+2 |
| exec | kworb | post_2026-04-10 | 1 | 1 | 0 | 1 | $0 | -0 (no CI: <10 weeks) | -1.01 |  |  |  |
| exec | kworb | tape_fills_only | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 |  | -48..+1 |
| exec | kworb | ex_repricing_after_decision | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 |  | -48..+1 |
| exec | kworb | rank=1 | 5 | 5 | 3 | 5 | $71 | -36 (no CI: <10 weeks) | -0.51 | 0.62 |  | -48..+2 |
| exec | kworb | rank=2 | 1 | 1 | 0 | 1 | $0 | -0 (no CI: <10 weeks) | -1.01 |  |  |  |
| quote_fallback | fast | all | 22 | 16 | 12 | 11 | $401 | +22 (-168..+213) | +0.06 (-0.41..+0.52) | 0.81 |  | -18..+47 |
| quote_fallback | fast | ex_top2_events | 21 | 15 | 11 | 10 | $400 | +20 (-172..+212) | +0.05 (-0.43..+0.52) | 0.82 | two largest events by taker volume | -20..+45 |
| quote_fallback | fast | ex_largest_position | 21 | 16 | 11 | 10 | $361 | -34 (-206..+138) | -0.09 (-0.58..+0.39) | 0.67 | market 1516231 dk5 pnl $+56 | -73..-9 |
| quote_fallback | fast | ex_largest_market | 21 | 16 | 11 | 10 | $361 | -34 (-206..+138) | -0.09 (-0.58..+0.39) | 0.67 | market 1516231 | -73..-9 |
| quote_fallback | fast | ex_largest_week | 20 | 15 | 11 | 10 | $345 | -18 (-188..+153) | -0.05 (-0.55..+0.45) | 0.83 | 2026-03-12 | -57..+7 |
| quote_fallback | fast | ex_2_most_influential_events | 18 | 14 | 10 | 9 | $302 | -46 (-204..+113) | -0.15 (-0.68..+0.38) | 0.54 | 250298,98168 | -85..-20 |
| quote_fallback | fast | ex_2_most_influential_weeks | 18 | 14 | 9 | 8 | $300 | -57 (-202..+88) | -0.19 (-0.67..+0.29) | 0.39 | 2026-03-12,2026-10-01 | -85..-32 |
| quote_fallback | fast | ex_week_2026-10-08 | 21 | 15 | 12 | 11 | $376 | +47 (-135..+229) | +0.13 (-0.34..+0.59) | 0.58 | 2026-10-08 | +7..+73 |
| quote_fallback | fast | ex_holiday_2025 | 17 | 13 | 9 | 8 | $331 | +14 (-165..+193) | +0.04 (-0.49..+0.58) | 0.86 | weeks ending 2025-12-04..2026-01-01 | -26..+39 |
| quote_fallback | fast | pre_2026-04-10 | 11 | 8 | 6 | 8 | $162 | +33 (no CI: <10 weeks) | +0.20 | 0.57 |  | -7..+55 |
| quote_fallback | fast | post_2026-04-10 | 11 | 8 | 6 | 3 | $238 | -11 (no CI: <10 weeks) | -0.05 | 0.88 |  | -50..+14 |
| quote_fallback | fast | tape_fills_only | 11 | 10 | 7 | 11 | $144 | +65 (-104..+234) | +0.45 (-0.51..+1.42) | 0.40 |  | +9..+86 |
| quote_fallback | fast | no_tape_fill_only | 11 | 10 | 5 | 0 | $257 | -43 (-217..+131) | -0.17 (-0.84..+0.51) | 0.59 |  | -88..-18 |
| quote_fallback | fast | repricing_after_decision | 4 | 4 | 3 | 3 | $54 | +29 (no CI: <10 weeks) | +0.54 | 0.38 | decisions followed by the day's largest repricing | +7..+31 |
| quote_fallback | fast | ex_repricing_after_decision | 18 | 14 | 9 | 8 | $347 | -7 (-182..+169) | -0.02 (-0.53..+0.49) | 0.94 |  | -47..+18 |
| quote_fallback | fast | rank=1 | 18 | 14 | 11 | 9 | $323 | +53 (-101..+207) | +0.16 (-0.29..+0.62) | 0.47 |  | +13..+76 |
| quote_fallback | fast | rank=2 | 4 | 4 | 1 | 2 | $77 | -31 (no CI: <10 weeks) | -0.40 | 0.38 |  | -53..-6 |
| quote_fallback | kworb | all | 23 | 18 | 12 | 6 | $470 | +105 (-174..+385) | +0.22 (-0.36..+0.81) | 0.45 |  | +17..+131 |
| quote_fallback | kworb | ex_top2_events | 22 | 17 | 11 | 5 | $464 | +94 (-188..+375) | +0.20 (-0.39..+0.80) | 0.51 | two largest events by taker volume | +6..+119 |
| quote_fallback | kworb | ex_largest_position | 22 | 18 | 11 | 6 | $445 | +2 (-213..+216) | +0.00 (-0.48..+0.49) | 0.99 | market 836978 dk1 pnl $+103 | -64..+27 |
| quote_fallback | kworb | ex_largest_market | 22 | 18 | 11 | 6 | $445 | +2 (-213..+216) | +0.00 (-0.48..+0.49) | 0.99 | market 836978 | -64..+27 |
| quote_fallback | kworb | ex_largest_week | 21 | 17 | 11 | 5 | $429 | +17 (-195..+230) | +0.04 (-0.46..+0.54) | 0.87 | 2025-12-11 | -48..+43 |
| quote_fallback | kworb | ex_2_most_influential_events | 20 | 16 | 10 | 5 | $404 | -48 (-205..+108) | -0.12 (-0.51..+0.27) | 0.51 | 98168,637598 | -78..-23 |
| quote_fallback | kworb | ex_2_most_influential_weeks | 20 | 16 | 10 | 5 | $404 | -48 (-205..+108) | -0.12 (-0.51..+0.27) | 0.51 | 2025-12-11,2026-07-02 | -78..-23 |
| quote_fallback | kworb | ex_week_2026-10-08 | 21 | 17 | 12 | 5 | $444 | +131 (-142..+403) | +0.29 (-0.31..+0.90) | 0.33 | 2026-10-08 | +43..+156 |
| quote_fallback | kworb | ex_holiday_2025 | 18 | 15 | 9 | 3 | $360 | -9 (-222..+203) | -0.03 (-0.61..+0.56) | 0.92 | weeks ending 2025-12-04..2026-01-01 | -75..+16 |
| quote_fallback | kworb | pre_2026-04-10 | 10 | 7 | 6 | 5 | $187 | +104 (no CI: <10 weeks) | +0.56 | 0.33 |  | +16..+129 |
| quote_fallback | kworb | post_2026-04-10 | 13 | 11 | 6 | 1 | $282 | +1 (-213..+215) | +0.00 (-0.75..+0.76) | 1.00 |  | -65..+27 |
| quote_fallback | kworb | tape_fills_only | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 |  | -48..+1 |
| quote_fallback | kworb | no_tape_fill_only | 17 | 15 | 9 | 0 | $398 | +142 (-182..+465) | +0.36 (-0.46..+1.17) | 0.38 |  | +38..+167 |
| quote_fallback | kworb | ex_repricing_after_decision | 23 | 18 | 12 | 6 | $470 | +105 (-174..+385) | +0.22 (-0.36..+0.81) | 0.45 |  | +17..+131 |
| quote_fallback | kworb | rank=1 | 19 | 15 | 11 | 5 | $394 | +126 (-136..+389) | +0.32 (-0.33..+0.97) | 0.35 |  | +39..+152 |
| quote_fallback | kworb | rank=2 | 4 | 3 | 1 | 1 | $75 | -21 (no CI: <10 weeks) | -0.28 | 1.00 |  | -51..+4 |
| exec_fallback | fast | all | 24 | 16 | 12 | 13 | $406 | +17 (-177..+211) | +0.04 (-0.43..+0.52) | 0.86 |  | -23..+47 |
| exec_fallback | fast | ex_top2_events | 23 | 15 | 11 | 12 | $405 | +14 (-181..+210) | +0.04 (-0.44..+0.52) | 0.87 | two largest events by taker volume | -26..+45 |
| exec_fallback | fast | ex_largest_position | 23 | 16 | 11 | 12 | $366 | -39 (-215..+136) | -0.11 (-0.59..+0.38) | 0.64 | market 1516231 dk5 pnl $+56 | -78..-9 |
| exec_fallback | fast | ex_largest_market | 23 | 16 | 11 | 12 | $366 | -39 (-215..+136) | -0.11 (-0.59..+0.38) | 0.63 | market 1516231 | -78..-9 |
| exec_fallback | fast | ex_largest_week | 22 | 15 | 11 | 12 | $350 | -23 (-197..+151) | -0.07 (-0.57..+0.44) | 0.78 | 2026-03-12 | -62..+7 |
| exec_fallback | fast | ex_2_most_influential_events | 20 | 14 | 11 | 11 | $320 | +7 (-156..+170) | +0.02 (-0.49..+0.53) | 0.93 | 250298,1121443 | -32..+32 |
| exec_fallback | fast | ex_2_most_influential_weeks | 20 | 14 | 9 | 10 | $305 | -62 (-211..+86) | -0.20 (-0.69..+0.28) | 0.37 | 2026-03-12,2026-10-01 | -90..-32 |
| exec_fallback | fast | ex_week_2026-10-08 | 22 | 15 | 12 | 12 | $376 | +47 (-135..+229) | +0.13 (-0.34..+0.59) | 0.59 | 2026-10-08 | +7..+72 |
| exec_fallback | fast | ex_holiday_2025 | 19 | 13 | 9 | 10 | $336 | +9 (-174..+192) | +0.03 (-0.51..+0.57) | 0.91 | weeks ending 2025-12-04..2026-01-01 | -31..+39 |
| exec_fallback | fast | pre_2026-04-10 | 11 | 8 | 6 | 8 | $162 | +33 (no CI: <10 weeks) | +0.20 | 0.57 |  | -7..+55 |
| exec_fallback | fast | post_2026-04-10 | 13 | 8 | 6 | 5 | $244 | -16 (no CI: <10 weeks) | -0.07 | 0.83 |  | -55..+14 |
| exec_fallback | fast | tape_fills_only | 13 | 12 | 7 | 13 | $149 | +60 (-106..+225) | +0.40 (-0.52..+1.32) | 0.46 |  | +4..+81 |
| exec_fallback | fast | no_tape_fill_only | 11 | 10 | 5 | 0 | $257 | -43 (-217..+131) | -0.17 (-0.84..+0.51) | 0.59 |  | -88..-18 |
| exec_fallback | fast | repricing_after_decision | 6 | 6 | 3 | 5 | $59 | +24 (no CI: <10 weeks) | +0.40 | 0.50 | decisions followed by the day's largest repricing | +2..+29 |
| exec_fallback | fast | ex_repricing_after_decision | 18 | 14 | 9 | 8 | $347 | -7 (-182..+169) | -0.02 (-0.53..+0.49) | 0.94 |  | -47..+18 |
| exec_fallback | fast | rank=1 | 19 | 14 | 11 | 10 | $323 | +53 (-101..+207) | +0.16 (-0.29..+0.62) | 0.47 |  | +13..+75 |
| exec_fallback | fast | rank=2 | 5 | 4 | 1 | 3 | $82 | -36 (no CI: <10 weeks) | -0.44 | 0.38 |  | -58..-6 |
| exec_fallback | kworb | all | 23 | 18 | 12 | 6 | $470 | +105 (-174..+385) | +0.22 (-0.36..+0.81) | 0.44 |  | +17..+131 |
| exec_fallback | kworb | ex_top2_events | 22 | 17 | 11 | 5 | $464 | +94 (-188..+375) | +0.20 (-0.39..+0.80) | 0.51 | two largest events by taker volume | +6..+119 |
| exec_fallback | kworb | ex_largest_position | 22 | 18 | 11 | 6 | $445 | +2 (-213..+216) | +0.00 (-0.48..+0.49) | 0.99 | market 836978 dk1 pnl $+103 | -64..+27 |
| exec_fallback | kworb | ex_largest_market | 22 | 18 | 11 | 6 | $445 | +2 (-213..+216) | +0.00 (-0.48..+0.49) | 0.99 | market 836978 | -64..+27 |
| exec_fallback | kworb | ex_largest_week | 21 | 17 | 11 | 5 | $429 | +17 (-195..+230) | +0.04 (-0.46..+0.54) | 0.87 | 2025-12-11 | -48..+43 |
| exec_fallback | kworb | ex_2_most_influential_events | 20 | 16 | 10 | 5 | $404 | -48 (-205..+108) | -0.12 (-0.51..+0.27) | 0.51 | 98168,637598 | -78..-23 |
| exec_fallback | kworb | ex_2_most_influential_weeks | 20 | 16 | 10 | 5 | $404 | -48 (-205..+108) | -0.12 (-0.51..+0.27) | 0.51 | 2025-12-11,2026-07-02 | -78..-23 |
| exec_fallback | kworb | ex_week_2026-10-08 | 21 | 17 | 12 | 5 | $444 | +131 (-142..+403) | +0.29 (-0.31..+0.90) | 0.35 | 2026-10-08 | +43..+156 |
| exec_fallback | kworb | ex_holiday_2025 | 18 | 15 | 9 | 3 | $360 | -9 (-222..+203) | -0.03 (-0.61..+0.56) | 0.93 | weeks ending 2025-12-04..2026-01-01 | -75..+16 |
| exec_fallback | kworb | pre_2026-04-10 | 10 | 7 | 6 | 5 | $187 | +104 (no CI: <10 weeks) | +0.56 | 0.33 |  | +16..+129 |
| exec_fallback | kworb | post_2026-04-10 | 13 | 11 | 6 | 1 | $282 | +1 (-213..+215) | +0.00 (-0.75..+0.76) | 1.00 |  | -65..+27 |
| exec_fallback | kworb | tape_fills_only | 6 | 6 | 3 | 6 | $72 | -37 (no CI: <10 weeks) | -0.51 | 0.56 |  | -48..+1 |
| exec_fallback | kworb | no_tape_fill_only | 17 | 15 | 9 | 0 | $398 | +142 (-182..+465) | +0.36 (-0.46..+1.17) | 0.39 |  | +38..+167 |
| exec_fallback | kworb | ex_repricing_after_decision | 23 | 18 | 12 | 6 | $470 | +105 (-174..+385) | +0.22 (-0.36..+0.81) | 0.46 |  | +17..+131 |
| exec_fallback | kworb | rank=1 | 19 | 15 | 11 | 5 | $394 | +126 (-136..+389) | +0.32 (-0.33..+0.97) | 0.35 |  | +39..+152 |
| exec_fallback | kworb | rank=2 | 4 | 3 | 1 | 1 | $75 | -21 (no CI: <10 weeks) | -0.28 | 1.00 |  | -51..+4 |

By days_known of entry (threshold 0.05; trades / wins / stake / P&L $; no intervals, every cell has few weeks):

| rule | feed | dk=0 | dk=1 | dk=2 | dk=3 | dk=4 | dk=5 | dk=6 |
|---|---|---|---|---|---|---|---|---|
| primary | fast | 1 / 1 / $11 / +6 | 3 / 3 / $5 / +7 | - | 5 / 3 / $54 / +36 | 3 / 0 / $40 / -40 | 1 / 1 / $40 / +56 | 1 / 0 / $0 / -0 |
| primary | kworb | 1 / 1 / $11 / +6 | 2 / 2 / $6 / +12 | 1 / 0 / $38 / -38 | - | 1 / 0 / $16 / -16 | - | 1 / 0 / $0 / -0 |
| exec | fast | 1 / 1 / $11 / +6 | 4 / 3 / $5 / +7 | - | 5 / 3 / $54 / +36 | 3 / 0 / $40 / -40 | 1 / 1 / $40 / +56 | 2 / 0 / $5 / -5 |
| exec | kworb | 1 / 1 / $11 / +6 | 2 / 2 / $6 / +12 | 1 / 0 / $38 / -38 | - | 1 / 0 / $16 / -16 | - | 1 / 0 / $0 / -0 |
| quote_fallback | fast | 3 / 1 / $52 / -36 | 4 / 4 / $30 / +53 | 4 / 2 / $100 / -20 | 6 / 3 / $113 / +3 | 4 / 1 / $65 / -34 | 1 / 1 / $40 / +56 | - |
| quote_fallback | kworb | 3 / 1 / $52 / -36 | 6 / 4 / $106 / +118 | 6 / 4 / $163 / -24 | 3 / 0 / $57 / -57 | 2 / 1 / $41 / +50 | 2 / 2 / $50 / +54 | 1 / 0 / $0 / -0 |
| exec_fallback | fast | 3 / 1 / $52 / -36 | 5 / 4 / $30 / +52 | 4 / 2 / $100 / -20 | 6 / 3 / $113 / +3 | 4 / 1 / $65 / -34 | 1 / 1 / $40 / +56 | 1 / 0 / $5 / -5 |
| exec_fallback | kworb | 3 / 1 / $52 / -36 | 6 / 4 / $106 / +118 | 6 / 4 / $163 / -24 | 3 / 0 / $57 / -57 | 2 / 1 / $41 / +50 | 2 / 2 / $50 / +54 | 1 / 0 / $0 / -0 |

## 6. Largest positions (threshold 0.05, base timing)

**Rule `primary`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 250298 | 2026-03-12 | 1 | American Girls - Harry Styles | 5 | 0.850 | 0.355 | 0.417 | tape | 9 | 14 | 40.1 | +56.0 |  |
| fast | 1082041 | 2026-10-01 | 2 | BbY WOW - KAROL G, Judeline, rus | 3 | 0.700 | 0.480 | 0.534 | tape | 1 | 5 | 25.0 | +21.7 | yes |
| fast | 1082039 | 2026-10-01 | 1 | Patient Zero - Taylor Swift | 3 | 0.850 | 0.533 | 0.534 | tape | 1 | 3 | 20.0 | +17.4 |  |
| kworb | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 1 | 0.850 | 0.315 | 0.330 | tape | 1 | 47 | 5.7 | +11.5 |  |
| fast | 153446 | 2026-01-15 | 1 | End of Beginning - Djo | 0 | 0.850 | 0.655 | 0.671 | tape | 3 | 28 | 11.3 | +5.5 |  |
| kworb | 153446 | 2026-01-15 | 1 | End of Beginning - Djo | 0 | 0.850 | 0.655 | 0.671 | tape | 3 | 28 | 11.3 | +5.5 |  |
| fast | 103466 | 2025-12-18 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.850 | 0.245 | 0.257 | tape | 2 | 9 | 1.0 | +2.8 |  |
| fast | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 1 | 0.850 | 0.255 | 0.309 | tape | 2 | 15 | 1.1 | +2.4 | yes |
| fast | 139458 | 2026-01-08 | 1 | End of Beginning - Djo | 1 | 0.850 | 0.565 | 0.570 | tape | 3 | 7 | 2.6 | +2.0 |  |
| fast | 1289315 | 2026-11-05 | 1 | Housewife - Tate McRae | 3 | 0.850 | 0.645 | 0.790 | tape | 1 | 23 | 4.9 | +1.3 | yes |

**Rule `primary`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kworb | 103466 | 2025-12-18 | 1 | All I Want For Christmas Is You  | 2 | 0.850 | 0.550 | 0.589 | tape | 3 | 38 | 37.8 | -37.8 |  |
| fast | 263701 | 2026-03-19 | 1 | Stateside + Zara Larsson - PinkP | 4 | 0.850 | 0.380 | 0.574 | tape | 2 | 24 | 20.7 | -20.7 |  |
| fast | 98168 | 2025-12-11 | 1 | All I Want For Christmas Is You  | 4 | 0.850 | 0.740 | 0.750 | tape | 4 | 32 | 17.7 | -17.7 |  |
| kworb | 98168 | 2025-12-11 | 1 | All I Want For Christmas Is You  | 4 | 0.850 | 0.715 | 0.719 | tape | 3 | 24 | 15.6 | -15.6 |  |
| fast | 887100 | 2026-08-27 | 2 | Earrings - Malcolm Todd | 3 | 0.700 | 0.375 | 0.098 | tape | 2 | 15 | 2.5 | -2.5 | yes |
| fast | 235086 | 2026-03-05 | 1 | DtMF - Bad Bunny | 4 | 0.850 | 0.705 | 0.350 | tape | 1 | 24 | 1.8 | -1.8 |  |
| fast | 103466 | 2025-12-18 | 1 | All I Want For Christmas Is You  | 3 | 0.850 | 0.525 | 0.580 | tape | 1 | 46 | 1.4 | -1.4 |  |
| kworb | 1121443 | 2026-10-08 | 2 | Patient Zero - Taylor Swift | 6 | 0.700 | 0.019 | 0.026 | tape | 2 | 24 | 0.5 | -0.5 |  |
| fast | 1121443 | 2026-10-08 | 2 | BbY WOW - KAROL G, Judeline, rus | 6 | 0.068 | 0.001 | 0.001 | tape | 1 | 37 | 0.1 | -0.1 | yes |

**Rule `exec_fallback`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kworb | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.850 | 0.130 | 0.195 | no_tape_fill | 0 |  | 25.0 | +103.2 |  |
| kworb | 637598 | 2026-07-02 | 1 | Billie Jean - Michael Jackson | 4 | 0.850 | 0.210 | 0.275 | no_tape_fill | 0 |  | 25.0 | +65.7 |  |
| fast | 250298 | 2026-03-12 | 1 | American Girls - Harry Styles | 5 | 0.850 | 0.355 | 0.417 | tape | 9 | 14 | 40.1 | +56.0 |  |
| kworb | 103466 | 2025-12-18 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.850 | 0.255 | 0.320 | no_tape_fill | 0 |  | 25.0 | +53.1 |  |
| fast | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 1 | 0.850 | 0.290 | 0.355 | no_tape_fill | 0 |  | 25.0 | +45.4 |  |
| kworb | 816056 | 2026-08-13 | 2 | hate that i made you love me - A | 5 | 0.700 | 0.385 | 0.457 | no_tape_fill | 0 |  | 25.0 | +29.5 |  |
| kworb | 250298 | 2026-03-12 | 1 | American Girls - Harry Styles | 5 | 0.850 | 0.459 | 0.504 | no_tape_fill | 0 |  | 25.0 | +24.7 |  |
| fast | 1289315 | 2026-11-05 | 1 | Housewife - Tate McRae | 2 | 0.850 | 0.435 | 0.507 | no_tape_fill | 0 |  | 25.0 | +24.2 |  |
| fast | 1082041 | 2026-10-01 | 2 | BbY WOW - KAROL G, Judeline, rus | 3 | 0.700 | 0.480 | 0.534 | tape | 1 | 5 | 25.0 | +21.7 | yes |
| fast | 1082039 | 2026-10-01 | 1 | Patient Zero - Taylor Swift | 3 | 0.850 | 0.533 | 0.534 | tape | 1 | 3 | 20.0 | +17.4 |  |

**Rule `exec_fallback`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kworb | 103466 | 2025-12-18 | 1 | All I Want For Christmas Is You  | 2 | 0.850 | 0.550 | 0.589 | tape | 3 | 38 | 37.8 | -37.8 |  |
| fast | 1121443 | 2026-10-08 | 2 | BbY WOW - KAROL G, Judeline, rus | 0 | 0.700 | 0.100 | 0.165 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1121443 | 2026-10-08 | 2 | BbY WOW - KAROL G, Judeline, rus | 0 | 0.700 | 0.100 | 0.165 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1045128 | 2026-09-24 | 2 | Ain't in LA - ADELA | 2 | 0.700 | 0.125 | 0.190 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 887096 | 2026-08-27 | 1 | Dai Dai - Shakira, Burna Boy | 3 | 0.850 | 0.199 | 0.264 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| fast | 1045128 | 2026-09-24 | 2 | Ain't in LA - ADELA | 2 | 0.700 | 0.205 | 0.270 | no_tape_fill | 0 |  | 25.0 | -25.2 |  |
| kworb | 1325775 | 2026-11-12 | 1 | Housewife - Tate McRae | 1 | 0.850 | 0.505 | 0.577 | no_tape_fill | 0 |  | 25.0 | -25.1 |  |
| fast | 887096 | 2026-08-27 | 1 | Dai Dai - Shakira, Burna Boy | 3 | 0.850 | 0.610 | 0.682 | no_tape_fill | 0 |  | 25.0 | -25.1 |  |
| kworb | 235086 | 2026-03-05 | 1 | DtMF - Bad Bunny | 1 | 0.850 | 0.350 | 0.395 | no_tape_fill | 0 |  | 25.0 | -25.0 |  |
| fast | 103466 | 2025-12-18 | 1 | All I Want For Christmas Is You  | 2 | 0.850 | 0.635 | 0.680 | no_tape_fill | 0 |  | 25.0 | -25.0 |  |

## 7. Stream cells that are not point-in-time masked

`approx_policy="mask"` now removes: in-week `derived_approx` cells; `derived_approx` cells of earlier weeks until their interpolation window (week end + 14 days) is knowable; and replaces the one restated cell (2025-12-24 Last Christmas) by the value kworb printed.

| cells | feed | log loss model | diff vs mid (95% CI) | primary rule | quote_fallback rule |
|---|---|---|---|---|---|
| keep | fast | 0.1011 | +0.0453 (+0.0236..+0.0670) | 14 trades, $+65 on $150 | 22 trades, $+22 on $401 |
| keep | kworb | 0.1057 | +0.0535 (+0.0317..+0.0754) | 6 trades, $-37 on $72 | 23 trades, $+105 on $470 |
| keep | both | 0.1035 | +0.0496 (+0.0285..+0.0707) |  |  |
| mask | fast | 0.1110 | +0.0553 (+0.0285..+0.0821) | 14 trades, $+65 on $150 | 22 trades, $+22 on $401 |
| mask | kworb | 0.1147 | +0.0626 (+0.0366..+0.0885) | 6 trades, $-37 on $72 | 23 trades, $+105 on $470 |
| mask | both | 0.1129 | +0.0591 (+0.0333..+0.0849) |  |  |

Predictions that move by more than 0.01 when masked: 16 of 7311 (2 events); largest change 0.837.

## 9. Calibration (coherent rows, model bins)

A market appears on up to 7 decision days: `markets` is the number of distinct markets, and the test uses one observation per market (binomial p of the number of winning markets against the mean probability).

| feed | bin | rows | weeks | events | markets | mean p | row win rate | winning markets | binomial p |
|---|---|---|---|---|---|---|---|---|---|
| fast | [0.0, 0.02) | 1476 | 38 | 38 | 349 | 0.013 | 0.009 | 8/349 | 0.15 |
| fast | [0.02, 0.05) | 599 | 17 | 22 | 143 | 0.031 | 0.012 | 5/143 | 0.81 |
| fast | [0.05, 0.1) | 74 | 6 | 6 | 39 | 0.060 | 0.095 | 3/39 | 0.51 |
| fast | [0.1, 0.2) | 5 | 1 | 1 | 5 | 0.100 | 0.200 | 1/5 | 0.41 |
| fast | [0.7, 0.8) | 54 | 15 | 15 | 20 | 0.700 | 0.833 | 14/20 | 1.00 |
| fast | [0.8, 0.9) | 222 | 48 | 48 | 59 | 0.850 | 0.901 | 46/59 | 0.14 |
| kworb | [0.0, 0.02) | 1626 | 38 | 38 | 350 | 0.014 | 0.010 | 9/350 | 0.0571 |
| kworb | [0.02, 0.05) | 622 | 17 | 22 | 142 | 0.031 | 0.010 | 4/142 | 1.00 |
| kworb | [0.05, 0.1) | 111 | 6 | 6 | 44 | 0.057 | 0.081 | 3/44 | 0.73 |
| kworb | [0.1, 0.2) | 5 | 1 | 1 | 5 | 0.100 | 0.200 | 1/5 | 0.41 |
| kworb | [0.7, 0.8) | 63 | 15 | 15 | 20 | 0.700 | 0.825 | 14/20 | 1.00 |
| kworb | [0.8, 0.9) | 241 | 48 | 48 | 61 | 0.850 | 0.888 | 46/61 | 0.0466 |

## 10. Comparisons counted

- 29 `evaluate()` calls in this suite (fixed list in `backtest/report.py`): family A: 16, family B: 2, family C: 9, family D: 2.
- Intervals produced by these calls: 7682 (every one is in the csv tables; the tables above show a subset).
- Rows in `backtest/out/comparisons_log.csv`: 298 before this suite, 356 after (two rows per call, one per feed; the first 68 rows are the version-1 runs made before the review).
- Primary cells were declared before the version-2 runs (`backtest/evaluate.py`, `PRIMARY_RULE`): pooled coherent log-loss difference with both feeds as one weekly cluster; P&L per dollar on the kworb feed at threshold 0.05, quote trigger, tape fills only. Everything else is secondary.

## Files

`results/prob_metrics_all.csv`, `results/trade_summary_all.csv`, `results/trades_all.csv`, `results/later_mid.csv`, `results/calibration.csv`, `results/evaluate_calls.csv`, `preds.parquet` (base timing), `preds_variants/` (other timings, masked cells, nested variants).
