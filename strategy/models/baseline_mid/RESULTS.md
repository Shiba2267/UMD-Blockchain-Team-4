# baseline_mid - results on the TRAINING events (harness version 2, after the review)

Generated 2026-12-08 01:52 UTC by `python -m backtest.report baseline_mid`. 7311 grid rows, 64 events, 48 tracking weeks, both feeds. Holdout events (title date after 2026-11-13) were not predicted, scored or looked at. The version-1 results (before the review) are in `strategy/review/before/`; what changed and why is in `strategy/review/RESOLUTION.md`.

Reading rules for every table: intervals are week-cluster t intervals and are printed only for cells with at least 10 tracking weeks; p = two-sided sign-flip test over weeks; Holm = adjusted over all secondary cells of the same evaluate() call. The fast feed is an UPPER BOUND: its 14:15 UTC release time has never been observed. Dollar P&L per dollar staked leads; per-share numbers weight a $2 position like a $100 one. The per-dollar interval is a linearised ratio interval: when one week holds most of the stake it is too narrow, so read it together with the interval of total P&L and the leave-out rows of section 5.

## 1. Verdict and pre-declared primary cells

- **Forecast (primary):** log loss on coherent rows, both feeds pooled and clustered by week: model 0.0539, mid 0.0539, difference +0.0000 (+0.0000..+0.0000) over 48 weeks, sign-flip p ; the model is not distinguishable from the market mid. Leave-one-week-out range +0.0000..+0.0000; the model was better in 0 of 48 weeks.
- Without its two most influential weeks (2025-11-20,2025-12-04): +0.0000 (+0.0000..+0.0000).
- **Trading (primary: kworb feed, threshold 0.05, quote trigger, tape fills only, 25% participation, $100 stake):** no trade.
- **All 18 pooled trading cells of the base timing** (4 thresholds x 4 rules x 2 feeds, cells with trades): 0 have at least 10 weeks and an interval, 0 of those exclude zero. Smallest sign-flip p: 0.0469 (fast, exec, threshold 0.03), Holm-adjusted over these 18 cells 0.75. Total stake per configuration $7 to $125 over the whole training year.
- **Conclusion: no evidence of a tradable edge.** Neither pre-declared primary cell is distinguishable from zero and no secondary trading cell survives the Holm adjustment. Positive fast-feed cells need the unobserved 14:15 UTC release and shrink when the decision is delayed; the stake that the tape would actually have filled is a few hundred dollars over the whole year. Sections 3-6 show how each dollar number depends on the decision time and on single positions.

## 2. Probability metrics, model vs market mid on identical rows (base timing)

Difference = model - mid; negative = model better.

