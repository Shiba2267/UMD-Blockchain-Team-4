# Can Spotify stream data beat Polymarket's weekly "#1 / #2 song on Spotify" markets?

Final research report, UMD Blockchain Team 4. Written 2026-12-08 UTC (2026-12-07 local time). Corrected the same
day after an independent verification; every change is listed in section 11.
Scope: Polymarket weekly "Spotify Global #1 song" and "#2 song" markets. Spotify US and Billboard markets are out of
scope. This is a research report; there is no live trading code.

Every number below names the file it comes from. Paths are relative to `strategy/`. Tables written for this report
are in `report/tables/`, figures in `report/figures/`; both are rebuilt by `report/build/build_report_assets.py`.

---

## 1. Summary

**What we tested.** Whether public Spotify daily stream counts let us price the weekly "#1 song" and "#2 song"
markets better than the market does, and whether the difference can be traded after costs. We built three
probability models and a backtest that uses only information available at each decision time, had it attacked by
three independent reviews, froze one rule, and scored it once on weeks kept aside.

**The answer: do not trade.** On 64 resolved events (48 weeks) no model is distinguishable from the market price
on the pre-declared forecast test, and no pre-declared trading cell has a profit distinguishable from zero. Under
our rule the recorded trades would have filled only $33 to $237 of total stake per model and feed over the year.

**How confident.** We found no evidence of an edge. That is not evidence that there is none: the intervals are too
wide to exclude an edge of a few cents per share. For the two stream-only models the forecast interval allows them
to be about 40% better or worse than the market price, and the pre-declared trading cells rest on 4 to 9 weeks,
too few for any interval. What we can say is about size, not existence: the tape would have filled $33 to $237 per
model and feed per year under our rule, so even a real edge of a few cents per share would be worth tens of dollars
a year at that stake. One model, a small correction to the market price, forecast slightly better than the market
in 41 of 48 training weeks and 3 of 3 holdout weeks; that is worth watching, not trading. The sealed test was
inconclusive, as predicted before it was opened.

---

## 2. The markets and the data

### 2.1 The markets

Each week Polymarket lists an event "#1 song on Spotify this week? (date)" and, since July 2026, a matching "#2
song" event. An event contains one Yes/No market per named song, plus "Other". A Yes share pays $1 if that song is
#1 (or #2) on Spotify's weekly Global chart and $0 otherwise, so its price is the market's probability.

Terms used throughout:

- **Tracking week.** Spotify's weekly chart sums streams from Friday to Thursday. The tracking week of an event is
  the Friday-to-Thursday week ending on the last Thursday on or before the date in the event title. This mapping
  reproduced the named winner in 118 of 118 Spotify events (`audit/00_data_audit_summary.md`, section 1, row 1).
- **Mid.** The midpoint between the best bid and the best ask in the order book. Our price history is mids, not
  trade prices.
- **Coherent book.** At a given moment, an event's book is coherent when the Yes mids of all listed songs sum to
  between 0.90 and 1.10. When the sum is far from 1 the mids come from empty or one-sided books and are not prices
  anyone could trade at. All headline results use coherent books only. Figure 1 shows how often that holds.
- **"Other".** A real outcome. It wins when the chart #1 was never listed, or when Spotify publishes the chart
  after Polymarket's deadline (the "late-chart rule"). In the week of March 6, 2026 the correct favourite, priced
  0.994, went to zero that way. Both kinds of loss are counted: 2 of the 64 training events resolved "Other", 1 of
  them late-chart (`data_ext/pm/event_master.csv`).
- **Taker, tape.** The tape is the list of every executed trade. The taker is the side that crossed the spread.
  Since 2026-04-10 takers pay a fee of `shares x 0.01 x p x (1 - p)` on most events. Two definitions of "after
  the fee change" appear in this report and each number names its own. **Fee-flagged events:** 41 of the 64
  training events, in 26 weeks; the simulation charges the fee on these. **Events since 2026-04-10** (tracking
  week starting on or after that Friday): 44 events in 28 weeks; this is the `post_2026-04-10` segment of the
  result tables. The 3 events in the second group but not the first paid no fee.
- **Fast feed and kworb feed.** We never observed when a day's stream counts become public. The price moves most
  in the 14:00-15:00 UTC hour of the next day; the free mirror we collect from (kworb.net) updates around
  18:00-19:00 UTC or later. We therefore run everything twice. The **fast feed** assumes day D is known at D+1 14:15
  UTC (decision at 14:30). The **kworb feed** assumes D+1 20:00 UTC (decision at 20:15). The fast feed needs a data
  source we do not have and a release time nobody has observed, so it is reported as an upper bound, never as a
  result.
- **Holdout.** The events with title dates after 2026-11-13. They were locked away from all fitting, tuning and
  inspection until the strategy was frozen (section 7).

![Figure 1](figures/fig1_coherent_coverage.png)

*Figure 1. Share of the 64 training events whose book is coherent at each decision time
(`report/tables/t02_coherent_coverage.csv`, from `backtest/out/decision_grid.parquet`). On Saturday, when the first
stream print of the week arrives, only 25-45% of events have a usable book.*

### 2.2 Data sources and coverage

| Dataset | File | Coverage | Note |
|---|---|---|---|
| Polymarket events, Spotify Global #1 and #2 | `data_ext/pm/event_master.csv` | 74 events, title dates 2025-11-20 to 2026-12-11: 64 resolved training events (48 #1, 16 #2), 8 holdout (6 resolved, 2 open), 2 void stubs | outcome, tracking week, fee flag, late-chart flag |
| 10-minute mids | `data_ext/pm/prices_10m_all.parquet` | 563,265 rows for Spotify Global, 2025-11-15 to 2026-12-07 | order-book midpoints; 1-minute mids in `data_ext/pm/prices_1m/` |
| Trade tape | `data_ext/pm/tape_all_roles.parquet` | 98,237 fill rows for Spotify Global, taker notional $1,730,745 | every fill with a taker flag; our only evidence of executable prices |
| Spotify Global daily streams per song | `data_ext/spotify/global_daily_song.parquet` | 82,632 song-days, 1,312 songs, from 2025-09-19; cells: 50.1% read from kworb, 23.9% official Spotify files, 24.4% derived exactly, 1.4% derived approximately, 0.2% missing | keyed by stream date, not by publication time |
| Spotify Global weekly Top 200 | `data_ext/spotify/weekly_top200_global.parquet` | 37,663 rows, 208 weeks ending 2022-12-15 to 2026-12-03 | independent source of the weekly winner |
| Long weekly history | `data_ext/history/spotify_weekly_2023_2025.parquet` | 144 weeks ending 2022-12-29 to 2025-09-25 | model priors only; ends before the first event |
| Earlier holiday seasons | `data_ext/holiday/spotify_daily_prior_seasons.parquet` | 27,982 rows, seasons 2023 and 2024 | holiday ramp shape; sparse |
| Market-to-song crosswalk | `data_ext/xwalk/market_to_song.csv` | 1,847 named markets, 100% mapped, hand-reviewed 2026-12-01 | joins a Polymarket label to a song |
| Order-book snapshots | `data_ext/live/books/` | 2,881 token snapshots on 2 days (2026-12-01, 2026-12-07) | cannot be backfilled; used only for the cost table |

