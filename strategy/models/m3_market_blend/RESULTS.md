# m3_market_blend - results on the TRAINING events (harness version 2, after the review)

Generated 2026-12-08 01:52 UTC by `python -m backtest.report m3_market_blend`. 7311 grid rows, 64 events, 48 tracking weeks, both feeds. Holdout events (title date after 2026-11-13) were not predicted, scored or looked at. The version-1 results (before the review) are in `strategy/review/before/`; what changed and why is in `strategy/review/RESOLUTION.md`.

Reading rules for every table: intervals are week-cluster t intervals and are printed only for cells with at least 10 tracking weeks; p = two-sided sign-flip test over weeks; Holm = adjusted over all secondary cells of the same evaluate() call. The fast feed is an UPPER BOUND: its 14:15 UTC release time has never been observed. Dollar P&L per dollar staked leads; per-share numbers weight a $2 position like a $100 one. The per-dollar interval is a linearised ratio interval: when one week holds most of the stake it is too narrow, so read it together with the interval of total P&L and the leave-out rows of section 5.

## 1. Verdict and pre-declared primary cells

- **Forecast (primary):** log loss on coherent rows, both feeds pooled and clustered by week: model 0.0510, mid 0.0539, difference -0.0029 (-0.0081..+0.0023) over 48 weeks, sign-flip p 0.32; the model is not distinguishable from the market mid. Leave-one-week-out range -0.0052..-0.0023; the model was better in 41 of 48 weeks.
- Without its two most influential weeks (2026-10-08,2025-12-25): -0.0047 (-0.0067..-0.0028).
- **Trading (primary: kworb feed, threshold 0.05, quote trigger, tape fills only, 25% participation, $100 stake):** 4 trades in 4 weeks, 4 wins, $118 staked in total, P&L $+159, per dollar staked +1.34 (no CI: <10 weeks), sign-flip p 0.12. This is not distinguishable from zero. Median stake obtained per trade $7.9.
- **All 36 pooled trading cells of the base timing** (4 thresholds x 4 rules x 2 feeds, cells with trades): 13 have at least 10 weeks and an interval, 0 of those exclude zero. Smallest sign-flip p: 0.0020 (kworb, exec, threshold 0.03), Holm-adjusted over these 36 cells 0.0605. Total stake per configuration $48 to $778 over the whole training year.
- **Fast feed, same rule (upper bound, not a result):** 5 trades, $+162 on $118, per dollar +1.37 (no CI: <10 weeks), p 0.56, 4 wins. Without its largest market: 4 trades, $-6 on $70, per dollar -0.09 (no CI: <10 weeks), p 1.00. Without decisions that were followed the same day by the market's main repricing: 4 trades, $-6 on $70, per dollar -0.09 (no CI: <10 weeks), p 1.00. Decision at 15:00 UTC: 8 trades, $+173 on $393, per dollar +0.44 (no CI: <10 weeks), p 0.0156. Decision at 15:30 UTC: 10 trades, $+177 on $420, per dollar +0.42 (+0.05..+0.79), p 0.0039. Decision at 17:00 UTC: 5 trades, $-99 on $119, per dollar -0.83 (no CI: <10 weeks), p 0.25.
- **Conclusion: no evidence of a tradable edge.** Neither pre-declared primary cell is distinguishable from zero and no secondary trading cell survives the Holm adjustment. Positive fast-feed cells need the unobserved 14:15 UTC release and shrink when the decision is delayed; the stake that the tape would actually have filled is a few hundred dollars over the whole year. Sections 3-6 show how each dollar number depends on the decision time and on single positions.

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

## 2. Probability metrics, model vs market mid on identical rows (base timing)

Difference = model - mid; negative = model better.

