# 03 - Top-10 wallet audit (and what the full trade tape adds)

Audit date 2026-11-30. Data pulled 2026-11-13. All numbers below come from scripts in `strategy/scripts/03_*.py`
(raw outputs: `strategy/data_ext/03_analyze_out.txt`, `03_deep_out.txt`, `03_deep2_out.txt`, `03_roles_out.txt`).

## 0. Bottom line

1. **The "top 10 by volume" list is mostly not smart money.** Seven of the ten are penny-collectors or neg-risk
   converters who buy No at 0.98-0.999 on songs that are already dead; two are a wash-trading pair; exactly one
   (`shovelingdigging`) is a directional trader with a measurable edge. Recomputed combined PnL of all ten is
   about **+$10.4k on $1.72M of two-sided volume** (0.6%).
2. **`polymarket_reported_pnl_usd` is wrong for wallets that use neg-risk conversion.** Snoorrason is reported at
   +$49,122; fills marked to resolution give **+$5,925**. A live probe of the positions API shows why: converted Yes
   positions carry a near-zero cost basis (total cost $4.8k versus $182k of actual buys). Do not rank wallets on
   that column.
3. **The repo cache contains the full trade tape for all wallets** (`polymarket-history/cache/trades/`, 256,137
   rows, 14,192 wallets, 182 closed events). This is far more useful than the top-10 extract: it gives real
   executed prices, a full wallet leaderboard, and true volume. I built `strategy/data_ext/tape_all.parquet` from it.
4. **Better "smart money" candidates sit outside the volume top 10**: `KimchiCapital` (86 events, +$5.4k, 15% on
   volume, event-clustered t = 3.0, still active Nov 2026) and `macrosteaks` (Billboard only, 41 events, +$3.0k,
   t = 2.8). Entering one hour after their taker fills would still have earned about +7 to +8 cents/share to
   resolution (t about 2.0 to 2.6). `shovelingdigging` is profitable himself but **not** copyable: the price has
   already moved past his entry an hour later (copy edge -1.2 c/share).
5. **Information arrives at about 14:00 UTC, mostly on Saturday and Sunday.** 27-39% of the week's absolute price
   movement in Spotify markets happens on Saturday, 20-22% on Sunday, 3-4% on Thursday. Contested Spotify trading
   is concentrated at 13:40-14:30 UTC (a single 10-minute bin at 14:00 holds 5.0% of contested USD in the EDT
   months; uniform would be 0.69%). This is consistent with traders reacting to the daily Spotify chart update.
6. **Capacity is small.** Median contested-phase volume per event since August 2026 is $0.5k-3.2k one-sided.
   Median taker order is $6-7, 99th percentile $300-530. A realistic order is a few hundred dollars per event.
7. **Makers win, takers lose, in aggregate**: makers +$19.0k (+1.0% of maker USD), takers -$19.0k, i.e. about
   +/-1 cent/share in the contested phase. Any strategy that crosses the spread starts about 1c/share behind.

## 1. Data integrity findings (affect every other workstream)