Source: `report/tables/t01_data_sources.csv`. Liquidity fell sharply during the year. The median "contested" taker
volume per event (trading while the outcome was still open) is $2,222 for the 23 events without the fee flag and
$627 for the 41 events with it (`data_ext/pm/event_master.csv`, column `contested_taker_usd`). Split by date
instead, it is $3,174 for the 20 events before 2026-04-10 and $672 for the 44 events since.

---

## 3. What the audit established

Before any modelling, ten analyst reports on the team's existing data were cross-checked and re-computed
(`audit/00_data_audit_summary.md`). The foundation held. The event-to-week mapping is right. Summing seven daily
values reproduces the weekly chart within 0.01% in 50 of 51 complete weeks. The weekly #1 is reconstructed in 51 of
53 weeks, and both misses are holes in our file.

The team's four hypotheses (`polymarket-history/Hypothesis`) came out as follows.

| Hypothesis | Verdict | Key numbers | Source |
|---|---|---|---|
| **H1.** YouTube activity leads Spotify streams by 1-7 days | **Not supported in a tradable form.** | YouTube and Spotify move together on the same day (correlation of daily log-changes about 0.43). The apparent 1-day lead follows the time of day of the YouTube snapshot, which marks it as an alignment artefact. For who wins the week, YouTube momentum is not significant after 2, 3 or 4 days (p = 0.34, 0.19, 0.96) and makes leave-one-out forecasts worse. 19% of the YouTube days are interpolated from the following day. | `audit/05_youtube_daily.md` |
| **H2.** Partial-week arithmetic beats the price | **Mostly already priced.** | Buying the week-to-date streams leader after 2, 3 or 4 known days earned between -2.8 and +5.0 cents per share; every interval spans zero. Only the first print looked large: +18.7c (interval +6.2 to +32.5) on 17 events. It does not survive. Adjusted for the 18 cells examined, p = 0.32. Without the four December 2025 holiday rows it is +6.9c (-0.3 to +15.1). After April 2026 it is +3.0c on 6 events. The tape would have filled $339 in total for +$37. | `backtest/out/baseline_audit_section3.csv` (= `report/tables/t03_audit_leader_vs_price.csv`), Figure 2 |
| **H3.** Prices are biased at the extremes; buying favourites wins | **Not supported.** | On coherent books the market is close to calibrated. The favourite's edge is -5.9c on Monday (68 of 81 won; interval -13.2 to +0.5), +0.1c on Wednesday (109 of 115), +2.5c on Thursday (121 of 123; +0.5 to +4.3). The "overpriced second choice" was an empty-book artefact: -10.7c unfiltered, +1.9c on coherent books. Late-week favourites at 0.90-0.98 won 15 of 15 (fast) and 11 of 11 (kworb), but with so few events the lower confidence bound of the win rate is 0.78 / 0.72 against a break-even of 0.99 / 0.98. | `audit/00_data_audit_summary.md` section 1 rows 9-10; `backtest/out/baseline_late_favourite.csv` |
| **H4.** Decay curves predict crossovers | **Not tested in the audit. Tested here through model m2, and not supported.** | m2 classifies each song by regime (debut, post-debut decay, incumbent, holiday and others) and simulates the rest of the week. Its forecast is not distinguishable from the market: log-loss difference -0.0033 (interval -0.0237 to +0.0172). | section 5; `models/m2_dynamics/RESULTS.md` |

![Figure 2](figures/fig2_audit_leader_edge.png)

*Figure 2. Edge of buying the streams leader at the mid, by number of known days and by how long after the data we
wait (`report/tables/t03_audit_leader_vs_price.csv`). Only the first print at 15:00 UTC stands out, on 17 events.*

Two further audit results shaped everything after.

- **The streams leader and the market favourite rarely disagree, and half the disagreements were our own data
  errors.** Over days 1-4 they differed in 10 of 45 events; in 5 of those 10 a listed song had missing days in our
  file (audit section 3).
- **Information timing is the largest unknown.** 33.5% of the price's net reaction to a day's streams happens in
  the single hour 14:00-15:00 UTC of the next day, and 37.7% in the 12 hours before it (audit section 1, row 15).
  Someone is faster than the free data.

---

## 4. Method

### 4.1 Point-in-time rules

The backtest harness is `backtest/` (documented in `backtest/README.md`). Its rules were fixed before any model was
scored (audit section 8).

1. **Universe.** Every named market with a price history, never filtered on volume. A song is tradable from its
   first price.
2. **Decision grid.** For each event there are seven decision times per feed, labelled by "days known" (0 to 6).
   Day 0 is Saturday 12:00 UTC, before any print. Day k is the moment day k's streams are assumed public, plus 15
   minutes. The grid has 7,311 market rows on the 64 training events, of which 5,098 are on coherent books
   (`backtest/out/decision_grid.parquet`). The count should be 5,105: one book (event 1045128, kworb feed, 3 days
   known, 7 market rows) has mids summing to exactly 0.90, which the convention includes, but the stored sum is
   0.8999999999999998 and the harness's comparison without a tolerance drops it. The harness was not changed and
   nothing was re-scored; 7 rows of 5,098 do not move any number at the printed precision.
3. **No look-ahead.** A model may read streams only through `backtest/pit.py`, which returns a day's value only
   after its assumed release time. Missing song-days stay missing; they are never treated as zero. Cells whose
   daily split was interpolated (1.4% of the panel) are flagged, and every result is re-run with them masked.
4. **Walk-forward fitting.** To predict an event, a model may be fitted only on events that resolved before the
   decision time and whose week ended earlier. Nothing is tuned on the pooled result.
5. **Holdout sealed.** Every loader removes holdout events. Scoring one raises an error unless a fixed unlock
   phrase is passed, which happened once (section 7).