| feed | rows | segment | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p | weeks model better | leave-one-week-out range | Brier diff (95% CI) | dropped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | coherent | all | 2430 | 48 | 0.0557 | 0.0557 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| fast | coherent | ex_top2_events | 2320 | 46 | 0.0531 | 0.0531 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | two largest events by taker volume |
| fast | coherent | pre_2026-04-10 | 967 | 20 | 0.0574 | 0.0574 | +0.0000 (+0.0000..+0.0000) |  |  | 0/20 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| fast | coherent | post_2026-04-10 | 1463 | 28 | 0.0546 | 0.0546 | +0.0000 (+0.0000..+0.0000) |  |  | 0/28 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| fast | coherent | ex_2_most_influential_weeks | 2366 | 46 | 0.0567 | 0.0567 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2025-11-20,2025-12-04 |
| fast | coherent | ex_week_2026-10-08 | 2370 | 47 | 0.0420 | 0.0420 | +0.0000 (+0.0000..+0.0000) |  |  | 0/47 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2026-10-08 |
| fast | coherent | ex_holiday_2025 | 2152 | 43 | 0.0473 | 0.0473 | +0.0000 (+0.0000..+0.0000) |  |  | 0/43 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | weeks ending 2025-12-04..2026-01-01 |
| fast | coherent | repricing_after_decision | 232 | 17 | 0.1558 | 0.1558 | +0.0000 (+0.0000..+0.0000) |  |  | 0/17 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | coherent | ex_repricing_after_decision | 2198 | 48 | 0.0452 | 0.0452 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | those decisions removed |
| fast | all_priced | all | 3623 | 48 | 0.1188 | 0.1188 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| fast | all_priced | ex_top2_events | 3483 | 46 | 0.1185 | 0.1185 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | two largest events by taker volume |
| fast | all_priced | pre_2026-04-10 | 1315 | 20 | 0.0736 | 0.0736 | +0.0000 (+0.0000..+0.0000) |  |  | 0/20 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| fast | all_priced | post_2026-04-10 | 2308 | 28 | 0.1445 | 0.1445 | +0.0000 (+0.0000..+0.0000) |  |  | 0/28 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| fast | all_priced | ex_2_most_influential_weeks | 3532 | 46 | 0.1211 | 0.1211 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2025-11-20,2025-12-04 |
| fast | all_priced | ex_week_2026-10-08 | 3553 | 47 | 0.1087 | 0.1087 | +0.0000 (+0.0000..+0.0000) |  |  | 0/47 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2026-10-08 |
| fast | all_priced | ex_holiday_2025 | 3294 | 43 | 0.1168 | 0.1168 | +0.0000 (+0.0000..+0.0000) |  |  | 0/43 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | weeks ending 2025-12-04..2026-01-01 |
| fast | all_priced | repricing_after_decision | 642 | 29 | 0.2366 | 0.2366 | +0.0000 (+0.0000..+0.0000) |  |  | 0/29 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | all_priced | ex_repricing_after_decision | 2981 | 48 | 0.0934 | 0.0934 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | those decisions removed |
| kworb | coherent | all | 2668 | 48 | 0.0521 | 0.0521 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| kworb | coherent | ex_top2_events | 2558 | 46 | 0.0499 | 0.0499 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | two largest events by taker volume |
| kworb | coherent | pre_2026-04-10 | 1028 | 20 | 0.0549 | 0.0549 | +0.0000 (+0.0000..+0.0000) |  |  | 0/20 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| kworb | coherent | post_2026-04-10 | 1640 | 28 | 0.0504 | 0.0504 | +0.0000 (+0.0000..+0.0000) |  |  | 0/28 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| kworb | coherent | ex_2_most_influential_weeks | 2604 | 46 | 0.0530 | 0.0530 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2025-11-20,2025-12-04 |
| kworb | coherent | ex_week_2026-10-08 | 2598 | 47 | 0.0382 | 0.0382 | +0.0000 (+0.0000..+0.0000) |  |  | 0/47 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2026-10-08 |
| kworb | coherent | ex_holiday_2025 | 2390 | 43 | 0.0453 | 0.0453 | +0.0000 (+0.0000..+0.0000) |  |  | 0/43 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | weeks ending 2025-12-04..2026-01-01 |
| kworb | coherent | repricing_after_decision | 55 | 6 | 0.0322 | 0.0322 | +0.0000 (no CI: <10 weeks) |  |  | 0/6 | +0.0000..+0.0000 | +0.0000 | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | coherent | ex_repricing_after_decision | 2613 | 48 | 0.0526 | 0.0526 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | those decisions removed |
| kworb | all_priced | all | 3688 | 48 | 0.1005 | 0.1005 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| kworb | all_priced | ex_top2_events | 3548 | 46 | 0.1001 | 0.1001 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | two largest events by taker volume |
| kworb | all_priced | pre_2026-04-10 | 1326 | 20 | 0.0676 | 0.0676 | +0.0000 (+0.0000..+0.0000) |  |  | 0/20 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| kworb | all_priced | post_2026-04-10 | 2362 | 28 | 0.1190 | 0.1190 | +0.0000 (+0.0000..+0.0000) |  |  | 0/28 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| kworb | all_priced | ex_2_most_influential_weeks | 3597 | 46 | 0.1024 | 0.1024 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2025-11-20,2025-12-04 |
| kworb | all_priced | ex_week_2026-10-08 | 3618 | 47 | 0.0914 | 0.0914 | +0.0000 (+0.0000..+0.0000) |  |  | 0/47 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2026-10-08 |
| kworb | all_priced | ex_holiday_2025 | 3359 | 43 | 0.0976 | 0.0976 | +0.0000 (+0.0000..+0.0000) |  |  | 0/43 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | weeks ending 2025-12-04..2026-01-01 |
| kworb | all_priced | repricing_after_decision | 191 | 14 | 0.2144 | 0.2144 | +0.0000 (+0.0000..+0.0000) |  |  | 0/14 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | all_priced | ex_repricing_after_decision | 3497 | 48 | 0.0943 | 0.0943 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | those decisions removed |
| both | coherent | all | 5098 | 48 | 0.0539 | 0.0539 | +0.0000 (+0.0000..+0.0000) |  | primary | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| both | coherent | ex_top2_events | 4878 | 46 | 0.0514 | 0.0514 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | two largest events by taker volume |
| both | coherent | pre_2026-04-10 | 1995 | 20 | 0.0561 | 0.0561 | +0.0000 (+0.0000..+0.0000) |  |  | 0/20 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| both | coherent | post_2026-04-10 | 3103 | 28 | 0.0524 | 0.0524 | +0.0000 (+0.0000..+0.0000) |  |  | 0/28 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| both | coherent | ex_2_most_influential_weeks | 4970 | 46 | 0.0548 | 0.0548 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2025-11-20,2025-12-04 |
| both | coherent | ex_week_2026-10-08 | 4968 | 47 | 0.0400 | 0.0400 | +0.0000 (+0.0000..+0.0000) |  |  | 0/47 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2026-10-08 |
| both | coherent | ex_holiday_2025 | 4542 | 43 | 0.0463 | 0.0463 | +0.0000 (+0.0000..+0.0000) |  |  | 0/43 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | weeks ending 2025-12-04..2026-01-01 |
| both | coherent | repricing_after_decision | 287 | 17 | 0.1321 | 0.1321 | +0.0000 (+0.0000..+0.0000) |  |  | 0/17 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | coherent | ex_repricing_after_decision | 4811 | 48 | 0.0492 | 0.0492 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | those decisions removed |
| both | all_priced | all | 7311 | 48 | 0.1096 | 0.1096 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| both | all_priced | ex_top2_events | 7031 | 46 | 0.1093 | 0.1093 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | two largest events by taker volume |
| both | all_priced | pre_2026-04-10 | 2641 | 20 | 0.0706 | 0.0706 | +0.0000 (+0.0000..+0.0000) |  |  | 0/20 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| both | all_priced | post_2026-04-10 | 4670 | 28 | 0.1316 | 0.1316 | +0.0000 (+0.0000..+0.0000) |  |  | 0/28 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) |  |
| both | all_priced | ex_2_most_influential_weeks | 7129 | 46 | 0.1116 | 0.1116 | +0.0000 (+0.0000..+0.0000) |  |  | 0/46 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2025-11-20,2025-12-04 |
| both | all_priced | ex_week_2026-10-08 | 7171 | 47 | 0.1000 | 0.1000 | +0.0000 (+0.0000..+0.0000) |  |  | 0/47 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | 2026-10-08 |
| both | all_priced | ex_holiday_2025 | 6653 | 43 | 0.1071 | 0.1071 | +0.0000 (+0.0000..+0.0000) |  |  | 0/43 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | weeks ending 2025-12-04..2026-01-01 |
| both | all_priced | repricing_after_decision | 833 | 29 | 0.2315 | 0.2315 | +0.0000 (+0.0000..+0.0000) |  |  | 0/29 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | all_priced | ex_repricing_after_decision | 6478 | 48 | 0.0939 | 0.0939 | +0.0000 (+0.0000..+0.0000) |  |  | 0/48 | +0.0000..+0.0000 | +0.0000 (+0.0000..+0.0000) | those decisions removed |

