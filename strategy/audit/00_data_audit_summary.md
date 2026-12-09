# 00 - Data audit summary, cross-check and gap-fill plan

Head-of-research review of the ten analyst reports (`01`..`10` in this folder). Written 2026-12-01.
Every number in sections 1-3 was re-computed by me with independent code unless it is attributed to a report number: `strategy/scripts/c00_common.py`,
`c01_week_mapping.py`, `c02_weekly_recon.py`, `c03_calibration.py`, `c04_extra_checks.py`, `c05_fees_kworb_clock.py`.
Tables: `strategy/audit/tables_00/`. Nothing outside `strategy/` was modified; nothing was committed.

## 0. Verdict

1. **The data foundation is good enough to build and backtest a Spotify Global strategy now.** The three things the
   whole project rests on all check out when re-run independently: the Polymarket-event-to-chart-week mapping
   (118/118 Spotify, 59/59 Billboard named winners), the weekly-winner reconstruction from daily streams (51/53
   weeks against an external chart source; both misses are holes in our file), and the calibration result (the
   market is close to calibrated on coherent books; no blanket favourite or longshot rule has an edge).
2. **The simple version of the team's core idea (H2: buy the week-to-date streams leader) is mostly already priced.**
   On coherent books the cumulative leader bought after 2, 3 or 4 known days earned -1.8c to +2.1c per share
   (all confidence intervals span zero). The only large number is day 1 (Saturday), +8c to +19c on 17-24 events,
   and it rests on four events where the leader was not the market favourite: the three December 2025 holiday weeks
   (all won) and one loss. Over days 1-4 the leader and the market favourite disagreed in only 10 of 45 events, and in
   5 of those 10 the "leader" was an artefact of a hole in our own data. The edge, if there is one, is in (a) the first data print of the week, (b) close weeks where a
   proper projection (holiday ramp, debut decay) beats the crowd, (c) #2 markets, not in a rank rule.
3. **Three analyst conclusions are wrong or unsafe and must not reach the backtest** (section 2): the Spotify Global
   "March 6" event is not void (it traded $48.7k and a correct 0.994 favourite went to zero on the late-chart
   rule); "mid-priced second choices are overpriced" is an empty-book artefact; and the Christmas-week 2025 margin
   was 0.64%, not 2.8% (our daily file overstates the winner by 2.1% that week).
4. **Information timing is the biggest unmeasured quantity.** The market reprices on day D's streams in the
   14:00-15:00 UTC hour of D+1; the kworb mirror our data comes from refreshes around 18:00-19:00 UTC. A strategy fed
   by kworb is 4-5 hours behind the people it trades against. Nobody has observed either time directly.
5. **Spotify US and Billboard are not ready.** US has no usable daily history (true #1 has zero US rows in 16 of
   53 weeks); Billboard has outcomes and radio but no fitted component model, and its price is already 0.97 by the
   end of the tracking week.
6. **Nothing historical can replace an order book.** Every edge above is measured at a midpoint. Order-book
   snapshots and publication-time logs cannot be backfilled and should start today.

## 1. What I re-ran, and what came out