6. **Tests.** Twelve automated leakage and accounting tests pass (`backtest/tests/test_leakage.py`; log
   `review/resolution/logs/tests_final.log`).

### 4.2 The three models and two references

| Name | What it does | Reads prices? |
|---|---|---|
| Market mid (reference) | Uses the mid as the probability. This is the benchmark every model must beat. | yes |
| Rank rule (reference) | The team's original idea: probability 0.85 (#1 market) or 0.70 (#2 market) on the week-to-date streams leader. | no |
| **m1 projection** | Projects each song's remaining days from its known days and weekday factors, simulates 20,000 joint outcomes with error sizes learned from past weeks, and counts how often each song finishes first or second. | no |
| **m2 dynamics** | Classifies each song into a regime (debut, re-entry, post-debut, incumbent, catalyst, holiday, new release) and simulates weekly totals with regime-specific decay. This is the test of H4. | no |
| **m3 market blend** | Starts from the market mid and adjusts it with six stream and book features, shrunk strongly towards the mid. With no information it returns the mid. | yes |

Details: `models/m1_projection/README.md` and `models/*/NOTES.md`. Each model's known weaknesses are listed there;
for example, m1 and m2 rest on only two earlier holiday seasons.

### 4.3 Cost model

- **Fills come from the tape, not from mids** (`backtest/fills.py`). After a decision, an order takes 25% of each
  later taker trade on its side, at that trade's own price, for 60 minutes, and only while the price is at or
  below the limit `model probability - threshold`. If nothing prints, nothing is traded.
- **Fees.** `shares x 0.01 x p x (1 - p)` on fee-flagged events.
- **Size.** At most $100 per market, one position per market, held to resolution.
- **Spread estimate.** It is used only to decide whether to trade. The half-spread by price level comes from two
  days of order books of other music markets, floored by the median taker cost on the training tape
  (`backtest/out/spread_table.csv`). For mids between 0.05 and 0.70 it is 4.4 to 7.2 cents.

### 4.4 Statistics

- **Log loss.** The forecast score: the average of `-log(probability given to what happened)`. Lower is better.
  We report the model's log loss minus the mid's on identical rows; negative means the model was better.
  Probabilities are clipped to [0.001, 0.999].
- **Clustering by week.** The 5,098 rows are not independent: one week produces up to a few hundred. Intervals
  are 95% t-intervals over the 48 weekly clusters and are not printed for cells with fewer than 10 weeks.
- **Sign-flip p-value.** A permutation test over weeks: how often random sign changes of the weekly results give
  a total at least as extreme as the one observed. With more than 14 weeks the harness draws 4,000 random sign
  patterns, so the smallest p-value it can return is 1/4001 = 0.00025. A stored p of 0.00025 means "below the
  resolution of the test", and a Holm value built from it is an upper bound.
- **Two pre-declared primary cells**, fixed before the final harness produced a number
  (`review/RESOLUTION.md` section 2). The first is the log-loss difference on coherent rows with both feeds pooled
  as one weekly cluster. The second is profit per dollar on the kworb feed under the **primary rule**: buy Yes
  when the model probability exceeds the mid plus half-spread by more than 0.05, on a coherent book, tape fills
  only.
- **Everything else is secondary** and carries a Holm-adjusted p-value (a correction for testing many cells at
  once). The search was large and is logged: 144 scoring calls and 36,660 intervals in the final harness, plus 68
  logged rows from the first version (`backtest/out/comparisons_log.csv`).
- **Robustness rows** on every table: without the two largest events by volume, without the largest market,
  without the most influential weeks, and before and after the fee change.

---

## 5. Training-period results (64 events, 48 weeks)

### 5.1 Forecasts: models against the market mid

| Model | Both feeds pooled (primary) | Fast feed (upper bound) | kworb feed | Weeks better than mid |
|---|---|---|---|---|
| Rank rule | +0.0496 (+0.0285 to +0.0707), p < 0.0003 (resolution of the test) | +0.0453 (+0.0236 to +0.0670) | +0.0535 (+0.0317 to +0.0754) | 4 of 48 |
| m1 projection | +0.0047 (-0.0129 to +0.0224), p 0.61 | -0.0019 (-0.0214 to +0.0176) | +0.0108 (-0.0060 to +0.0276) | 19 of 48 |
| m2 dynamics | -0.0033 (-0.0237 to +0.0172), p 0.78 | -0.0081 (-0.0308 to +0.0145) | +0.0012 (-0.0175 to +0.0199) | 23 of 48 |
| m3 market blend | -0.0029 (-0.0081 to +0.0023), p 0.32 | -0.0049 (-0.0074 to -0.0023) | -0.0011 (-0.0091 to +0.0070) | 41 of 48 |

The table shows the log loss of the model minus the log loss of the mid on coherent rows. The mid's own log loss
is 0.0539 pooled, 0.0557 fast and 0.0521 kworb. Source: `report/tables/t04_train_forecast_vs_mid.csv`, from
`models/<model>/results/prob_metrics_all.csv`. The per-week split was recomputed from the stored predictions and
matches the harness to machine precision (`report/tables/t05_recompute_check.csv`). The rank rule's p-value sits
at the floor of the 4,000-draw test; an independent re-computation with 4,000,000 draws gives 0.000013
(`review/final_verify/v11_pvals.py`). The same re-computation gives 0.317 for m3's primary cell.

![Figure 3](figures/fig3_train_forecast_vs_mid.png)

*Figure 3. Forecast comparison on the training events.*

Reading:

- **The rank rule is clearly worse than the market.** It is the one statistically solid forecast result in the
  project, and it goes against the team's starting idea.
- **m1 and m2 are not distinguishable from the mid.** Their intervals are about 0.04 wide, and each was better
  than the mid in fewer than half the weeks.
- **m3 is not distinguishable from the mid on the primary cell.** Its interval is three to four times narrower
  because it stays close to the mid by construction.
- **The edge is not established for any model.** Without the two largest events by volume the pooled differences
  are +0.0077 (m1), -0.0003 (m2) and -0.0023 (m3), all with intervals spanning zero.
- **Later decision times erase the fast-feed number.** m3's fast-feed difference shrinks from -0.0049 at 14:30 to
  -0.0008 (-0.0059 to +0.0044) at 17:00. Against the mid 5.75 hours later, no model is ahead: m1 +0.0033, m2
  +0.0005, m3 +0.0062, all with intervals spanning zero (`models/<model>/results/later_mid.csv`). The market
  itself improves by 0.0115 over those hours.