| Finding | Evidence | Consequence |
|---|---|---|
| README filter `volume_shares > 0` drops real markets | 79 markets have Gamma `volume_shares = 0` but a price series and 1,216,525 shares in the tape. All are rank-1 events with `week_end_date` 2026-03-06 to 2026-03-27 (31 spotify_global, 32 spotify_us, 16 billboard). **9 of them are winners** (e.g. "Other", "Choosin' Texas", "American Girls"). | Filtering on `volume_shares > 0` makes 9 closed events look like they had no winner and deletes four weeks of March. Filter placeholders by "has a price series or tape trades" instead. |
| Tape vs Gamma volume otherwise agrees | For 1,501 closed markets with Gamma volume > 0, tape shares / 2 divided by `volume_shares` has median 1.000, mean 0.997 (min 0.14, max 1.33). | Cursor pagination looks complete; tape is trustworthy. |
| Cache covers closed events only | 182 event files; the 6 open events (week of 2026-11-13/17) are absent. 33 of 14,637 top-10 fills are in open events. | Maker/taker flags and leaderboard cover closed events only. |
| 4 exact duplicate rows in `top10_trades.csv` | Same tx hash, price, size (influenz.eth x2 pairs, Billy-Ray x2 pairs). Probably two identical maker orders in one tx. | I dropped them (about $45); immaterial. |
| Wash trades at event open | See section 3 (ranks 2 and 4). 12 transactions, $431,772, six Billboard songs crossed at 0.48-0.52 each within 13 minutes, 18 minutes after the event opened. | Volume in that event is fake; the sampled price series for those six markets shows 0.25-0.50 simultaneously (sum of Yes prices far above 1). Prices in the first hour after an event opens are not informative. |
| Reported PnL unreliable | Section 2. | Use fills-based PnL. |
| Maker/taker not in the repo data | `taker_only=false` rows carry no role flag. | **Filled**: pulled `taker_only=true` for all 182 events (`03_pull_taker_flags.py`); every one of 102,174 transactions has exactly one taker wallet. Saved `strategy/data_ext/03_taker_flags.parquet` and `tape_enriched_roles.parquet`. |

### Why fills-based mark-to-resolution PnL is valid under neg-risk conversion

Conversions, splits and merges exchange token bundles that have identical value at resolution (1 No on A converts to
1 Yes on every other outcome; 1 USDC splits to Yes + No). So `sum over fills of dir * (resolution value - price) * size`
equals true PnL as long as tokens are not transferred between wallets and every event's outcomes are exhaustive.
Check: summed over all 14,192 wallets the fills-based PnL is +$28.8 on $6.64M of two-sided volume (zero-sum to
rounding). No fees appeared in the one positions probe (`entry_fees_usdc` = 0 on all 194 rows) - fee status for a new
account is not verified.

## 2. PnL recomputed versus Polymarket-reported

Mark-to-resolution; open markets marked at `last_yes_price`.

| # | wallet | fills | two-sided USD | recomputed PnL | reported PnL | diff | PnL / buy USD | events | event win rate | event t-stat | worst event |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | influenz.eth | 6,892 | 305,037 | +384 | +2,625 | -2,242 | 0.1% | 47 | 81% | 0.62 | -191 |
| 2 | anasheDispatch | 13 | 219,126 | +361 | +361 | 0 | 0.3% | 2 | - | - | - |
| 3 | Ross1212 | 1,885 | 215,643 | -4,313 | -3,285 | -1,029 | -2.1% | 88 | 81% | -0.52 | -7,969 |
| 4 | crawMetox | 14 | 212,649 | -361 | -361 | 0 | -0.3% | 3 | - | - | - |
| 5 | Snoorrason | 490 | 183,899 | +5,925 | +49,122 | -43,197 | 3.3% | 18 | 89% | 1.44 | -129 |
| 6 | shovelingdigging | 1,184 | 135,503 | +6,629 | +5,987 | +642 | 6.6% | 124 | 82% | 1.00 (2.74 ex worst event) | -4,766 |
| 7 | Billy-Ray | 2,297 | 131,887 | +380 | +385 | -5 | 0.3% | 35 | 89% | 0.16 | -1,726 |
| 8 | sweetj | 555 | 113,248 | +699 | +689 | +11 | 0.6% | 64 | 95% | 4.72 | -23 |
| 9 | zzzx2 | 562 | 105,389 | +47 | -78 | +126 | 0.0% | 79 | 94% | 0.02 | -1,706 |
| 10 | SweetChariot | 741 | 101,088 | +601 | +611 | -10 | 0.7% | 54 | 87% | 2.75 | -83 |

- Wallets that only buy and hold (Billy-Ray, sweetj, SweetChariot, the wash pair) reconcile to within $11.
- Wallets with net-short token positions from fills (tokens they sold but never bought, i.e. obtained by
  conversion/split) do not reconcile: Snoorrason has 76 such token positions totalling -443,869 shares, Ross1212 43
  (-21,535 shares). influenz.eth differs by $2.2k with no sells at all, so its reported figure is also affected
  (cause not verified).