| # | Claim (source) | My result | Status |
|---|---|---|---|
| 1 | Spotify tracking week = Fri..Thu ending the last Thursday on/before the title date (04); "last Thursday on/before week_end_date" (05); "last Thursday strictly before close date" (07) | The three rules give the same Thursday on 122 of 122 resolved Spotify events. 118 of 118 named winners equal the kworb weekly #1/#2 for that week. Shifted one week either way: 61/118 and 54/118. | Confirmed. The one-week-misalignment worry in 09 is closed. |
| 2 | Billboard: title Saturday S, tracking Fri S-15..Thu S-9 (01, 02, 08) | 59 of 59 named winners equal the Hot 100 #1/#2 of chart date S; the one "Other" (June 13) was an unlisted song (Hate That I Made You Love Me). Resolution is 91.5-185.4h (median 94.4h) after Fri 00:00 UTC ending the tracking week. | Confirmed. |
| 3 | Mapping holds on the new events pulled by 09 | 16 newly resolved events with chart data (12 Spotify for Nov 13/20/27, 4 Billboard for Nov 21/28) all agree with kworb / Hot 100 (read from printed tables). | Confirmed out of sample. |
| 4 | Billboard markets sometimes open late (01, 09) | 20 of 60 resolved Billboard events opened more than 96h into the tracking week; 3 opened after it had ended. | Confirmed. Flag these; they have no forecasting window. |
| 5 | Daily sums reconstruct the Spotify Global weekly #1 in 43/45 Polymarket weeks (04, 10) | Against the external kworb weekly chart, 53 weeks 2025-11-06..2026-11-05, raw panel, max over track ids: #1 51/53, #2 47/53. Both #1 misses and all #2 misses are weeks where the true song has fewer than 7 days in our file. | Confirmed, and no longer circular (label source is independent of the file). |
| 6 | "Weekly chart = exact sum of the seven dailies" (07); "derived rows match exactly" (README, unverified by 04) | When the true #1 has all 7 days (51 weeks) our daily sum equals the weekly chart total within 0.01% in 50 weeks; 48/48 for #2; US 30/30 and 34/34. **One exception: week ending 2025-12-25, Last Christmas (Wham!) sums to 87,626,874 in our file versus 85,802,156 on the weekly chart (+2.13%).** | Confirmed with one material exception (section 2, item 3). |
| 7 | Spotify US cannot be rebuilt from the file (04) | US #1 31/53, #2 21/53; the true US #1 has zero `us_streams` rows in 16 of 53 weeks. | Confirmed. |
| 8 | Partial-week leader hit rates (04: 84% after Fri, 86% after 3 days, 89.5% after 4; 05: 79%, 86%, 93%) | Versus external truth, 53 weeks: prior Thursday 37/53; after 1 day 44/53 (83.0%); 2 days 44/53; 3 days 45/53 (84.9%); 4 days 47/53 (88.7%); 5 days 49/53; 6 days 50/53. Run-rate projection: 45, 47, 49 of 53 after 2, 3, 4 days. | 04 confirmed. 05's table is off by a few weeks at days 1, 4 and 5; use 04. |
| 9 | Calibration on coherent books (02) | Rank-1 favourite: Mon 12:00 UTC 68/81 (edge -5.9c, CI -13.2..+0.5); Wed 109/115 (+0.1c, CI -3.3..+3.0); Thu 121/123 (+2.5c, CI +0.5..+4.3); 3 days before resolution 116/120 (+2.3c, CI -0.7..+5.2); 1 day before 125/128 (-0.5c). 0.90-0.98 bucket: Mon 54/60, Wed 50/51, Thu 42/42. 51 independent weeks. | Reproduced almost exactly (identical at Mon/Wed/Thu). |
| 10 | Empty-book trap (01, 02) | Songs priced 0.10-0.60 at Mon 12:00 UTC: unfiltered 32 wins of 160 at mean price 0.307 (-10.7c); coherent books only 12 of 40 at 0.281 (+1.9c). | Confirmed. The apparent overpricing is the artefact. |
| 11 | `volume_shares > 0` drops real markets (01, 02, 03, 09) | 1,622 priced markets; 79 priced markets have volume 0, 4 of them winners; 9 winners in total have volume 0 (the other 5 are "Other" rows). | Confirmed. 03's "9 of the 79 are winners" should read 4. |
| 12 | Late-listed songs (01: 29 markets, 10 won; 02: 20 markets, 3 won) | First price more than 1h after the event's first price: 36 markets, 17 events, 11 won. More than 6h: 29 / 16 / 10. More than 24h: 20 / 13 / 9. | 01 confirmed. 02's "3 won" is not reproducible. |
| 13 | Fees (01: off on sampled Spotify events; 08: on for Nov Billboard; 09: on since 2026-04-10) | 149 of 206 events carry the fee flag (54 Billboard, 47 Global, 48 US). None of the 50 events that started before 2026-04-10 20:28 UTC do. 7 later events are fee-free (2 Spotify starting 2026-04-10, 1 Billboard 2026-06-01, 4 Spotify 2026-10-23). | 09 confirmed. Fees apply to all three families. Whether they were charged per fill is still unverified. |
| 14 | "USD volume" (01, 03: $3.32M / $3.10M; 09: $4.53M) | Same tape, two definitions: taker notional $4,544,456; half of all maker+taker rows $3,319,922 (ratio 1.37). Wash rows $431,772. In the contested phase the two agree (ratio 1.055). | Not a conflict. Use taker notional for costs, contested one-sided USD for capacity. |
| 15 | Daily data becomes public about 14:00 UTC on D+1 (02, 03, inferred) vs kworb at about 19:00 UTC (07, one observation) | Signed test on 149 event-days: the price gap between the top two songs moves in the direction of day D's relative-stream surprise mostly in the 14:00-15:00 UTC hour of D+1 (33.5% of the net signed move in one hour; 1.1% at 19:00-21:00; 4.0% at 14:00-15:00 of D+2). 37.7% of it happens in the 12 hours before the release. Wayback digests of kworb `global_daily.html` (117 consecutive capture pairs under 24h apart): a single 19:00 UTC refresh contradicts 12 pairs, 18:00 13, 14:00 28; in 10 same-day pairs that began before 13:00 the page was still unchanged at the later capture, taken between 14:06 and 21:18 UTC. | Both right. The market's clock is 14:00 UTC; kworb is hours later. Neither time has been observed directly. |
| 16 | H2 evidence: buying the cumulative leader showed +9.2c after Friday, +5.0c after 2 days, +3.8c after 3 (04, unfiltered mids, D+1 24:00 lag) | Reproduced unfiltered at that lag: +9.2c (n=39), +1.2c, +1.0c, +3.2c for 1-4 days. Coherent books only: see section 3. | The day-1 figure reproduces; days 2-3 do not. |