One point needs stating plainly, because the frozen specification gets it wrong. `report/FREEZE.md` says
"Secondary cells surviving Holm: none". That was false when it was written. **13 of the 107 secondary forecast
cells of m3's base-timing call have a Holm-adjusted p below 0.05, all with m3 better than the mid**
(`models/m3_market_blend/results/prob_metrics_all.csv`, timing base, policy keep; the file was written at 01:36
UTC, before the freeze). The 13 cells are:

| Cut | Feeds | Example: log-loss difference |
|---|---|---|
| #1 markets only | fast, pooled | pooled -0.0041 (-0.0064 to -0.0019), better in 42 of 48 weeks; fast -0.0045 (-0.0066 to -0.0024) |
| Without the week of 2026-10-08 | fast, kworb, pooled | pooled -0.0052 (-0.0074 to -0.0031) |
| Without the two most influential weeks | fast, pooled | pooled -0.0047 (-0.0067 to -0.0028) |
| Rows the harness labels `repricing_after_decision` | fast, pooled | pooled -0.0215 (-0.0357 to -0.0072), 17 weeks |
| 1 day known; 4 days known | fast | -0.0153 (-0.0249 to -0.0057), 18 weeks; -0.0087 (-0.0129 to -0.0045), 41 weeks |
| 6 days known | kworb, pooled | pooled -0.0054 (-0.0099 to -0.0008); kworb -0.0040 (-0.0086 to +0.0006) |

Three cautions apply to this list.

- **The Holm values are upper bounds.** Twelve of the 13 cells have a raw p at the floor of the test (0.00025),
  which gives Holm 107 x 0.00025 = 0.027. The thirteenth, #1 markets pooled, has raw p 0.0005 and Holm 0.047. With
  4,000,000 draws the raw p is 0.00014 for #1 markets pooled (Holm at most 0.015) and 0.000012 for the pooled cell
  without the week of 2026-10-08 (`review/final_verify/v11_pvals.py`).
- **The adjustment is within one scoring call out of 144**, several of the cuts were chosen with hindsight (the
  week of 2026-10-08, the most influential weeks), and the 13 cells overlap heavily. In one of them, kworb with 6
  days known, the t-interval still includes zero.
- **The size is small.** The improvement in the pooled cuts is about a tenth of the mid's log loss.

For comparison, the same count is 0 of 107 for m1, 1 of 107 for m2 (rows of all priced books, not coherent ones,
segment `repricing_after_decision`), and 29 of 107 for the rank rule, all 29 worse than the mid. The primary cell
and the verdict are unchanged: m3 pooled -0.0029 (-0.0081 to +0.0023), p 0.32. These cells do not change the
conclusion, because a forecast gain this small produces almost no trades (section 5.2). They are the reason m3 is
the model worth following.

### 5.2 Trading simulation, by feed

Primary rule: threshold 0.05, tape fills only, 25% participation, $100 cap.

| Model | kworb feed (primary cell) | Without its largest market | Fast feed (upper bound) | Without its largest market |
|---|---|---|---|---|
| Market mid | 0 trades | - | 0 trades | - |
| Rank rule | 6 trades, 3 won, -$37 on $72, p 0.56 | +$1 on $34 | 14 trades, 8 won, +$65 on $150; total -$99 to +$229; per dollar +0.43 (-0.46 to +1.33); p 0.41 | +$9 on $110 |
| m1 projection | 11 trades, 5 won, +$15 on $33, p 0.32 | +$4 on $27 | 16 trades, 12 won, +$344 on $206; total -$77 to +$765; per dollar +1.67 (+0.77 to +2.56); p 0.020 | +$161 on $136 |
| m2 dynamics | 10 trades, 5 won, +$12 on $38, p 0.50 | +$0 on $32 | 12 trades, 10 won, +$263 on $237; total +$7 to +$519; per dollar +1.11 (-0.07 to +2.29); p 0.034 | +$174 on $185 |
| m3 market blend | 4 trades, 4 won, +$159 on $118, p 0.12 | +$7 on $18 | 5 trades, 4 won, +$162 on $118, p 0.56 | -$6 on $70 |

Source: `report/tables/t07_train_trading_primary_rule.csv`, from `models/<model>/results/trade_summary_all.csv`.
Each position is listed in `report/tables/t08_train_positions_primary_rule.csv`. No interval is shown for cells
with fewer than 10 weeks. Two interval types are shown where they exist, and they can disagree: "total" is the
interval of the dollar profit, "per dollar" the interval of profit divided by stake. m1's fast-feed cell excludes
zero per dollar but not in total; m2's does the opposite. All are unadjusted for the search.

![Figure 4](figures/fig4_train_trading_pnl.png)

*Figure 4. Total simulated profit over the training year, with and without each cell's largest market.*

Reading:

- **The primary cell is not distinguishable from zero for any model.** Each kworb cell has 4 to 11 positions, too
  few for an interval.
- **Capacity is the binding fact.** Over a whole year the tape would have filled $33 to $237 of total stake per
  model and feed, and the median position is $1.89 to $16.79. A real edge of the measured size would be worth tens
  of dollars a year.
- **Under today's conditions the kworb rule is not distinguishable from zero, in either direction.** In the 28
  weeks since 2026-04-10 (44 events, date definition of section 2.1) the three models together took 7 or 8 kworb
  positions under each timing assumption: at 20:15, 7 positions, 1 won, -$13 on $16; at 20:45, 7 positions, 3 won,
  +$4 on $52; at 21:15, 7 positions, 4 won, +$39 on $144; at 02:00 two days after the stream day, 8 positions, 5
  won, +$32 on $88 (rows `post_2026-04-10` of table t07 for timings base, d30, d60 and late). These are too few
  for any interval, and the sign depends on the assumed clock. One of the 7 positions at 20:15 (Babydoll, event
  365062, week ending 2026-04-16) is in an event without the fee flag and paid no fee.
- **The fast-feed profits are not results.** They need the unobserved 14:15 UTC release, and for m1 and m2 they
  decay when the decision is assumed later (Figure 5). Before any adjustment some fast-feed intervals exclude
  zero. Of the 232 scoreboard cells with trades, 149 have an interval (148 secondary cells, plus m2's kworb
  primary rule under the masked-cell policy). The per-dollar interval excludes zero in 23 of the 149 and the
  dollar interval in 6 of the 149; 22 of the 23 and all 6 are on the fast feed, all are positive, and none is a
  primary cell. m1 at the fast base timing alone supplies 9 of the 23
  (`backtest/out/train_scoreboard_pooled.csv`; count in `report/build/extra_counts.py`). After the Holm adjustment
  within each scoring call, one stays below 0.05: m3 on the fast feed at 15:30 UTC with fallback fills allowed,
  +$192 on $495, Holm p 0.042. That adjustment covers one scoring call out of 144, the cell's dollar interval is
  -$16 to +$401, and the same model at 17:00 loses $99 under the primary rule. We do not treat it as evidence.