| feed | rows | segment | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p | weeks model better | leave-one-week-out range | Brier diff (95% CI) | dropped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | coherent | all | 2430 | 48 | 0.0509 | 0.0557 | -0.0049 (-0.0074..-0.0023) | 0.0007 | 0.0705 | 41/48 | -0.0056..-0.0044 | -0.0011 (-0.0021..-0.0001) |  |
| fast | coherent | ex_top2_events | 2320 | 46 | 0.0485 | 0.0531 | -0.0046 (-0.0071..-0.0020) | 0.0012 | 0.11 | 39/46 | -0.0053..-0.0041 | -0.0009 (-0.0019..+0.0000) | two largest events by taker volume |
| fast | coherent | pre_2026-04-10 | 967 | 20 | 0.0555 | 0.0574 | -0.0020 (-0.0060..+0.0021) | 0.34 | 1.00 | 14/20 | -0.0030..-0.0008 | -0.0005 (-0.0021..+0.0011) |  |
| fast | coherent | post_2026-04-10 | 1463 | 28 | 0.0478 | 0.0546 | -0.0068 (-0.0101..-0.0034) | 0.0012 | 0.11 | 27/28 | -0.0081..-0.0061 | -0.0015 (-0.0028..-0.0002) |  |
| fast | coherent | ex_2_most_influential_weeks | 2310 | 46 | 0.0339 | 0.0390 | -0.0052 (-0.0072..-0.0032) | 0.0002 | 0.0267 | 40/46 | -0.0056..-0.0048 | -0.0006 (-0.0013..+0.0000) | 2026-10-08,2026-11-12 |
| fast | coherent | ex_week_2026-10-08 | 2370 | 47 | 0.0363 | 0.0420 | -0.0056 (-0.0077..-0.0035) | 0.0002 | 0.0267 | 41/47 | -0.0061..-0.0052 | -0.0007 (-0.0014..-0.0001) | 2026-10-08 |
| fast | coherent | ex_holiday_2025 | 2152 | 43 | 0.0426 | 0.0473 | -0.0047 (-0.0073..-0.0021) | 0.0012 | 0.11 | 38/43 | -0.0055..-0.0042 | -0.0009 (-0.0018..+0.0001) | weeks ending 2025-12-04..2026-01-01 |
| fast | coherent | repricing_after_decision | 232 | 17 | 0.1307 | 0.1558 | -0.0251 (-0.0414..-0.0088) | 0.0002 | 0.0267 | 17/17 | -0.0270..-0.0190 | -0.0089 (-0.0180..+0.0002) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | coherent | ex_repricing_after_decision | 2198 | 48 | 0.0424 | 0.0452 | -0.0027 (-0.0062..+0.0007) | 0.10 | 1.00 | 41/48 | -0.0042..-0.0024 | -0.0003 (-0.0008..+0.0002) | those decisions removed |
| fast | all_priced | all | 3623 | 48 | 0.0966 | 0.1188 | -0.0222 (-0.0407..-0.0037) | 0.0117 | 0.94 | 35/48 | -0.0247..-0.0151 | -0.0072 (-0.0130..-0.0013) |  |
| fast | all_priced | ex_top2_events | 3483 | 46 | 0.0965 | 0.1185 | -0.0220 (-0.0413..-0.0028) | 0.0195 | 1.00 | 33/46 | -0.0247..-0.0146 | -0.0070 (-0.0131..-0.0008) | two largest events by taker volume |
| fast | all_priced | pre_2026-04-10 | 1315 | 20 | 0.0738 | 0.0736 | +0.0002 (-0.0088..+0.0092) | 0.97 | 1.00 | 11/20 | -0.0026..+0.0023 | +0.0002 (-0.0032..+0.0037) |  |
| fast | all_priced | post_2026-04-10 | 2308 | 28 | 0.1095 | 0.1445 | -0.0350 (-0.0625..-0.0075) | 0.0087 | 0.74 | 24/28 | -0.0394..-0.0244 | -0.0114 (-0.0200..-0.0027) |  |
| fast | all_priced | ex_2_most_influential_weeks | 3371 | 46 | 0.0903 | 0.1019 | -0.0116 (-0.0228..-0.0004) | 0.0492 | 1.00 | 33/46 | -0.0141..-0.0088 | -0.0036 (-0.0065..-0.0007) | 2026-07-23,2026-08-06 |
| fast | all_priced | ex_week_2026-10-08 | 3553 | 47 | 0.0840 | 0.1087 | -0.0247 (-0.0428..-0.0067) | 0.0017 | 0.15 | 35/47 | -0.0267..-0.0176 | -0.0073 (-0.0133..-0.0013) | 2026-10-08 |
| fast | all_priced | ex_holiday_2025 | 3294 | 43 | 0.0931 | 0.1168 | -0.0237 (-0.0440..-0.0035) | 0.0142 | 1.00 | 32/43 | -0.0265..-0.0159 | -0.0075 (-0.0140..-0.0011) | weeks ending 2025-12-04..2026-01-01 |
| fast | all_priced | repricing_after_decision | 642 | 29 | 0.1784 | 0.2366 | -0.0583 (-0.1045..-0.0121) | 0.0262 | 1.00 | 24/29 | -0.0686..-0.0435 | -0.0215 (-0.0351..-0.0080) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| fast | all_priced | ex_repricing_after_decision | 2981 | 48 | 0.0790 | 0.0934 | -0.0144 (-0.0283..-0.0006) | 0.0285 | 1.00 | 38/48 | -0.0178..-0.0093 | -0.0041 (-0.0084..+0.0003) | those decisions removed |
| kworb | coherent | all | 2668 | 48 | 0.0511 | 0.0521 | -0.0011 (-0.0091..+0.0070) | 0.98 | 1.00 | 41/48 | -0.0049..-0.0003 | -0.0004 (-0.0014..+0.0006) |  |
| kworb | coherent | ex_top2_events | 2558 | 46 | 0.0497 | 0.0499 | -0.0002 (-0.0084..+0.0080) | 1.00 | 1.00 | 39/46 | -0.0042..+0.0002 | -0.0001 (-0.0008..+0.0006) | two largest events by taker volume |
| kworb | coherent | pre_2026-04-10 | 1028 | 20 | 0.0533 | 0.0549 | -0.0016 (-0.0069..+0.0037) | 0.63 | 1.00 | 14/20 | -0.0028..+0.0005 | -0.0005 (-0.0026..+0.0016) |  |
| kworb | coherent | post_2026-04-10 | 1640 | 28 | 0.0497 | 0.0504 | -0.0007 (-0.0137..+0.0123) | 1.00 | 1.00 | 27/28 | -0.0070..-0.0001 | -0.0004 (-0.0014..+0.0007) |  |
| kworb | coherent | ex_2_most_influential_weeks | 2528 | 46 | 0.0307 | 0.0348 | -0.0042 (-0.0061..-0.0023) | 0.0007 | 0.0705 | 40/46 | -0.0047..-0.0039 | -0.0003 (-0.0008..+0.0001) | 2026-10-08,2025-12-25 |
| kworb | coherent | ex_week_2026-10-08 | 2598 | 47 | 0.0333 | 0.0382 | -0.0049 (-0.0072..-0.0025) | 0.0002 | 0.0267 | 41/47 | -0.0054..-0.0042 | -0.0007 (-0.0015..+0.0002) | 2026-10-08 |
| kworb | coherent | ex_holiday_2025 | 2390 | 43 | 0.0448 | 0.0453 | -0.0005 (-0.0093..+0.0083) | 1.00 | 1.00 | 38/43 | -0.0048..-0.0001 | -0.0001 (-0.0009..+0.0006) | weeks ending 2025-12-04..2026-01-01 |
| kworb | coherent | repricing_after_decision | 55 | 6 | 0.0261 | 0.0322 | -0.0060 (no CI: <10 weeks) | 0.0938 | 1.00 | 5/6 | -0.0076..-0.0035 | -0.0007 | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | coherent | ex_repricing_after_decision | 2613 | 48 | 0.0516 | 0.0526 | -0.0009 (-0.0091..+0.0072) | 0.98 | 1.00 | 41/48 | -0.0049..-0.0001 | -0.0004 (-0.0014..+0.0006) | those decisions removed |
| kworb | all_priced | all | 3688 | 48 | 0.0863 | 0.1005 | -0.0143 (-0.0296..+0.0011) | 0.0685 | 1.00 | 34/48 | -0.0173..-0.0087 | -0.0046 (-0.0092..+0.0001) |  |
| kworb | all_priced | ex_top2_events | 3548 | 46 | 0.0865 | 0.1001 | -0.0136 (-0.0296..+0.0023) | 0.10 | 1.00 | 32/46 | -0.0167..-0.0079 | -0.0042 (-0.0091..+0.0006) | two largest events by taker volume |
| kworb | all_priced | pre_2026-04-10 | 1326 | 20 | 0.0700 | 0.0676 | +0.0024 (-0.0087..+0.0135) | 0.72 | 1.00 | 11/20 | -0.0018..+0.0043 | +0.0007 (-0.0033..+0.0047) |  |
| kworb | all_priced | post_2026-04-10 | 2362 | 28 | 0.0954 | 0.1190 | -0.0236 (-0.0461..-0.0011) | 0.0362 | 1.00 | 23/28 | -0.0287..-0.0154 | -0.0076 (-0.0143..-0.0008) |  |
| kworb | all_priced | ex_2_most_influential_weeks | 3436 | 46 | 0.0811 | 0.0872 | -0.0060 (-0.0164..+0.0044) | 0.26 | 1.00 | 32/46 | -0.0091..-0.0039 | -0.0018 (-0.0042..+0.0005) | 2026-07-23,2026-08-06 |
| kworb | all_priced | ex_week_2026-10-08 | 3618 | 47 | 0.0742 | 0.0914 | -0.0173 (-0.0315..-0.0030) | 0.0110 | 0.90 | 34/47 | -0.0191..-0.0118 | -0.0049 (-0.0096..-0.0002) | 2026-10-08 |
| kworb | all_priced | ex_holiday_2025 | 3359 | 43 | 0.0826 | 0.0976 | -0.0150 (-0.0317..+0.0018) | 0.0965 | 1.00 | 31/43 | -0.0183..-0.0089 | -0.0047 (-0.0098..+0.0004) | weeks ending 2025-12-04..2026-01-01 |
| kworb | all_priced | repricing_after_decision | 191 | 14 | 0.1637 | 0.2144 | -0.0507 (-0.1234..+0.0220) | 0.21 | 1.00 | 10/14 | -0.0702..-0.0354 | -0.0181 (-0.0366..+0.0003) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| kworb | all_priced | ex_repricing_after_decision | 3497 | 48 | 0.0820 | 0.0943 | -0.0123 (-0.0261..+0.0015) | 0.0845 | 1.00 | 34/48 | -0.0154..-0.0071 | -0.0038 (-0.0081..+0.0004) | those decisions removed |
| both | coherent | all | 5098 | 48 | 0.0510 | 0.0539 | -0.0029 (-0.0081..+0.0023) | 0.32 | primary | 41/48 | -0.0052..-0.0023 | -0.0007 (-0.0014..-0.0000) |  |
| both | coherent | ex_top2_events | 4878 | 46 | 0.0492 | 0.0514 | -0.0023 (-0.0076..+0.0030) | 0.52 | 1.00 | 39/46 | -0.0047..-0.0019 | -0.0005 (-0.0009..-0.0000) | two largest events by taker volume |
| both | coherent | pre_2026-04-10 | 1995 | 20 | 0.0544 | 0.0561 | -0.0018 (-0.0064..+0.0028) | 0.46 | 1.00 | 14/20 | -0.0029..-0.0001 | -0.0005 (-0.0023..+0.0013) |  |
| both | coherent | post_2026-04-10 | 3103 | 28 | 0.0488 | 0.0524 | -0.0036 (-0.0118..+0.0047) | 0.52 | 1.00 | 27/28 | -0.0075..-0.0030 | -0.0009 (-0.0013..-0.0005) |  |
| both | coherent | ex_2_most_influential_weeks | 4828 | 46 | 0.0316 | 0.0363 | -0.0047 (-0.0067..-0.0028) | 0.0002 | 0.0267 | 40/46 | -0.0052..-0.0044 | -0.0004 (-0.0009..+0.0000) | 2026-10-08,2025-12-25 |
| both | coherent | ex_week_2026-10-08 | 4968 | 47 | 0.0348 | 0.0400 | -0.0052 (-0.0074..-0.0031) | 0.0002 | 0.0267 | 41/47 | -0.0057..-0.0047 | -0.0007 (-0.0014..+0.0000) | 2026-10-08 |
| both | coherent | ex_holiday_2025 | 4542 | 43 | 0.0438 | 0.0463 | -0.0025 (-0.0081..+0.0031) | 0.51 | 1.00 | 38/43 | -0.0051..-0.0021 | -0.0005 (-0.0009..-0.0000) | weeks ending 2025-12-04..2026-01-01 |
| both | coherent | repricing_after_decision | 287 | 17 | 0.1107 | 0.1321 | -0.0214 (-0.0357..-0.0072) | 0.0002 | 0.0267 | 17/17 | -0.0236..-0.0165 | -0.0073 (-0.0150..+0.0004) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | coherent | ex_repricing_after_decision | 4811 | 48 | 0.0474 | 0.0492 | -0.0018 (-0.0077..+0.0042) | 0.78 | 1.00 | 41/48 | -0.0046..-0.0012 | -0.0003 (-0.0011..+0.0004) | those decisions removed |
| both | all_priced | all | 7311 | 48 | 0.0914 | 0.1096 | -0.0182 (-0.0350..-0.0014) | 0.0260 | 1.00 | 35/48 | -0.0210..-0.0119 | -0.0059 (-0.0111..-0.0006) |  |
| both | all_priced | ex_top2_events | 7031 | 46 | 0.0915 | 0.1093 | -0.0178 (-0.0353..-0.0003) | 0.0357 | 1.00 | 33/46 | -0.0207..-0.0112 | -0.0056 (-0.0110..-0.0001) | two largest events by taker volume |
| both | all_priced | pre_2026-04-10 | 2641 | 20 | 0.0719 | 0.0706 | +0.0013 (-0.0086..+0.0112) | 0.80 | 1.00 | 11/20 | -0.0022..+0.0033 | +0.0005 (-0.0032..+0.0041) |  |
| both | all_priced | post_2026-04-10 | 4670 | 28 | 0.1024 | 0.1316 | -0.0292 (-0.0541..-0.0044) | 0.0180 | 1.00 | 24/28 | -0.0340..-0.0198 | -0.0094 (-0.0171..-0.0018) |  |
| both | all_priced | ex_2_most_influential_weeks | 6807 | 46 | 0.0857 | 0.0944 | -0.0088 (-0.0194..+0.0018) | 0.11 | 1.00 | 33/46 | -0.0116..-0.0063 | -0.0027 (-0.0053..-0.0002) | 2026-07-23,2026-08-06 |
| both | all_priced | ex_week_2026-10-08 | 7171 | 47 | 0.0790 | 0.1000 | -0.0210 (-0.0370..-0.0050) | 0.0040 | 0.34 | 35/47 | -0.0228..-0.0146 | -0.0061 (-0.0114..-0.0008) | 2026-10-08 |
| both | all_priced | ex_holiday_2025 | 6653 | 43 | 0.0878 | 0.1071 | -0.0193 (-0.0377..-0.0009) | 0.0357 | 1.00 | 32/43 | -0.0224..-0.0124 | -0.0061 (-0.0118..-0.0004) | weeks ending 2025-12-04..2026-01-01 |
| both | all_priced | repricing_after_decision | 833 | 29 | 0.1750 | 0.2315 | -0.0565 (-0.1046..-0.0084) | 0.0497 | 1.00 | 24/29 | -0.0673..-0.0424 | -0.0208 (-0.0340..-0.0075) | only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c) |
| both | all_priced | ex_repricing_after_decision | 6478 | 48 | 0.0806 | 0.0939 | -0.0133 (-0.0269..+0.0004) | 0.0525 | 1.00 | 35/48 | -0.0165..-0.0081 | -0.0039 (-0.0082..+0.0003) | those decisions removed |

By market rank and by days_known (coherent rows):

