# 01 - Polymarket weekly song markets: data audit

Scope: `polymarket-history/data/markets.csv` and `prices_<family>.csv` (pulled 2026-11-13), cross-checked against
`polymarket-history/cache/trades/*.json` (full fill tape for the 182 resolved events) and a few live Gamma API lookups.
Audit run 2026-11-30. Every number below comes from the scripts in `strategy/scripts/a01..a13_*.py`.
Derived tables are in `strategy/audit/tables_01/`; intermediate parquet files in `strategy/data_ext/derived/`.

## 0. Headline

1. The data is structurally clean (unique ids, no duplicate price points, exactly one winner in all 182 resolved events,
   10-minute grid 98% complete) but four things will silently break a backtest if ignored:
   - **`volume_shares = 0` does not mean "placeholder".** 79 real markets across 9 events in March 2026 have volume 0 only
     because Gamma returns `volume = null` for them. They have full price history and 1.2M shares / $586k of fills in the
     trade cache. The README filter `volume_shares > 0` drops 6 whole events, including the single largest event in the set.
   - **The first ~18 hours of every price series are empty-book midpoints (~0.50 for every song).** Median sum of Yes prices
     in the first hour is 2.87. These are not tradable prices.
   - **`open_time_utc` is the slot-creation time, not the time a song became tradable.** 29 songs were added mid-week
     (first price 20-161h after the event opened); 10 of those 29 won.
   - **"Other" is a real outcome with no price series.** It won 5 of 182 events (2.7%). The sum of listed Yes prices is
     therefore legitimately below 1 when an unlisted song is in contention.
2. Liquidity is thin and has collapsed since Q1 2026. Median event traded $35k/$30k/$32k (Billboard/Global/US) in 2026Q1
   and $4.2k/$3.4k/$3.1k in 2026Q3. Only 25% of USD volume traded at Yes-equivalent prices between 0.10 and 0.90;
   48% is No-buying on dead songs at Yes <= 0.02. Median event had only $713 traded in the 0.10-0.90 zone.
3. 67 of 182 resolved events (37%) were contested by the mid-week definition (winner priced below 0.80 or not listed);
   66 (36%) were foregone (winner >= 0.95). #2 markets are contested far more often (58%) than #1 markets (29%).
4. Mid prices are roughly calibrated at the favourite level (favourite mean price 0.813, win rate 0.819, n=182), so the
   edge has to come from information, not from a blanket favourite/longshot rule.

## 1. Coverage

### 1.1 Family x rank

Title date = the date in the event title (Spotify: week label; Billboard: chart "Week of" Saturday).

| family | rank | events | resolved | open at pull | markets | named songs | slots ("Song X") | "Other" | named with price history | first title date | last title date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| billboard_hot100 | 1 | 43 | 42 | 1 | 812 | 374 | 395 | 43 | 373 | 2026-01-17 | 2026-11-21 |
| billboard_hot100 | 2 | 19 | 18 | 1 | 297 | 145 | 133 | 19 | 145 | 2026-04-25 | 2026-11-21 |
| spotify_global | 1 | 48 | 47 | 1 | 984 | 444 | 492 | 48 | 444 | 2025-11-20 | 2026-11-13 |
| spotify_global | 2 | 16 | 15 | 1 | 245 | 123 | 106 | 16 | 123 | 2026-07-24 | 2026-11-13 |
| spotify_us | 1 | 46 | 45 | 1 | 919 | 419 | 454 | 46 | 419 | 2025-12-18 | 2026-11-13 |
| spotify_us | 2 | 16 | 15 | 1 | 239 | 118 | 105 | 16 | 118 | 2026-07-24 | 2026-11-13 |
| total | | 188 | 182 | 6 | 3,496 | 1,623 | 1,685 | 188 | 1,622 | | |

- 3,496 rows, all `market_id` / `condition_id` / `yes_token_id` unique. 188 events.
- Real vs placeholder: 1,623 named song markets; 1,685 unused slots ("Song A".."Song O", "Song 1".."Song 7"); 188 "Other"
  (one per event). Slots and "Other" never have price history or volume. 8.6 named songs per event on average (min 5, max 17).
- By the README's rule (`volume_shares > 0`) only 1,543 markets look real. The other 80 named markets are: 79 with
  missing volume (section 5.1) and 1 genuinely never-traded listing ("Body to Body - BTS", Billboard week of April 4).

### 1.2 Missing weeks (inside each series' own first-to-last span)