![Figure 5](figures/fig5_train_timing_decay.png)

*Figure 5. Fast-feed profit of the primary rule when the same information is assumed to arrive later
(`report/tables/t09a_train_timing_trading.csv`). m1 falls from +$344 to +$32 within an hour; m3 turns negative
by 17:00.*

The figure shows the fast feed only, and "decay" describes m1 and m2 there: m1 +$344, +$120, +$32, +$25 and m2
+$263, +$179, +$51, +$24 at 14:30, 15:00, 15:30 and 17:00. It does not describe the rest of the same table. m3's
fast-feed total is flat for the first 60 minutes (+$162 on $118, +$173 on $393, +$177 on $420) and negative at
17:00 (-$99 on $119). On the kworb feed the totals are not monotone and swing between about $0 and +$286 with the
timing, because single positions dominate: m1 +$15 on $33, +$24 on $27, +$286 on $40, +$22 on $54 and m2 +$12 on
$38, +$7 on $34, +$273 on $43, -$0 on $18 at 20:15, 20:45, 21:15 and 02:00. The jump at 21:15 is one $20.00
position in "The Fate of Ophelia" on 2025-12-08, filled at 0.069, worth +$270.14 to each model.

### 5.3 The weeks that drive the result

![Figure 6](figures/fig6_train_weekly_split.png)

*Figure 6. Each week's contribution to the pooled log-loss difference
(`report/tables/t06_train_weekly_logloss_split.csv`).*

- **Week ending 2026-10-08, "#2 song" event.** "Nicole Kidman" by ADÉLA, priced at 1-2% for most of the week,
  finished #2. m1 and m2 gave it more weight than the market did and gain -0.0046 and -0.0074 there, which is more
  than m2's entire pooled advantage (-0.0033). m3, tied to the mid, loses +0.0022 there, which is why its pooled
  interval spans zero. The same market supplies $183 of m1's $344 fast-feed profit and $168 of m3's $162.
- **December 2025 holiday weeks.** m1 and m2 gain in the week ending 2025-12-11, and the audit's first-print cell
  rests on four December 2025 rows. This is one holiday season.
- **m3's kworb profit is one position.** $151.56 of the $158.58 comes from $100 of "Last Christmas" bought at 0.398
  in the week ending 2025-12-25. That week also holds the one known data error: kworb printed 24,488,959 streams
  for the song on December 24 against a true 22,664,241, and the final weekly margin was 0.64% (audit section 2,
  item 3; `backtest/README.md` section 2). Our reading, which the data cannot prove, is that this win was closer
  to a coin flip than the model's 0.75 suggests.

---

## 6. What the reviewers broke and how it changed the numbers

After the first version of the backtest showed profits of several hundred dollars per model, three independent
reviews (leakage, execution, statistics) attacked it. They raised 23 findings and all 23 were real. 21 were fixed.
The other 2 cannot be fixed with existing data, because the two feed release times were never observed; they are
handled by labelling and by a timing sensitivity (`review/RESOLUTION.md`).

Three mechanisms produced most of the first-version profit.

1. **Fills that never printed.** When no trade followed a signal, version 1 assumed a fill at the mid plus an
   estimated half-spread. One such position, $3.10 at 1 cent on a market with no two-sided flow, was worth +$292
   of the rank rule's +$400 (finding F09). Version 2 trades only against real prints.
2. **Buying at the average price of the move.** Version 1 filled at the 60-minute average price after the signal
   at 100% participation, which hands the simulation part of the price move it claims to predict (F10, F11).
   Version 2 takes 25% of each trade at its own price and only below the limit.
3. **Results that depended on an unobserved clock.** The fast-feed gains sit in the minutes after an assumed 14:15
   UTC release (F01, F18). Version 2 labels the fast feed an upper bound and re-scores every model 30 and 60
   minutes later and at 17:00.

| Model, feed | Before: trades, P&L on stake | After (tape only): trades, P&L on stake |
|---|---|---|
| Rank rule, fast | 37, +$400 on $948 | 14, +$65 on $150 |
| Rank rule, kworb | 39, +$326 on $785 | 6, -$37 on $72 |
| m1, fast | 50, +$409 on $849 | 16, +$344 on $206 |
| m1, kworb | 53, +$0 on $765 | 11, +$15 on $33 |
| m2, fast | 40, +$217 on $984 | 12, +$263 on $237 |
| m2, kworb | 49, +$28 on $764 | 10, +$12 on $38 |
| m3, fast | 16, +$193 on $616 | 5, +$162 on $118 |
| m3, kworb | 21, +$197 on $639 | 4, +$159 on $118 |

Source: `report/tables/t10_review_before_after.csv`. The "before" rows come from the version-1 entries of
`backtest/out/comparisons_log.csv` (threshold 0.05, quote trigger).

![Figure 7](figures/fig7_review_stake_before_after.png)

*Figure 7. The review cut the stake the simulation could claim by 76% to 96%, depending on the model and feed.*

Other changes that moved conclusions:

- **The forecast point estimates did not move**, because the leakage fixes changed almost no prediction. What
  changed is how they are read: the primary cell pools both feeds, and m3's claim "works on the fast feed" was
  withdrawn (F17).
- **m2's advantage rested partly on approximate data cells.** With the interpolated cells masked, m2's pooled
  difference goes from -0.0033 to +0.0025 (F03).
- **Intervals from a handful of weeks were removed** (F19), the count of comparisons was corrected from 68 logged
  rows to the full search (F20), and the order-book cost table no longer uses books of holdout events (F06).

---

## 7. The frozen strategy and the sealed holdout result

### 7.1 What was frozen

The specification was written before any holdout event was predicted or scored (`report/FREEZE.md`,
`report/frozen_spec.json`). Its file time is 2026-12-08 01:59:48 UTC; the first holdout file was written at
02:00:16 UTC and the first scoring call was logged at 02:05:42 UTC. Code hashes before and after the run are
identical (`report/_hashes_at_freeze.json`, `report/_hashes_after_holdout.json`).

The freeze record has three weaknesses, none of which changes a result.