| feed | slice | n rows | weeks | log loss model | log loss mid | diff (95% CI) | p | Holm p |
|---|---|---|---|---|---|---|---|---|
| fast | rank=1 | 2020 | 48 | 0.0362 | 0.0407 | -0.0045 (-0.0066..-0.0024) | 0.0002 | 0.0267 |
| fast | rank=2 | 410 | 15 | 0.1231 | 0.1299 | -0.0067 (-0.0174..+0.0039) | 0.20 | 1.00 |
| fast | days_known=0 | 134 | 14 | 0.1465 | 0.1391 | +0.0074 (-0.0086..+0.0234) | 0.33 | 1.00 |
| fast | days_known=1 | 160 | 18 | 0.0906 | 0.1060 | -0.0153 (-0.0249..-0.0057) | 0.0002 | 0.0267 |
| fast | days_known=2 | 276 | 27 | 0.0813 | 0.0837 | -0.0024 (-0.0152..+0.0104) | 0.75 | 1.00 |
| fast | days_known=3 | 371 | 36 | 0.0916 | 0.0926 | -0.0011 (-0.0107..+0.0086) | 0.85 | 1.00 |
| fast | days_known=4 | 460 | 41 | 0.0211 | 0.0299 | -0.0087 (-0.0129..-0.0045) | 0.0002 | 0.0267 |
| fast | days_known=5 | 518 | 45 | 0.0356 | 0.0392 | -0.0036 (-0.0065..-0.0007) | 0.0165 | 1.00 |
| fast | days_known=6 | 511 | 45 | 0.0095 | 0.0162 | -0.0067 (-0.0149..+0.0015) | 0.0020 | 0.17 |
| kworb | rank=1 | 2210 | 48 | 0.0335 | 0.0373 | -0.0038 (-0.0063..-0.0013) | 0.0012 | 0.11 |
| kworb | rank=2 | 458 | 15 | 0.1359 | 0.1238 | +0.0122 (-0.0362..+0.0606) | 1.00 | 1.00 |
| kworb | days_known=0 | 134 | 14 | 0.1482 | 0.1391 | +0.0092 (-0.0088..+0.0271) | 0.29 | 1.00 |
| kworb | days_known=1 | 238 | 24 | 0.1195 | 0.1221 | -0.0026 (-0.0215..+0.0164) | 0.89 | 1.00 |
| kworb | days_known=2 | 344 | 33 | 0.0764 | 0.0795 | -0.0031 (-0.0140..+0.0079) | 0.64 | 1.00 |
| kworb | days_known=3 | 422 | 39 | 0.0605 | 0.0612 | -0.0008 (-0.0115..+0.0099) | 0.92 | 1.00 |
| kworb | days_known=4 | 491 | 45 | 0.0411 | 0.0422 | -0.0012 (-0.0098..+0.0074) | 0.99 | 1.00 |
| kworb | days_known=5 | 521 | 46 | 0.0238 | 0.0226 | +0.0012 (-0.0072..+0.0096) | 0.98 | 1.00 |
| kworb | days_known=6 | 518 | 45 | 0.0070 | 0.0111 | -0.0040 (-0.0086..+0.0006) | 0.0002 | 0.0267 |
| both | rank=1 | 4230 | 48 | 0.0348 | 0.0389 | -0.0041 (-0.0064..-0.0019) | 0.0005 | 0.0475 |
| both | rank=2 | 868 | 15 | 0.1299 | 0.1267 | +0.0032 (-0.0273..+0.0338) | 1.00 | 1.00 |
| both | days_known=0 | 268 | 14 | 0.1474 | 0.1391 | +0.0083 (-0.0086..+0.0252) | 0.31 | 1.00 |
| both | days_known=1 | 398 | 24 | 0.1079 | 0.1156 | -0.0077 (-0.0207..+0.0053) | 0.26 | 1.00 |
| both | days_known=2 | 620 | 33 | 0.0786 | 0.0814 | -0.0028 (-0.0143..+0.0087) | 0.69 | 1.00 |
| both | days_known=3 | 793 | 41 | 0.0750 | 0.0759 | -0.0009 (-0.0108..+0.0090) | 0.89 | 1.00 |
| both | days_known=4 | 951 | 46 | 0.0314 | 0.0362 | -0.0048 (-0.0101..+0.0004) | 0.0572 | 1.00 |
| both | days_known=5 | 1039 | 46 | 0.0297 | 0.0309 | -0.0012 (-0.0066..+0.0042) | 0.84 | 1.00 |
| both | days_known=6 | 1029 | 47 | 0.0083 | 0.0136 | -0.0054 (-0.0099..-0.0008) | 0.0002 | 0.0267 |

## 3. Does the result depend on acting before the market reprices?

Neither publication time is observed. The same information set (same days_known) is scored at later decision times; the model is re-run on each grid. Log-loss difference on coherent rows:

| timing | decision time (days_known >= 1) | fast | kworb | both feeds |
|---|---|---|---|---|
| base | fast 14:30 / kworb 20:15 | -0.0049 (-0.0074..-0.0023) | -0.0011 (-0.0091..+0.0070) | -0.0029 (-0.0081..+0.0023) |
| d30 | fast 15:00 / kworb 20:45 | -0.0033 (-0.0079..+0.0013) | -0.0011 (-0.0082..+0.0061) | -0.0021 (-0.0079..+0.0037) |
| d60 | fast 15:30 / kworb 21:15 | -0.0028 (-0.0087..+0.0031) | -0.0014 (-0.0094..+0.0066) | -0.0021 (-0.0090..+0.0048) |
| late | fast 17:00 / kworb D+2 02:00 | -0.0008 (-0.0059..+0.0044) | +0.0001 (-0.0087..+0.0089) | -0.0003 (-0.0073..+0.0066) |

Base timing, split by whether the day's largest 5-minute repricing (at least 10c, 12:00-24:00 UTC) came AFTER the decision time (hindsight split, reporting only):

| feed | rows | n rows | weeks | diff (95% CI) | p |
|---|---|---|---|---|---|
| fast | repricing_after_decision | 232 | 17 | -0.0251 (-0.0414..-0.0088) | 0.0002 |
| fast | ex_repricing_after_decision | 2198 | 48 | -0.0027 (-0.0062..+0.0007) | 0.10 |
| kworb | repricing_after_decision | 55 | 6 | -0.0060 (no CI: <10 weeks) | 0.0938 |
| kworb | ex_repricing_after_decision | 2613 | 48 | -0.0009 (-0.0091..+0.0072) | 0.98 |
| both | repricing_after_decision | 287 | 17 | -0.0214 (-0.0357..-0.0072) | 0.0002 |
| both | ex_repricing_after_decision | 4811 | 48 | -0.0018 (-0.0077..+0.0042) | 0.78 |

Fast-feed prediction against the mid 5.75 hours later (kworb decision time, same days_known), rows coherent at both times:

| comparison | n rows | weeks | log-loss diff (95% CI) | p |
|---|---|---|---|---|
| model(fast time) - mid(kworb time) | 2212 | 47 | +0.0062 (-0.0043..+0.0167) | 0.20 |
| mid(fast time) - mid(kworb time) | 2212 | 47 | +0.0115 (+0.0017..+0.0213) | 0.0002 |
| model(fast time) - mid(fast time), same rows | 2212 | 47 | -0.0053 (-0.0077..-0.0030) | 0.0007 |

Trading at later decision times (threshold 0.05):

| rule | feed | timing | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | base | 5 | 5 | 4 | 5 | $118 | +162 (no CI: <10 weeks) | +1.37 | 0.56 | +11.7c | 0.68 / 0% | $16.8 |
| primary | fast | d30 | 8 | 7 | 8 | 8 | $393 | +173 (no CI: <10 weeks) | +0.44 | 0.0156 | +25.1c | 0.75 / 0% | $35.6 |
| primary | fast | d60 | 10 | 10 | 9 | 10 | $420 | +177 (-35..+388) | +0.42 (+0.05..+0.79) | 0.0039 | +13.2c (-9.8c..+36.1c) | 0.77 / 0% | $16.0 |
| primary | fast | late | 5 | 5 | 2 | 5 | $119 | -99 (no CI: <10 weeks) | -0.83 | 0.25 | -33.2c | 0.73 / 0% | $11.3 |
| primary | kworb | base | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 | +31.5c | 0.69 / 0% | $7.9 |
| primary | kworb | d30 | 5 | 5 | 5 | 5 | $154 | +155 (no CI: <10 weeks) | +1.01 | 0.0625 | +29.7c | 0.70 / 0% | $11.3 |
| primary | kworb | d60 | 5 | 4 | 5 | 5 | $232 | +162 (no CI: <10 weeks) | +0.70 | 0.12 | +30.0c | 0.70 / 0% | $40.4 |
| primary | kworb | late | 5 | 4 | 5 | 5 | $58 | +24 (no CI: <10 weeks) | +0.42 | 0.12 | +37.2c | 0.63 / 0% | $10.7 |
| exec | fast | base | 16 | 12 | 10 | 16 | $399 | +143 (-235..+521) | +0.36 (-0.59..+1.31) | 0.71 | +6.4c (-13.9c..+26.7c) | 0.56 / 6% | $14.0 |
| exec | fast | d30 | 16 | 13 | 14 | 16 | $490 | +209 (+0..+417) | +0.43 (+0.10..+0.75) | 0.0022 | +13.8c (-4.0c..+31.7c) | 0.74 / 0% | $19.9 |
| exec | fast | d60 | 18 | 14 | 13 | 18 | $325 | +68 (+9..+127) | +0.21 (+0.10..+0.32) | 0.0081 | +1.5c (-13.9c..+16.9c) | 0.71 / 0% | $4.1 |
| exec | fast | late | 8 | 8 | 5 | 8 | $173 | -79 (no CI: <10 weeks) | -0.46 | 0.52 | -12.9c | 0.75 / 0% | $11.1 |
| exec | kworb | base | 7 | 7 | 7 | 7 | $126 | +160 (no CI: <10 weeks) | +1.27 | 0.0156 | +24.3c | 0.76 / 0% | $4.5 |
| exec | kworb | d30 | 9 | 8 | 9 | 9 | $163 | +157 (no CI: <10 weeks) | +0.96 | 0.0078 | +23.1c | 0.77 / 0% | $3.8 |
| exec | kworb | d60 | 8 | 6 | 6 | 8 | $101 | +15 (no CI: <10 weeks) | +0.15 | 0.44 | +11.7c | 0.63 / 12% | $5.4 |
| exec | kworb | late | 9 | 8 | 9 | 9 | $125 | +70 (no CI: <10 weeks) | +0.56 | 0.0078 | +27.8c | 0.72 / 0% | $10.7 |
| quote_fallback | fast | base | 11 | 10 | 10 | 5 | $268 | +214 (-160..+589) | +0.80 (-0.45..+2.04) | 0.0762 | +18.7c (-7.2c..+44.6c) | 0.72 / 0% | $25.0 |
| quote_fallback | fast | d30 | 14 | 13 | 11 | 8 | $543 | +116 (-130..+363) | +0.21 (-0.18..+0.61) | 0.38 | +4.0c (-20.0c..+28.0c) | 0.75 / 0% | $25.0 |
| quote_fallback | fast | d60 | 13 | 12 | 12 | 10 | $495 | +192 (-16..+401) | +0.39 (+0.08..+0.70) | 0.0010 | +14.1c (-3.0c..+31.2c) | 0.78 / 0% | $25.0 |
| quote_fallback | fast | late | 9 | 9 | 6 | 5 | $219 | -80 (no CI: <10 weeks) | -0.36 | 0.51 | -11.5c | 0.78 / 0% | $25.0 |
| quote_fallback | kworb | base | 13 | 11 | 12 | 4 | $343 | +188 (-150..+526) | +0.55 (-0.18..+1.28) | 0.16 | +16.2c (-3.7c..+36.1c) | 0.76 / 0% | $25.0 |
| quote_fallback | kworb | d30 | 11 | 10 | 10 | 5 | $304 | +166 (-159..+490) | +0.54 (-0.25..+1.34) | 0.27 | +15.7c (-8.3c..+39.7c) | 0.75 / 0% | $25.0 |
| quote_fallback | kworb | d60 | 15 | 14 | 12 | 5 | $482 | +149 (-141..+440) | +0.31 (-0.21..+0.83) | 0.33 | +5.8c (-19.8c..+31.4c) | 0.74 / 0% | $25.0 |
| quote_fallback | kworb | late | 12 | 11 | 10 | 4 | $247 | +29 (-92..+151) | +0.12 (-0.37..+0.61) | 0.62 | +11.4c (-20.3c..+43.1c) | 0.72 / 0% | $25.0 |