| family | rank | weeks in span | events | missing | missing title dates (approx) |
|---|---|---|---|---|---|
| billboard_hot100 | 1 | 45 | 43 | 2 | chart weeks of 2026-03-14 and 2026-10-31 |
| billboard_hot100 | 2 | 31 | 19 | 12 | 2026-05-02 through 2026-07-11 (11 weeks: one-off April 25 event, then relaunch July 18), and 2026-10-24 |
| spotify_global | 1 | 52 | 48 | 4 | ~2025-11-28, ~2026-06-05, ~2026-07-10, ~2026-10-23 |
| spotify_global | 2 | 17 | 16 | 1 | ~2026-10-23 |
| spotify_us | 1 | 48 | 46 | 2 | ~2026-06-05, ~2026-07-10 |
| spotify_us | 2 | 17 | 16 | 1 | ~2026-10-23 |

I pulled all 940 events under Gamma music tag 100 (`strategy/data_ext/gamma_event_samples/music_tag_event_titles.csv`)
and found no differently-titled weekly #1/#2 song event for any of those weeks, so the gaps appear to be weeks Polymarket
did not list (or did not tag as music), not a regex miss in the pull script. Not verified beyond the tag listing.

Series start dates differ: Spotify Global #1 from Nov 2025, Spotify US #1 from Dec 2025, Billboard #1 from Jan 2026,
all three #2 series effectively from mid-July 2026.

### 1.3 The repo is 17 days stale

The same Gamma listing shows the 6 events open at pull time have since resolved, and 16 newer weekly events exist
(Spotify x4 for Nov 20 and Nov 27, Billboard x2 for Nov 28 and Dec 5, plus 6 currently open for Dec 4 / Dec 12).
Re-running `pull_polymarket_history.py` would add about 3 weeks per series.

### 1.4 `week_end_date` is not a reliable key

`week_end_date` is Gamma's scheduled `endDate`, not the chart date. For Billboard it falls on Tue (44 events), Wed (10),
Mon (6), Thu (1), Sat (1), 2-5 days before the "Week of" Saturday. For Spotify it equals the title date in 107 of 126
events and is off by +1/-1 day in the rest. Spotify title dates are themselves inconsistent: 122 Fridays, 4 Thursdays.
Join on `event_id` / `market_id` and derive the chart week from the title or the resolution time, never from `week_end_date`.

## 2. Per-event checks

### 2.1 Winners

- All 182 resolved events have exactly one market with `won = 1`. The 6 open events have none. No partially-closed events.
- `won` is derived in the pull script as `outcomePrices[0] > 0.5`; a 50/50 resolution would be invisible. None suspected.
- **"Other" won 5 events (2.7%)**. It has no price series, so in these events every priced market lost:

| event | why |
|---|---|
| Spotify Global #1 (March 6) and Spotify US #1 (March 6) | closed 2026-03-08 07:18 UTC, 55h after the tracking week ended; the rules say the market defaults to "Other" if Spotify has not published by 11:59 PM ET the day after. Consistent with a late Spotify chart, not verified. Listed favourite was 0.84 (Global) mid-week. |
| Spotify Global #1 (March 20) | "Other" won; cause not verified |
| Billboard #1 week of June 13 | unlisted song won; all listed songs fell to < 0.01 two days before resolution |
| Spotify US #1 (October 16) | unlisted song won; listed songs summed to < 0.2 from Tuesday on |

- In 177 of 182 events the winner has a price series. Its last sampled price is >= 0.965 in all 177; no loser's last sample is above 0.1.

### 2.2 Sum of Yes prices across an event

Method: 10-minute grid per event, forward-fill each market between its own first and last sample, sum across priced
markets, stop at the first market close. 192,720 event-timestamps. The series are Polymarket's sampled price (midpoint
style, 0.001 tick, values like 0.0005 and 0.9995), not executable quotes, so a sum above 1 is not an arbitrage by itself.

| window | n obs | 5% | 25% | median | 75% | 95% |
|---|---|---|---|---|---|---|
| first hour after first price | 1,316 | 1.023 | | 2.865 | | 5.000 |
| 1-6h after first price | 5,640 | 0.935 | | 1.964 | | 4.295 |
| 6-24h after first price | 20,304 | 0.705 | | 1.116 | | 3.190 |
| > 24h after open and > 1h before resolution | 164,731 | 0.838 | 1.001 | 1.009 | 1.027 | 1.254 |

- **Opening artifact.** 56% of all markets have a first sampled price in [0.45, 0.55] and the median is 0.48: an empty or
  one-sided book reports a ~0.5 midpoint. The sum takes a median of 17.7 hours (75th pct 31.8h, 90th pct 65.4h) to settle
  inside [0.9, 1.1] for a full hour.