- **The time stamp written inside both files is wrong.** `FREEZE.md` says "Frozen 2026-12-08 02:05 UTC" and
  `frozen_spec.json` says `frozen_at_utc` 02:05, which is later than the first holdout prediction files
  (02:00:16 to 02:05:28). The claim that the freeze came first rests only on file modification times
  (`_hashes_at_freeze.json` 01:59:05, `FREEZE.md` and `frozen_spec.json` 01:59:48), and file times are not
  tamper-proof.
- **The two scripts that ran the holdout are outside the hash list.** `report/holdout_a_predict.py` (02:00:11)
  and `report/holdout_b_score.py` (02:00:27) were written 23 and 39 seconds after the freeze. They call the
  frozen models with their defaults, and the 10 holdout rows of the comparison log match the specification's run
  list and rule.
- **The hash list is narrow.** It covers 16 of the more than 200 files under `models/` and `backtest/`: the
  harness modules, the three `model.py` files, the spread table and two m1 training files. It does not cover the
  tests, the `run_*.py` scripts or the stored training predictions. All 16 hashes still match today, and the only
  files under those two folders newer than `FREEZE.md` are the comparison log and the two holdout decision grids.

- **Primary conclusion: no trade.** The market is efficient to our data.
- **One exploratory candidate, labelled unproven**, so that the holdout had something to score. The model is m3
  market blend, fitted on the 64 training events only. It covers #1 and #2 markets at all decision times. The
  verdict uses the kworb feed at 20:15 UTC; the fast feed is an upper bound, and kworb at 02:00 UTC two days after
  the stream day is the sensitivity. The rule is the primary rule exactly as pre-declared, not the best cell of
  the grid: limit at model probability minus 0.05, 25% of each taker trade inside the limit for 60 minutes, no
  print no trade, at most $100 per market, held to resolution, fee charged.
- **Fixed run list:** m3 base (verdict), m3 late, m1 and m2 (references), mid (sanity check). Nothing else.
- **Criteria written in advance.** D is the log-loss difference m3 minus mid on coherent rows with feeds pooled.
  "Supported" needs all of: D < 0 overall and in every week; kworb profit > 0 with at least 3 positions in at
  least 2 weeks; profit still > 0 without the largest market; late-timing profit >= 0. "Contradicted" is D > 0
  overall and in at least 2 weeks, or a loss with at least 3 positions. Anything else is "inconclusive".
- **Stated in advance:** with 3 weeks nothing can be statistically significant (the smallest possible sign-flip p
  is 0.25), and the most likely outcome is "inconclusive, zero or one position".

### 7.2 The result

The run covered six resolved events in three weeks (title dates November 20, November 27 and December 4; #1 and
#2), 677 grid rows, and five scoring calls, each run once (`report/HOLDOUT.md`, `report/holdout/`).

**Verdict: the candidate rule is INCONCLUSIVE. The primary conclusion, no trade, stands.**

| Pre-written test | Result | Pass |
|---|---|---|
| D < 0 overall | -0.0166 (0.0566 against 0.0731, 470 rows) | yes |
| D < 0 in every week | -0.0196, -0.0296, -0.0057 | yes |
| kworb profit > 0 with at least 3 positions in at least 2 weeks | +$1.32 on $16.17, 1 position, 1 week | **no** |
| Profit > 0 without the largest market | no position left | no |
| Late-timing kworb profit >= 0 | +$8.26 on $32.79, 2 positions, both won | yes |

| Model, timing | D pooled | D fast | D kworb | kworb trades | Fast trades (upper bound) |
|---|---|---|---|---|---|
| m3 base (verdict) | -0.0166 | -0.0245 | -0.0100 | 1, won, +$1.32 on $16.17 | 1, won, +$21.50 on $10.68 |
| m3 late | -0.0080 | -0.0079 | -0.0081 | 2, both won, +$8.26 on $32.79 | 0 |
| m1 base (reference) | -0.0080 | -0.0288 | +0.0091 | 0 | 5, 2 won, +$53.64 on $118.68 |
| m2 base (reference) | -0.0129 | -0.0360 | +0.0062 | 1, lost, -$0.91 on $0.90 | the same 5 fills as m1 |
| Mid (sanity check) | 0 | 0 | 0 | 0 | 0 |

Sources: `report/tables/t11_holdout_forecast_vs_mid.csv`, `t12_holdout_forecast_by_week.csv`,
`t13_holdout_positions.csv` and `t14_holdout_trade_summary.csv`, all copied from `report/holdout/`.

![Figure 8](figures/fig8_holdout_by_week.png)

*Figure 8. Holdout forecast difference by week. The dashed line is m3's training value.*

What the result shows and does not show:

- **No holdout number is statistically significant, and no confidence interval can be given.** Three weeks allow
  no interval (the harness requires 10) and a smallest p of 0.25.
- **It does not show a tradable edge.** The verdict cell is one position that made $1.32. "Inconclusive" rests on
  the pre-written minimum of three positions, not on a measured absence of edge. The rule staked $16 in three
  weeks, which confirms the capacity finding.
- **The one encouraging fact is on the forecast side.** m3 had lower log loss than the mid in 3 of 3 weeks and 6
  of 6 events, on both feeds and both timings. On training the same quantity was -0.0029 (-0.0081 to +0.0023).
- **m1 and m2 were worse than the mid on the kworb feed**, and worse on both feeds pooled in the holiday week
  ending 2026-12-03 (+0.0146 and +0.0203).
- **The dollar results repeat the training pattern:** unobserved fast feed, and one position that supplies more
  than the whole total. m1 and m2 hold the same 5 fast-feed positions, in 2 weeks, 3 events and 5 markets. One of
  them, $100 of "Flower In A Hurricane" #1 bought on November 24 at 14:30 UTC, makes +$61.55 of the +$53.64. The
  other four lose $7.91 on $18.68: "Stop The Wedding!" #1 (-$13.85 on $13.74), "Stop The Wedding!" #2 (+$10.51 on
  $0.41) and "Flower In A Hurricane" #2 (-$2.76 on $2.73) on November 23, and "All I Want For Christmas Is You" #2
  (-$1.82 on $1.80) on November 29, in the week ending 2026-12-03. `report/HOLDOUT.md` section 4 says all
  fast-feed profit "sits in week 2026-11-26, on the day-4 print of one song"; that sentence is wrong for m1 and m2.
- **Against the mid 5.75 hours later no model is ahead:** m3 +0.0177, m1 +0.0035, m2 +0.0059
  (`report/tables/t15_holdout_later_mid.csv`).