Only fills after the first taker fill that follows the assumed release (base timing, threshold 0.05):

| rule | feed | fills | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all fills | 5 | 5 | 4 | 5 | $118 | +162 (no CI: <10 weeks) | +1.37 | 0.56 | +11.7c | 0.68 / 0% | $16.8 |
| primary | fast | after first post-print fill | 5 | 5 | 4 | 5 | $218 | +176 (no CI: <10 weeks) | +0.81 | 0.38 | +10.7c | 0.69 / 0% | $42.1 |
| primary | kworb | all fills | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 | +31.5c | 0.69 / 0% | $7.9 |
| primary | kworb | after first post-print fill | 4 | 4 | 4 | 4 | $117 | +158 (no CI: <10 weeks) | +1.35 | 0.12 | +31.4c | 0.69 / 0% | $7.5 |
| exec | fast | all fills | 16 | 12 | 10 | 16 | $399 | +143 (-235..+521) | +0.36 (-0.59..+1.31) | 0.71 | +6.4c (-13.9c..+26.7c) | 0.56 / 6% | $14.0 |
| exec | fast | after first post-print fill | 15 | 12 | 9 | 15 | $396 | +152 (-227..+530) | +0.38 (-0.54..+1.30) | 0.62 | +6.0c (-15.7c..+27.7c) | 0.54 / 7% | $16.5 |
| exec | kworb | all fills | 7 | 7 | 7 | 7 | $126 | +160 (no CI: <10 weeks) | +1.27 | 0.0156 | +24.3c | 0.76 / 0% | $4.5 |
| exec | kworb | after first post-print fill | 7 | 7 | 7 | 7 | $125 | +160 (no CI: <10 weeks) | +1.28 | 0.0156 | +24.3c | 0.76 / 0% | $3.8 |

## 4. Trading simulation (base timing)

Buy Yes when the edge exceeds the threshold; marketable limit at p_model - threshold; the order takes 25% of each taker fill of the next 60 minutes whose price is still below the limit, in time order, up to $100; held to resolution; taker fee included; "Other" and late-chart resolutions are losses. `primary` / `exec` need a tape print. `*_fallback` also allow a fill at mid + half spread when the window has no print, only on markets with taker fills on both sides in the previous 24 hours and a mid of at least 0.05, capped at the touch size of the cost table.

| rule | threshold | feed | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | per share (95% CI) | mean price / share of trades under 10c | median stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | 0.03 | fast | 8 | 7 | 7 | 8 | $125 | +163 (no CI: <10 weeks) | +1.31 | 0.52 | +12.4c | 0.75 / 0% | $6.9 |
| primary | 0.03 | kworb | 6 | 6 | 6 | 6 | $137 | +161 (no CI: <10 weeks) | +1.17 | 0.0312 | +25.0c | 0.75 / 0% | $8.7 |
| primary | 0.05 | fast | 5 | 5 | 4 | 5 | $118 | +162 (no CI: <10 weeks) | +1.37 | 0.56 | +11.7c | 0.68 / 0% | $16.8 |
| primary (primary) | 0.05 | kworb | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 | +31.5c | 0.69 / 0% | $7.9 |
| primary | 0.08 | fast | 2 | 2 | 2 | 2 | $48 | +168 (no CI: <10 weeks) | +3.51 | 0.50 | +47.8c | 0.52 / 0% | $24.0 |
| primary | 0.08 | kworb | 2 | 2 | 2 | 2 | $104 | +153 (no CI: <10 weeks) | +1.46 | 0.50 | +40.3c | 0.60 / 0% | $52.2 |
| primary | 0.12 | fast | 1 | 1 | 1 | 1 | $48 | +168 (no CI: <10 weeks) | +3.53 |  | +77.8c | 0.22 / 0% | $47.7 |
| primary | 0.12 | kworb | 1 | 1 | 1 | 1 | $100 | +152 (no CI: <10 weeks) | +1.52 |  | +60.2c | 0.40 / 0% | $100.0 |
| exec | 0.03 | fast | 23 | 18 | 17 | 23 | $631 | +153 (-225..+531) | +0.24 (-0.35..+0.84) | 0.56 | +8.7c (-4.9c..+22.3c) | 0.65 / 4% | $5.2 |
| exec | 0.03 | kworb | 10 | 10 | 10 | 10 | $70 | +20 (-1..+40) | +0.28 (-0.05..+0.62) | 0.0020 | +19.4c (+6.9c..+31.9c) | 0.81 / 0% | $4.7 |
| exec | 0.05 | fast | 16 | 12 | 10 | 16 | $399 | +143 (-235..+521) | +0.36 (-0.59..+1.31) | 0.71 | +6.4c (-13.9c..+26.7c) | 0.56 / 6% | $14.0 |
| exec | 0.05 | kworb | 7 | 7 | 7 | 7 | $126 | +160 (no CI: <10 weeks) | +1.27 | 0.0156 | +24.3c | 0.76 / 0% | $4.5 |
| exec | 0.08 | fast | 11 | 8 | 5 | 11 | $122 | +123 (no CI: <10 weeks) | +1.01 | 0.86 | +2.4c | 0.43 / 9% | $3.0 |
| exec | 0.08 | kworb | 5 | 5 | 5 | 5 | $120 | +159 (no CI: <10 weeks) | +1.33 | 0.0625 | +28.6c | 0.71 / 0% | $4.5 |
| exec | 0.12 | fast | 8 | 6 | 2 | 8 | $107 | +121 (no CI: <10 weeks) | +1.13 | 1.00 | -4.0c | 0.29 / 12% | $3.6 |
| exec | 0.12 | kworb | 1 | 1 | 1 | 1 | $100 | +152 (no CI: <10 weeks) | +1.52 |  | +60.2c | 0.40 / 0% | $100.0 |
| quote_fallback | 0.03 | fast | 15 | 13 | 14 | 7 | $322 | +217 (-146..+580) | +0.67 (-0.35..+1.70) | 0.0601 | +16.7c (-1.4c..+34.8c) | 0.77 / 0% | $25.0 |
| quote_fallback | 0.03 | kworb | 21 | 17 | 18 | 5 | $535 | +172 (-168..+513) | +0.32 (-0.22..+0.87) | 0.36 | +10.6c (-4.5c..+25.7c) | 0.75 / 0% | $25.0 |
| quote_fallback | 0.05 | fast | 11 | 10 | 10 | 5 | $268 | +214 (-160..+589) | +0.80 (-0.45..+2.04) | 0.0762 | +18.7c (-7.2c..+44.6c) | 0.72 / 0% | $25.0 |
| quote_fallback | 0.05 | kworb | 13 | 11 | 12 | 4 | $343 | +188 (-150..+526) | +0.55 (-0.18..+1.28) | 0.16 | +16.2c (-3.7c..+36.1c) | 0.76 / 0% | $25.0 |
| quote_fallback | 0.08 | fast | 5 | 4 | 5 | 2 | $123 | +198 (no CI: <10 weeks) | +1.61 | 0.12 | +34.6c | 0.65 / 0% | $25.0 |
| quote_fallback | 0.08 | kworb | 5 | 5 | 4 | 2 | $179 | +148 (no CI: <10 weeks) | +0.82 | 0.56 | +11.1c | 0.69 / 0% | $25.0 |
| quote_fallback | 0.12 | fast | 2 | 2 | 2 | 1 | $73 | +188 (no CI: <10 weeks) | +2.58 | 0.50 | +60.9c | 0.39 / 0% | $36.4 |
| quote_fallback | 0.12 | kworb | 1 | 1 | 1 | 1 | $100 | +152 (no CI: <10 weeks) | +1.52 |  | +60.2c | 0.40 / 0% | $100.0 |
| exec_fallback | 0.03 | fast | 28 | 21 | 22 | 22 | $778 | +186 (-185..+557) | +0.24 (-0.24..+0.72) | 0.39 | +10.8c (+0.1c..+21.5c) | 0.68 / 4% | $18.8 |
| exec_fallback | 0.03 | kworb | 25 | 20 | 22 | 9 | $468 | +31 (-88..+151) | +0.07 (-0.19..+0.32) | 0.58 | +10.7c (-1.9c..+23.2c) | 0.77 / 0% | $25.0 |
| exec_fallback | 0.05 | fast | 21 | 16 | 15 | 16 | $524 | +176 (-186..+537) | +0.34 (-0.35..+1.03) | 0.40 | +9.7c (-5.3c..+24.7c) | 0.62 / 5% | $18.9 |
| exec_fallback | 0.05 | kworb | 16 | 13 | 15 | 7 | $351 | +189 (-142..+521) | +0.54 (-0.15..+1.23) | 0.15 | +15.9c (+0.3c..+31.6c) | 0.78 / 0% | $25.0 |
| exec_fallback | 0.08 | fast | 14 | 10 | 8 | 11 | $197 | +153 (-234..+540) | +0.78 (-0.94..+2.50) | 0.57 | +7.4c (-10.3c..+25.1c) | 0.50 / 7% | $7.3 |
| exec_fallback | 0.08 | kworb | 8 | 8 | 7 | 5 | $195 | +154 (no CI: <10 weeks) | +0.79 | 0.45 | +14.7c | 0.73 / 0% | $18.1 |
| exec_fallback | 0.12 | fast | 9 | 7 | 3 | 8 | $132 | +140 (no CI: <10 weeks) | +1.06 | 0.84 | +1.3c | 0.32 / 11% | $4.2 |
| exec_fallback | 0.12 | kworb | 1 | 1 | 1 | 1 | $100 | +152 (no CI: <10 weeks) | +1.52 |  | +60.2c | 0.40 / 0% | $100.0 |

## 5. How much rests on single positions, markets and weeks (threshold 0.05, base timing)