- Positions API probe for Snoorrason (`strategy/data_ext/probe_top_traders/positions_snoorrason.json`): Yes positions
  show `total_pnl` +$56.3k with average prices of 0.04-0.07 on eventual winners, while `total_cost_usdc` across all
  positions is only $4,810 against $182,013 of actual buys. The cost of the No tokens that were converted is not
  carried over.
- High win rate with tiny t-stat (Ross1212, zzzx2, Billy-Ray) is the signature of selling tail risk: many small
  wins, one loss that erases them.

## 3. Wallet by wallet

Yes-equivalent price = price for Yes tokens, 1 - price for No tokens. "Contested" = yes-equivalent price 0.05-0.95
and before the eventual winner went above 0.95 for good. Role = exact taker flag from the API.

| wallet | what it does | taker share of USD | USD at yes-eq <= 0.02 | long-Yes share of USD | contested USD | contested PnL | verdict |
|---|---|---|---|---|---|---|---|
| influenz.eth | Buys No only (6,892 buys, zero sells), 90% of USD in same-second baskets of 3+ songs, median token price 0.998. Active Nov 2025 - May 2026. | 91% | 88% | 0% | 18,546 | -374 | Tail-risk seller / basket No buyer. No edge (+0.1%). |
| anasheDispatch + crawMetox | 24 mirrored fills, both wallets in all 12 tx, 2026-03-10 22:24-22:37 UTC, about 36,000 shares per song at 0.48-0.52 on six songs of Billboard "Week of March 21". Other wallets traded those songs at 0.96 / 0.01. | 50% each | 0% | 50% | - | +361 / -361 | Wash trading (volume farming or fund transfer). Ignore. Confirms README caveat. |
| Ross1212 | Buys No (87% short-Yes), mostly longshots at 0.98-0.99 but also fades mid-priced songs. Active all year, fading out after June. | 82% | 65% | 13% | 26,255 | -5,512 | Negative edge. Lost $8,868 buying No on "Drop Dead" at 0.79 (US Spotify, week of 2026-05-08). Counter-indicator at best. |
| Snoorrason | Buys No at 0.98-0.999, converts, dumps the resulting Yes at about 0.001 (269 sells, 446k shares for $1,375). Dec 2025 - Mar 2026 only. | 98% | 92% | 3% | 4,441 | +4,879 | Converter. Almost all profit is one event: Christmas week 2025 global (+$4,109): bought No on "All I Want For Christmas" at 0.32 and Yes on "Last Christmas" at 0.37, with fills starting 14:23-14:26 UTC on Dec 20 and Dec 23. One informed trade, not a repeatable record. |
| shovelingdigging | Directional. 70% long-Yes, 73% of USD at yes-eq 0.3-0.98, trades all six market types, 129 events, active Jan - Nov 2026. | 73% | 4% | 70% | 73,120 | +6,123 | The only top-10 wallet with a real directional edge. Section 4. |
| Billy-Ray | Spotify only. 74% short-Yes; many small No buys (median fill $19), 29% maker. Dec 2025 - Apr 2026. | 71% | 53% | 26% | 15,986 | +665 | Small edge, one -$1,726 event (No on "End of Beginning" at 0.13 token price, i.e. fading an 0.87 favourite... it won). Not informative. |
| sweetj | Buys No at median 0.994, 100% taker, trades 04-11 UTC (72% of USD). Jan - Jul 2026. | 100% | 80% | 16% | 545 | +23 | Pure penny collection: 95% event win rate, +$699 on $113k. Worst event -$23. |
| zzzx2 | Buys No and Yes at about 0.99 (53% at yes-eq <= 0.02, 29% at >= 0.98). | 57% | 53% | 40% | 4,184 | +357 | Penny collection; +$47 total after a -$1,706 event. |
| SweetChariot | Same as sweetj, Billboard-heavy (84% of USD). Trades 20-07 UTC. | 100% | 71% | 33% | 427 | -28 | Penny collection, +$601 on $101k. |