**Not scored:** events 1519084 and 1519085 ("December 11", #1 and #2) were still open, with 1 of 7 stream days on
disk.

---

## 8. Limitations and what would change the conclusion

1. **About 50 weeks.** There are 48 training weeks and 3 holdout weeks. The forecast intervals for m1 and m2 are
   about 0.04 log loss wide and the audit's rank-rule intervals about 10 cents wide, so an edge of 3-5 cents per
   share cannot be excluded. The result is "no evidence of an edge", not "evidence of no edge". There are only 16
   training "#2" events and one earlier holiday season with prices.
2. **One week moves the pooled numbers.** The week ending 2026-10-08 changes the sign of the story for m2 and the
   significance for m3. Both versions are reported; neither is the "right" one.
3. **Mids, not books.** The price history is midpoints. Historical bids, asks and depth do not exist. Fills are
   inferred from the tape with an assumed 25% participation. The spread table rests on two days of books from
   other music markets, with one or two tokens in the contested price buckets.
4. **Information timing was never observed.** Neither the official release time nor kworb's refresh time is logged
   historically. The fast feed is an upper bound. Even the kworb time of 20:00 UTC is optimistic, since observed
   updates run to about 01:30 UTC, which is why the late timing exists. Stream values are final prints, so
   restatements are not modelled, apart from the one known wrong cell.
5. **Capacity.** Median contested flow is $627 per event for the 41 fee-flagged events and $672 for the 44 events
   since 2026-04-10. The rule filled $33-$237 per model and feed per year in the backtest and $16 in three holdout
   weeks. Those figures describe this rule at 25% participation; they are not a bound on the edge. At that stake
   even a real 5-cent edge would not pay for the effort.
6. **Search size.** 144 scoring calls were made on the same 64 events. Any single favourable cell should be
   discounted accordingly.
7. **Data quality in the last holdout week.** Stream days 2026-11-30 to 12-03 are kworb values, not official ones,
   and "Rockin' Around The Christmas Tree" is understated by about 1% that week.
8. **Fees.** The fee flag is today's flag per event. Whether fees were charged on every historical fill was never
   verified on-chain.
9. **Checks not run on the holdout.** The 30- and 60-minute timings and the masked-cell policy were not scored on
   the holdout, by design. No equal-weight average of the models was ever evaluated.

**What would change the conclusion.**

- A forward log of when stream data really becomes public, showing a repeatable window in which our data is
  ahead of the price.
- At least 10, preferably 25 or more, further weeks in which m3's log loss stays below the mid's, so that an
  interval exists and excludes zero on the pre-declared cell.
- Order-book evidence that the positions the rule wants can be filled at more than a few dollars.
- A second holiday season in which the first-print effect repeats.
- Liquidity returning to the levels of late 2025.

---

## 9. How to reproduce

All commands are PowerShell, run from `strategy/` unless a line changes directory. Nothing here touches the
network except stage 0.

```powershell
$PY = "C:\Users\Sheam\Blockchain Project\.venv-quant\Scripts\python.exe"
cd "C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy"

# 0. (optional, network) refresh the data. Read data_ext/pm/README.md and data_ext/spotify/README.md first.
cd scripts\gapfill
& $PY g01_c_snapshot.py before ; & $PY g01_a_pull.py ; & $PY g01_b_build.py ; & $PY g10_resolutions.py
& $PY g01_b_build.py ; & $PY g09_a_pull_1m.py ; & $PY g09_b_build_1m.py ; & $PY g01_c_snapshot.py after
& $PY G02_daily_snapshot.py        # kworb daily pages (>= 2.6 s spacing)
& $PY g04_run_all.py               # rebuild the repaired daily panel, no network
cd ..\..

# 1. audit re-computation
& $PY scripts\c01_week_mapping.py ; & $PY scripts\c02_weekly_recon.py ; & $PY scripts\c03_calibration.py
& $PY scripts\c04_extra_checks.py ; & $PY scripts\c05_fees_kworb_clock.py

# 2. decision grids for all four timings (1 minute)
& $PY -m backtest.grid all

# 3. walk-forward training predictions (1.5-5 minutes each)
foreach ($m in "m1_projection","m2_dynamics","m3_market_blend") {
  & $PY -m backtest.run_model $m base keep
  & $PY -m backtest.run_model $m base mask
  foreach ($t in "d30","d60","late") { & $PY -m backtest.run_model $m $t keep }
}
& $PY -m backtest.run_model m3_market_blend base keep mid_only

# 4. evaluation suites (each call appends rows to backtest/out/comparisons_log.csv)
& $PY -m backtest.baselines                                   # 25 minutes
foreach ($m in "m1_projection","m2_dynamics","m3_market_blend") { & $PY -m backtest.report $m }
& $PY -m backtest.scoreboard
#    to rebuild the RESULTS.md files without scoring again:  & $PY -m backtest.report <model> --report-only

# 5. leakage and accounting tests (4 minutes)
& $PY -m backtest.tests.test_leakage

# 6. tables and figures of this report (reads stored outputs only, logs nothing, 1 minute)
& $PY report\build\build_report_assets.py
```

**The holdout run must not be repeated.** It was run once. Running it again would add rows to the comparison log
and break the "scored once" claim. For the record, the commands were:

```powershell
# DO NOT RE-RUN. Record of the frozen run (report/HOLDOUT.md).
$env:PYTHONHASHSEED = "0"
$env:BT_TIMING = "base"; & $PY report\holdout_a_predict.py base baseline_mid m3_market_blend m1_projection m2_dynamics
$env:BT_TIMING = "late"; & $PY report\holdout_a_predict.py late m3_market_blend
$env:BT_TIMING = "base"; & $PY report\holdout_b_score.py base m3_market_blend
$env:BT_TIMING = "late"; & $PY report\holdout_b_score.py late m3_market_blend
$env:BT_TIMING = "base"; & $PY report\holdout_b_score.py base m1_projection m2_dynamics baseline_mid
```

Stages 3 and 4 reproduce the stored training numbers only while the data in `data_ext/` is unchanged. After a
data refresh (stage 0) more events are resolved and the numbers will move. Stage 4 also appends to the comparison
log each time it runs, so the log's row count will no longer match the 366 quoted here.

---

## 10. Next steps

1. **Keep "no trade".** Nothing here justifies risking money.
2. **Run a paper forward test of m3 for at least 10 more weeks**, under the frozen specification and without
   changing it, starting with the two open "December 11" events. Ten weeks is the minimum for the harness to print
   an interval.
3. **Leave the collectors running** (`collectors/`): order books every minute and the publication-time log. These
   two datasets cannot be backfilled, and they address limitations 3 and 4 directly.
4. **Measure the release time.** With a few weeks of publication logs, replace the assumed 14:15 and 20:00 UTC
   with observed times and re-score once.
5. **Watch the 2026 holiday weeks.** They are the second season for the first-print effect and for the holiday
   ramp profiles on which m1 and m2 failed in the holdout.
6. **Do not extend to Spotify US or Billboard on this evidence.** The audit found no usable US daily history and
   no Billboard component model, and the Global result gives no reason to expect a larger edge there.
7. **If the work continues, change the question, not the threshold.** The evidence points at speed (who sees the
   data first) and at liquidity, not at better arithmetic on the same data.

---

## 11. Corrections after independent verification (2026-12-08 UTC, 2026-12-07 local)

An independent verifier re-computed the report's numbers from the raw artefacts (`review/final_verify/`). Each
point below was checked again against the stored files before the text was changed. No model, harness file,
`FREEZE.md`, `frozen_spec.json`, `HOLDOUT.md` or holdout output was modified, and nothing was re-scored. The
tables in `report/tables/` and the figures were already correct and are unchanged.

**Conclusion.** "Do not trade" stands. One conclusion was worded more strongly than the evidence allows and has
been withdrawn: the Summary said we were "confident that no edge large enough to matter exists". No interval in
this report supports a statement of absence. The Summary now says what the numbers support: no evidence of an
edge, intervals too wide to exclude one of a few cents per share, and a stake so small ($33-$237 per model and
feed per year under our rule) that such an edge would be worth tens of dollars.

| # | Where | What was wrong | What it says now |
|---|---|---|---|
| 1 | Section 1 | Claimed confidence that no meaningful edge exists | No evidence of an edge; absence not shown; capacity stated as a property of the rule |
| 2 | Section 5.2 | "Under today's conditions the kworb rule lost" rested on 7 positions and $15.52, and the sign reverses at the other three timings | -$13 to +$39 on $16 to $144 across the four timings, 7 or 8 positions each; not distinguishable from zero |
| 3 | Section 5.1 | Named 2 m3 secondary forecast cells passing Holm; the stored call has 13 of 107 | All 13 listed, with the cautions that apply |
| 4 | Sections 4.4, 5.1 | Several p-values were the floor of the 4,000-draw test (0.00025), quoted as if measured | Marked as "below resolution"; finer values quoted; Holm values marked as upper bounds |
| 5 | Section 5.2 | "23 of the 149 secondary cells" mixed two interval types and miscounted | 23 of 149 per-dollar intervals and 6 of 149 dollar intervals exclude zero; 148 of the 149 cells are secondary; both interval types shown in the table |
| 6 | Section 5.2, Figure 5 | "Decay" was stated for all fast-feed profits | True for m1 and m2 on the fast feed; m3 is flat for 60 minutes; kworb totals are not monotone |
| 7 | Section 7.2 | "One week, one market" for the holdout fast-feed positions | 5 positions in 2 weeks, 3 events, 5 markets; one position supplies more than the total |
| 8 | Section 7.1 | Freeze record described without its weaknesses | Wrong 02:05 stamp, precedence by file time only, unhashed driver scripts, narrow hash list |
| 9 | Sections 2.1, 2.2, 5.2, 8 | Two definitions of "after the fee change" used without saying so | 41 fee-flagged events (26 weeks) against 44 events in 28 weeks since 2026-04-10, named at each number |
| 10 | Section 4.1 | 5,098 coherent rows | Should be 5,105; one book at exactly 0.90 is dropped by a floating-point comparison |

**Errata for files that were deliberately not edited.**

- `report/FREEZE.md`, section 1, row "Secondary cells surviving Holm: none" is wrong. At the time of the freeze
  the stored m3 base-timing call had 13 of 107 secondary forecast cells with Holm p below 0.05, m2 had 1, the rank
  rule had 29 (all worse than the mid), and one trading cell (m3, fast feed, 15:30 UTC, fallback fills) had Holm p
  0.042. The frozen primary cell, rule and run list are not affected.
- `report/FREEZE.md` and `report/frozen_spec.json` carry the stamp 02:05 UTC. Their file time is 01:59:48 UTC.
- `report/HOLDOUT.md`, section 4, "All fast-feed P&L of all models sits in week 2026-11-26, on the day-4 print of
  one song" is wrong for m1 and m2 (correction 7). It is right for m3, which has one fast-feed position.
- `backtest/grid.py` compares the book sum to 0.90 without a tolerance (correction 10). A future run should use
  `sum >= 0.90 - 1e-9`.

**Points of the verification that were not adopted as proposed.**

- Correction 3: the proposed wording "13 cells exclude zero after the Holm adjustment (all in #1 markets, without
  the 2026-10-08 week, or late in the week)" was not used. 13 cells have Holm p below 0.05, but the t-interval of
  one (kworb, 6 days known) includes zero, and the list also contains the first print (1 day known) and the
  `repricing_after_decision` segment, which are neither #1-only nor late in the week.