## 2. Contradictions between reports, and how to resolve them

1. **Spotify Global "March 6" 2026 is a real event, not a void one.** Reports 04 and 07 call it zero-volume and
   untradeable and recommend excluding it. That is the Gamma `volume = null` artefact. The tape has 1,276 taker fills,
   74,264 shares, $48,701 taker notional. The true chart #1 (DtMF) was a listed song priced 0.555 on Friday 12:00 UTC,
   0.895 at 18:00, **0.994 on Saturday 12:00 UTC**, 0.397 at Sunday 00:00 and 0.013 at 06:00; the event resolved
   "Other" at 07:19 UTC Sunday under the rule "Other if Spotify has not published by 11:59 PM ET the day after".
   $18,289 of taker notional traded after Friday 12:00 UTC. The US event of the same week resolved the same way seven
   minutes later, and the March 13 events resolved at 01:26-01:33 UTC Saturday, also late. **Keep these events. A
   correct pick can lose 100% when Spotify publishes late; it happened in 1 of 51 weeks.**
2. **"Mid-priced non-favourites are overpriced" (01) versus "no bias on coherent books" (02).** My re-run sides with
   02 (row 10 above). Report 01's 24-hours-after-open rule does not remove all empty-book mids. Do not build a
   sell-the-second-choice rule on it.
3. **Christmas week 2025 margin: 2.8% (10) versus 0.64% (kworb weekly chart).** Our daily file has Last Christmas at
   87.63M for the week; the weekly chart has 85.80M, against 85.25M for All I Want for Christmas Is You, which matches
   exactly. Either one or more daily values for that track are wrong or Spotify's weekly total filtered streams.
   Cause not determined. This was the largest event in the data and a daily-sum model would have been far too
   confident. It is the only such deviation in 51 full weeks.
4. **Information lag: D+1 24:00 UTC (04), D+1 14:00 UTC (03), D+1 19:00 UTC from kworb (07).** Resolution in row 15:
   backtest two feeds, "fast" (14:15 UTC, needs an official or faster source) and "kworb" (20:00 UTC), and report both.
   Report 07's statement that Thursday's daily is not available before resolution is true for kworb only.
5. **Partial-week leader hit rates differ between 04 and 05** (row 8). Use 04's method (max over track ids, labels
   from an external source). 05 summed over track ids and labelled from its own reconstruction.
6. **Reconstruction accuracy: 43/45 (04, 10) versus 43/47 (05).** Same result; 05 counted the two "Other" weeks as
   misses. Neither is a disagreement with Spotify.
7. **Late-listed songs: 29 with 10 winners (01) versus 20 with 3 winners (02).** Row 12: 01 is right.
8. **"Only the top-10 fills are in the repo" (02) versus "the full tape is in `cache/trades`" (01, 03, 09).** The full
   tape exists (256,137 rows) with exact taker flags in `strategy/data_ext/tape_enriched_roles.parquet`. 02's gap is closed.
9. **Fee status** (row 13): 01's "fees off on Spotify" came from fee-free exception events. Fees are on for all
   families since 2026-04-10.
10. **Volume in dollars** (row 14): definitional. Quarter medians in 01 ($35k) and 09 ($62.6k) for 2026Q1 Billboard
    describe the same events.
11. **Wayback reachability.** 08 could not reach `web.archive.org`; 07 and 10 downloaded several hundred captures
    from the same machine at 5s spacing. 08's request for another network is not needed. Likewise 06's "probes
    blocked by the permission system" did not affect the other probes; every source 06 lists as untested was tested
    by 07, 08 or 10.
12. **kworb track page for Choosin' Texas "stops at 2026-07-03" (08) versus "58 consecutive weeks" (07).** Different
    track ids for the same song. Track ids must be discovered from the current chart pages, never taken from
    `spotify_daily.csv`.
13. **Number of #1 changes on Spotify Global: 24 of 54 weeks (10) versus 22 of 55 (07 and my count from the weekly
    chart).** 10 used a reconstruction with holes; its debut-versus-older split (5 / 18) is approximate.