Family split of USD and PnL (top-10 extract):

| wallet | BB #1 USD / PnL | BB #2 | Global #1 | Global #2 | US #1 | US #2 |
|---|---|---|---|---|---|---|
| influenz.eth | 64,678 / -161 | - | 145,055 / +163 | - | 95,304 / +382 | - |
| Ross1212 | 22,239 / +173 | - | 96,278 / +844 | 239 / -96 | 96,550 / -5,411 | 338 / +177 |
| Snoorrason | - | - | 82,926 / +5,222 | - | 100,974 / +702 | - |
| shovelingdigging | 27,179 / -282 | 15,826 / +121 | 29,506 / +4,632 | 11,454 / +3,047 | 37,816 / -2,335 | 13,722 / +1,446 |
| Billy-Ray | - | - | 61,265 / -304 | - | 70,622 / +684 | - |
| sweetj | 8,367 / +269 | - | 59,884 / +258 | - | 44,997 / +173 | - |
| zzzx2 | 43,098 / +1,923 | 3,626 / +11 | 28,883 / +302 | 107 / +1 | 29,444 / -2,191 | 231 / 0 |
| SweetChariot | 85,130 / +609 | 6,366 / +36 | 2,861 / +30 | - | 6,720 / -73 | 11 / 0 |

### Timing

- Events: Spotify events open Friday about 20-22 UTC and the winner market resolves the following Friday 16-19 UTC
  (median 6.8 days). Billboard events open about 10 days before resolving on Monday/Tuesday 20-22 UTC.
- The winner's price stays above 0.95 from a median of **73.8 h** (global #1), **70.3 h** (US #1) and **109 h**
  (Billboard #1) before resolution. #2 markets stay open much longer: 32.4 h, 25.6 h, 20.4 h.
- Most top-10 USD is placed 2-7 days before resolution. USD share after the winner was already decided:
  zzzx2 53%, SweetChariot 46%, influenz.eth 37%, Snoorrason 36%, sweetj 34%, shovelingdigging 8%.
- Hour-of-day USD share in 12-19 UTC: shovelingdigging 70%, Snoorrason 72%, Billy-Ray 61%, zzzx2 58%.
  sweetj and SweetChariot trade off-hours (Asia/Europe morning), consistent with sweeping stale 0.99 offers.
- Nobody in the top 10 trades meaningfully within one hour of event open except the wash pair.

### Do prices move toward their trades?

Signed drift in cents/share, share-weighted, contested fills only, measured from the fill price to the sampled
price 1h/6h/24h later and to resolution. `cost vs p0` = fill price minus the last sampled price before the fill
(positive = paid above the sample). Other wallets' baseline: takers +0.97 / +0.80 / -0.66 / -1.74.

| wallet | n | cost vs p0 | +1h | +6h | +24h | to resolution | t(24h), event-clustered | t(resolution) |
|---|---|---|---|---|---|---|---|---|
| influenz.eth | 1,050 | -1.5 | +0.8 | +0.7 | +0.2 | +0.4 | 0.5 | 0.3 |
| Ross1212 | 592 | +2.4 | +0.5 | +0.5 | +6.7 | -10.2 | 1.3 | -0.8 |
| Snoorrason | 108 | -1.7 | +9.3 | +8.5 | +19.7 | +27.4 | 1.4 | 1.3 |
| shovelingdigging | 1,026 | +9.1 | +5.9 | +6.8 | +9.1 | +3.3 | **4.9** | 0.8 |
| Billy-Ray | 655 | -2.2 | +1.2 | +2.1 | +0.9 | +4.7 | 0.2 | 0.7 |
| sweetj | 68 | +2.7 | -1.8 | -0.1 | +1.9 | +5.2 | 1.7 | 1.6 |
| zzzx2 | 120 | -3.4 | -0.6 | +1.6 | +5.7 | -5.7 | 0.5 | -0.4 |
| SweetChariot | 51 | +6.2 | -1.4 | +0.1 | +1.8 | +1.5 | 0.9 | 0.5 |

Only shovelingdigging shows statistically reliable drift in his direction. Ross1212's trades look right for 24 h
(+6.7c) and then lose 10c to resolution - he fades moves that later turn out to be correct.

## 4. shovelingdigging in detail

- Fills: 691 Buy Yes ($84.9k, median price 0.75), 208 Buy No ($14.9k), 285 sells ($35.7k). 73% taker by USD.
  Taker fills earn +$8,206; his maker fills lose -$1,850 (contested: taker +6.7 c/share, maker -9.1 c/share).
- Long-Yes contested fills: average price paid 0.666, realised win frequency 0.695 (share-weighted, n = 747);
  74% of long USD was on the eventual winner. Short-Yes fills: average yes-eq price 0.496, realised 0.442.
  So the edge is about 3-5 cents per share, not a blowout.
- **Where the money is made**: Spotify Global #1 (+$4,632 on $29.5k) and the #2 markets (+$3,047 global,
  +$1,446 US, +$121 Billboard). He loses on Spotify US #1 (-$2,335) and is flat on Billboard #1 (-$282).