- **Steady state.** After the first 24h the median sum is 1.009, i.e. about +1% overround on midpoints. 77% of observations
  are above 1.00, 31% above 1.02, 16% above 1.05, 9.5% above 1.10; 13% are below 0.98 and 6.8% below 0.90. The median is
  stable by quarter (1.003-1.013).
- **Overround grows with uncertainty.** When the top price is 0.95-0.99 the 5-95% band is 0.992-1.070; when the top price
  is 0.5-0.8 it is 0.797-1.638; below 0.5 it is 0.056-3.092.
- **#2 markets are much noisier.** 95th percentile of the settled sum: Global #2 2.78, US #2 2.24, Billboard #2 1.59,
  versus 1.10-1.15 for the #1 markets. Stale mids on several thin songs stack up.
- **Underround is mostly "Other" mass.** In events where "Other" won the settled median sum is 0.56 (5th pct 0.04);
  where a listed song won it is 1.010 (5th pct 0.898). Nine events have a lifetime mean sum below 0.9; three are "Other"
  wins and five have the eventual winner added late (section 4.3).

## 3. Price-series quality

- 1,628,285 rows, 1,622 markets. No duplicate (market, ts), no nulls, `ts` and `timestamp_utc` agree everywhere, prices
  within [0.0005, 0.9995]. Series run from 2025-11-15 01:30 to 2026-11-13 05:42 UTC.
- **Grid completeness.** Median step 600s; 98.1% of steps <= 660s; 314 steps exceed 1h; the largest gap is 3.35h; none
  exceed 6h. Median fill ratio (points / expected 10-minute points) is 1.00, 5th percentile 0.85.
- **Start/end alignment.** First price is a median 0.33h after `open_time_utc` (95th pct 0.44h); last price is a median
  0.09h before `close_time_utc` (max 0.56h). Never before open, never after close. Exception: 20 closed markets start
  more than 24h after their `open_time_utc` (late-added songs, section 4.3).
- **Staleness.** The grid is complete because the API forward-fills, not because the market trades. Per market, a median
  82% of 10-minute points are unchanged from the previous point (5th pct 49%, 95th pct 96%). The longest flat run per
  market has median 28.8h, 75th pct 48.3h, 95th pct 106h. Median number of price changes over a market's life is 171
  (10th pct 50). Medians are similar across families (longest flat run 24-37h).
- **Trades vs sampled mid** (fills more than 24h after open and more than 1h before resolution, matched to the prior
  10-minute sample): the absolute gap is the best available proxy for half-spread plus staleness.

| sampled mid | fills | 25% | median | 75% | 90% |
|---|---|---|---|---|---|
| < 0.05 | 45,865 | 0.0010 | 0.0020 | 0.0045 | 0.0140 |
| 0.05-0.20 | 6,759 | 0.0100 | 0.0226 | 0.0480 | 0.0811 |
| 0.20-0.80 | 11,101 | 0.0150 | 0.0367 | 0.0977 | 0.2075 |
| 0.80-0.95 | 8,025 | 0.0100 | 0.0150 | 0.0335 | 0.0600 |
| > 0.95 | 11,990 | 0.0015 | 0.0041 | 0.0100 | 0.0180 |

  In the contested zone a fill is typically 3.7 cents away from the sampled price and 10% are more than 20 cents away.
  A backtest that fills at the sampled mid in this zone is overstating edge by several cents per share.

## 4. Event timeline