By market rank and by days_known (coherent rows):

| feed | slice | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p |
|---|---|---|---|---|---|---|---|---|
| fast | rank=1 | 2020 | 48 | 0.0407 | 0.0407 | +0.0000 (+0.0000..+0.0000) |  |  |
| fast | rank=2 | 410 | 15 | 0.1299 | 0.1299 | +0.0000 (+0.0000..+0.0000) |  |  |
| fast | days_known=0 | 134 | 14 | 0.1391 | 0.1391 | +0.0000 (+0.0000..+0.0000) |  |  |
| fast | days_known=1 | 160 | 18 | 0.1060 | 0.1060 | +0.0000 (+0.0000..+0.0000) |  |  |
| fast | days_known=2 | 276 | 27 | 0.0837 | 0.0837 | +0.0000 (+0.0000..+0.0000) |  |  |
| fast | days_known=3 | 371 | 36 | 0.0926 | 0.0926 | +0.0000 (+0.0000..+0.0000) |  |  |
| fast | days_known=4 | 460 | 41 | 0.0299 | 0.0299 | +0.0000 (+0.0000..+0.0000) |  |  |
| fast | days_known=5 | 518 | 45 | 0.0392 | 0.0392 | +0.0000 (+0.0000..+0.0000) |  |  |
| fast | days_known=6 | 511 | 45 | 0.0162 | 0.0162 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | rank=1 | 2210 | 48 | 0.0373 | 0.0373 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | rank=2 | 458 | 15 | 0.1238 | 0.1238 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | days_known=0 | 134 | 14 | 0.1391 | 0.1391 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | days_known=1 | 238 | 24 | 0.1221 | 0.1221 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | days_known=2 | 344 | 33 | 0.0795 | 0.0795 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | days_known=3 | 422 | 39 | 0.0612 | 0.0612 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | days_known=4 | 491 | 45 | 0.0422 | 0.0422 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | days_known=5 | 521 | 46 | 0.0226 | 0.0226 | +0.0000 (+0.0000..+0.0000) |  |  |
| kworb | days_known=6 | 518 | 45 | 0.0111 | 0.0111 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | rank=1 | 4230 | 48 | 0.0389 | 0.0389 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | rank=2 | 868 | 15 | 0.1267 | 0.1267 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | days_known=0 | 268 | 14 | 0.1391 | 0.1391 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | days_known=1 | 398 | 24 | 0.1156 | 0.1156 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | days_known=2 | 620 | 33 | 0.0814 | 0.0814 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | days_known=3 | 793 | 41 | 0.0759 | 0.0759 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | days_known=4 | 951 | 46 | 0.0362 | 0.0362 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | days_known=5 | 1039 | 46 | 0.0309 | 0.0309 | +0.0000 (+0.0000..+0.0000) |  |  |
| both | days_known=6 | 1029 | 47 | 0.0136 | 0.0136 | +0.0000 (+0.0000..+0.0000) |  |  |

## 3. Does the result depend on acting before the market reprices?

Neither publication time is observed. The same information set (same days_known) is scored at later decision times; the model is re-run on each grid. Log-loss difference on coherent rows:

| timing | decision time (days_known >= 1) | fast | kworb | both feeds |
|---|---|---|---|---|
| base | fast 14:30 / kworb 20:15 | +0.0000 (+0.0000..+0.0000) | +0.0000 (+0.0000..+0.0000) | +0.0000 (+0.0000..+0.0000) |
| d30 | fast 15:00 / kworb 20:45 | +0.0000 (+0.0000..+0.0000) | +0.0000 (+0.0000..+0.0000) | +0.0000 (+0.0000..+0.0000) |
| d60 | fast 15:30 / kworb 21:15 | +0.0000 (+0.0000..+0.0000) | +0.0000 (+0.0000..+0.0000) | +0.0000 (+0.0000..+0.0000) |
| late | fast 17:00 / kworb D+2 02:00 | +0.0000 (+0.0000..+0.0000) | +0.0000 (+0.0000..+0.0000) | +0.0000 (+0.0000..+0.0000) |

Base timing, split by whether the day's largest 5-minute repricing (at least 10c, 12:00-24:00 UTC) came AFTER the decision time (hindsight split, reporting only):