- By entry price (long side): +$2,195 at 0.1-0.3, +$2,659 at 0.3-0.5, **-$1,955 at 0.5-0.7**, +$1,002 at 0.7-0.9.
- Backing the market favourite in #1 markets lost money (-$2,889 on $42.4k); backing the second-priced song made
  +$1,417 on $9.2k; in #2 markets backing the favourite made +$4,328 on $24.5k.
- **Timing**: 50% of his contested USD is traded 13:00-15:59 UTC. In Spotify Global, $14.1k of about $29.8k
  contested USD is in the single hour 14:00-14:59 UTC. Heaviest days: Tuesday (global), Sunday (US), Saturday
  (Billboard).
- Momentum: only 47% of his USD follows a 6-hour price move in his direction (12% flat), mean prior 6h move
  +2.8c. He is not simply chasing price; he pays +9c above the last sampled price, i.e. he is the one moving it.
  Measured from the last fill of each hourly cluster the drift is still +5.0c (1h), +5.8c (6h), +8.1c (24h).
- Check against `spotify_daily.csv` (global only, song-key matches from `04_spotify_global_market_songkey.csv`,
  assuming day D is public by D+1): 70% of his long USD in #1 markets was on the week-to-date streams leader
  among listed songs. Other wallets' long fills: 68%. So "buy the week-to-date leader" is common knowledge, not
  his edge. In #2 markets only 47-59% of his long USD is on the week-to-date #2 song and he profits either way
  (+$1,847 when it is, +$1,274 when it is not, lag = 1 day). Sample: 243 fills, $26.7k - small.
- Stability: first half of his events +$1,374, second half +$4,982. Monthly PnL ranges from -$2,868 (May 2026)
  to +$2,918 (Sep 2026); last two months negative (-$238 Oct, -$1,373 the one closed Nov event).
- Worst events: US Spotify 2026-05-08 "Drop Dead" (-$4,766), US Spotify 2026-06-13 (-$1,628), Billboard #2
  2026-11-11 "Thriller" (-$1,373), Billboard #1 2026-02-10 (-$1,149).
- Size relative to the market: his contested USD equals a median **23%** of the event's total contested one-sided
  volume (90th percentile 76%). He is a large part of the flow in the markets he trades.
- **Copyability**: entering at the sampled price one hour after his taker fills and holding to resolution earns
  -1.2 c/share (t = -0.3, 114 events). His own +6.7 c/share is fully consumed by the +7.8c price move in the first
  hour. He is worth studying, not following.

Plausible information set (inference, not verified): the daily Spotify chart as soon as it is published, converted
to week-to-date totals plus a projection of remaining days; better handling of the #2 race than the crowd. His
weakness is US #1, where a late-week catalyst (Drop Dead) overturned the early-week leader.