`ex_top2_events` removes the two largest events by taker volume (convention 8.10); the other rows remove what drives THIS result (largest |P&L|). Last column: range of total P&L when any one week is left out.

| rule | feed | segment | trades | weeks | wins | tape fills | stake | P&L $ (95% CI) | P&L per $ staked (95% CI) | p (sign-flip) | dropped | leave-one-week-out P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | fast | all | 5 | 5 | 4 | 5 | $118 | +162 (no CI: <10 weeks) | +1.37 | 0.56 |  | -6..+179 |
| primary | fast | ex_top2_events | 5 | 5 | 4 | 5 | $118 | +162 (no CI: <10 weeks) | +1.37 | 0.56 | two largest events by taker volume | -6..+179 |
| primary | fast | ex_largest_position | 4 | 4 | 3 | 4 | $70 | -6 (no CI: <10 weeks) | -0.09 | 1.00 | market 5219996 dk6 pnl $+168 | -12..+10 |
| primary | fast | ex_largest_market | 4 | 4 | 3 | 4 | $70 | -6 (no CI: <10 weeks) | -0.09 | 1.00 | market 5219996 | -12..+10 |
| primary | fast | ex_largest_week | 4 | 4 | 3 | 4 | $70 | -6 (no CI: <10 weeks) | -0.09 | 1.00 | 2026-10-08 | -12..+10 |
| primary | fast | ex_2_most_influential_events | 3 | 3 | 3 | 3 | $54 | +10 (no CI: <10 weeks) | +0.19 | 0.25 | 1121443,235086 | +5..+10 |
| primary | fast | ex_2_most_influential_weeks | 3 | 3 | 3 | 3 | $54 | +10 (no CI: <10 weeks) | +0.19 | 0.25 | 2026-10-08,2026-03-05 | +5..+10 |
| primary | fast | ex_week_2026-10-08 | 4 | 4 | 3 | 4 | $70 | -6 (no CI: <10 weeks) | -0.09 | 1.00 | 2026-10-08 | -12..+10 |
| primary | fast | ex_holiday_2025 | 4 | 4 | 3 | 4 | $76 | +157 (no CI: <10 weeks) | +2.07 | 0.62 | weeks ending 2025-12-04..2026-01-01 | -11..+174 |
| primary | fast | pre_2026-04-10 | 3 | 3 | 2 | 3 | $70 | -6 (no CI: <10 weeks) | -0.09 | 1.00 |  | -12..+10 |
| primary | fast | post_2026-04-10 | 2 | 2 | 2 | 2 | $48 | +168 (no CI: <10 weeks) | +3.51 | 0.50 |  | +0..+168 |
| primary | fast | tape_fills_only | 5 | 5 | 4 | 5 | $118 | +162 (no CI: <10 weeks) | +1.37 | 0.56 |  | -6..+179 |
| primary | fast | repricing_after_decision | 1 | 1 | 1 | 1 | $48 | +168 (no CI: <10 weeks) | +3.53 |  | decisions followed by the day's largest repricing |  |
| primary | fast | ex_repricing_after_decision | 4 | 4 | 3 | 4 | $70 | -6 (no CI: <10 weeks) | -0.09 | 1.00 |  | -12..+10 |
| primary | fast | rank=1 | 3 | 3 | 2 | 3 | $70 | -6 (no CI: <10 weeks) | -0.09 | 1.00 |  | -12..+10 |
| primary | fast | rank=2 | 2 | 2 | 2 | 2 | $48 | +168 (no CI: <10 weeks) | +3.51 | 0.50 |  | +0..+168 |
| primary | kworb | all | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 |  | +7..+158 |
| primary | kworb | ex_top2_events | 3 | 3 | 3 | 3 | $18 | +7 (no CI: <10 weeks) | +0.39 | 0.25 | two largest events by taker volume | +1..+7 |
| primary | kworb | ex_largest_position | 3 | 3 | 3 | 3 | $18 | +7 (no CI: <10 weeks) | +0.39 | 0.25 | market 972970 dk6 pnl $+152 | +1..+7 |
| primary | kworb | ex_largest_market | 3 | 3 | 3 | 3 | $18 | +7 (no CI: <10 weeks) | +0.39 | 0.25 | market 972970 | +1..+7 |
| primary | kworb | ex_largest_week | 3 | 3 | 3 | 3 | $18 | +7 (no CI: <10 weeks) | +0.39 | 0.25 | 2025-12-25 | +1..+7 |
| primary | kworb | ex_2_most_influential_events | 2 | 2 | 2 | 2 | $7 | +1 (no CI: <10 weeks) | +0.22 | 0.50 | 111963,153446 | +0..+1 |
| primary | kworb | ex_2_most_influential_weeks | 2 | 2 | 2 | 2 | $7 | +1 (no CI: <10 weeks) | +0.22 | 0.50 | 2025-12-25,2026-01-15 | +0..+1 |
| primary | kworb | ex_week_2026-10-08 | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 | 2026-10-08 | +7..+158 |
| primary | kworb | ex_holiday_2025 | 2 | 2 | 2 | 2 | $14 | +6 (no CI: <10 weeks) | +0.43 | 0.50 | weeks ending 2025-12-04..2026-01-01 | +0..+6 |
| primary | kworb | pre_2026-04-10 | 3 | 3 | 3 | 3 | $116 | +158 (no CI: <10 weeks) | +1.37 | 0.25 |  | +7..+157 |
| primary | kworb | post_2026-04-10 | 1 | 1 | 1 | 1 | $2 | +0 (no CI: <10 weeks) | +0.14 |  |  |  |
| primary | kworb | tape_fills_only | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 |  | +7..+158 |
| primary | kworb | ex_repricing_after_decision | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 |  | +7..+158 |
| primary | kworb | rank=1 | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 |  | +7..+158 |
| exec | fast | all | 16 | 12 | 10 | 16 | $399 | +143 (-235..+521) | +0.36 (-0.59..+1.31) | 0.71 |  | -23..+167 |
| exec | fast | ex_top2_events | 14 | 11 | 9 | 14 | $365 | +167 (-206..+541) | +0.46 (-0.58..+1.50) | 0.48 | two largest events by taker volume | +2..+184 |
| exec | fast | ex_largest_position | 15 | 12 | 9 | 15 | $351 | -26 (-110..+59) | -0.07 (-0.32..+0.18) | 0.53 | market 5219996 dk6 pnl $+168 | -42..-1 |
| exec | fast | ex_largest_market | 15 | 12 | 9 | 15 | $351 | -26 (-110..+59) | -0.07 (-0.32..+0.18) | 0.53 | market 5219996 | -42..-1 |
| exec | fast | ex_largest_week | 14 | 11 | 9 | 14 | $348 | -23 (-108..+63) | -0.06 (-0.32..+0.19) | 0.58 | 2026-10-08 | -39..+2 |
| exec | fast | ex_2_most_influential_events | 12 | 10 | 8 | 12 | $315 | +2 (-65..+69) | +0.01 (-0.21..+0.22) | 0.96 | 1121443,111963 | -15..+19 |
| exec | fast | ex_2_most_influential_weeks | 12 | 10 | 8 | 12 | $315 | +2 (-65..+69) | +0.01 (-0.21..+0.22) | 0.96 | 2026-10-08,2025-12-25 | -15..+19 |
| exec | fast | ex_week_2026-10-08 | 14 | 11 | 9 | 14 | $348 | -23 (-108..+63) | -0.06 (-0.32..+0.19) | 0.58 | 2026-10-08 | -39..+2 |
| exec | fast | ex_holiday_2025 | 11 | 8 | 6 | 11 | $304 | +156 (no CI: <10 weeks) | +0.51 | 0.60 | weeks ending 2025-12-04..2026-01-01 | -9..+173 |
| exec | fast | pre_2026-04-10 | 8 | 7 | 6 | 8 | $223 | -8 (no CI: <10 weeks) | -0.04 | 0.88 |  | -25..+16 |
| exec | fast | post_2026-04-10 | 8 | 5 | 4 | 8 | $175 | +151 (no CI: <10 weeks) | +0.86 | 0.88 |  | -15..+163 |
| exec | fast | tape_fills_only | 16 | 12 | 10 | 16 | $399 | +143 (-235..+521) | +0.36 (-0.59..+1.31) | 0.71 |  | -23..+167 |
| exec | fast | repricing_after_decision | 5 | 4 | 2 | 5 | $57 | +168 (no CI: <10 weeks) | +2.97 | 0.50 | decisions followed by the day's largest repricing | +3..+171 |
| exec | fast | ex_repricing_after_decision | 11 | 10 | 8 | 11 | $342 | -25 (-121..+71) | -0.07 (-0.36..+0.22) | 0.57 |  | -42..+5 |
| exec | fast | rank=1 | 12 | 10 | 8 | 12 | $345 | -20 (-107..+67) | -0.06 (-0.32..+0.20) | 0.61 |  | -37..+4 |
| exec | fast | rank=2 | 4 | 2 | 2 | 4 | $53 | +163 (no CI: <10 weeks) | +3.05 | 1.00 |  | -2..+165 |
| exec | kworb | all | 7 | 7 | 7 | 7 | $126 | +160 (no CI: <10 weeks) | +1.27 | 0.0156 |  | +8..+160 |
| exec | kworb | ex_top2_events | 6 | 6 | 6 | 6 | $26 | +8 (no CI: <10 weeks) | +0.33 | 0.0312 | two largest events by taker volume | +3..+8 |
| exec | kworb | ex_largest_position | 6 | 6 | 6 | 6 | $26 | +8 (no CI: <10 weeks) | +0.33 | 0.0312 | market 972970 dk6 pnl $+152 | +3..+8 |
| exec | kworb | ex_largest_market | 6 | 6 | 6 | 6 | $26 | +8 (no CI: <10 weeks) | +0.33 | 0.0312 | market 972970 | +3..+8 |
| exec | kworb | ex_largest_week | 6 | 6 | 6 | 6 | $26 | +8 (no CI: <10 weeks) | +0.33 | 0.0312 | 2025-12-25 | +3..+8 |
| exec | kworb | ex_2_most_influential_events | 5 | 5 | 5 | 5 | $14 | +3 (no CI: <10 weeks) | +0.20 | 0.0625 | 111963,153446 | +2..+3 |
| exec | kworb | ex_2_most_influential_weeks | 5 | 5 | 5 | 5 | $14 | +3 (no CI: <10 weeks) | +0.20 | 0.0625 | 2025-12-25,2026-01-15 | +2..+3 |
| exec | kworb | ex_week_2026-10-08 | 7 | 7 | 7 | 7 | $126 | +160 (no CI: <10 weeks) | +1.27 | 0.0156 | 2026-10-08 | +8..+160 |
| exec | kworb | ex_holiday_2025 | 5 | 5 | 5 | 5 | $21 | +7 (no CI: <10 weeks) | +0.34 | 0.0625 | weeks ending 2025-12-04..2026-01-01 | +2..+7 |
| exec | kworb | pre_2026-04-10 | 4 | 4 | 4 | 4 | $122 | +159 (no CI: <10 weeks) | +1.31 | 0.12 |  | +8..+158 |
| exec | kworb | post_2026-04-10 | 3 | 3 | 3 | 3 | $4 | +1 (no CI: <10 weeks) | +0.16 | 0.25 |  | +0..+1 |
| exec | kworb | tape_fills_only | 7 | 7 | 7 | 7 | $126 | +160 (no CI: <10 weeks) | +1.27 | 0.0156 |  | +8..+160 |
| exec | kworb | repricing_after_decision | 1 | 1 | 1 | 1 | $0 | +0 (no CI: <10 weeks) | +0.13 |  | decisions followed by the day's largest repricing |  |
| exec | kworb | ex_repricing_after_decision | 6 | 6 | 6 | 6 | $125 | +160 (no CI: <10 weeks) | +1.28 | 0.0312 |  | +8..+160 |
| exec | kworb | rank=1 | 5 | 5 | 5 | 5 | $124 | +160 (no CI: <10 weeks) | +1.28 | 0.0625 |  | +8..+159 |
| exec | kworb | rank=2 | 2 | 2 | 2 | 2 | $1 | +0 (no CI: <10 weeks) | +0.19 | 0.50 |  | +0..+0 |
| quote_fallback | fast | all | 11 | 10 | 10 | 5 | $268 | +214 (-160..+589) | +0.80 (-0.45..+2.04) | 0.0762 |  | +46..+231 |
| quote_fallback | fast | ex_top2_events | 11 | 10 | 10 | 5 | $268 | +214 (-160..+589) | +0.80 (-0.45..+2.04) | 0.0762 | two largest events by taker volume | +46..+231 |
| quote_fallback | fast | ex_largest_position | 10 | 9 | 9 | 4 | $220 | +46 (no CI: <10 weeks) | +0.21 | 0.15 | market 5219996 dk6 pnl $+168 | +26..+63 |
| quote_fallback | fast | ex_largest_market | 10 | 9 | 9 | 4 | $220 | +46 (no CI: <10 weeks) | +0.21 | 0.15 | market 5219996 | +26..+63 |
| quote_fallback | fast | ex_largest_week | 10 | 9 | 9 | 4 | $220 | +46 (no CI: <10 weeks) | +0.21 | 0.15 | 2026-10-08 | +26..+63 |
| quote_fallback | fast | ex_2_most_influential_events | 9 | 8 | 8 | 4 | $195 | +26 (no CI: <10 weeks) | +0.14 | 0.30 | 1121443,103466 | +17..+43 |
| quote_fallback | fast | ex_2_most_influential_weeks | 9 | 8 | 8 | 4 | $195 | +26 (no CI: <10 weeks) | +0.14 | 0.30 | 2026-10-08,2025-12-18 | +17..+43 |
| quote_fallback | fast | ex_week_2026-10-08 | 10 | 9 | 9 | 4 | $220 | +46 (no CI: <10 weeks) | +0.21 | 0.15 | 2026-10-08 | +26..+63 |
| quote_fallback | fast | ex_holiday_2025 | 9 | 8 | 8 | 4 | $201 | +190 (no CI: <10 weeks) | +0.94 | 0.20 | weeks ending 2025-12-04..2026-01-01 | +22..+207 |
| quote_fallback | fast | pre_2026-04-10 | 4 | 4 | 3 | 3 | $95 | +13 (no CI: <10 weeks) | +0.14 | 0.62 |  | -6..+30 |
| quote_fallback | fast | post_2026-04-10 | 7 | 6 | 7 | 2 | $173 | +201 (no CI: <10 weeks) | +1.16 | 0.0312 |  | +33..+197 |
| quote_fallback | fast | tape_fills_only | 5 | 5 | 4 | 5 | $118 | +162 (no CI: <10 weeks) | +1.37 | 0.56 |  | -6..+179 |
| quote_fallback | fast | no_tape_fill_only | 6 | 6 | 6 | 0 | $150 | +52 (no CI: <10 weeks) | +0.35 | 0.0312 |  | +33..+49 |
| quote_fallback | fast | repricing_after_decision | 4 | 4 | 4 | 1 | $123 | +203 (no CI: <10 weeks) | +1.65 | 0.12 | decisions followed by the day's largest repricing | +35..+197 |
| quote_fallback | fast | ex_repricing_after_decision | 7 | 6 | 6 | 4 | $145 | +11 (no CI: <10 weeks) | +0.08 | 0.69 |  | +4..+28 |
| quote_fallback | fast | rank=1 | 7 | 7 | 6 | 3 | $170 | +31 (no CI: <10 weeks) | +0.18 | 0.34 |  | +11..+48 |
| quote_fallback | fast | rank=2 | 4 | 4 | 4 | 2 | $98 | +183 (no CI: <10 weeks) | +1.87 | 0.12 |  | +15..+183 |
| quote_fallback | kworb | all | 13 | 11 | 12 | 4 | $343 | +188 (-150..+526) | +0.55 (-0.18..+1.28) | 0.16 |  | +36..+213 |
| quote_fallback | kworb | ex_top2_events | 12 | 10 | 11 | 3 | $243 | +36 (-41..+114) | +0.15 (-0.16..+0.46) | 0.32 | two largest events by taker volume | +23..+62 |
| quote_fallback | kworb | ex_largest_position | 12 | 10 | 11 | 3 | $243 | +36 (-41..+114) | +0.15 (-0.16..+0.46) | 0.32 | market 972970 dk6 pnl $+152 | +23..+62 |
| quote_fallback | kworb | ex_largest_market | 12 | 10 | 11 | 3 | $243 | +36 (-41..+114) | +0.15 (-0.16..+0.46) | 0.32 | market 972970 | +23..+62 |
| quote_fallback | kworb | ex_largest_week | 12 | 10 | 11 | 3 | $243 | +36 (-41..+114) | +0.15 (-0.16..+0.46) | 0.32 | 2025-12-25 | +23..+62 |
| quote_fallback | kworb | ex_2_most_influential_events | 11 | 9 | 11 | 3 | $218 | +62 (no CI: <10 weeks) | +0.28 | 0.0039 | 111963,1121443 | +48..+60 |
| quote_fallback | kworb | ex_2_most_influential_weeks | 11 | 9 | 11 | 3 | $218 | +62 (no CI: <10 weeks) | +0.28 | 0.0039 | 2025-12-25,2026-10-08 | +48..+60 |
| quote_fallback | kworb | ex_week_2026-10-08 | 12 | 10 | 12 | 4 | $318 | +213 (-116..+542) | +0.67 (-0.01..+1.35) | 0.0020 | 2026-10-08 | +62..+212 |
| quote_fallback | kworb | ex_holiday_2025 | 11 | 9 | 10 | 2 | $239 | +35 (no CI: <10 weeks) | +0.15 | 0.34 | weeks ending 2025-12-04..2026-01-01 | +22..+60 |
| quote_fallback | kworb | pre_2026-04-10 | 3 | 3 | 3 | 3 | $116 | +158 (no CI: <10 weeks) | +1.37 | 0.25 |  | +7..+157 |
| quote_fallback | kworb | post_2026-04-10 | 10 | 8 | 9 | 1 | $227 | +30 (no CI: <10 weeks) | +0.13 | 0.42 |  | +16..+55 |
| quote_fallback | kworb | tape_fills_only | 4 | 4 | 4 | 4 | $118 | +159 (no CI: <10 weeks) | +1.34 | 0.12 |  | +7..+158 |
| quote_fallback | kworb | no_tape_fill_only | 9 | 8 | 8 | 0 | $225 | +29 (no CI: <10 weeks) | +0.13 | 0.42 |  | +16..+55 |
| quote_fallback | kworb | repricing_after_decision | 1 | 1 | 1 | 0 | $25 | +9 (no CI: <10 weeks) | +0.37 |  | decisions followed by the day's largest repricing |  |
| quote_fallback | kworb | ex_repricing_after_decision | 12 | 10 | 11 | 4 | $318 | +179 (-166..+523) | +0.56 (-0.23..+1.35) | 0.23 |  | +27..+204 |
| quote_fallback | kworb | rank=1 | 9 | 9 | 9 | 4 | $243 | +190 (no CI: <10 weeks) | +0.78 | 0.0039 |  | +38..+189 |
| quote_fallback | kworb | rank=2 | 4 | 4 | 3 | 0 | $100 | -2 (no CI: <10 weeks) | -0.02 | 1.00 |  | -14..+23 |
| exec_fallback | fast | all | 21 | 16 | 15 | 16 | $524 | +176 (-186..+537) | +0.34 (-0.35..+1.03) | 0.40 |  | +10..+200 |
| exec_fallback | fast | ex_top2_events | 19 | 15 | 14 | 14 | $490 | +200 (-155..+556) | +0.41 (-0.32..+1.14) | 0.14 | two largest events by taker volume | +35..+217 |
| exec_fallback | fast | ex_largest_position | 20 | 16 | 14 | 15 | $476 | +7 (-80..+95) | +0.02 (-0.17..+0.20) | 0.87 | market 5219996 dk6 pnl $+168 | -9..+32 |
| exec_fallback | fast | ex_largest_market | 20 | 16 | 14 | 15 | $476 | +7 (-80..+95) | +0.02 (-0.17..+0.20) | 0.88 | market 5219996 | -9..+32 |
| exec_fallback | fast | ex_largest_week | 19 | 15 | 14 | 14 | $473 | +10 (-78..+98) | +0.02 (-0.17..+0.21) | 0.81 | 2026-10-08 | -6..+35 |
| exec_fallback | fast | ex_2_most_influential_events | 17 | 14 | 13 | 12 | $440 | +35 (-32..+102) | +0.08 (-0.08..+0.24) | 0.28 | 1121443,111963 | +18..+52 |
| exec_fallback | fast | ex_2_most_influential_weeks | 17 | 14 | 13 | 12 | $440 | +35 (-32..+102) | +0.08 (-0.08..+0.24) | 0.28 | 2026-10-08,2025-12-25 | +18..+52 |
| exec_fallback | fast | ex_week_2026-10-08 | 19 | 15 | 14 | 14 | $473 | +10 (-78..+98) | +0.02 (-0.17..+0.21) | 0.81 | 2026-10-08 | -6..+35 |
| exec_fallback | fast | ex_holiday_2025 | 16 | 12 | 11 | 11 | $429 | +189 (-177..+555) | +0.44 (-0.43..+1.31) | 0.23 | weeks ending 2025-12-04..2026-01-01 | +24..+206 |
| exec_fallback | fast | pre_2026-04-10 | 8 | 7 | 6 | 8 | $223 | -8 (no CI: <10 weeks) | -0.04 | 0.88 |  | -25..+16 |
| exec_fallback | fast | post_2026-04-10 | 13 | 9 | 9 | 8 | $300 | +184 (no CI: <10 weeks) | +0.61 | 0.18 |  | +18..+196 |
| exec_fallback | fast | tape_fills_only | 16 | 12 | 10 | 16 | $399 | +143 (-235..+521) | +0.36 (-0.59..+1.31) | 0.71 |  | -23..+167 |
| exec_fallback | fast | no_tape_fill_only | 5 | 5 | 5 | 0 | $125 | +33 (no CI: <10 weeks) | +0.26 | 0.0625 |  | +24..+29 |
| exec_fallback | fast | repricing_after_decision | 7 | 6 | 4 | 5 | $107 | +183 (no CI: <10 weeks) | +1.72 | 0.12 | decisions followed by the day's largest repricing | +18..+186 |
| exec_fallback | fast | ex_repricing_after_decision | 14 | 12 | 11 | 11 | $417 | -7 (-105..+90) | -0.02 (-0.25..+0.22) | 0.88 |  | -24..+23 |
| exec_fallback | fast | rank=1 | 15 | 13 | 11 | 12 | $420 | -2 (-90..+85) | -0.01 (-0.21..+0.20) | 0.95 |  | -19..+22 |
| exec_fallback | fast | rank=2 | 6 | 4 | 4 | 4 | $103 | +178 (no CI: <10 weeks) | +1.72 | 0.25 |  | +13..+180 |
| exec_fallback | kworb | all | 16 | 13 | 15 | 7 | $351 | +189 (-142..+521) | +0.54 (-0.15..+1.23) | 0.15 |  | +38..+215 |
| exec_fallback | kworb | ex_top2_events | 15 | 12 | 14 | 6 | $251 | +38 (-38..+113) | +0.15 (-0.14..+0.44) | 0.31 | two largest events by taker volume | +24..+63 |
| exec_fallback | kworb | ex_largest_position | 15 | 12 | 14 | 6 | $251 | +38 (-38..+113) | +0.15 (-0.14..+0.44) | 0.31 | market 972970 dk6 pnl $+152 | +24..+63 |
| exec_fallback | kworb | ex_largest_market | 15 | 12 | 14 | 6 | $251 | +38 (-38..+113) | +0.15 (-0.14..+0.44) | 0.31 | market 972970 | +24..+63 |
| exec_fallback | kworb | ex_largest_week | 15 | 12 | 14 | 6 | $251 | +38 (-38..+113) | +0.15 (-0.14..+0.44) | 0.31 | 2025-12-25 | +24..+63 |
| exec_fallback | kworb | ex_2_most_influential_events | 14 | 11 | 14 | 6 | $226 | +63 (+29..+97) | +0.28 (+0.19..+0.36) | 0.0010 | 111963,1121443 | +49..+63 |
| exec_fallback | kworb | ex_2_most_influential_weeks | 14 | 11 | 14 | 6 | $226 | +63 (+29..+97) | +0.28 (+0.19..+0.36) | 0.0010 | 2025-12-25,2026-10-08 | +49..+63 |
| exec_fallback | kworb | ex_week_2026-10-08 | 15 | 12 | 15 | 7 | $326 | +215 (-108..+537) | +0.66 (+0.01..+1.30) | 0.0005 | 2026-10-08 | +63..+214 |
| exec_fallback | kworb | ex_holiday_2025 | 14 | 11 | 13 | 5 | $246 | +37 (-40..+113) | +0.15 (-0.15..+0.45) | 0.32 | weeks ending 2025-12-04..2026-01-01 | +23..+62 |
| exec_fallback | kworb | pre_2026-04-10 | 4 | 4 | 4 | 4 | $122 | +159 (no CI: <10 weeks) | +1.31 | 0.12 |  | +8..+158 |
| exec_fallback | kworb | post_2026-04-10 | 12 | 9 | 11 | 3 | $229 | +30 (no CI: <10 weeks) | +0.13 | 0.41 |  | +16..+55 |
| exec_fallback | kworb | tape_fills_only | 7 | 7 | 7 | 7 | $126 | +160 (no CI: <10 weeks) | +1.27 | 0.0156 |  | +8..+160 |
| exec_fallback | kworb | no_tape_fill_only | 9 | 8 | 8 | 0 | $225 | +29 (no CI: <10 weeks) | +0.13 | 0.42 |  | +16..+55 |
| exec_fallback | kworb | repricing_after_decision | 2 | 1 | 2 | 1 | $25 | +9 (no CI: <10 weeks) | +0.37 |  | decisions followed by the day's largest repricing |  |
| exec_fallback | kworb | ex_repricing_after_decision | 14 | 12 | 13 | 6 | $325 | +180 (-156..+516) | +0.55 (-0.20..+1.31) | 0.22 |  | +29..+205 |
| exec_fallback | kworb | rank=1 | 10 | 10 | 10 | 5 | $249 | +191 (-143..+525) | +0.77 (-0.01..+1.54) | 0.0020 |  | +39..+191 |
| exec_fallback | kworb | rank=2 | 6 | 6 | 5 | 2 | $101 | -2 (no CI: <10 weeks) | -0.01 | 1.00 |  | -14..+24 |