| feed | rows | n rows | weeks | diff (95% CI) | p |
|---|---|---|---|---|---|
| fast | repricing_after_decision | 232 | 17 | +0.0000 (+0.0000..+0.0000) |  |
| fast | ex_repricing_after_decision | 2198 | 48 | +0.0000 (+0.0000..+0.0000) |  |
| kworb | repricing_after_decision | 55 | 6 | +0.0000 (no CI: <10 weeks) |  |
| kworb | ex_repricing_after_decision | 2613 | 48 | +0.0000 (+0.0000..+0.0000) |  |
| both | repricing_after_decision | 287 | 17 | +0.0000 (+0.0000..+0.0000) |  |
| both | ex_repricing_after_decision | 4811 | 48 | +0.0000 (+0.0000..+0.0000) |  |

Fast-feed prediction against the mid 5.75 hours later (kworb decision time, same days_known), rows coherent at both times:

| comparison | n rows | weeks | log-loss diff (95% CI) | p |
|---|---|---|---|---|
| model(fast time) - mid(kworb time) | 2212 | 47 | +0.0115 (+0.0017..+0.0213) | 0.0002 |
| mid(fast time) - mid(kworb time) | 2212 | 47 | +0.0115 (+0.0017..+0.0213) | 0.0005 |
| model(fast time) - mid(fast time), same rows | 2212 | 47 | +0.0000 (+0.0000..+0.0000) |  |

Trading at later decision times (threshold 0.05):

| rule | feed | timing | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | base | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | fast | d30 | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | fast | d60 | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | fast | late | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | kworb | base | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | kworb | d30 | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | kworb | d60 | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | kworb | late | 0 |  |  |  |  |  |  |  |  |  |  |
| exec | fast | base | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 | -13.9c | 0.39 / 12% | $3.2 |
| exec | fast | d30 | 7 | 7 | 4 | 7 | $182 | -66 (no CI: <10 weeks) | -0.36 | 0.91 | -2.0c | 0.59 / 0% | $3.3 |
| exec | fast | d60 | 4 | 4 | 1 | 4 | $105 | -103 (no CI: <10 weeks) | -0.97 | 0.25 | -15.6c | 0.41 / 25% | $2.3 |
| exec | fast | late | 4 | 4 | 2 | 4 | $18 | +2 (no CI: <10 weeks) | +0.11 | 0.50 | +3.0c | 0.47 / 25% | $3.5 |
| exec | kworb | base | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 | +42.8c | 0.57 / 0% | $5.9 |
| exec | kworb | d30 | 0 |  |  |  |  |  |  |  |  |  |  |
| exec | kworb | d60 | 2 | 2 | 1 | 2 | $2 | +3 (no CI: <10 weeks) | +1.04 | 1.00 | +23.3c | 0.27 / 50% | $1.2 |
| exec | kworb | late | 2 | 2 | 1 | 2 | $34 | +27 (no CI: <10 weeks) | +0.80 | 1.00 | -1.3c | 0.51 / 0% | $17.0 |
| quote_fallback | fast | base | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | fast | d30 | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | fast | d60 | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | fast | late | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | kworb | base | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | kworb | d30 | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | kworb | d60 | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | kworb | late | 0 |  |  |  |  |  |  |  |  |  |  |

Only fills after the first taker fill that follows the assumed release (base timing, threshold 0.05):

| rule | feed | fills | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all fills | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | fast | after first post-print fill | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | kworb | all fills | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | kworb | after first post-print fill | 0 |  |  |  |  |  |  |  |  |  |  |
| exec | fast | all fills | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 | -13.9c | 0.39 / 12% | $3.2 |
| exec | fast | after first post-print fill | 8 | 7 | 2 | 8 | $87 | -75 (no CI: <10 weeks) | -0.86 | 0.0469 | -14.0c | 0.39 / 12% | $3.2 |
| exec | kworb | all fills | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 | +42.8c | 0.57 / 0% | $5.9 |
| exec | kworb | after first post-print fill | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 | +42.8c | 0.57 / 0% | $5.9 |

## 4. Trading simulation (base timing)

Buy Yes when the edge exceeds the threshold; marketable limit at p_model - threshold; the order takes 25% of each taker fill of the next 60 minutes whose price is still below the limit, in time order, up to $100; held to resolution; taker fee included; "Other" and late-chart resolutions are losses. `primary` / `exec` need a tape print. `*_fallback` also allow a fill at mid + half spread when the window has no print, only on markets with taker fills on both sides in the previous 24 hours and a mid of at least 0.05, capped at the touch size of the cost table.