14. **"Information arrives Saturday and Sunday" (03) versus "the usable window is Sunday to Tuesday" (02).** Both
    are true and together they are the main execution problem: the most informative print (Friday's streams, Saturday
    14:00 UTC) lands when only 40 of 130 event books are coherent (02's count at Saturday 12:00 UTC; not re-run).

## 3. The core question: does our stream data disagree with the price, and is it right when it does?

Spotify Global #1, 47 resolved events. Pick = cumulative Fri-to-D leader among listed songs (my own song key,
560 of 567 priced markets matched). Price = mid at the stated time after day D; coherent books only (sum of listed
Yes mids 0.90-1.10); event-clustered bootstrap. Table: `tables_00/leader_vs_price_critic.csv`.

| days known | price taken D+1 15:00 UTC | D+1 20:00 UTC | D+2 00:00 UTC |
|---|---|---|---|
| 1 (Fri) | n=17, 16 won, price 0.754, **+18.7c** (CI +6.5..+32.4) | n=22, 19 won, +8.2c (CI -7.4..+23.3) | n=24, 21 won, +11.7c (CI +1.0..+22.9) |
| 2 | n=28, 23 won, -0.6c (CI -12.5..+10.3) | n=32, -0.1c | n=30, +4.4c (CI -4.3..+12.2) |
| 3 | n=34, 29 won, -0.8c | n=37, -1.8c | n=36, -3.0c |
| 4 | n=40, 35 won, +0.1c | n=44, +2.1c | n=44, +2.4c |
| 5 | n=44, 41 won, +3.0c (CI +0.7..+6.5) | n=45, +2.9c (CI +0.9..+5.9) | n=45, +2.7c |
| 6 | n=45, 43 won, +3.3c (CI +0.9..+6.6) | n=44, +1.6c | n=44, +1.4c |

Reading:
- Days 2-4: no measurable edge from the rank rule. Intervals are about 10c wide, so a 3-5c edge cannot be excluded,
  but there is no evidence for one.
- Day 1: large, on few events, and only where the book is already coherent on Saturday afternoon. This is where
  spread and depth are worst; it needs execution evidence before anyone believes it.