## 5. Smart money outside the volume top 10 (full tape, closed events)

Leaderboard saved at `strategy/data_ext/03_wallet_leaderboard.csv`. 60% of wallets are profitable (mostly tiny
amounts); the top 10 by volume earn $10.2k combined.

| wallet | events | two-sided USD | PnL | PnL / USD | event win rate | event t | taker share | families | contested c/share to resolution | copy at +1h (c/share, taker fills) | t(copy) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mistreciberatit | 9 | 33,283 | +86,612 | 260% | 56% | 1.1 | 34% | US 95% | +57 | +64 | 1.2 |
| shovelingdigging | 124 | 134,117 | +6,356 | 4.7% | 82% | 1.0 | 73% | all | +3.3 | -1.2 | -0.3 |
| KimchiCapital | 86 | 36,234 | +5,417 | 15.0% | 83% | **3.2** | 91% | all, 49% in #2 markets | +12.3 | **+7.3** | **2.0** |
| macrosteaks | 41 | 28,522 | +3,000 | 10.5% | 83% | **2.8** | 100% | Billboard only | +8.2 | **+8.0** | **2.6** |
| ageg43oiklbd | 42 | 78,523 | +3,291 | 4.2% | 88% | 0.8 | 95% | Spotify, 74% in #2 | +7.0 | +2.5 | 0.3 |
| kokoroko | 26 | 56,276 | +1,733 | 3.1% | 77% | 2.1 | 43% | Spotify | +3.5 | +3.2 | 0.8 |
| chaosj88 | 70 | 42,411 | +1,241 | 2.9% | 84% | 2.7 | 90% | Spotify | +5.7 | +1.8 | 0.5 |
| gmgmgmgmg | 45 | 14,683 | +1,182 | 8.1% | 73% | 2.2 | 82% | 87% in #2 markets, short-only | +15.7 | -6.1 | -0.4 |

- **mistreciberatit**: $79,854 of the $86.6k came from one event (US Spotify week of 2026-05-08). Between
  2026-05-02 17:18 and 2026-05-05 13:54 UTC it accumulated 53,530 Yes shares of "Drop Dead" at an average 0.145
  and 39,115 No shares of "Choosin' Texas" at 0.173, 66% as resting maker bids while the price fell from 0.49 to
  0.076. `spotify_daily.csv` shows Drop Dead at US rank 2 on May 1-3 and rank 1 from May 4 (US streams 1.48M on
  May 3, 1.87M on May 4, 2.17M on May 5). The last buy was minutes before the roughly 14:00 UTC publication of
  the May 4 figures; the market repriced to 0.97 on May 6. Either an anticipated catalyst or a contrarian
  longshot bid that paid; with 9 events it is not statistically distinguishable. It lost on 4 of 9 events.
- **KimchiCapital**: active 2026-04-08 to 2026-11-09, 43% of contested USD at 13-15 UTC, heaviest Sunday/Monday/
  Saturday, profitable in every price bucket and on both sides, biggest PnL in #2 markets (US #2 +$2,354,
  Billboard #2 +$1,660). Worst event only -$324. First half of events +$3,010, second half +$2,154 (copy edge
  +$2,348 then +$635 - decaying).