| rule | threshold | feed | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | 0.03 | fast | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | 0.03 | kworb | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | 0.05 | fast | 0 |  |  |  |  |  |  |  |  |  |  |
| primary (primary) | 0.05 | kworb | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | 0.08 | fast | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | 0.08 | kworb | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | 0.12 | fast | 0 |  |  |  |  |  |  |  |  |  |  |
| primary | 0.12 | kworb | 0 |  |  |  |  |  |  |  |  |  |  |
| exec | 0.03 | fast | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 | -13.9c | 0.39 / 12% | $3.2 |
| exec | 0.03 | kworb | 3 | 3 | 3 | 3 | $76 | +128 (no CI: <10 weeks) | +1.69 | 0.25 | +31.2c | 0.69 / 0% | $4.1 |
| exec | 0.05 | fast | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 | -13.9c | 0.39 / 12% | $3.2 |
| exec | 0.05 | kworb | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 | +42.8c | 0.57 / 0% | $5.9 |
| exec | 0.08 | fast | 8 | 7 | 2 | 8 | $125 | -20 (no CI: <10 weeks) | -0.16 | 0.48 | -14.4c | 0.39 / 12% | $4.0 |
| exec | 0.08 | kworb | 2 | 2 | 2 | 2 | $10 | +30 (no CI: <10 weeks) | +2.96 | 0.50 | +43.4c | 0.57 / 0% | $5.1 |
| exec | 0.12 | fast | 7 | 6 | 1 | 7 | $95 | -5 (no CI: <10 weeks) | -0.05 | 0.75 | -17.4c | 0.32 / 14% | $5.0 |
| exec | 0.12 | kworb | 1 | 1 | 1 | 1 | $7 | +23 (no CI: <10 weeks) | +3.55 |  | +78.0c | 0.22 / 0% | $6.5 |
| quote_fallback | 0.03 | fast | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | 0.03 | kworb | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | 0.05 | fast | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | 0.05 | kworb | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | 0.08 | fast | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | 0.08 | kworb | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | 0.12 | fast | 0 |  |  |  |  |  |  |  |  |  |  |
| quote_fallback | 0.12 | kworb | 0 |  |  |  |  |  |  |  |  |  |  |
| exec_fallback | 0.03 | fast | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 | -13.9c | 0.39 / 12% | $3.2 |
| exec_fallback | 0.03 | kworb | 3 | 3 | 3 | 3 | $76 | +128 (no CI: <10 weeks) | +1.69 | 0.25 | +31.2c | 0.69 / 0% | $4.1 |
| exec_fallback | 0.05 | fast | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 | -13.9c | 0.39 / 12% | $3.2 |
| exec_fallback | 0.05 | kworb | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 | +42.8c | 0.57 / 0% | $5.9 |
| exec_fallback | 0.08 | fast | 8 | 7 | 2 | 8 | $125 | -20 (no CI: <10 weeks) | -0.16 | 0.48 | -14.4c | 0.39 / 12% | $4.0 |
| exec_fallback | 0.08 | kworb | 2 | 2 | 2 | 2 | $10 | +30 (no CI: <10 weeks) | +2.96 | 0.50 | +43.4c | 0.57 / 0% | $5.1 |
| exec_fallback | 0.12 | fast | 7 | 6 | 1 | 7 | $95 | -5 (no CI: <10 weeks) | -0.05 | 0.75 | -17.4c | 0.32 / 14% | $5.0 |
| exec_fallback | 0.12 | kworb | 1 | 1 | 1 | 1 | $7 | +23 (no CI: <10 weeks) | +3.55 |  | +78.0c | 0.22 / 0% | $6.5 |

## 5. How much rests on single positions, markets and weeks (threshold 0.05, base timing)

`ex_top2_events` removes the two largest events by taker volume (convention 8.10); the other rows remove what drives THIS result (largest |P&L|). Last column: range of total P&L when any one week is left out.