- Days 5-6: +1.4c to +3.3c at prices above 0.90. This is the same late-week favourite lead report 02 found
  (Thursday 121/123). The spread proxy at that level is about 1.2c (02's figure) and the fee is under 0.1c per
  share (09's formula); neither was re-measured here.
- By margin (days 1-4 pooled, 20:00 UTC): leader margin under 5%: 20 rows, 12 events, 10 wins at mean price 0.454
  (+4.6c, CI -19..+28); 5-15%: 37 rows, 29 wins at 0.792 (-0.8c); 15% or more: 78 rows, 76 wins at 0.956 (+1.8c,
  CI -2.0..+4.7).
- **Disagreements are rare and half are our own errors.** The streams leader differed from the market favourite in
  17 event-days across 10 events (days 1-4, 20:00 UTC). The leader won 5 of 17 at a mean price of 0.199
  (+9.5c, CI -11..+36). In 5 of the 10 events a listed contender had missing days, so the "leader" may be wrong
  because of the hole (e.g. SWIM shown ahead of Beauty and a Beat in the week ending 2026-05-07); those rows won 1
  of 7. In the 5 clean events the rows won 4 of 10: the leader won in the three December 2025 weeks and lost in two
  (one of them DtMF in the March 6 week, which was the true chart #1 and lost only to the late-chart rule).
- The price already moves toward the surprise before the release (37.7% of the net signed response in the 12 hours
  before 14:00 UTC). Someone is nowcasting. That supports testing a same-day nowcast (trend, YouTube) rather than
  waiting for the print.

Consequence for the strategy phase: the model has to produce a probability, not a pick, and has to be most careful
in exactly the regimes where the rank rule appears to work (holiday weeks, release weeks, close margins). The data
must be hole-free for every listed contender before any disagreement with the market is trusted.

## 4. Claims that remain unverified

1. Spotify publishes the daily chart at about 14:00 UTC. Inferred from price jumps and my signed-response test;
   never observed.
2. kworb refreshes at about 18:00-19:00 UTC. One live `Last-Modified` reading plus my Wayback digest test.
3. The Spotify chart-day boundary (UTC or other) and Luminate's week boundary (UTC, ET or PT).
4. Whether taker fees were actually charged on historical fills after 2026-04-10 (only today's flags are visible).
5. The follow-the-wallet edges (KimchiCapital +7.3c, macrosteaks +8.0c per share): in-sample, chosen after the fact
   from 201 wallets, already decaying. No out-of-sample test was run although the post-Nov-9 tape is now on disk.
6. Holiday mispricing: three weeks in one season. Whether it repeats is unknown, and the Christmas-week daily data
   has the 2.1% discrepancy above.
7. Late-week 0.90-0.98 favourites (+3c): not significant after clustering, and flips to -5c on Mondays.
8. Apple Music rank as a Billboard signal (8 of 15 change weeks): 39 weeks, one song won 22.
9. kworb radio audience versus Billboard's audience: six song-weeks, ratio 0.78-1.40.
10. Spotify US daily reconstruction from Wayback (estimated 193 of 333 days): an estimate from capture counts; only
    12 of about 110 captures were downloaded.
11. YouTube same-day nowcast (elasticity about 0.25): cannot be validated on the irregular historical snapshots.
12. That the sampled price is a pure midpoint at all times (live check on 10 tokens only), and historical tick size.
13. Why "Other" won Spotify Global March 20 (the chart #1, Babydoll, was simply not listed, per the kworb weekly
    file; consistent but not checked against Polymarket's resolution notes).
14. How Spotify's weekly chart treats a mid-week track-id switch or two concurrent versions of a song.
15. Capacity ("$100-600 per event"): a judgement from tape flow, not a measurement of resting depth.

## 5. What nobody examined

Data streams and sources not tested:
- **Direct observation of publication times** (official Spotify daily and weekly, kworb, Billboard Monday article).
- **Polymarket resolution metadata** (`/v2/resolutions`: proposal time, disputes). It would give a cleaner
  information cutoff than `closedTime` and document the late-chart events. Endpoint found by 09, not pulled.
- **A second venue's prices.** Kalshi has weekly Hot 100 #1 (182 events) and #2 (82), weekly US Spotify #1 from
  2025-01-31 to 2026-07-02 (72 events) and daily Spotify #1 markets, with historical bid/ask candles. 09 confirmed the
  endpoints and pulled nothing. This is the only way to get more than 51 weeks of market prices.
- **Earlier holiday seasons.** One season (2025) is in the repo. December markets are trading now.
- **Longer chart history for model fitting** (Spotify weekly 2023-2025, Hot 100 back years). Without it the stream
  model is fitted on the same 51 weeks it is tested on.
- **Spotify per-track play counts and kworb artist pages** (daily streams for every song of an artist, including
  songs outside the Top 200). 07's one attempt at the play-count route was blocked; the kworb artist pages were not
  tried. Unverified whether they exist in the needed form.
- **Spotify's own chart playlists** (Top 50 Global / USA daily, Top Songs weekly) through the embed page that 10
  showed works for other playlists. A possible keyless official source for ranks and for publication timing. Not tested.
- **Mid-week Hot 100 forecasts** (X accounts): identified as probably what Billboard traders use; not obtainable free.
- **On-chain fills** (fee actually paid per fill, neg-risk conversions).
- **A scheduled-catalyst calendar** (album releases, award shows, film releases, holidays, deluxe drops).

Analyses not run:
- **H4 (decay curves predict crossovers) was not tested by anyone.** 04 and 10 produced descriptive decay
  multipliers (debut keeps a median 4.33x day 1; incumbent 6.52x Friday) but no forecast test.
- **No model-versus-price test for Spotify US, Billboard, or any #2 market** beyond rank rules within noise.
- **No execution test at signal times**: what the tape shows one could actually have paid at 14:05 UTC on the days
  the signal fired. All edges are at mids.
- **No minute-level look at the 14:00 UTC repricing** (how long the window stays open). Needs 1-minute mids.
- **No out-of-sample check of the candidate wallets** on the weeks since 2026-11-09.
- **No probability model at all yet.** Expected; it is the next phase.
- **No point-in-time version of the stream data.** `spotify_daily.csv` is a final panel assembled later; rows are
  keyed by stream date, not by when they were knowable.

## 6. Readiness by market family

| Family | Labels | Daily features | Prices and tape | Verdict |
|---|---|---|---|---|
| Spotify Global #1 (51 events with gap fill) | Ready (kworb weekly, 56 weeks) | Usable after hole repair; ends 2026-11-07 | Ready (mids, full tape, fees known) | **Build and backtest first.** |
| Spotify Global #2 (19 events) | Ready | Same panel; #2 vs #3 margin under 5% in 42% of weeks, so holes matter more | Ready, thin | Second; small sample. |
| Spotify US #1 / #2 (49 / 19 events) | Ready (kworb weekly) | **Not ready.** No complete daily history | Ready | Weekly-level backtest only until US dailies are rebuilt or a token is supplied. |
| Billboard #1 / #2 (46 / 22 events) | Ready (Hot 100, 61 weeks) | Radio archive proven; US streaming partial; sales none; no points model | Ready; 20 of 60 events opened after day 4 | Third. Needs a component model and has the least time before the price converges. |

## 7. Gap-fill worklist

Priorities: P0 = the strategy cannot be built or backtested honestly without it; P1 = likely adds real edge;
P2 = nice to have; skip = not worth it. All outputs go under `strategy/data_ext/`.

| id | pri | dataset | source and recipe | feasibility | output |
|---|---|---|---|---|---|
| G01 | P0 | Polymarket canonical set through today, plus an event master table | Merge `polymarket-history/data` (188 events) with 09's `gap_fill/` (24 events); re-run `p09_pull_gap.py` weekly; taker flags via `taker_only=true`. Master table per event: title date, tracking Fri-Thu, resolution time, fee flag, first-price time per market (late listings), "Other" flag, open-after-day-4 flag, taker USD, contested USD. Mapping code in `c00_common.py`. | Proven; about 300 requests | `pm/markets_all.parquet`, `pm/prices_10m_all.parquet`, `pm/tape_all_roles.parquet`, `pm/event_master.csv` |
| G02 | P0 | Spotify Global and US daily, 2026-10-30 to today | 07 recipe R1: four live kworb chart pages for seeds, then `kworb.net/spotify/track/<id>.html` (31-day daily table, Global and US columns), 400-500 pages at 2.5s. **Rolling window: the Nov 8 gap is lost after about 2026-12-09 and one day of complete US data is lost per day of delay.** Then save the four chart pages daily. | Proven (81 pages crawled; values match the repo 100%) | `spotify/daily_recent_global_us.parquet`, raw HTML in `spotify/raw_kworb/` |
| G03 | P0 | Spotify weekly Top 200, Global and US, 56+ weeks, all 200 rows with streams | Parse the 58 Wayback captures per region already on disk (`probe_spotify/wb/`) plus live pages; derive the previous week from `Streams - Streams+`; fill the 6 uncaptured weeks per region from track pages. | Proven for #1/#2; zero new requests for 50 of 56 weeks | `spotify/weekly_top200_global.parquet`, `spotify/weekly_top200_us.parquet` |
| G04 | P0 | Spotify Global daily hole repair (44 days with a missing top-10 song; 5 of 10 leader/favourite disagreements were caused by holes) | For each song-week with exactly one missing day, solve it exactly from the G03 weekly total. For longer holes, Wayback `global_daily.html` captures (254) give D, D-1 and D-7. Flag every repaired cell. Investigate the 2025-12-25 Last Christmas 2.1% excess. | Single-day solve is exact; longer holes partly (the repo already used these captures) | `spotify/global_daily_patched.parquet` |
| G05 | P0 | Publication-time log (forward only) | Every 5 minutes 12:00-22:00 UTC: HEAD/GET the four kworb pages (store `Last-Modified` and the page's chart date), GET `charts-spotify-com-service.spotify.com/public/v0/charts` (weekly date field), Spotify chart-playlist embed pages. Record first-seen time of each new chart day. | kworb and the public endpoint proven reachable; playlist route untested | `live/publication_log.csv` |
| G06 | P0 | Order-book snapshots (forward only) | `POST clob.polymarket.com/books` for all Yes tokens of open events, once a minute (3 calls per snapshot), plus per-minute midpoints. | Proven (62 books in 1.3s). Cannot be backfilled | `live/books/<date>.parquet` |
| G07 | P0 | Song crosswalk, hand-reviewed | One row per song: Polymarket labels, song key, all Spotify track ids, Billboard title, Apple id, kworb radio name; version policy (remix vs original; same title by different artists, e.g. Last Christmas). Start from `tables_01/songs_normalized.csv` and `04_common.py`. | No requests; about 130 songs | `xwalk/song_crosswalk.csv` |
| G08 | P0 | Spotify US daily history, 2025-12 to 2026-10-29 | 07 recipe R3: Wayback `us_daily.html` (120 captures, 12 downloaded) at 5s spacing; each gives D, D-1, D-7 and a rolling 7-day total; add archived track pages for songs ever in the US weekly top 5; close single gaps with G03 weekly totals. Quality flag per cell. Replaced entirely by G20 if a token is supplied. | Partial: estimated 193 of 333 days; 4 of 48 weeks complete before constraints | `spotify/us_daily_reconstructed.parquet` |
| G09 | P1 | 1-minute mids, all events | `clob/prices-history?fidelity=1` with 14-day windows, about 1,770 named markets. | Proven on old markets; about 2,000 requests, 8 minutes, 17M rows | `pm/prices_1m/<family>.parquet` |
| G10 | P1 | Resolution metadata | `data-api.polymarket.com/v2/resolutions?event_id=` in batches of 20 for 206 events. | Endpoint returned data in 09; 11 requests | `pm/resolutions.csv` |
| G11 | P1 | Kalshi music markets with bid/ask candles | `api.elections.kalshi.com/trade-api/v2`: events for `KXTOPSONG`, `KXBILLBOARDRUNNERUPSONG`, `KXSPOTIFYW`, `KXSPOTIFYD`, `KXSPOTIFYGLOBALD`; `/historical/markets` and candlesticks for settled ones. | Endpoints return 200 without a key; volumes small; 600-1,000+ requests | `kalshi/events.parquet`, `kalshi/candles.parquet` |
| G12 | P1 | Earlier holiday seasons (time-critical) | (a) Hot 100 charts for Nov-Jan of 2019-2025 from the GitHub mirror (proven source); (b) kworb track-page weekly tables, Global and US, for about 20 holiday tracks; (c) Wayback `global_daily.html` / `us_daily.html` captures for 15 Nov-5 Jan of 2023-24 and 2024-25. | (a) proven; (b) weekly tables have holes for some songs, untested for these tracks; (c) capture density unknown | `holiday/hot100_dec_2019_2025.csv`, `holiday/spotify_weekly_holiday_tracks.csv`, `holiday/spotify_daily_prior_seasons.parquet` |
| G13 | P1 | Long weekly history for model fitting outside the test window | Hot 100 weekly 2018-2025 from the mirror; Spotify weekly Top 200 Global/US 2023-01 to 2025-10 from Wayback `global_weekly.html` / `us_weekly.html` (CDX first). | Hot 100 proven; Spotify needs a CDX count | `history/hot100_weekly_2018_2025.csv`, `history/spotify_weekly_2023_2025.parquet` |
| G14 | P1 | Release dates and scheduled catalysts | iTunes Search API and MusicBrainz for every contender and every Friday top-50 debut; Wikipedia album list with revision ids for point-in-time; a hand list of holidays, award shows, film releases, deluxe drops. | Proven on one song; bulk run not done | `calendar/releases.csv`, `calendar/catalysts.csv` |
| G15 | P1 | Radio audience, daily, with cross-platform US ranks | `kworb.net/radio/archives/<YYYYMMDD>.html` for 2025-10-01 to today (about 430 pages at 1 request/s); keep audience, daily change, and the iTunes / Spotify / Apple / Shazam rank columns. | Proven on 50 day files | `billboard/radio_daily.parquet` |
| G16 | P1 | Billboard component totals and announcement times | Monday chart article per week (URLs from the Wikipedia 2026 number-ones list): `article:published_time`, streams, audience and sales sentences; hand-check the extracted numbers. | Proven on 6 of 6; free text; 5 weeks without a reference | `billboard/article_components.csv` |
| G17 | P1 | Apple Music Top 100 USA and Global, daily | 10 recipe R1: Wayback captures of the two playlist pages, JSON-LD track list, about 740 fetches at 5s; store capture time. | Proven on 39 of 39 samples; ranks only | `apple/top100_daily.parquet` |
| G18 | P1 | Forward daily collectors with `chart_date` and `fetched_at` | Shazam top-200 CSV (US, world), Apple RSS most-played, iTunes RSS top songs with price, Genius chart API, kworb radio / Apple / iTunes pages, Spotify chart playlists. Run under `strategy/`, not by editing `liveFetcher`. | Each endpoint returned 200 once; no history exists | `live/charts/<source>/<date>.parquet` |
| G19 | P1 | Out-of-sample wallet check | No pull: join 09's `gap_fill/trades_all_rows.parquet` to the candidate wallet addresses in `03_wallet_leaderboard.csv`. | Data on disk; only 3 weeks | `pm/wallet_followup_oos.csv` |
| G20 | P1 | Official Spotify charts feed (if the user supplies a token) | `charts-spotify-com-service.spotify.com/auth/v0/charts/regional-{us,global}-{daily,weekly}/<date>` with a Bearer token; about 365 requests per region. Would replace G08 and settle publication timing. | Untested (401 without a token) | `spotify/official_daily_{global,us}.parquet` |
| G21 | P2 | Billboard component chart ranks | `billboard.com/charts/{radio-songs,streaming-songs,digital-song-sales}/<date>/` for each chart Saturday; parser to build. | One date tested; ranks only, published with the Hot 100 | `billboard/component_ranks.csv` |
| G22 | P2 | Artist monthly listeners | Wayback `kworb.net/spotify/listeners.html` (285 days), `read_html`. | Proven on a sample | `spotify/monthly_listeners.parquet` |
| G23 | P2 | YouTube fixed-time collector for contender videos | YouTube Data API `videos.list` hourly for a curated video-id list per contender (needs a free API key and a weekly hand-maintained list). | Not tested; H1 result does not justify more | `live/youtube_views/<date>.parquet` |
| G24 | P2 | On-chain fee and conversion check | Sample of `OrderFilled` logs on Polygon for fills after 2026-04-10 (needs an RPC endpoint), or one small live trade. | Not tested | `pm/onchain_fee_sample.csv` |
| G25 | skip | Mid-week Hot 100 forecasts (X accounts, HITS) | No free machine-readable archive; HITS page is stale. Revisit only if the user has X API access. | Not feasible free | - |
| G26 | skip | Wikipedia pageviews, Google Trends, Last.fm, TikTok, Genius history, Melon, Deezer, Tencent, JioSaavn, KKBOX, Billboard 200 album markets | Tested as not leading, not available, or not relevant to these markets. | - | - |

Suggested order: G02 today (window is closing), start G05 and G06 today (cannot be backfilled), then G01, G03, G07,
G04, then G08. G09-G12 next. Billboard items (G15-G17, G21) only if Billboard stays in scope.

## 8. Conventions the strategy and backtest phases must follow

1. Universe = named markets with a price history. Never `volume_shares > 0`.
2. Week key: Spotify = last Thursday on or before the title date; Billboard = title Saturday minus 9 days. Never `week_end_date`.
3. Use a price only when the event's listed Yes mids sum to 0.90-1.10; record the share of events that pass at each decision time.
4. A song is tradable from its first price timestamp, not from `open_time_utc`.
5. Day D streams are unknown before D+1 14:15 UTC (fast feed) or D+1 20:00 UTC (kworb feed). Run both.
6. Song-days missing from the file are missing, not zero. Require every listed contender to be complete or repaired before computing a leader.
7. "Other" is a real outcome (5 of 200) with two causes: unlisted winner and late chart. Do not renormalise listed prices to 1. Keep the March 2026 events.
8. Costs: fills at tape-based prices, not mids; taker fee `shares x 0.01 x p x (1-p)` for events starting on or after 2026-04-10 (per-event flag in G01); makers pay none.
9. Size against post-April-2026 contested flow (median $0.5k-3.2k per event), not full-sample volume. Report Nov 2025-Mar 2026 separately.
10. Cluster every statistic by week (51 weeks), show results excluding the two largest events, and state the number of comparisons tried.
11. Hold out the weeks since 2026-11-13 (18 new events) as an untouched test set until the strategy is frozen.

## 9. Questions only the user can answer (most important first)

1. Is this real money or a research/class project, and what bankroll and weekly loss limit apply? Realistic capacity
   since April 2026 is about $100-600 per event and $1-3k per week.
2. Which markets should version 1 cover? Recommended: Spotify Global #1 and #2 first, Spotify US once US dailies are
   rebuilt, Billboard last (needs a separate component model and extra data).
3. How will orders be placed: an automated bot with API keys that can post resting limit orders and act at about
   14:00 UTC every day, or manual taker trades? The cost model and the reachable edge differ completely.
4. Can you supply a logged-in `charts.spotify.com` Bearer token, and is there any budget for paid data
   (Luminate / Chartmetric-type feeds, X API for chart-forecast accounts)? The token is the only route to complete
   US daily history and to the same data timing the fastest traders have.
5. May we start always-on collectors now (order book every minute, publication-time polling, daily chart saves),
   and where should they run: this PC left on, or a cloud / GitHub Actions job? Is it acceptable to keep them under
   `strategy/` instead of changing `liveFetcher`?
6. Are these backtest rules acceptable: treat Nov 2025-Mar 2026 (5-10x the liquidity, no fees) as a separate regime;
   count "Other" and late-chart resolutions as real losses; keep the weeks since Nov 13 as a sealed test set; and may
   wallet-following (other traders' fills) be used as a signal or should the strategy use chart data only?

## 10. Files from this review

- Scripts: `strategy/scripts/c00_common.py`, `c01_week_mapping.py`, `c02_weekly_recon.py`, `c03_calibration.py`,
  `c04_extra_checks.py`, `c05_fees_kworb_clock.py` (plus `c00_peek.py`).
- Tables: `strategy/audit/tables_00/events_mapping.csv` (event to tracking week under three rules),
  `weekly_recon_vs_truth.csv` (daily-sum reconstruction against the kworb weekly chart, Global and US),
  `calibration_samples_critic.csv`, `leader_vs_price_critic.csv`.