Conventions: tracking week = Friday 00:00 to the following Friday 00:00 **UTC** (assumed; neither Spotify's nor
Luminate's day boundary is documented in the repo). Resolution time = the winner's `close_time_utc`.
Rules text was read from live Gamma event descriptions (samples in `strategy/data_ext/gamma_event_samples/`).

### 4.1 Spotify Global and Spotify US (identical schedule)

Rules: "Spotify ... updates it on Fridays to reflect streaming data for the previous week, beginning on the preceding
Friday and ending on Thursday"; defaults to "Other" if not published by 11:59 PM ET on the day after.

| step | typical time | evidence |
|---|---|---|
| tracking week starts | Fri 00:00 UTC | rules text |
| market opens (first price) | Fri ~21:00-23:00 UTC, median 21.5-23h into the tracking week | 84 of 126 open on Fri, 30 on Sat (UTC). 10th-90th pct: 18-25h early on, 21-48h since July; max 113h |
| prices become meaningful | ~18h later, i.e. Saturday afternoon UTC | sum-settling time, section 2.2 |
| tracking week ends | Thu 24:00 UTC | rules text |
| chart published | Fri ~14:00-15:00 UTC | when the winner crosses 0.99 for good within 8h of resolution, the crossing is at median 15.2 UTC (Global, n=26) / 14.9 UTC (US, n=28), always a Friday |
| market resolves | Fri ~17:00 UTC, median 16.9-18.0h after week end | 118 of 122 on Friday; 10th-90th pct 16.2-22h; two events at +55h (March 6, "Other") |
| market life | median 162-165h (6.8 days) | |

The whole market lives inside its own tracking week. At open, about one of seven days has elapsed and (assuming a daily
chart for day D is published on D+1, **not verified in this audit**) zero days of that week's data are public. By the
mid-week reference point (Mon 12:00 UTC) 3.5 days have elapsed and two to three daily charts are public. After Thu 24:00
UTC all streams have happened; the last daily chart and the weekly chart both arrive on Friday, within hours of resolution.

### 4.2 Billboard Hot 100

Rules: chart updated "each Tuesday (with adjusted release schedules on some holiday weeks), reflecting data from the
previous week (Friday-Thursday)", titled "Week of (date of the upcoming Saturday)". Chart dated Saturday D therefore
tracks Friday D-15 through Thursday D-9. The November 2026 rules also carry an alphabetical tie-break that the
January and June 2026 samples do not have.

| step | typical time | evidence |
|---|---|---|
| tracking week | Fri D-15 00:00 to Fri D-8 00:00 | rules text |
| market opens, chart weeks before April 2026 (10 events) | median 120h into the tracking week (Tue/Wed evening UTC, right after the previous chart) | min 118h, max 168h |
| market opens, April to mid-July 2026 (16 events) | median 94h in; ranges from 19h to 187h | transition period |
| market opens, since mid-July 2026 (36 events) | median 23.3h in (Friday night / Saturday UTC); 10th-90th pct 20.5-58.9h | |
| tracking week ends | Thu 24:00 UTC | |
| top of chart announced | Mon ~18:00 UTC | final crossing of 0.99 within 8h of resolution: median 18.0 UTC (n=33), 29 on Mon, 3 Tue, 1 Wed |
| market resolves | Mon ~21:00 UTC, median 94h after week end | 38 on Mon, 19 on Tue, 2 Wed, 1 Fri; early 2026 had delays up to 185h |
| market life | median 143h before April 2026; 239h (10 days) since mid-July | |

Unlike Spotify, a Billboard market stays open for about four days after the tracking week has ended. During that window
all streaming for the week has already happened; what remains unknown publicly is the airplay and sales component and
Billboard's weighting. In the early regime the market only opened on day 5-6 of the tracking week, so there is no
"early-week" price at all for those 10 events.

### 4.3 Songs added after the event opened

29 markets have a first price more than 6h after their event's first price (median 71h later, max 161h); 16 of 188
events have at least one. **10 of the 29 won** (34%, against a base rate of roughly one winner in 8.6 named songs).
Examples: SWIM - BTS (Billboard week of April 4 and Spotify Global March 27), Aperture - Harry Styles (US, Jan 30),
The Great Divide - Noah Kahan (US, Feb 6), American Girls - Harry Styles (Global and US, March 13), Billie Jean -
Michael Jackson (Global, July 3). Before a song is listed its probability sits in the untradable "Other" bucket.
`open_time_utc` in `markets.csv` does not reveal lateness for most of them (it is within 0.3h of the event open for the
slot that was later renamed); use the first timestamp in the price file.

### 4.4 Close-time stragglers

Within an event, markets do not all close together. The gap between the first and last market close has median 0.46h
but 90th pct 338h and max 6,941h. Losing-song markets can stay unresolved for weeks (e.g. Billboard week of January 17:
winner closed Jan 14, some losers closed Feb 5). Use the winner's close as the event resolution time; capital in a No
position on a straggler is locked until that market closes.

## 5. Volume and liquidity

### 5.1 Units and the March 2026 hole

- `volume_shares` is in shares: for the 1,501 resolved markets with volume > 0, half the summed fill size in the trade
  cache equals `volume_shares` (ratio 1.000 at the 5th through 95th percentile). USD notional (size x token price) is
  43% of shares overall.
- 79 named markets in 9 events between March 6 and March 28, 2026 have `volume_shares = 0` because Gamma returns
  `volume: null` for them (confirmed on event 235068). The trade cache holds their real volume:

| event | shares | USD | fills |
|---|---|---|---|
| Billboard #1 week of March 21 | 559,080 | 262,689 | 1,710 |
| Spotify US #1 (March 13) | 215,848 | 82,874 | 2,846 |
| Billboard #1 week of March 28 | 114,285 | 81,819 | 863 |
| Spotify Global #1 (March 13) | 85,239 | 43,329 | 1,043 |
| Spotify Global #1 (March 6) | 74,264 | 35,443 | 1,276 |
| Spotify US #1 (March 6) | 68,496 | 31,977 | 1,362 |
| Spotify US #1 (March 20) | 55,512 | 27,697 | 777 |
| Spotify Global #1 (March 20) | 34,103 | 16,473 | 646 |
| Spotify Global #1 (March 27), partial | 9,697 | 4,329 | 322 |

  Patched totals: 7,555,358 shares across 1,622 traded markets; $3,319,922 USD across the 182 resolved events.
  A patched per-market table is in `tables_01/market_trade_volume.csv`, per-event in `tables_01/event_volume.csv`.

### 5.2 Distribution

Per market (1,622 traded): median 1,087 shares / $453; 64% traded under $1,000; 3.5% over $10,000.

Per resolved event, USD:

| family | rank | events | 10% | 25% | median | 75% | 90% | max | total USD |
|---|---|---|---|---|---|---|---|---|---|
| billboard_hot100 | 1 | 42 | 1,934 | 2,546 | 6,892 | 21,034 | 41,079 | 264,333 | 1,023,944 |
| billboard_hot100 | 2 | 18 | 2,268 | 3,491 | 6,822 | 9,305 | 10,039 | 17,300 | 122,589 |
| spotify_global | 1 | 47 | 3,029 | 3,763 | 8,284 | 25,656 | 48,130 | 187,057 | 1,125,238 |
| spotify_global | 2 | 15 | 1,804 | 2,809 | 3,805 | 5,467 | 6,798 | 7,762 | 62,716 |
| spotify_us | 1 | 45 | 2,405 | 4,272 | 9,763 | 27,697 | 58,016 | 82,874 | 875,690 |
| spotify_us | 2 | 15 | 1,732 | 2,295 | 5,261 | 12,965 | 15,774 | 16,059 | 109,745 |

- **Concentration.** The top 10 events hold 40% of all USD volume, the top 20 hold 55%. 71 of 182 events traded less
  than $5k, 114 less than $10k, only 35 traded $25k or more.
- **Decay over time** (median USD per event, Billboard / Global / US): 2026Q1 35,364 / 30,188 / 31,977; 2026Q2 6,892 /
  5,622 / 9,621; 2026Q3 4,175 / 3,443 / 3,098; 2026Q4 6,906 / 6,712 / 6,911. Since mid-August the median event is
  $2.8k-$7.0k in every series.
- **Where the volume sits.** By Yes-equivalent fill price: 48.3% of USD at <= 0.02 (No bought at ~0.98+ on dead songs),
  7.3% at 0.02-0.10, 25.0% at 0.10-0.90, 7.6% at 0.90-0.98, 11.7% above 0.98. USD traded per event in the 0.10-0.90
  zone before resolution: 10th pct $18, 25th pct $112, median $713, 75th pct $3,144, 90th pct $8,022 ($820,890 in total).
- **Fill size.** 102,174 fills; median $5.13, 75th pct $17.50, 90th pct $50, 99th pct $539.
- **Activity while contested.** For a market-day with mid in (0.1, 0.9): median 6 fills and $109 traded; 75th pct 20 fills / $465.
- **Timing.** Spotify: 21-25% of USD trades more than 5 days before resolution, 58-63% between 1 and 5 days, 16% in the
  last 24h. Billboard: 51% more than 5 days before resolution, 16% in the last 24h.
- **Contested weeks draw more money on Billboard only.** Median event shares, contested vs not: Billboard 22,553 vs
  8,592; Global 12,947 vs 11,211; US 14,642 vs 14,258 (reported shares, March hole not patched in this split).
- **Participants.** 14,192 wallets; the top 10 account for 26% of wallet-side USD, the top 50 for 50%.
- **Fees and rewards are not in the repo.** Live Gamma metadata shows `feesEnabled: true` with `makerBaseFee` and
  `takerBaseFee` of 1000 on the two November 2026 Billboard events I sampled, and `feesEnabled: false` on the sampled
  Spotify events and on earlier Billboard events. Markets also carry liquidity-reward settings (`rewardsMaxSpread` 4.5,
  `rewardsMinSize` 20-50), minimum order size 5 and tick 0.001. I did not determine what the fee units mean in cents.

### 5.3 What is tradable

Realistic capacity per event is in the hundreds of dollars for a contested position, with a cost of about 2-4 cents per
share against the sampled price (section 3), and far less in the #2 markets and in most weeks since Q2 2026. The
handful of big weeks (album releases, Christmas, BTS, Bad Bunny) carry most of the capacity.

## 6. Labels, songs and artists

- All 1,623 named labels are split with " - " (1,617) or " by " (only the 6 labels of the first Spotify event,
  November 20, 2025); no en-dash labels, no blank artist among named markets. `Been by Now - Morgan Wallen` contains
  both separators and is split correctly because " - " is tried first. Slots and "Other" have a blank artist (1,873 rows).
- Split errors: `Dracula - JENNIE Remix - Tame Impala & JENNIE` splits on the first hyphen, giving artist
  "JENNIE Remix - Tame Impala & JENNIE" (2 rows). Nothing else found mis-split.
- The file is valid UTF-8 (no replacement characters); 54 labels contain non-ASCII characters (ADELA with accented E,
  LA CANCION with accented O, curly apostrophes). Read with `encoding='utf-8'`; a Windows console will garble them.
- **Distinct songs.** 159 distinct raw labels, 152 distinct raw (song, artist) pairs, **125 distinct songs** after
  normalising case, accents, punctuation, parentheticals and reducing to the primary artist. 69 primary artists.
  27 songs appear under more than one raw spelling, for example:
  - `Golden - HUNTR/X: EJAE, Audrey Nuna & REI AMI` / `Golden - HUNTR/X` / `Golden by HUNTR/X`
  - `Beauty and a Beat - Justin Bieber, Nicki Minaj` / `... ft. Nicki Minaj` / `Beauty And A Beat - Justin Bieber`
  - `Earrings - Malcolm Todd` / `Earrings - Malcom Todd` (typo)
  - `Stateside + Zara Larsson - PinkPantheress, Zara Larsson` / `... Pink Pantheress & Zara Larsson` / `Stateside - PinkPantheress with Zara Larsson`
  - `Choosin' Texas` with straight and curly apostrophe; `LA CANCION - Bad Bunny` with and without a trailing space
- A raw-string join to Spotify/YouTube data will miss these; join on a normalised key (`tables_01/songs_normalized.csv`).
- Repetition: 46 songs appear in 10 or more events; 11 appear in only one. `Choosin' Texas - Ella Langley` is listed in
  118 events and won 45. Only 36 distinct songs ever won. Distinct winners per series: Billboard #1 11, Billboard #2 8,
  Global #1 15, Global #2 7, US #1 18, US #2 7. The 182 outcomes are far from independent.

## 7. Contested weeks vs foregone conclusions

Definition. Reference point = tracking-week start + 3.5 days (Monday 12:00 UTC), provided the market had been open at
least 24h by then (to avoid empty-book mids); otherwise the first later checkpoint that satisfies this. 140 of 182
events use the Monday point; 25 Billboard events use a later one because the market opened late in the tracking week.
An unlisted ("Other") winner counts as price 0.

| class at reference point | BB #1 | BB #2 | Global #1 | Global #2 | US #1 | US #2 | all | share |
|---|---|---|---|---|---|---|---|---|
| foregone (winner >= 0.95) | 22 | 4 | 20 | 3 | 16 | 1 | 66 | 36.3% |
| leaning (0.80-0.95) | 9 | 5 | 13 | 2 | 15 | 5 | 49 | 26.9% |
| contested (0.50-0.80) | 4 | 2 | 7 | 5 | 4 | 5 | 27 | 14.8% |
| upset (winner < 0.50) | 6 | 7 | 5 | 5 | 8 | 4 | 35 | 19.2% |
| unlisted winner ("Other") | 1 | 0 | 2 | 0 | 2 | 0 | 5 | 2.7% |
| events | 42 | 18 | 47 | 15 | 45 | 15 | 182 | |

- **Contested = winner below 0.80 or unlisted: 67 of 182 (36.8%).** By rank: #1 markets 39 of 134 (29%), #2 markets
  28 of 48 (58%). Using the favourite's price instead (favourite below 0.80) gives 57 events (30-34% per family).
- Full list with prices at each checkpoint: `tables_01/contested_events.csv`; all events: `tables_01/event_classified.csv`.

How fast uncertainty resolves (winner's sampled price; resolved events; "Other" winner = 0):

| checkpoint | Billboard: median, share < 0.8 | Global: median, share < 0.8 | US: median, share < 0.8 |
|---|---|---|---|
| week start + 2d | 0.780, 51% (n=35) | 0.760, 57% (n=53) | 0.695, 64% (n=50) |
| week start + 3.5d | 0.942, 36% (n=36) | 0.885, 41% (n=54) | 0.910, 38% (n=53) |
| week start + 5d | 0.912, 33% (n=48) | 0.978, 16% (n=62) | 0.966, 23% (n=60) |
| week end | 0.971, 14% (n=56) | 0.994, 6.5% (n=62) | 0.991, 10% (n=60) |
| 24h before resolution | 0.986, 5% (n=60) | 0.992, 6.5% (n=62) | 0.990, 10% (n=60) |
| 6h before resolution | 0.992, 3.3% (n=60) | 0.994, 6.5% (n=62) | 0.994, 11.7% (n=60) |
| 1h before resolution | 1.000, 1.7% (n=60) | 1.000, 3.2% (n=62) | 1.000, 3.3% (n=60) |

(The week start + 2d row still contains some empty-book mids for markets that opened late; treat it as indicative.)

Convergence of the winner (177 events with a priced winner), hours before resolution at which the winner's price was
last below the threshold:

| threshold | Billboard 25% / median / 75% | Global 25% / median / 75% | US 25% / median / 75% |
|---|---|---|---|
| 0.80 | 92.6 / 139.2 / 202.5 | 73.7 / 95.7 / 146.3 | 51.2 / 97.2 / 127.3 |
| 0.95 | 34.2 / 91.1 / 144.5 | 26.3 / 70.9 / 96.7 | 21.8 / 54.5 / 95.9 |
| 0.99 | 3.4 / 6.5 / 28.6 | 2.6 / 13.4 / 44.7 | 2.6 / 8.9 / 56.1 |

- The winner was at >= 0.95 for good before the tracking week even ended in 83% of Spotify Global events, 76% of Spotify
  US events and 49% of Billboard events.
- In 12% (Billboard), 13% (Global) and 21% (US) of events the winner only reached 0.95 for good in the last 6 hours.
- Late surprises with real money behind them (winner's price 6h before resolution): Spotify Global Dec 26, 2025 (Last
  Christmas 0.44, $187k event); Spotify US June 12 (Choosin' Texas 0.16, favourite at 0.84 lost); Spotify US May 1
  (Doors - Noah Kahan 0.014, favourite at 0.986 lost); Spotify US #2 Nov 6 (0.46); Spotify US #2 Sept 11 (0.46);
  Spotify US #2 Aug 7 (0.40); Billboard #2 July 25 (0.72). All Spotify cases happened after the tracking week had
  ended, i.e. with six of seven days' data presumably public.

### 7.1 Calibration snapshot (sampled mids, not executable)

Favourite at the reference point, n=182: mean price 0.813, win rate 0.819.

| favourite price | n | win rate | mean price |
|---|---|---|---|
| <= 0.50 | 22 | 0.364 | 0.400 |
| 0.50-0.65 | 22 | 0.727 | 0.578 |
| 0.65-0.80 | 13 | 0.769 | 0.698 |
| 0.80-0.90 | 23 | 0.826 | 0.855 |
| 0.90-0.95 | 35 | 0.857 | 0.928 |
| 0.95-0.99 | 66 | 0.985 | 0.974 |

All markets at week start + 3.5d (1,242 markets, 148 events, at least 24h after open):

| price bucket | n | mean price | win rate |
|---|---|---|---|
| 0-0.02 | 766 | 0.006 | 0.004 |
| 0.02-0.05 | 167 | 0.031 | 0.012 |
| 0.05-0.10 | 41 | 0.069 | 0.049 |
| 0.10-0.20 | 44 | 0.156 | 0.023 |
| 0.20-0.35 | 41 | 0.267 | 0.195 |
| 0.35-0.50 | 58 | 0.416 | 0.259 |
| 0.50-0.65 | 19 | 0.581 | 0.684 |
| 0.65-0.80 | 12 | 0.701 | 0.667 |
| 0.80-0.90 | 16 | 0.850 | 0.812 |
| 0.90-0.95 | 29 | 0.929 | 0.828 |
| 0.95-0.98 | 36 | 0.970 | 0.972 |
| 0.98-1.00 | 13 | 0.985 | 1.000 |

Songs priced 0.10-0.50 mid-week won less often than priced (143 markets, 24 wins against about 42 implied by price), and 0.90-0.95
favourites won 83%. Part of the 0.10-0.50 shortfall is the +1% to +5% overround, which sits in exactly these buckets.
Sample sizes per bucket are small and observations within an event are dependent; this is a lead, not a result.

High-priced favourites that lost (sampled mid): at 6h before resolution, favourites >= 0.95: 160 events, 1 loss, mean
price 0.991, win rate 0.994. At tracking-week end, favourites >= 0.95: 143 events, 1 loss, mean price 0.987, win rate
0.993. At week start + 3.5d, favourites >= 0.90: 78 events, 6 losses, mean price 0.957, win rate 0.923. Buying
near-certain favourites earned roughly zero at mid before costs and carries a rare 0.98-to-0 loss.

## 8. Traps for the strategy and backtest builders

1. Do not filter real markets with `volume_shares > 0`. Use "label is not a slot / Other" or "has price history".
2. Do not use any price in the first 24h after an event opens (or until the event sum is within ~0.9-1.1). Most are 0.5 empty-book mids.
3. Sampled prices are forward-filled mids. Model fills at mid +/- 2-4 cents in the 0.2-0.8 zone, cap size at a fraction of the few hundred dollars that actually traded, and prefer the trade tape for execution prices.
4. "Other" can win (2.7%) and cannot be bought directly; it has no price. Normalising listed prices to sum to 1 is wrong when an unlisted song is live. A late Spotify chart also resolves to "Other".
5. Late-added songs: use the first price timestamp as the listing time. A model that only scores songs listed at open misses 10 winners.
6. `week_end_date` is not the chart date and Spotify title dates mix Thursdays and Fridays. Derive the tracking week from the resolution Friday (Spotify) or the "Week of" Saturday minus 15 days (Billboard).
7. The Billboard regime changed: before April 2026 markets opened on day 5-6 of the tracking week; since mid-July they open on day 1 and run 10 days. Do not pool timing features across regimes without a flag.
8. Chart publication precedes formal close by 2-3h (Spotify ~14-15 UTC Friday, Billboard ~18 UTC Monday). Any signal timestamped after publication is look-ahead; `close_time_utc` is too late as an information cutoff.
9. Losing markets can stay open days or weeks after the winner resolves; do not use the event's last close as resolution time, and account for locked capital on No positions.
10. Outcomes are heavily autocorrelated (one song won 45 events; 36 distinct winners in 182 events) and the three #1 series often share the same story in the same week. Effective sample size is far below 182.
11. Volume in the README and CSV is shares, not dollars (USD is ~43% of shares), and half of all USD volume is No-buying at 0.98+.
12. Fees are now enabled on at least some Billboard markets and are not recorded in `markets.csv`.
13. Song labels are inconsistent across weeks (27 songs with multiple spellings, one typo, one mis-split remix). Join on a normalised key.

## 9. Not verified / open items

- The publication lag of Spotify daily charts and the day boundary (UTC or otherwise) of the Spotify and Luminate tracking weeks. Section 4's "how much is known" statements depend on these.
- Why "Other" won Spotify Global March 20, and which unlisted songs won Billboard June 13 and Spotify US October 16.
- Whether the sampled price is a pure midpoint or falls back to last trade when the spread is wide. Historical bid/ask is not in the repo.
- The meaning of the fee fields (1000) and which markets have fees enabled.
- Whether the missing weeks (section 1.2) exist on Polymarket under a tag other than music.
- The trade cache covers only the 182 events resolved at pull time; fills for the 6 then-open events are absent.

## 10. Files produced

- Scripts: `strategy/scripts/a01_common.py`, `a02_coverage.py`, `a03_prices.py`, `a04_events_timeline.py`, `a05_summ.py`, `a06_contested.py`, `a07_trades_build.py`, `a08_liquidity.py`, `a09_misc.py`, `a10_final.py`, `a11_spot.py`, `a12_favloss.py`, `a13_gamma_titles.py` (plus exploratory `a01_explore.py`, `a01b_explore.py`).
- Tables (`strategy/audit/tables_01/`): `events.csv`, `event_timeline.csv`, `event_classified.csv`, `contested_events.csv`, `winner_price_by_point.csv`, `market_price_quality.csv`, `market_trade_volume.csv`, `event_volume.csv`, `songs_normalized.csv`.
- Derived data (`strategy/data_ext/derived/`): `prices_all.parquet`, `event_sums.parquet`, `snapshots.parquet`, `trades_all.parquet` (256,137 wallet-side fill rows).
- External samples (`strategy/data_ext/gamma_event_samples/`): 7 event JSONs and `music_tag_event_titles.csv`.