| rule | feed | segment | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | dropped | leave-one-week-out P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all | 0 |  |  |  |  |  |  |  |  |  |
| primary | kworb | all | 0 |  |  |  |  |  |  |  |  |  |
| exec | fast | all | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 |  | -78..-28 |
| exec | fast | ex_top2_events | 6 | 6 | 1 | 6 | $31 | -28 (no CI: <10 weeks) | -0.90 | 0.0938 | two largest events by taker volume | -28..-9 |
| exec | fast | ex_largest_position | 7 | 7 | 2 | 7 | $35 | -23 (no CI: <10 weeks) | -0.65 | 0.36 | market 972969 dk4 pnl $-55 | -28..-4 |
| exec | fast | ex_largest_market | 7 | 7 | 2 | 7 | $35 | -23 (no CI: <10 weeks) | -0.65 | 0.36 | market 972969 | -28..-4 |
| exec | fast | ex_largest_week | 6 | 6 | 1 | 6 | $31 | -28 (no CI: <10 weeks) | -0.90 | 0.0938 | 2025-12-25 | -28..-9 |
| exec | fast | ex_2_most_influential_events | 5 | 5 | 1 | 5 | $12 | -9 (no CI: <10 weeks) | -0.73 | 0.19 | 111963,1289315 | -9..-4 |
| exec | fast | ex_2_most_influential_weeks | 5 | 5 | 1 | 5 | $12 | -9 (no CI: <10 weeks) | -0.73 | 0.19 | 2025-12-25,2026-11-05 | -9..-4 |
| exec | fast | ex_week_2026-10-08 | 7 | 6 | 2 | 7 | $85 | -73 (no CI: <10 weeks) | -0.86 | 0.0938 | 2026-10-08 | -73..-23 |
| exec | fast | ex_holiday_2025 | 6 | 6 | 1 | 6 | $31 | -28 (no CI: <10 weeks) | -0.90 | 0.0938 | weeks ending 2025-12-04..2026-01-01 | -28..-9 |
| exec | fast | pre_2026-04-10 | 3 | 2 | 1 | 3 | $60 | -51 (no CI: <10 weeks) | -0.85 | 0.50 |  | -50..-2 |
| exec | fast | post_2026-04-10 | 5 | 5 | 1 | 5 | $30 | -26 (no CI: <10 weeks) | -0.89 | 0.19 |  | -27..-7 |
| exec | fast | tape_fills_only | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 |  | -78..-28 |
| exec | fast | repricing_after_decision | 4 | 4 | 1 | 4 | $11 | -2 (no CI: <10 weeks) | -0.20 | 0.88 | decisions followed by the day's largest repricing | -8..+3 |
| exec | fast | ex_repricing_after_decision | 4 | 4 | 1 | 4 | $79 | -75 (no CI: <10 weeks) | -0.96 | 0.25 |  | -76..-20 |
| exec | fast | rank=1 | 6 | 5 | 2 | 6 | $82 | -70 (no CI: <10 weeks) | -0.85 | 0.19 |  | -70..-21 |
| exec | fast | rank=2 | 2 | 2 | 0 | 2 | $7 | -7 (no CI: <10 weeks) | -1.01 | 0.50 |  | -5..-2 |
| exec | kworb | all | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 |  | +0..+33 |
| exec | kworb | ex_top2_events | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | two largest events by taker volume |  |
| exec | kworb | ex_largest_position | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | market 972970 dk6 pnl $+33 |  |
| exec | kworb | ex_largest_market | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | market 972970 |  |
| exec | kworb | ex_largest_week | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | 2025-12-25 |  |
| exec | kworb | ex_week_2026-10-08 | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 | 2026-10-08 | +0..+33 |
| exec | kworb | ex_holiday_2025 | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | weeks ending 2025-12-04..2026-01-01 |  |
| exec | kworb | pre_2026-04-10 | 1 | 1 | 1 | 1 | $12 | +33 (no CI: <10 weeks) | +2.84 |  |  |  |
| exec | kworb | post_2026-04-10 | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  |  |  |
| exec | kworb | tape_fills_only | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 |  | +0..+33 |
| exec | kworb | repricing_after_decision | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | decisions followed by the day's largest repricing |  |
| exec | kworb | ex_repricing_after_decision | 1 | 1 | 1 | 1 | $12 | +33 (no CI: <10 weeks) | +2.84 |  |  |  |
| exec | kworb | rank=1 | 1 | 1 | 1 | 1 | $12 | +33 (no CI: <10 weeks) | +2.84 |  |  |  |
| exec | kworb | rank=2 | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  |  |  |
| quote_fallback | fast | all | 0 |  |  |  |  |  |  |  |  |  |
| quote_fallback | kworb | all | 0 |  |  |  |  |  |  |  |  |  |
| exec_fallback | fast | all | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 |  | -78..-28 |
| exec_fallback | fast | ex_top2_events | 6 | 6 | 1 | 6 | $31 | -28 (no CI: <10 weeks) | -0.90 | 0.0938 | two largest events by taker volume | -28..-9 |
| exec_fallback | fast | ex_largest_position | 7 | 7 | 2 | 7 | $35 | -23 (no CI: <10 weeks) | -0.65 | 0.36 | market 972969 dk4 pnl $-55 | -28..-4 |
| exec_fallback | fast | ex_largest_market | 7 | 7 | 2 | 7 | $35 | -23 (no CI: <10 weeks) | -0.65 | 0.36 | market 972969 | -28..-4 |
| exec_fallback | fast | ex_largest_week | 6 | 6 | 1 | 6 | $31 | -28 (no CI: <10 weeks) | -0.90 | 0.0938 | 2025-12-25 | -28..-9 |
| exec_fallback | fast | ex_2_most_influential_events | 5 | 5 | 1 | 5 | $12 | -9 (no CI: <10 weeks) | -0.73 | 0.19 | 111963,1289315 | -9..-4 |
| exec_fallback | fast | ex_2_most_influential_weeks | 5 | 5 | 1 | 5 | $12 | -9 (no CI: <10 weeks) | -0.73 | 0.19 | 2025-12-25,2026-11-05 | -9..-4 |
| exec_fallback | fast | ex_week_2026-10-08 | 7 | 6 | 2 | 7 | $85 | -73 (no CI: <10 weeks) | -0.86 | 0.0938 | 2026-10-08 | -73..-23 |
| exec_fallback | fast | ex_holiday_2025 | 6 | 6 | 1 | 6 | $31 | -28 (no CI: <10 weeks) | -0.90 | 0.0938 | weeks ending 2025-12-04..2026-01-01 | -28..-9 |
| exec_fallback | fast | pre_2026-04-10 | 3 | 2 | 1 | 3 | $60 | -51 (no CI: <10 weeks) | -0.85 | 0.50 |  | -50..-2 |
| exec_fallback | fast | post_2026-04-10 | 5 | 5 | 1 | 5 | $30 | -26 (no CI: <10 weeks) | -0.89 | 0.19 |  | -27..-7 |
| exec_fallback | fast | tape_fills_only | 8 | 7 | 2 | 8 | $90 | -78 (no CI: <10 weeks) | -0.87 | 0.0469 |  | -78..-28 |
| exec_fallback | fast | repricing_after_decision | 4 | 4 | 1 | 4 | $11 | -2 (no CI: <10 weeks) | -0.20 | 0.88 | decisions followed by the day's largest repricing | -8..+3 |
| exec_fallback | fast | ex_repricing_after_decision | 4 | 4 | 1 | 4 | $79 | -75 (no CI: <10 weeks) | -0.96 | 0.25 |  | -76..-20 |
| exec_fallback | fast | rank=1 | 6 | 5 | 2 | 6 | $82 | -70 (no CI: <10 weeks) | -0.85 | 0.19 |  | -70..-21 |
| exec_fallback | fast | rank=2 | 2 | 2 | 0 | 2 | $7 | -7 (no CI: <10 weeks) | -1.01 | 0.50 |  | -5..-2 |
| exec_fallback | kworb | all | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 |  | +0..+33 |
| exec_fallback | kworb | ex_top2_events | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | two largest events by taker volume |  |
| exec_fallback | kworb | ex_largest_position | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | market 972970 dk6 pnl $+33 |  |
| exec_fallback | kworb | ex_largest_market | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | market 972970 |  |
| exec_fallback | kworb | ex_largest_week | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | 2025-12-25 |  |
| exec_fallback | kworb | ex_week_2026-10-08 | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 | 2026-10-08 | +0..+33 |
| exec_fallback | kworb | ex_holiday_2025 | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | weeks ending 2025-12-04..2026-01-01 |  |
| exec_fallback | kworb | pre_2026-04-10 | 1 | 1 | 1 | 1 | $12 | +33 (no CI: <10 weeks) | +2.84 |  |  |  |
| exec_fallback | kworb | post_2026-04-10 | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  |  |  |
| exec_fallback | kworb | tape_fills_only | 2 | 2 | 2 | 2 | $12 | +33 (no CI: <10 weeks) | +2.79 | 0.50 |  | +0..+33 |
| exec_fallback | kworb | repricing_after_decision | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | decisions followed by the day's largest repricing |  |
| exec_fallback | kworb | ex_repricing_after_decision | 1 | 1 | 1 | 1 | $12 | +33 (no CI: <10 weeks) | +2.84 |  |  |  |
| exec_fallback | kworb | rank=1 | 1 | 1 | 1 | 1 | $12 | +33 (no CI: <10 weeks) | +2.84 |  |  |  |
| exec_fallback | kworb | rank=2 | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  |  |  |