By days_known of entry (threshold 0.05; trades / wins / stake / P&L $; no intervals, every cell has few weeks):

| rule | feed | dk=0 | dk=1 | dk=2 | dk=3 | dk=4 | dk=5 | dk=6 |
|---|---|---|---|---|---|---|---|---|
| primary | fast | 1 / 1 / $11 / +6 | - | 1 / 0 / $17 / -17 | - | - | 2 / 2 / $42 / +5 | 1 / 1 / $48 / +168 |
| primary | kworb | 1 / 1 / $11 / +6 | - | - | 1 / 1 / $2 / +0 | 1 / 1 / $4 / +1 | - | 1 / 1 / $100 / +152 |
| exec | fast | 1 / 1 / $11 / +6 | 3 / 2 / $20 / +6 | 3 / 1 / $136 / -19 | 2 / 1 / $6 / +3 | 2 / 1 / $130 / -23 | 2 / 2 / $42 / +5 | 3 / 2 / $54 / +166 |
| exec | kworb | 1 / 1 / $11 / +6 | - | 1 / 1 / $6 / +1 | 1 / 1 / $2 / +0 | 2 / 2 / $6 / +1 | 1 / 1 / $0 / +0 | 1 / 1 / $100 / +152 |
| quote_fallback | fast | 1 / 1 / $11 / +6 | - | 2 / 1 / $42 / -11 | 1 / 1 / $25 / +8 | 2 / 2 / $50 / +26 | 4 / 4 / $92 / +17 | 1 / 1 / $48 / +168 |
| quote_fallback | kworb | 1 / 1 / $11 / +6 | - | 2 / 2 / $50 / +19 | 5 / 5 / $102 / +29 | 3 / 3 / $54 / +8 | 1 / 0 / $25 / -25 | 1 / 1 / $100 / +152 |
| exec_fallback | fast | 1 / 1 / $11 / +6 | 3 / 2 / $20 / +6 | 4 / 2 / $161 / -13 | 3 / 2 / $31 / +11 | 3 / 2 / $155 / -17 | 4 / 4 / $92 / +17 | 3 / 2 / $54 / +166 |
| exec_fallback | kworb | 1 / 1 / $11 / +6 | - | 3 / 3 / $56 / +20 | 5 / 5 / $102 / +29 | 4 / 4 / $56 / +8 | 2 / 1 / $25 / -25 | 1 / 1 / $100 / +152 |