- **macrosteaks**: Billboard only (#1 +$2,079, #2 +$921), 1,024 small taker fills, spread across all weekdays,
  median entry 5.3 days before resolution. Only 16% of USD at 13-15 UTC, so not driven by the Spotify update.
  Its copy edge equals its own edge (+8.0 vs +8.1 c/share): the market does not react to its trades within an
  hour. Loses when buying 0.7-0.9 favourites (-$880) and wins fading them (+$1,316).
- **Multiple-testing warning**: 201 wallets have 20+ closed events; 31 have t >= 2 and 49 have t <= -2 (median t
  -0.18). Penny collectors mechanically produce high t until they blow up (sweetj t = 4.7 on +$699). Treat
  KimchiCapital and macrosteaks as hypotheses to validate out of sample, not as proven signals.

## 6. What information do the profitable wallets plausibly trade on?

Evidence-backed:
- **Daily Spotify chart update at about 14:00 UTC.** Price-move share by UTC hour peaks at 14:00 (6.0% global,
  7.0% US; uniform 4.2%; in the US-standard-time months 8.6%). Contested USD by hour: global 34% and US 25% in
  13:00-15:59. In the EDT months the 14:00-14:09 bin holds 5.0% of all contested Spotify USD and 13:40-14:29 holds
  13.7%. The peak stays at 14 UTC in both DST regimes, so the release appears anchored to UTC rather than US
  local time (not confirmed against Spotify itself).
- **The weekend is decisive.** Share of weekly absolute price movement: Saturday 27.5% (global) / 38.5% (US),
  Sunday 22.4% / 19.8%, Monday 17.5% / 12.9%, Thursday 2.9% / 3.7%. The first one or two daily prints of the
  tracking week (Friday and Saturday streams) carry most of the information; by Tuesday afternoon the median
  #1 market is over.
- **#2 markets are less efficient.** They stay undecided about two days longer and are where shovelingdigging,
  KimchiCapital, ageg43oiklbd and gmgmgmgmg earn a disproportionate share.

Inferred, not verified:
- Catalyst knowledge (release schedules, deluxe editions, viral events) behind late-week reversals such as Drop
  Dead (May 2026) and Last Christmas vs All I Want For Christmas (Dec 2025, the lead flipped four times).
- Billboard-specific sources for macrosteaks (mid-week sales/airplay forecasts). Nothing in the repo covers this.

Aggregate price-bias check from the tape (taker fills, pre-decided): Yes bought at 0.05-0.5 (average 0.208) won
33.1% of the time, +12.3 c/share, but event-clustered t = 1.5 and only +2.3 c/share after removing the two
largest events. Yes at 0.5-0.8 (average 0.660) won 59.7%, -6.3 c/share, which flips to +6.3 without the same
two events. **There is no robust favourite-longshot bias in the contested range; H3 results will be dominated by
two upset weeks.**

## 7. Trade sizes and capacity

Top-10 fill sizes (USD): median $15-90 for the real traders (influenz.eth $15, Billy-Ray $19, shovelingdigging $30,
Ross1212 $33, zzzx2 $56, SweetChariot $59, sweetj $90); 99th percentile $450-2,500 (Snoorrason $5,100); maximum single fill $6,494
(Snoorrason, at 0.999). Grouped into hourly parent orders per market: median $33-98 (Snoorrason $9), 90th percentile $225-590
(Snoorrason $2,030), 99th percentile $0.9k-7.7k. Per event: shovelingdigging median $626 (90th percentile $2,520),
Ross1212 $752, influenz.eth $4,815, Snoorrason $5,564 (almost all at 0.98+).

Whole market, wash trades removed (one-sided USD = tape USD / 2):

| family / rank | events | median total per event | median contested per event | 25th-75th pct contested | since Aug 2026: median total | since Aug 2026: median contested |
|---|---|---|---|---|---|---|
| Billboard #1 | 42 | 6,892 | 1,047 | 429 - 3,885 | 2,903 | 865 |
| Billboard #2 | 18 | 6,822 | 2,198 | 973 - 5,066 | 6,883 | 3,171 |
| Spotify Global #1 | 47 | 8,284 | 1,386 | 368 - 4,537 | 3,702 | 1,052 |
| Spotify Global #2 | 15 | 3,805 | 2,033 | 650 - 3,295 | 3,805 | 2,033 |
| Spotify US #1 | 45 | 9,763 | 2,362 | 496 - 4,869 | 3,025 | 453 |
| Spotify US #2 | 15 | 5,261 | 2,890 | 309 - 8,722 | 5,261 | 2,890 |

- Total one-sided volume across all 182 closed events: $3.10M, of which only $873k (28%) was traded while the
  outcome was contested. The rest is 0.98+/0.02- clean-up.
- Liquidity collapsed after Q1 2026: median total per #1 event fell from $30-37k (2026 Q1) to $5.6-9.6k (Q2) and
  $2.8-3.4k (Q3), with a partial recovery in Q4 for Global #1 ($8.3k).
- Contested volume per event-day: median $312-392, 90th percentile $1.8k-3.5k. Spotify contested volume in the
  13-15 UTC window: median $160 per event-day, 90th percentile $1,192.
- Taker orders in the contested phase: median $5.8-6.9, 90th percentile $47-68, 99th percentile $307-527.
  Since August 2026: median $7.9, 90th $65, 99th $496, about 14 taker orders per event-day (median).
- Price range swept inside one taker order: $100-250 orders median 0.1c / mean 2.4c / 90th pct 6c;
  $250-500 median 1c / mean 3.2c / 90th pct 8c; $500-1,000 median 1c / mean 4.1c / 90th pct 10c;
  above $1,000 (65 orders) mean 3.1c. Larger orders happen when depth is available, so these understate impact
  for an order placed at a random time.
- Concentration: top 10 wallets are 36% of contested volume, top 50 are 59% (6,527 wallets).

**Capacity estimate (judgement, not a measurement):** at 10-20% of contested flow, a strategy can deploy roughly
$100-600 per event, about $1-3k per week across six events, with 1-4c of slippage on orders above $250. The edges
measured above are 3-12 c/share, so slippage matters. Passive (maker) entry is worth about +1 c/share on average
versus -1 c/share for takers.

## 8. Traps for the strategy and backtest builders

1. Do not filter markets with `volume_shares > 0` (drops 79 traded markets and 9 winners in March 2026).
2. Do not use `polymarket_reported_pnl_usd` to pick wallets to follow.
3. Volume rank is not skill: 8 of the top 10 by volume have PnL/volume below 1% (one of them negative).
4. `prices_*.csv` is a 10-minute sample of unknown type (mid or last trade). shovelingdigging pays on average 9c
   above the last sample; a backtest that fills at the sampled price is optimistic by several cents on exactly the
   trades that matter. Use tape prices from `tape_enriched_roles.parquet` for execution modelling.
5. Sampled prices in the first hour after an event opens are placeholders (all songs near 0.33-0.50) and one
   Billboard event has wash prints there.
6. Post-trade drift over 24 h is not the same as profit to resolution (Ross1212: +6.7c at 24 h, -10.2c at
   resolution; shovelingdigging: +9.1c vs +3.3c).
7. Wallet-level results are dominated by a few events. Use event-clustered statistics; two upset weeks
   (US 2026-05-08, Global 2025-12-26) account for $119k of the largest wallet gains.
8. After the winner crosses 0.95, 0.99 offers are swept by several dedicated wallets around the clock; there is
   no yield left there worth the tail risk (sweetj: +$699 on $113k).
9. Wallet names are user-set labels and can change; key on wallet address.
10. The follow-the-wallet numbers are in-sample and selected after the fact from 201 candidates.
11. Timestamps are UTC throughout; the daily data `date` is the streaming day, published the next day at about
    14 UTC (inferred). A model must not use day D streams before D+1 14:00 UTC.

## 9. Files produced

- `strategy/scripts/03_build_tape.py`, `03_prep.py`, `03_analyze.py`, `03_deep.py`, `03_deep2.py`,
  `03_probe_api.py`, `03_pull_taker_flags.py`, `03_roles.py`, `03_fl_check.py`, `03_explore*.py`
- `strategy/data_ext/tape_all.parquet` (256,137 fills, all wallets), `tape_enriched_roles.parquet` (adds outcome,
  yes-equivalent price, direction, PnL, timing, sampled prices at 0/+1h/+6h/+24h, exact taker flag, wash flag,
  contested flag), `top10_enriched.parquet`, `event_ref.csv` (event open, resolution, winner-decided time),
  `03_taker_flags.parquet`, `03_wallet_leaderboard.csv`, `probe_top_traders/` (raw API samples)