- Correction 10: the proposed code change was not made, because this correction pass does not touch the harness.
- Correction 8: the verifier counted 241 files under `models/` and `backtest/`; our count without Python cache
  folders is 226. The report says "more than 200".

Checks run for this pass: `review/final_verify/v08_misc.py` and `v11_pvals.py` were re-run on training data and
reproduce the verifier's numbers; the remaining counts were read from the stored result files named in each
section.

---

## Appendix: files

| What | Where |
|---|---|
| Audit and conventions | `audit/00_data_audit_summary.md` (reports 01-10 beside it) |
| Harness, its README and tests | `backtest/` |
| Models and their full result tables | `models/<model>/RESULTS.md`, `models/<model>/results/` |
| Training scoreboards | `backtest/out/train_scoreboard.csv`, `train_scoreboard_pooled.csv` |
| Log of every comparison | `backtest/out/comparisons_log.csv` (366 rows: 68 version 1, 288 version 2 training, 10 holdout) |
| Review findings and resolution | `review/RESOLUTION.md`, `review/leakage/`, `review/execution/`, `review/statistics/` |
| Freeze and holdout | `report/FREEZE.md`, `report/frozen_spec.json`, `report/HOLDOUT.md`, `report/holdout/` |
| Tables and figures of this report | `report/tables/`, `report/figures/`, built by `report/build/build_report_assets.py` |