## 6. Largest positions (threshold 0.05, base timing)

**Rule `primary`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 1121443 | 2026-10-08 | 2 | Nicole Kidman - ADÉLA | 6 | 0.584 | 0.196 | 0.221 | tape | 1 | 13 | 47.7 | +168.3 | yes |
| kworb | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 6 | 0.755 | 0.435 | 0.398 | tape | 8 | 20 | 100.0 | +151.6 |  |
| kworb | 153446 | 2026-01-15 | 1 | End of Beginning - Djo | 0 | 0.779 | 0.655 | 0.671 | tape | 3 | 28 | 11.3 | +5.5 |  |
| fast | 153446 | 2026-01-15 | 1 | End of Beginning - Djo | 0 | 0.776 | 0.655 | 0.671 | tape | 3 | 28 | 11.3 | +5.5 |  |
| fast | 98168 | 2025-12-11 | 1 | The Fate of Ophelia - Taylor Swi | 5 | 0.953 | 0.859 | 0.898 | tape | 1 | 17 | 42.1 | +4.8 |  |
| kworb | 103466 | 2025-12-18 | 1 | The Fate of Ophelia - Taylor Swi | 4 | 0.895 | 0.755 | 0.796 | tape | 2 | 18 | 4.5 | +1.2 |  |
| kworb | 1325775 | 2026-11-12 | 1 | BbY WOW - KAROL G, Judeline, rus | 3 | 0.936 | 0.855 | 0.876 | tape | 2 | 37 | 2.5 | +0.3 |  |
| fast | 887100 | 2026-08-27 | 2 | Loser - Tame Impala | 5 | 0.930 | 0.815 | 0.820 | tape | 1 | 53 | 0.3 | +0.1 |  |

**Rule `primary`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 235086 | 2026-03-05 | 1 | DtMF - Bad Bunny | 2 | 0.873 | 0.730 | 0.800 | tape | 3 | 2 | 16.8 | -16.8 |  |