By days_known of entry (threshold 0.05; trades / wins / stake / P&L $; no intervals, every cell has few weeks):

| rule | feed | dk=0 | dk=1 | dk=2 | dk=3 | dk=4 | dk=5 | dk=6 |
|---|---|---|---|---|---|---|---|---|
| primary | fast | - | - | - | - | - | - | - |
| primary | kworb | - | - | - | - | - | - | - |
| exec | fast | - | 1 / 0 / $0 / -0 | 1 / 0 / $19 / -19 | 2 / 1 / $6 / +3 | 2 / 0 / $57 / -57 | - | 2 / 1 / $8 / -5 |
| exec | kworb | - | - | - | - | - | 1 / 1 / $0 / +0 | 1 / 1 / $12 / +33 |
| quote_fallback | fast | - | - | - | - | - | - | - |
| quote_fallback | kworb | - | - | - | - | - | - | - |
| exec_fallback | fast | - | 1 / 0 / $0 / -0 | 1 / 0 / $19 / -19 | 2 / 1 / $6 / +3 | 2 / 0 / $57 / -57 | - | 2 / 1 / $8 / -5 |
| exec_fallback | kworb | - | - | - | - | - | 1 / 1 / $0 / +0 | 1 / 1 / $12 / +33 |

## 6. Largest positions (threshold 0.05, base timing)

Rule `primary`: no trades.

**Rule `exec_fallback`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kworb | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 6 | 0.435 | 0.435 | 0.261 | tape | 10 | 20 | 11.7 | +33.1 |  |
| fast | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 3 | 0.440 | 0.440 | 0.371 | tape | 2 | 48 | 3.3 | +5.5 | yes |
| fast | 365062 | 2026-04-16 | 1 | SWIM - BTS | 6 | 0.989 | 0.989 | 0.900 | tape | 2 | 57 | 3.0 | +0.3 |  |
| kworb | 1289316 | 2026-11-05 | 2 | BbY WOW - KAROL G, Judeline, rus | 5 | 0.986 | 0.986 | 0.883 | tape | 1 | 18 | 0.2 | +0.0 | yes |

**Rule `exec_fallback`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 111963 | 2025-12-25 | 1 | All I Want For Christmas Is You  | 4 | 0.535 | 0.535 | 0.381 | tape | 7 | 15 | 55.1 | -55.1 |  |
| fast | 1289315 | 2026-11-05 | 1 | BbY WOW - KAROL G, Judeline, rus | 2 | 0.545 | 0.545 | 0.205 | tape | 8 | 23 | 18.8 | -18.9 |  |
| fast | 1121443 | 2026-10-08 | 2 | Patient Zero - Taylor Swift | 6 | 0.764 | 0.764 | 0.243 | tape | 2 | 16 | 5.0 | -5.0 | yes |
| fast | 887100 | 2026-08-27 | 2 | Earrings - Malcolm Todd | 3 | 0.375 | 0.375 | 0.098 | tape | 2 | 15 | 2.5 | -2.5 | yes |
| fast | 235086 | 2026-03-05 | 1 | DtMF - Bad Bunny | 4 | 0.705 | 0.705 | 0.350 | tape | 1 | 24 | 1.8 | -1.8 |  |
| fast | 1325775 | 2026-11-12 | 1 | Housewife - Tate McRae | 1 | 0.815 | 0.815 | 0.560 | tape | 1 | 13 | 0.2 | -0.3 | yes |

## 7. Stream cells that are not point-in-time masked

`approx_policy="mask"` now removes: in-week `derived_approx` cells; `derived_approx` cells of earlier weeks until their interpolation window (week end + 14 days) is knowable; and replaces the one restated cell (2025-12-24 Last Christmas) by the value kworb printed.

| cells | feed | log loss model | diff vs mid (95% CI) | primary rule | quote_fallback rule |
|---|---|---|---|---|---|
| keep | fast | 0.0557 | +0.0000 (+0.0000..+0.0000) |  |  |
| keep | kworb | 0.0521 | +0.0000 (+0.0000..+0.0000) |  |  |
| keep | both | 0.0539 | +0.0000 (+0.0000..+0.0000) |  |  |

