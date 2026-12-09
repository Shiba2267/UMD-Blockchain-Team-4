# 02 - Polymarket price calibration and microstructure (preliminary)

Scope: `polymarket-history/data/markets.csv` + `prices_<family>.csv` (+ `top10_trades.csv` as a cross-check). Data pulled 2026-11-13.
Every number below was produced by the scripts in `strategy/scripts/p02*.py`; raw tables are in `strategy/audit/02_tables/`.

## 0. Bottom line

1. **The raw price series is not a tradable price for the first 1-2 days of each market.** At event open the Yes prices of the listed songs sum to a median of 2.77 (should be ~1.0); the median event needs 18-35 hours before the sum sits inside 0.90-1.10. In that state, fills by the top-10 wallets happened a median of 0.40 away from the series when the series said 0.40-0.60. Any calibration or backtest that uses those prints will "find" a huge fake edge (shorting 10-60c songs: -19c/share at Saturday noon). After filtering to coherent books that edge is gone (+2c, CI -14c..+18c).
2. **On coherent prices the market is close to calibrated; we cannot reject calibration with this sample.** The logistic recalibration slope is above 1 in 13 of 14 sample points we looked at (direction = favourite-longshot bias) but mostly inside noise: e.g. 1.39 (se 0.25) three days before resolution, 0.95 (se 0.14) at Monday 12:00 UTC, 1.12 (se 0.14) at Wednesday 12:00 UTC. These points reuse the same 51 weeks, so they are not 14 independent confirmations.
3. **H3 as written ("buy the favourite, guaranteed win") is not supported.** Buying the favourite at the series price earned between -5.9c and +4.4c per share on rank-1 markets depending on the day; every confidence interval spans zero except Thursday 12:00 (+2.5c, CI +0.2..+4.2c, 123 events, 2 losses). At Monday 12:00 the rank-1 favourite lost 13 of 81 times (16%) against 10% implied, and three favourites priced at 0.90+ lost.
4. **Minimum detectable edge is large.** With ~51 independent weeks, we need roughly a 4.5-5c/share true edge on 0.90-0.98 favourites, and 19-28c on mid-priced songs, to detect it 80% of the time. Calibration alone will not prove a strategy; the edge has to come from our own stream data (H1/H2), with the market price as the benchmark.
5. **Prices move in jumps, on a UTC clock, and jumps partly reverse.** 83% of hourly squared price variation comes from moves of 10c or more. For Spotify markets the 14:00-14:59 UTC hour has a 5c+ move in 17.5% of event-hours versus 4-8% for most other hours, in both US winter and summer time (so it is a UTC-clocked data release, not US-clocked traders). After a 5c+ one-hour move, the price gives back 1.0c in the next hour and 2.5c over the next day on average (CI -3.6c..-1.2c), about 20% of the move.
6. **Upsets are front-loaded.** On coherent prices the rank-1 favourite lost 16% of the time on Monday noon, 5% on Wednesday noon, 1.6% on Thursday noon. Of the 15 rank-1 weeks where the Monday or Wednesday favourite lost, 6 were two runs of three consecutive weeks on Spotify Global with the same losing favourite (December, March), 6 had "Choosin' Texas" as the losing favourite, and 2 were won by the unpriced "Other" bucket.

## 1. Data and definitions

| item | value |
|---|---|
| events | 188 (182 resolved, 6 still open on pull date and excluded) |
| resolved events by family/rank | Billboard #1 42, #2 18; Spotify Global #1 47, #2 15; Spotify US #1 45, #2 15 |
| markets in `markets.csv` | 3,496; 1,543 with `volume_shares > 0`; 1,622 with a price history |
| independent weeks (ISO week of resolution) | 51 |
| price rows | 1.63M, median spacing 600s, max gap 12,054s, no duplicates |

Checks that changed how the data must be used:

- **Use "has a price history", not `volume_shares > 0`, as the universe.** 79 markets have prices but zero recorded volume, and 4 of them were winners (the README's filter would drop them). 9 winners have zero volume.
- **5 rank-1 events were won by "Other", which has no price history** (Spotify Global 2026-03-06 and 2026-03-20, Spotify US 2026-03-06 and 2026-10-17, Billboard 2026-06-10). In those events every priced song lost. They are kept in all tables.
- **`week_end_date` is not a usable time anchor.** The winner's close time ranges from 98h before to 89h after `week_end_date` on Billboard, and -8h to +55h on Spotify. I use two anchors instead:
  - `t_res` = close time of the winning market (formal resolution).
  - `A` = 00:00 UTC of the Friday after the tracking week. Spotify: the Friday on or before `t_res`. Billboard: chart date parsed from the title ("Week of January 17") minus 8 days. The tracking week is the 7 days before `A`. This Billboard mapping (tracking Fri X-15..Thu X-9, published Mon X-5) is my assumption from the standard Billboard schedule; it matches the market open dates for late-2026 events but I could not verify it from repo data.
- **Sample points.** `res-<h>`: h before `t_res` (7d,5d,3d,2d,1d,12h,6h,1h). `cal-T1..T6`: 12:00 UTC on Sat..Thu of the tracking week; `cal-T7_Fri00` = A; `cal-P1_Fri12`; Billboard also `P2_Sat12`, `P3_Sun12`, `P4_Mon12` (post-tracking, pre-publication). Prices are taken as-of from the last complete 10-minute bin before the sample time (no look-ahead); a market whose series ended more than an hour earlier is dropped.
- **Coherent filter.** An event-time is "coherent" when the Yes prices of its listed songs sum to 0.90-1.10. This is known at the time, so filtering on it is legitimate. Unless stated, tables below use coherent samples.
- **Confidence intervals** are cluster bootstraps (4,000 draws). Pooled tables cluster by ISO week of resolution (ties Global/US/#1/#2 of the same week together); per-family tables cluster by event. Where a bucket had zero losses the bootstrap interval only reflects price variation and is too narrow; treat "0 losses in n" with the rule of three (true loss rate could be up to about 3/n).
- **I did not use "hours before the market became decided" as a horizon.** That stopping time is defined from the price path and mechanically makes winners look underpriced.

## 2. The early-price trap (most important data issue)

Sum of Yes prices over listed songs, by hours since the event opened (188 events):

| hours since open | median sum | 10th pct | 90th pct |
|---|---|---|---|
| 0 | 2.77 | 1.29 | 4.62 |
| 6 | 1.45 | 0.99 | 3.33 |
| 12 | 1.15 | 0.94 | 2.84 |
| 24 | 1.05 | 0.86 | 1.76 |
| 48 | 1.02 | 0.90 | 1.26 |
| 72 | 1.01 | 0.94 | 1.10 |
| 96 | 1.01 | 0.97 | 1.05 |

- 56% of markets print their first price between 0.45 and 0.55 (12% exactly 0.50), which is what a midpoint of an empty or very wide book looks like.
- Hours from open until the sum stays inside 0.90-1.10 for 6 straight hours: median 18h (Billboard #1), 18.5h (Spotify Global #1), 27h (Spotify US #1), 20-35h for the #2 markets; 90th percentile 59-87h. 4 events never get there.
- Share of events coherent at each anchor: Sat noon 40/130, Sun 87/148, Mon 105/151, Tue 133/163, Wed 155/175, Thu 165/177.
- Top-10-wallet fills versus the last series print (at least 10 minutes old), median absolute gap:

| series price | incoherent book (n fills) | coherent book (n fills) |
|---|---|---|
| under 0.02 | 0.004 (1,236) | 0.002 (6,276) |
| 0.02-0.10 | 0.020 (1,006) | 0.018 (947) |
| 0.10-0.40 | 0.190 (862) | 0.030 (571) |
| 0.40-0.60 | 0.395 (454) | 0.045 (409) |
| 0.60-0.90 | 0.065 (301) | 0.031 (782) |
| 0.90-0.98 | 0.025 (54) | 0.012 (848) |
| 0.98+ | 0.0015 (7) | 0.0035 (694) |

  The coherent-book gaps are the best spread proxy available in the repo: roughly 3-4.5c in the middle of the range, about 1.2c for 0.90-0.98 favourites, 0.2-0.35c at the tails. They include up to 10+ minutes of genuine price movement and come only from 10 large wallets, so they are a rough bound, not a measured spread.
- Effect on calibration if you do not filter: the 10-60c bucket at Saturday noon wins 12.4% against a mean price of 31.8% (edge -19.4c, CI -22.6..-14.9, n=418). With the coherent filter: 29.2% against 26.9% (edge +2.3c, CI -13.5..+18.1, n=24).

## 3. Calibration and H3

### 3.1 Calibration curve (pooled, coherent, cluster = week)

| point | bucket | n | wins | mean price | win rate | edge (win - price) | 95% CI |
|---|---|---|---|---|---|---|---|
| res-3d | under 2c | 1,080 | 0 | 0.0035 | 0.000 | -0.0035 | -0.0039..-0.0032 |
| res-3d | 2-10c | 64 | 1 | 0.042 | 0.016 | -0.026 | -0.046..+0.014 |
| res-3d | 10-40c | 19 | 4 | 0.210 | 0.211 | +0.001 | -0.155..+0.194 |
| res-3d | 60-90c | 23 | 18 | 0.767 | 0.783 | +0.015 | -0.163..+0.167 |
| res-3d | 90-98c | 61 | 60 | 0.953 | 0.984 | +0.031 | -0.010..+0.053 |
| res-3d | 98c+ | 70 | 70 | 0.989 | 1.000 | +0.011 | zero losses; see rule of three |
| Mon 12:00 | under 2c | 635 | 3 | 0.0055 | 0.0047 | -0.001 | -0.006..+0.007 |
| Mon 12:00 | 2-10c | 102 | 3 | 0.038 | 0.029 | -0.009 | -0.038..+0.031 |
| Mon 12:00 | 10-40c | 29 | 7 | 0.199 | 0.241 | +0.043 | -0.085..+0.226 |
| Mon 12:00 | 40-60c | 10 | 5 | 0.489 | 0.500 | +0.011 | -0.172..+0.260 |
| Mon 12:00 | 60-90c | 23 | 17 | 0.758 | 0.739 | -0.019 | -0.227..+0.161 |
| Mon 12:00 | 90-98c | 60 | 54 | 0.951 | 0.900 | -0.051 | -0.155..+0.031 |
| Mon 12:00 | 98c+ | 14 | 14 | 0.985 | 1.000 | +0.015 | zero losses |
| Wed 12:00 | under 2c | 1,073 | 1 | 0.0033 | 0.0009 | -0.002 | -0.004..-0.000 |
| Wed 12:00 | 2-10c | 82 | 2 | 0.039 | 0.024 | -0.015 | -0.041..+0.024 |
| Wed 12:00 | 10-40c | 21 | 4 | 0.181 | 0.190 | +0.009 | -0.128..+0.139 |
| Wed 12:00 | 60-90c | 26 | 19 | 0.785 | 0.731 | -0.054 | -0.201..+0.091 |
| Wed 12:00 | 90-98c | 51 | 50 | 0.951 | 0.980 | +0.030 | -0.014..+0.056 |
| Wed 12:00 | 98c+ | 76 | 75 | 0.991 | 0.987 | -0.004 | -0.033..+0.011 |

Reading: the only buckets with enough observations to say anything are the extremes. Mid-range buckets have 10-30 observations each; their intervals are 30c wide. Full per-family and per-rank bucket tables: `02_tables/calibration_buckets_coh.csv` (same shape, even smaller cells).

Sub-2c longshots are overpriced by about 0.2-0.35c per share at two of three points (0-3 wins in 635-1,080 markets). That is below the tick/spread and the series floor is 0.0005, so it is not a trade.

### 3.2 Logistic recalibration (slope b > 1 = favourites underpriced, longshots overpriced)

`won ~ a + b * logit(price)`, prices in (0.001, 0.999), cluster-robust by week:

| point | n | weeks | b | se | z for b=1 |
|---|---|---|---|---|---|
| res-5d | 980 | 49 | 1.23 | 0.18 | 1.32 |
| res-3d | 1,093 | 51 | 1.39 | 0.25 | 1.54 |
| res-2d | 1,131 | 51 | 1.44 | 0.18 | 2.38 |
| res-1d | 955 | 51 | 1.26 | 0.20 | 1.32 |
| res-12h | 855 | 51 | 1.22 | 0.21 | 1.04 |
| res-6h | 775 | 51 | 1.15 | 0.19 | 0.79 |
| Sat 12:00 | 325 | 26 | 1.27 | 0.18 | 1.46 |
| Sun 12:00 | 702 | 38 | 1.34 | 0.30 | 1.14 |
| Mon 12:00 | 845 | 47 | 0.95 | 0.14 | -0.37 |
| Tue 12:00 | 1,030 | 48 | 1.26 | 0.15 | 1.73 |
| Wed 12:00 | 1,116 | 51 | 1.12 | 0.14 | 0.88 |
| Thu 12:00 | 1,006 | 51 | 1.54 | 0.20 | 2.69 |
| Fri 00:00 | 923 | 51 | 1.27 | 0.20 | 1.31 |
| Fri 12:00 | 873 | 51 | 1.17 | 0.17 | 0.96 |

- The direction is consistent (13 of 14 above 1), two points exceed |z|=2. The points share the same weeks and, late in the week, the same already-decided markets, so this is weak evidence of a mild favourite-longshot bias, not a confirmed one. No multiple-testing correction was applied; with one, nothing survives.
- By family at Wed 12:00: Billboard #1 1.63 (se 0.40), Spotify US #1 1.74 (0.40), Spotify Global #1 1.20 (0.23); all three #2 markets are below or near 1 (0.74-1.05, se 0.31-0.37). At Mon 12:00 every family is between 0.80 and 1.10. Billboard at res-3d is perfectly separated (38/38 and 14/14 favourites won) so the slope is not estimable there.

### 3.3 H3: buy the favourite (highest-priced song) at the series price, no costs

| point | group | events | fav wins | mean price | win rate | edge/share | 95% CI |
|---|---|---|---|---|---|---|---|
| res-5d | rank 1 | 95 | 84 | 0.900 | 0.884 | -0.016 | -0.070..+0.031 |
| res-3d | rank 1 | 119 | 116 | 0.948 | 0.975 | +0.027 | -0.002..+0.051 |
| res-2d | rank 1 | 126 | 124 | 0.963 | 0.984 | +0.021 | -0.003..+0.040 |
| res-1d | rank 1 | 129 | 126 | 0.979 | 0.977 | -0.002 | -0.029..+0.018 |
| Sun 12:00 | rank 1 | 69 | 62 | 0.854 | 0.899 | +0.044 | -0.021..+0.102 |
| Mon 12:00 | rank 1 | 81 | 68 | 0.899 | 0.840 | -0.059 | -0.135..+0.002 |
| Tue 12:00 | rank 1 | 101 | 95 | 0.927 | 0.941 | +0.014 | -0.032..+0.054 |
| Wed 12:00 | rank 1 | 115 | 109 | 0.947 | 0.948 | +0.001 | -0.034..+0.032 |
| Thu 12:00 | rank 1 | 123 | 121 | 0.959 | 0.984 | +0.025 | +0.002..+0.042 |
| Fri 00:00 | rank 1 | 122 | 118 | 0.971 | 0.967 | -0.004 | -0.033..+0.020 |
| Mon 12:00 | rank 2 | 24 | 19 | 0.808 | 0.792 | -0.016 | -0.266..+0.156 |
| Wed 12:00 | rank 2 | 40 | 36 | 0.908 | 0.900 | -0.008 | -0.110..+0.068 |
| res-1d | rank 2 | 42 | 42 | 0.959 | 1.000 | +0.042 | zero losses in 42 |

By favourite price (all ranks pooled):

| point | fav 0.60-0.90 | fav 0.90-0.98 | fav 0.98+ |
|---|---|---|---|
| res-3d | 18/23 won, edge +0.015 | 60/61 won, edge +0.031 (CI -0.008..+0.053) | 70/70 won |
| Mon 12:00 | 17/23, edge -0.019 | 54/60, edge -0.051 (CI -0.157..+0.031) | 14/14 |
| Wed 12:00 | 19/26, edge -0.054 | 50/51, edge +0.030 (CI -0.014..+0.056) | 75/76, edge -0.004 |
| Thu 12:00 | 15/18, edge +0.022 | 42/42 | 98/98 |
| Fri 12:00 | 9/12, edge -0.059 | 31/31 | 116/117, edge -0.001 |

Verdict on H3:
- "Guaranteed win" is false: coherent rank-1 favourites lost 13/81 on Monday, 6/115 on Wednesday, 4/122 on Friday 00:00; favourites priced 0.90+ lost 3/59 on Monday and 2/80 on Tuesday.
- The 0.90-0.98 favourite bucket shows +3 to +4.5c at several late-week points with zero or one loss, but -5c on Monday. One extra loss in a 40-60 event cell moves the estimate by about 2c, and the proxy spread at that price level is about 1.2c. This is the single most promising calibration lead (late-week 0.90-0.98 favourites) and it is unproven.
- Per-family numbers (e.g. Billboard #1 favourites 38/38 at res-3d, edge +4.1c) are driven by one song: "Choosin' Texas" won 26 of 42 Billboard #1 weeks (62%). Effective sample size there is far below 42.

## 4. Brier score and log-loss by horizon (coherent samples)

Event Brier = sum over listed songs of (price - outcome)^2; uniform baseline (1/n songs) is about 0.87.

| point | events | market Brier | market log-loss | event Brier | 95% CI | mean winner price | median winner price | favourite hit rate |
|---|---|---|---|---|---|---|---|---|
| res-7d | 34 | 0.0166 | 0.061 | 0.125 | 0.048..0.233 | 0.877 | 0.971 | 0.853 |
| res-5d | 125 | 0.0170 | 0.065 | 0.142 | 0.083..0.215 | 0.846 | 0.935 | 0.880 |
| res-3d | 154 | 0.0064 | 0.028 | 0.055 | 0.020..0.101 | 0.926 | 0.976 | 0.961 |
| res-2d | 170 | 0.0050 | 0.020 | 0.043 | 0.014..0.079 | 0.944 | 0.985 | 0.965 |
| res-1d | 171 | 0.0030 | 0.015 | 0.026 | 0.005..0.057 | 0.967 | 0.990 | 0.983 |
| res-12h | 171 | 0.0032 | 0.015 | 0.028 | 0.005..0.061 | 0.965 | 0.992 | 0.988 |
| res-6h | 171 | 0.0035 | 0.015 | 0.030 | 0.006..0.065 | 0.966 | 0.994 | 0.983 |
| res-1h | 175 | 0.0000 | 0.002 | 0.0001 | 0.000..0.000 | 0.997 | 0.9995 | 1.000 |
| Sat 12:00 | 40 | 0.0253 | 0.091 | 0.206 | 0.086..0.357 | 0.779 | 0.915 | 0.825 |
| Sun 12:00 | 87 | 0.0211 | 0.082 | 0.172 | 0.095..0.269 | 0.797 | 0.923 | 0.874 |
| Mon 12:00 | 105 | 0.0269 | 0.100 | 0.224 | 0.122..0.355 | 0.800 | 0.940 | 0.829 |
| Tue 12:00 | 133 | 0.0135 | 0.051 | 0.115 | 0.067..0.169 | 0.868 | 0.965 | 0.925 |
| Wed 12:00 | 155 | 0.0103 | 0.042 | 0.089 | 0.046..0.140 | 0.909 | 0.980 | 0.936 |
| Thu 12:00 | 165 | 0.0055 | 0.022 | 0.048 | 0.022..0.077 | 0.936 | 0.986 | 0.958 |
| Fri 00:00 | 164 | 0.0050 | 0.021 | 0.043 | 0.016..0.080 | 0.953 | 0.989 | 0.963 |
| Fri 12:00 | 163 | 0.0052 | 0.022 | 0.045 | 0.016..0.086 | 0.951 | 0.990 | 0.969 |
| Billboard Sat 12:00 (post-tracking) | 57 | 0.0037 | 0.018 | 0.031 | 0.002..0.089 | 0.951 | 0.982 | 0.983 |
| Billboard Sun 12:00 | 57 | 0.0002 | 0.007 | 0.002 | 0.001..0.003 | 0.978 | 0.987 | 1.000 |
| Billboard Mon 12:00 | 56 | 0.0002 | 0.006 | 0.002 | 0.001..0.004 | 0.980 | 0.989 | 1.000 |

- Most of the uncertainty is resolved between Monday and Wednesday of the tracking week: event Brier falls from 0.22 (Mon) to 0.09 (Wed) to 0.05 (Thu). Monday is not better than Sunday on the coherent subset; the composition of coherent events changes day to day (40 on Sat, 105 on Mon, 155 on Wed), so day-to-day differences early in the week are partly a sample-mix effect.
- By Wednesday noon the median winner is priced 0.98, and 69% of coherent events already have a song at 0.95+. A strategy that only trades mid-priced songs has few opportunities after Tuesday: 3% of coherent events on Wednesday have a favourite below 0.70.
- No Brier improvement in the last 24 hours before resolution until the chart is published (0.026 at 1d, 0.030 at 6h): the residual is a handful of genuine late surprises, not gradual learning.
- Without the coherence filter everything looks much worse (event Brier 0.55 on Saturday, 0.29 on Monday, 0.14 on Wednesday). That gap is the artifact in section 2, not market inefficiency.
- Rank-2 markets are noisier than rank-1 at every point (e.g. Wed 12:00 event Brier 0.15-0.22 for #2 versus 0.04-0.07 for #1) on only 12-15 events per family.

## 5. Price dynamics

### 5.1 Momentum or mean reversion

Regression of the next change on the previous change over the same horizon, non-overlapping windows on a common clock, price at the split in 0.05-0.95, coherent books, cluster-robust by event:

| horizon | n | events | slope | se | t |
|---|---|---|---|---|---|
| 10 min | 87,742 | 180 | -0.099 | 0.027 | -3.6 |
| 1 hour | 13,716 | 171 | -0.029 | 0.029 | -1.0 |
| 6 hours | 1,974 | 145 | -0.071 | 0.052 | -1.4 |
| 1 day | 318 | 84 | -0.040 | 0.093 | -0.4 |

- No momentum at any horizon. Mild negative autocorrelation at 10 minutes (bounce between quote midpoint and trade prints, most likely), nothing distinguishable from a random walk at 1h/6h/1d.
- Without the coherence filter the slopes are -0.33 (10m), -0.19 (1h), -0.11 (6h): that "mean reversion" is empty-book midpoints snapping around, not a signal.
- By family at 6h: Billboard -0.17 (se 0.09), Spotify US -0.07 (0.09), Spotify Global +0.04 (0.05). Not significant.

### 5.2 Jump sizes (coherent, start price 0.05-0.95)

| window | share with no change | median abs move | 90th pct | 95th pct | 99th pct | share 5c+ | share 10c+ |
|---|---|---|---|---|---|---|---|
| 10 min | 60% | 0.000 | 0.020 | 0.036 | 0.125 | 3.6% | 1.4% |
| 1 hour | 37% | 0.005 | 0.058 | 0.102 | 0.280 | 11.8% | 5.2% |

Moves of 5c or more carry 94% of hourly squared variation; moves of 10c or more carry 83%. Prices sit still and then gap. A strategy has to be positioned before the information arrives; reacting within the hour means paying the post-jump price.

### 5.3 When jumps happen

Unit: event-hour with a coherent book; "jump" = the largest one-hour move of any song in the event is 5c or more. 1,505 such event-hours out of 24,502 (Billboard 505/9,965 = 5.1%, Spotify Global 507/7,459 = 6.8%, Spotify US 493/7,078 = 7.0%).

Spotify (Global + US), by UTC hour: other hours 3.6-8.3%; **13:00 11.3%, 14:00 17.5%, 15:00 9.8%**. The 14:00 UTC peak is present in both DST regimes (20.5% in US winter time, 16.2% in US summer time; 13:00 is 12.6%/10.7%; 15:00 is 11.4%/9.1%), so it is tied to UTC. Looking at the largest 5c+ move of each event-day, 14:00 UTC is the modal hour in both regimes (26 of 111 in winter, 43 of 232 in summer). This is consistent with a daily data release around 14:00-15:00 UTC; the repo data cannot tell me what that release is. Confirming the actual publication time of the Spotify daily chart (and of the kworb-style mirrors) is a data gap.

Spotify, by day (UTC):

| day | event-hours | 5c+ jumps | rate | share of squared variation |
|---|---|---|---|---|
| Fri | 2,034 | 73 | 3.6% | 16% |
| Sat | 739 | 139 | 18.8% | 16% |
| Sun | 1,626 | 191 | 11.7% | 16% |
| Mon | 2,095 | 206 | 9.8% | 14% |
| Tue | 2,519 | 191 | 7.6% | 21% |
| Wed | 2,717 | 112 | 4.1% | 7% |
| Thu | 2,807 | 88 | 3.1% | 9% |

Saturday through Tuesday is when Spotify markets are repriced (the first one to four daily prints of the tracking week). Friday's share is mostly the resolution jump.

Billboard: no sharp clock. Rates are 3.4-6.9% across days, highest Tue-Thu (6.0-6.9%); hours 14:00 UTC (8.2%), 20:00 UTC (7.3%) and 08:00 UTC (7.0%) are mildly elevated. Monday carries 21% of squared variation (publication day). With 62 events this is too thin to call a schedule.

### 5.4 After a jump

Market-level 5c+ one-hour moves (n=1,828 in 145 events, mean size 12.7c); continuation = sign(jump) x later change:

| subset | next 1h | next 6h | next 1d |
|---|---|---|---|
| all | -0.010 (CI -0.015..-0.005) | -0.018 (-0.026..-0.010) | -0.025 (-0.036..-0.012) |
| jump 10c+ (n=804, mean 19.9c) | -0.017 (-0.026..-0.007) | -0.035 (-0.049..-0.020) | -0.046 (-0.068..-0.024) |
| rank 1 only (n=1,071) | -0.006 (-0.012..+0.000) | -0.012 (-0.022..-0.001) | -0.020 (-0.038..-0.003) |
| up jumps | -0.011 | -0.023 | -0.026 |
| down jumps | -0.009 | -0.013 | -0.024 |

Jumps give back roughly 20% on average, in all three families. Caveats before anyone trades this: (a) selecting on a large move in a noisy series produces reversal mechanically when part of the move is a stale or one-sided quote; (b) the average give-back (2.5c on a 12.7c move) is smaller than the mid-range spread proxy (3-4.5c); (c) 45-53% of jumps continue. One documented case shows what is behind some of these: Billboard #1, week of October 17 2026 - one wallet bought about 760 shares of "Choosin' Texas" between 08:04 and 08:22 UTC on Oct 5 and the series went from 0.375 to 0.885-0.948 for six hours while "Patient Zero" printed 0.002; by 16:00 UTC it was back to 0.106 / 0.858, and "Patient Zero" won. Sub-$1,000 flow can move these prices by 50c.

## 6. How often does the mid-week favourite lose?

Coherent prices, rank-1 events (all three families), Clopper-Pearson intervals on the loss rate:

| point | events | favourite lost | loss rate | 95% CI | mean fav price | lost when fav 0.90+ | lost when fav under 0.70 |
|---|---|---|---|---|---|---|---|
| Sat 12:00 | 34 | 6 | 17.6% | 6.8-34.5% | 0.848 | 0/20 | 3/5 |
| Sun 12:00 | 69 | 7 | 10.1% | 4.2-19.8% | 0.854 | 0/42 | 5/15 |
| Mon 12:00 | 81 | 13 | 16.0% | 8.8-25.9% | 0.899 | 3/59 | 5/8 |
| Tue 12:00 | 101 | 6 | 5.9% | 2.2-12.5% | 0.927 | 2/80 | 1/4 |
| Wed 12:00 | 115 | 6 | 5.2% | 1.9-11.0% | 0.947 | 0/98 | 2/3 |
| Thu 12:00 | 123 | 2 | 1.6% | 0.2-5.8% | 0.959 | 0/109 | 1/3 |
| Fri 00:00 | 122 | 4 | 3.3% | 0.9-8.2% | 0.971 | 1/113 | 2/2 |
| Fri 12:00 | 123 | 4 | 3.3% | 0.9-8.1% | 0.968 | 1/114 | 1/3 |
| Billboard Sat/Sun/Mon 12:00 (post-tracking) | 40 | 1 / 0 / 0 | 2.5% / 0% / 0% | up to 13% / 9% / 9% | 0.962 / 0.978 / 0.986 | 0/36, 0/39, 0/40 | - |

Rank-2: Monday 5/24 lost (21%), Wednesday 4/40 (10%), Thursday 5/42 (12%), Friday 00:00 2/42 (5%). Rank-2 favourites at 0.90+ lost 3/15 on Monday and 2/29 on Wednesday.

By family on Wednesday 12:00: Billboard #1 1/28, Spotify Global #1 3/46, Spotify US #1 2/41. Family differences are not distinguishable.

Without the coherence filter the rank-1 Monday loss rate is 24/108 (22%) and Saturday 28/94 (30%); much of that is fake favourites in incoherent books.

### What the losing weeks looked like

15 rank-1 events had a losing favourite at Monday or Wednesday noon (coherent). Table: `02_tables/upset_events.csv`; anchor-by-anchor paths in `02_tables/out_upsets.txt`.

| family | week end | favourite then (price) | winner (price then) | crossover |
|---|---|---|---|---|
| Spotify Global | 2025-12-12 | All I Want For Christmas (0.92 Mon) | The Fate of Ophelia (0.04) | Tue 22:50 UTC, 67h before resolution |
| Spotify Global | 2025-12-18 | All I Want For Christmas (0.55 Mon) | The Fate of Ophelia (0.44) | Tue 15:50 UTC |
| Spotify Global | 2025-12-26 | All I Want For Christmas (0.72 Mon) | Last Christmas (0.24) | flipped back and forth; final crossover 5h before resolution |
| Spotify Global | 2026-03-06 | Stateside (0.81 Wed) | Other (unpriced) | listed songs still summed to 0.96-1.04 Mon-Fri 00:00 |
| Spotify Global | 2026-03-13 | Stateside (0.83 Wed) | American Girls (0.09; market added late) | winner 0.89 by Thu noon (brief re-cross Fri 18:50 UTC) |
| Spotify Global | 2026-03-20 | Stateside (0.78 Wed) | Other (unpriced) | sum of listed fell to 0.53 Thu, 0.20 Fri |
| Spotify Global | 2026-06-13 | Billie Jean (0.49 Mon) | hate that i made you love me (0.29) | Mon 14:00 UTC, +51c in 2h |
| Spotify US | 2026-03-27 | Choosin' Texas (0.44 Mon) | Babydoll (0.42) | Mon 15:00 UTC |
| Spotify US | 2026-05-08 | Choosin' Texas (0.63 Wed) | Drop Dead (0.32) | Wed 14:00 UTC, +60c in 2h |
| Spotify US | 2026-06-13 | I Knew It, I Knew You (0.47 Wed; 0.84 Fri 12:00) | Choosin' Texas (0.42; 0.15 Fri 12:00) | 4h before resolution, +48c |
| Spotify US | 2026-06-26 | Choosin' Texas (0.60 Mon) | Stupid Song (0.31) | Mon 17:20 UTC |
| Billboard | 2026-05-02 | Choosin' Texas (0.72 Mon) | Drop Dead (0.29) | Mon 17:00 UTC, +34c |
| Billboard | 2026-06-02 | Choosin' Texas (0.73 Wed) | Janice STFU (0.30) | Wed 14:10 UTC, +33c |
| Billboard | 2026-10-13 | Choosin' Texas (0.94 Mon) | Patient Zero (0.003) | the thin-book spike described in 5.4; reversed the same day |
| Billboard | 2026-11-04 | Housewife (0.50 Mon) | Choosin' Texas (0.42) | Mon 14:20 UTC |

Patterns (descriptive; 15 events):
- **Crossovers are single jumps, not drifts.** In 8 of the 13 with a priced winner the winner moved 25c or more in the two hours around the crossover, and 10 of 13 crossovers fall between 14:00 and 17:59 UTC.
- **Three situations account for most upsets:** (i) the same incumbent being mispriced against a challenger in consecutive weeks (Mariah Carey three December weeks running on Spotify Global, "Stateside" three March weeks running), (ii) new-release weeks where the debut's first daily numbers arrive Saturday-Tuesday, (iii) the winner not being a listed song at all ("Other", or a market added after open: 20 markets were added more than an hour after their event opened and 3 of them won).
- **A favourite under 0.70 is close to a coin flip**: it lost 5/8 on Monday, 5/15 on Sunday, 2/3 on Wednesday. These contested weeks are where a stream-based model can matter (H2), and there are only about 3-15 of them per anchor in a year.
- **Winners rarely come from deep.** On coherent prices the eventual rank-1 winner was priced under 0.50 in 11/79 events on Monday, 5/100 on Tuesday, 4/113 on Wednesday, 1/122 on Thursday.
- **Late surprises exist.** Spotify US week ending 2026-06-13: the favourite was 0.84 at Friday 12:00 UTC and lost four hours later. One event, but it is why "buy 0.9+ on Friday" is not riskless.

## 7. Statistical power and what this study cannot say

- 182 resolved events collapse to 51 weeks. Spotify Global and US share winners in many weeks and #1/#2 markets are mechanically linked, so week-clustered intervals are the honest ones.
- Winners persist: last week's winner repeats in 61% of Billboard weeks, 54% of Spotify Global, 46% of Spotify US; one song holds 62% of Billboard #1 wins. Per-family favourite statistics are mostly statistics about a few long-running incumbents.
- Minimum detectable edge at 80% power (2.8 x bootstrap SE), pooled coherent samples: 0.90-0.98 bucket 4.5c (res-3d), 5.0c (Wed), 13c (Mon); 60-90c bucket 21-28c; 10-40c bucket 19-25c; 2-10c bucket 4.3-4.9c. Real edges after spread are unlikely to be that large, so absence of a significant result here is not evidence of efficiency, and any significant-looking cell is more likely noise than edge.
- About 40 sample points x 11 buckets x 7 groups were tabulated. I pre-selected three points (res-3d, Mon 12:00, Wed 12:00) for the headline tables; cells outside those are exploratory.
- The price series is Polymarket's sampled price, not bid/ask. No spread, no depth. Median market volume is 990 shares; median rank-1 event volume is 11,700-14,800 shares. The top-10-wallet fills are the only execution evidence and are not a random sample of trades.
- "Coherent" is a filter on quoted sums, not on depth. The October 5 Billboard episode passed the filter.
- Not verified from data: the Billboard tracking-week mapping, what is published at 14:00 UTC, whether the series is a midpoint or last trade at any given moment, and resolution rules (tie-breaks, which chart edition counts).
- The 2026-03 "Other" wins and late-added winners show the listed set is not exhaustive. A model that only ranks listed songs will be wrong in those weeks no matter how good its stream forecast is.

## 8. Files

Scripts (`strategy/scripts/`): `p02_common.py` (loader, 10-min panel, as-of pricing, cluster bootstrap), `p02c_calibration.py` (run with `TAG=all` or `TAG=coh`), `p02d_early_prices.py`, `p02e_dynamics.py`, `p02f_upsets.py`, `p02g_summary.py`, plus the exploration scripts `02a_explore.py`, `02b_explore2.py`.

Tables (`strategy/audit/02_tables/`): `samples.csv` (every market x sample point, with `coh` flag and week cluster), `calibration_buckets_{all,coh}.csv`, `calibration_coarse_{all,coh}.csv`, `logit_recalibration_{all,coh}.csv`, `favourite_edge_{all,coh}.csv`, `favourites_{all,coh}.csv`, `brier_logloss_{all,coh}.csv`, `event_sum_prices_{all,coh}.csv`, `favourite_loss_rates.csv`, `upset_events.csv`, `autocorr.csv`, `event_hour_moves.csv`, `jumps_market_level.csv`, `post_jump.csv`, and the console logs `out_*.txt`.