**Rule `exec_fallback`: 10 largest wins**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 1121443 | 2026-10-08 | 2 | Nicole Kidman - ADÉLA | 6 | 0.584 | 0.196 | 0.221 | tape | 1 | 13 | 47.7 | +168.3 | yes |
| kworb | 111963 | 2025-12-25 | 1 | Last Christmas - Wham! | 6 | 0.755 | 0.435 | 0.398 | tape | 8 | 20 | 100.0 | +151.6 |  |
| fast | 139458 | 2026-01-08 | 1 | End of Beginning - Djo | 2 | 0.915 | 0.875 | 0.858 | tape | 7 | 32 | 100.0 | +16.6 |  |
| kworb | 1325776 | 2026-11-12 | 2 | Housewife - Tate McRae | 2 | 0.750 | 0.590 | 0.662 | no_tape_fill | 0 |  | 25.0 | +12.7 |  |
| kworb | 1289315 | 2026-11-05 | 1 | Housewife - Tate McRae | 3 | 0.786 | 0.700 | 0.730 | no_tape_fill | 0 |  | 25.0 | +9.2 | yes |
| fast | 966689 | 2026-09-10 | 2 | Earrings - Malcolm Todd | 5 | 0.786 | 0.705 | 0.735 | no_tape_fill | 0 |  | 25.0 | +8.9 | yes |
| fast | 563394 | 2026-06-11 | 1 | hate that i made you love me - A | 3 | 0.812 | 0.732 | 0.761 | no_tape_fill | 0 |  | 25.0 | +7.8 |  |
| kworb | 1082041 | 2026-10-01 | 2 | BbY WOW - KAROL G, Judeline, rus | 3 | 0.889 | 0.740 | 0.770 | no_tape_fill | 0 |  | 25.0 | +7.4 |  |
| fast | 1289315 | 2026-11-05 | 1 | Housewife - Tate McRae | 4 | 0.986 | 0.925 | 0.936 | tape | 1 | 8 | 100.0 | +6.8 |  |
| kworb | 365062 | 2026-04-16 | 1 | SWIM - BTS | 2 | 0.868 | 0.765 | 0.795 | no_tape_fill | 0 |  | 25.0 | +6.4 |  |

**Rule `exec_fallback`: 10 largest losses**

| feed | event | week | rank | song | dk | p_model | mid | price paid | source | fills | min after decision | stake $ | P&L $ | repricing after decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 111963 | 2025-12-25 | 1 | All I Want For Christmas Is You  | 4 | 0.476 | 0.535 | 0.345 | tape | 5 | 24 | 30.0 | -30.0 |  |
| kworb | 1121443 | 2026-10-08 | 2 | Patient Zero - Taylor Swift | 5 | 0.923 | 0.783 | 0.813 | no_tape_fill | 0 |  | 25.0 | -25.0 |  |
| fast | 1289315 | 2026-11-05 | 1 | BbY WOW - KAROL G, Judeline, rus | 2 | 0.472 | 0.545 | 0.205 | tape | 8 | 23 | 18.8 | -18.9 |  |
| fast | 235086 | 2026-03-05 | 1 | DtMF - Bad Bunny | 2 | 0.873 | 0.730 | 0.800 | tape | 3 | 2 | 16.8 | -16.8 |  |
| fast | 1121443 | 2026-10-08 | 2 | Patient Zero - Taylor Swift | 6 | 0.393 | 0.764 | 0.190 | tape | 1 | 22 | 2.9 | -2.9 | yes |
| fast | 887100 | 2026-08-27 | 2 | Earrings - Malcolm Todd | 3 | 0.424 | 0.375 | 0.098 | tape | 2 | 15 | 2.5 | -2.5 | yes |
| fast | 1325775 | 2026-11-12 | 1 | Housewife - Tate McRae | 1 | 0.770 | 0.815 | 0.560 | tape | 1 | 13 | 0.2 | -0.3 | yes |

## 7. Stream cells that are not point-in-time masked

`approx_policy="mask"` now removes: in-week `derived_approx` cells; `derived_approx` cells of earlier weeks until their interpolation window (week end + 14 days) is knowable; and replaces the one restated cell (2025-12-24 Last Christmas) by the value kworb printed.

| cells | feed | log loss model | diff vs mid (95% CI) | primary rule | quote_fallback rule |
|---|---|---|---|---|---|
| keep | fast | 0.0509 | -0.0049 (-0.0074..-0.0023) | 5 trades, $+162 on $118 | 11 trades, $+214 on $268 |
| keep | kworb | 0.0511 | -0.0011 (-0.0091..+0.0070) | 4 trades, $+159 on $118 | 13 trades, $+188 on $343 |
| keep | both | 0.0510 | -0.0029 (-0.0081..+0.0023) |  |  |
| mask | fast | 0.0505 | -0.0052 (-0.0082..-0.0022) | 6 trades, $+217 on $120 | 13 trades, $+276 on $295 |
| mask | kworb | 0.0511 | -0.0010 (-0.0097..+0.0077) | 4 trades, $+159 on $120 | 15 trades, $+181 on $395 |
| mask | both | 0.0508 | -0.0030 (-0.0088..+0.0027) |  |  |

Predictions that move by more than 0.01 when masked: 140 of 7311 (26 events); largest change 0.326.

## 8. Nested variants of the model (coherent rows, base timing)

| variant | feed | log loss | diff vs mid (95% CI) | p |
|---|---|---|---|---|
| full model | fast | 0.0509 | -0.0049 (-0.0074..-0.0023) | 0.0007 |
| full model | kworb | 0.0511 | -0.0011 (-0.0091..+0.0070) | 0.98 |
| full model | both | 0.0510 | -0.0029 (-0.0081..+0.0023) | 0.32 |
| mid_only | fast | 0.0561 | +0.0004 (-0.0040..+0.0047) | 0.97 |
| mid_only | kworb | 0.0539 | +0.0018 (-0.0052..+0.0088) | 0.95 |
| mid_only | both | 0.0550 | +0.0011 (-0.0046..+0.0068) | 0.96 |

## 9. Calibration (coherent rows, model bins)

A market appears on up to 7 decision days: `markets` is the number of distinct markets, and the test uses one observation per market (binomial p of the number of winning markets against the mean probability).

| feed | bin | rows | weeks | events | markets | mean p | row win rate | winning markets | binomial p |
|---|---|---|---|---|---|---|---|---|---|
| fast | [0.0, 0.02) | 2035 | 48 | 63 | 482 | 0.002 | 0.002 | 2/482 | 0.23 |
| fast | [0.02, 0.05) | 44 | 21 | 23 | 39 | 0.029 | 0.000 | 0/39 | 0.63 |
| fast | [0.05, 0.1) | 25 | 16 | 18 | 24 | 0.072 | 0.040 | 1/24 | 1.00 |
| fast | [0.1, 0.2) | 17 | 11 | 11 | 16 | 0.154 | 0.118 | 1/16 | 0.49 |
| fast | [0.2, 0.3) | 12 | 8 | 8 | 10 | 0.245 | 0.417 | 4/10 | 0.27 |
| fast | [0.3, 0.4) | 12 | 8 | 8 | 9 | 0.345 | 0.667 | 6/9 | 0.0722 |
| fast | [0.4, 0.5) | 13 | 9 | 10 | 11 | 0.454 | 0.231 | 2/11 | 0.13 |
| fast | [0.5, 0.6) | 13 | 9 | 10 | 11 | 0.558 | 0.538 | 7/11 | 0.76 |
| fast | [0.6, 0.7) | 7 | 6 | 6 | 6 | 0.648 | 0.286 | 2/6 | 0.19 |
| fast | [0.7, 0.8) | 9 | 8 | 8 | 8 | 0.757 | 0.556 | 5/8 | 0.42 |
| fast | [0.8, 0.9) | 22 | 16 | 17 | 18 | 0.861 | 0.818 | 15/18 | 0.73 |
| fast | [0.9, 0.95) | 22 | 18 | 19 | 19 | 0.928 | 0.955 | 18/19 | 1.00 |
| fast | [0.95, 0.98) | 58 | 37 | 38 | 38 | 0.968 | 0.966 | 37/38 | 1.00 |
| fast | [0.98, 1.0) | 141 | 39 | 51 | 51 | 0.990 | 0.993 | 50/51 | 0.43 |
| kworb | [0.0, 0.02) | 2242 | 48 | 63 | 483 | 0.002 | 0.002 | 1/483 | 0.58 |
| kworb | [0.02, 0.05) | 48 | 24 | 26 | 44 | 0.031 | 0.021 | 1/44 | 1.00 |
| kworb | [0.05, 0.1) | 24 | 14 | 15 | 23 | 0.072 | 0.083 | 2/23 | 0.68 |
| kworb | [0.1, 0.2) | 17 | 12 | 14 | 17 | 0.142 | 0.118 | 2/17 | 1.00 |
| kworb | [0.2, 0.3) | 13 | 10 | 10 | 13 | 0.247 | 0.308 | 4/13 | 0.54 |
| kworb | [0.3, 0.4) | 12 | 8 | 9 | 10 | 0.345 | 0.333 | 3/10 | 1.00 |
| kworb | [0.4, 0.5) | 14 | 8 | 8 | 12 | 0.456 | 0.429 | 6/12 | 0.78 |
| kworb | [0.5, 0.6) | 6 | 4 | 4 | 4 | 0.569 | 0.167 | 1/4 | 0.32 |
| kworb | [0.6, 0.7) | 10 | 8 | 8 | 9 | 0.640 | 0.600 | 5/9 | 0.73 |
| kworb | [0.7, 0.8) | 10 | 9 | 10 | 10 | 0.755 | 0.600 | 6/10 | 0.27 |
| kworb | [0.8, 0.9) | 27 | 20 | 22 | 23 | 0.862 | 0.815 | 19/23 | 0.54 |
| kworb | [0.9, 0.95) | 28 | 21 | 24 | 24 | 0.929 | 0.893 | 22/24 | 0.69 |
| kworb | [0.95, 0.98) | 78 | 39 | 47 | 47 | 0.969 | 0.974 | 46/47 | 1.00 |
| kworb | [0.98, 1.0) | 139 | 39 | 51 | 52 | 0.989 | 0.993 | 51/52 | 0.47 |

## 10. Comparisons counted

- 30 `evaluate()` calls in this suite (fixed list in `backtest/report.py`): family A: 16, family B: 2, family C: 9, family D: 2, family E: 1.
- Intervals produced by these calls: 7200 (every one is in the csv tables; the tables above show a subset).
- Rows in `backtest/out/comparisons_log.csv`: 68 before this suite, 242 after (two rows per call, one per feed; the first 68 rows are the version-1 runs made before the review).
- Primary cells were declared before the version-2 runs (`backtest/evaluate.py`, `PRIMARY_RULE`): pooled coherent log-loss difference with both feeds as one weekly cluster; P&L per dollar on the kworb feed at threshold 0.05, quote trigger, tape fills only. Everything else is secondary.

## Files

`results/prob_metrics_all.csv`, `results/trade_summary_all.csv`, `results/trades_all.csv`, `results/later_mid.csv`, `results/calibration.csv`, `results/evaluate_calls.csv`, `preds.parquet` (base timing), `preds_variants/` (other timings, masked cells, nested variants).