## 9. Calibration (coherent rows, model bins)

A market appears on up to 7 decision days: `markets` is the number of distinct markets, and the test uses one observation per market (binomial p of the number of winning markets against the mean probability).

| feed | bin | rows | weeks | events | markets | mean p | row win rate | winning markets | binomial p |
|---|---|---|---|---|---|---|---|---|---|
| fast | [0.0, 0.02) | 1873 | 48 | 63 | 469 | 0.004 | 0.002 | 1/469 | 1.00 |
| fast | [0.02, 0.05) | 184 | 44 | 53 | 149 | 0.028 | 0.011 | 2/149 | 0.45 |
| fast | [0.05, 0.1) | 34 | 23 | 24 | 31 | 0.068 | 0.000 | 0/31 | 0.27 |
| fast | [0.1, 0.2) | 23 | 16 | 16 | 20 | 0.144 | 0.174 | 3/20 | 1.00 |
| fast | [0.2, 0.3) | 22 | 12 | 14 | 16 | 0.242 | 0.364 | 4/16 | 1.00 |
| fast | [0.3, 0.4) | 8 | 6 | 7 | 8 | 0.354 | 0.375 | 3/8 | 1.00 |
| fast | [0.4, 0.5) | 13 | 9 | 9 | 12 | 0.451 | 0.462 | 5/12 | 1.00 |
| fast | [0.5, 0.6) | 11 | 6 | 7 | 9 | 0.541 | 0.455 | 5/9 | 1.00 |
| fast | [0.6, 0.7) | 8 | 8 | 8 | 8 | 0.641 | 0.500 | 4/8 | 0.47 |
| fast | [0.7, 0.8) | 17 | 13 | 14 | 14 | 0.741 | 0.588 | 9/14 | 0.37 |
| fast | [0.8, 0.9) | 27 | 20 | 22 | 24 | 0.854 | 0.815 | 20/24 | 0.77 |
| fast | [0.9, 0.95) | 33 | 24 | 27 | 27 | 0.929 | 0.970 | 26/27 | 1.00 |
| fast | [0.95, 0.98) | 61 | 31 | 36 | 36 | 0.967 | 0.967 | 35/36 | 1.00 |
| fast | [0.98, 1.0) | 116 | 37 | 46 | 46 | 0.990 | 0.991 | 45/46 | 0.36 |
| kworb | [0.0, 0.02) | 2086 | 48 | 63 | 476 | 0.004 | 0.001 | 1/476 | 1.00 |
| kworb | [0.02, 0.05) | 173 | 37 | 45 | 132 | 0.029 | 0.012 | 1/132 | 0.19 |
| kworb | [0.05, 0.1) | 40 | 22 | 23 | 33 | 0.067 | 0.025 | 1/33 | 0.72 |
| kworb | [0.1, 0.2) | 26 | 18 | 19 | 25 | 0.141 | 0.154 | 4/25 | 0.77 |
| kworb | [0.2, 0.3) | 18 | 12 | 13 | 18 | 0.233 | 0.333 | 6/18 | 0.40 |
| kworb | [0.3, 0.4) | 14 | 9 | 9 | 12 | 0.358 | 0.286 | 3/12 | 0.56 |
| kworb | [0.4, 0.5) | 9 | 6 | 6 | 9 | 0.450 | 0.333 | 3/9 | 0.53 |
| kworb | [0.5, 0.6) | 10 | 7 | 8 | 9 | 0.551 | 0.300 | 3/9 | 0.32 |
| kworb | [0.6, 0.7) | 11 | 8 | 8 | 9 | 0.636 | 0.727 | 7/9 | 0.50 |
| kworb | [0.7, 0.8) | 18 | 13 | 15 | 17 | 0.748 | 0.667 | 11/17 | 0.40 |
| kworb | [0.8, 0.9) | 31 | 21 | 24 | 26 | 0.855 | 0.774 | 20/26 | 0.26 |
| kworb | [0.9, 0.95) | 30 | 24 | 24 | 25 | 0.926 | 0.967 | 24/25 | 1.00 |
| kworb | [0.95, 0.98) | 58 | 32 | 37 | 37 | 0.967 | 0.983 | 36/37 | 1.00 |
| kworb | [0.98, 1.0) | 144 | 41 | 52 | 53 | 0.991 | 0.986 | 52/53 | 0.40 |

## 10. Comparisons counted

- 27 `evaluate()` calls in this suite (fixed list in `backtest/report.py`): family A: 16, family C: 9, family D: 2.
- Intervals produced by these calls: 5853 (every one is in the csv tables; the tables above show a subset).
- Rows in `backtest/out/comparisons_log.csv`: 244 before this suite, 298 after (two rows per call, one per feed; the first 68 rows are the version-1 runs made before the review).
- Primary cells were declared before the version-2 runs (`backtest/evaluate.py`, `PRIMARY_RULE`): pooled coherent log-loss difference with both feeds as one weekly cluster; P&L per dollar on the kworb feed at threshold 0.05, quote trigger, tape fills only. Everything else is secondary.

## Files

`results/prob_metrics_all.csv`, `results/trade_summary_all.csv`, `results/trades_all.csv`, `results/later_mid.csv`, `results/calibration.csv`, `results/evaluate_calls.csv`, `preds.parquet` (base timing), `preds_variants/` (other timings, masked cells, nested variants).
