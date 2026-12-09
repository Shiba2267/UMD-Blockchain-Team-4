# 09 - Gap probe: Polymarket microstructure and freshness

Probe run 2026-11-30 23:40 to 2026-12-01 00:05 local (2026-12-01 ~04:40-05:05 UTC). About 660 read-only requests to
Gamma, CLOB, Data API v2, Polymarket docs and Kalshi, generic User-Agent, no keys, no personal data. No throttling or 429 seen.
Every number below comes from a script in `strategy/scripts/p09_*.py`. Samples are in `strategy/data_ext/probe_polymarket/` (17 MB).

## 0. Headline

1. **The "missing" full trade tape is already on disk.** `polymarket-history/cache/trades/` holds every fill (maker and taker rows, all wallets) for the 182 events that were closed on 2026-11-13: 256,137 rows, 102,174 transactions, 14,192 wallets, 2025-11-15 to 2026-11-09. `top10_trades.csv` is only 5.7% of those rows. No request is needed for gap (c) on history.
2. **I filled the freshness gap (a) during the probe.** 24 events (the 6 that were open on 11-13 plus 18 new ones, through the 6 currently open) are in `data_ext/probe_polymarket/gap_fill/`: 377 markets, 166,916 ten-minute price rows, 16,731 trade rows with a true taker flag. 261 requests, 58 seconds.
3. **1-minute price history is retrievable for every market back to Nov 2025** via CLOB `/prices-history?fidelity=1` with explicit `startTs/endTs` (tested on the first-ever event: 9,626 points for one week).
4. **The price series is the bid/ask midpoint, not a traded price.** Only 2.5% of 10-minute points equal the last trade (median over the 60 most-traded markets); a live check of 10 tokens matched the book mid exactly on 5 and within 0.0005-0.0055 on the rest (20-27 s sampling lag).
5. **No historical order book or spread exists on any public Polymarket endpoint** (tested, section 3). Spread must be proxied from the tape or collected forward.
6. **Taker fees are live on these markets since 2026-04-10**: `fee = shares x 0.01 x p x (1-p)`, taker only. Earlier events were fee-free.
7. **`volume_shares > 0` (the README's placeholder filter) silently drops 79 real markets in 9 events** from March 2026, including the highest-volume Billboard week in the tape.
8. **"Other" has won 5 of 200 resolved events and is not tradable** (no order book). In those weeks every listed song resolved No.

## 1. Freshness (gap a)

Discovery re-run with the puller's own logic (`tag_id=100`, classify by title): 940 music events, 206 weekly song events (188 already in `markets.csv` + 18 new), 3,783 markets.

| family | rank | events now | title-date range |
|---|---|---|---|
| billboard_hot100 | 1 | 46 | 2026-01-17 to 2026-12-12 |
| billboard_hot100 | 2 | 22 | 2026-04-25 to 2026-12-12 |
| spotify_global | 1 | 51 | 2025-11-20 to 2026-12-04 |
| spotify_global | 2 | 19 | 2026-07-24 to 2026-12-04 |
| spotify_us | 1 | 49 | 2025-12-18 to 2026-12-04 |
| spotify_us | 2 | 19 | 2026-07-24 to 2026-12-04 |

- 200 events resolved, 6 open: Spotify Global/US #1 and #2 "(December 4)" and Billboard #1/#2 "Week of December 12".
- All 188 old events still exist in Gamma; no label changed and no `won` value changed since the 11-13 pull.
- **Weeks with no event** (searched Gamma `public-search`, nothing found, so Polymarket did not list them): Spotify Global #1 for 11-28-2025 (event 86363 exists with zero volume, not returned by the tag listing), 06-05, 07-10, 10-23-2026; Spotify US #1 for 06-05 and 07-10; all #2 Spotify for 10-23; Billboard #1 for 03-14 and 10-31; Billboard #2 for 10-24 and nothing between 04-25 and 07-18. A backtest calendar must not assume one event per week.
- Gap-fill winners (11-13 to 12-05 charts) are listed by `p09_t_infotime.py`; taker USD per event ranged $3.1k to $34.0k.

Gap-fill files (`gap_fill/`): `markets.parquet` (adds `no_token_id`, `is_other`, `is_placeholder`, fee and tick fields, description), `prices_fid10.parquet`, `trades_all_rows.parquet` (`is_taker` from the `taker_only=true` feed).

## 2. What the existing price data actually is

- `/prices-history` `p` = order-book midpoint. Live test on 10 tokens: the last history point equalled the `/book` mid exactly on 5; the other 5 differed by 0.0005-0.0055, with the history point 3-27 seconds older than the book. On cached data, 33% of points have sub-0.001 precision, which trades cannot have.
- **Stale 0.5 artefact at open**: 12.1% of markets start at exactly 0.5 (empty book), 2.9% still at 0.5 at the sixth point, 0.1% by point 20.
- **Sum of Yes mids across songs in an event** (per 10-minute bucket): median 1.011, 5th percentile 0.40, 95th percentile 2.16, 99th 3.76. The tails are stale/empty-book mids and partially listed events, not arbitrage.
- First trade lags the first price point by a median 3.1 hours (90th percentile 24 h). Median gap between trades within a market is 33 minutes (90th percentile 4.4 h). A mid can be untradeable for hours.
- The series runs to within a median 5.6 minutes of `closedTime`, so it includes post-announcement prices. Winner's mid was already >= 0.98 a median 26 h (Spotify US), 40 h (Spotify Global), 39 h (Billboard) before `closedTime`. Winner mid 24 h before close: median 0.989; only 7.9% of winners were below 0.90. 96 h before close: median 0.953, 39% below 0.90.

## 3. Bid/ask and depth (gap b)

**Live (works, no key):** `GET /book?token_id=`, `POST /books` (list of `{token_id}`), `/midpoint`, `/spread`, `/price?side=`, `/tick-size`, `/neg-risk`, `/fee-rate`, `/last-trade-price`, `/markets/{condition_id}`.
One snapshot of all 6 open events = 107 Yes tokens in 3 POSTs, 1.3 s; 62 books returned (placeholders and Other return nothing). Saved as `open_markets_book_snapshot.csv`.

Snapshot at 2026-12-01 04:43 UTC:

| event | sum of Yes bids | sum of Yes asks | favourite bid / ask |
|---|---|---|---|
| Spotify Global #1 (Dec 4) | 0.969 | 1.099 | 0.953 / 0.984 |
| Spotify US #1 (Dec 4) | 0.992 | 1.062 | 0.978 / 0.990 |
| Spotify Global #2 (Dec 4) | 0.977 | 1.160 | 0.940 / 0.960 |
| Spotify US #2 (Dec 4) | 0.924 | 1.137 | 0.880 / 0.890 |
| Billboard #1 (Dec 12) | 0.968 | 1.086 | 0.948 / 0.978 |
| Billboard #2 (Dec 12) | 0.879 | 1.048 | 0.580 / 0.590 |

- Favourite spreads 1-3 cents. Long shots are quoted 0.001-0.013 bid with asks up to 0.09; most long-shot bids are a single 0.001 order (bid-side depth under $2).
- Bid-side depth on favourites: $484 to $2,000 total resting. Buying $1,000 of a 0.984 favourite walks to an average 0.9935.
- Trap: `/book` `last_trade_price` is not always in Yes terms (returned 0.016 for a token with mid 0.984).

**Historical book/spread: not available.** `/book` on a closed token returns 404 "No orderbook exists"; `/book-history`, `/orderbook-history`, `/spreads-history` return 404; Data API v2 `/prices-history` returns only `timestamp, price, resolution_seconds`. Authenticated CLOB `/trades` returns 401. Third-party archives were not tested.

**Proxies available now from the tape:**
- Buy-then-sell (or reverse) taker fills in the same market within 10 minutes, a rough measure of the spread crossed (n = 8,198 pairs):

| Yes price | n | median | mean | 75th pct |
|---|---|---|---|---|
| 0-0.02 | 1,398 | 0.003 | 0.005 | 0.007 |
| 0.02-0.05 | 412 | 0.018 | 0.021 | 0.037 |
| 0.05-0.20 | 1,043 | 0.020 | 0.032 | 0.050 |
| 0.20-0.80 | 2,392 | 0.025 | 0.054 | 0.067 |
| 0.80-0.95 | 1,523 | 0.020 | 0.025 | 0.038 |
| 0.95-0.98 | 551 | 0.010 | 0.014 | 0.024 |
| 0.98-1.00 | 879 | 0.002 | 0.004 | 0.005 |

- Maker rows of a sweep list every resting level consumed (one sample transaction: 1 taker row at average 0.1486 against 39 maker rows from 0.003 to 0.33 Yes-equivalent), so depth at the moment of large trades can be reconstructed.

## 4. Trade tape (gap c)

Endpoint: `GET https://data-api.polymarket.com/v2/trades?event_id=<id>&limit=1000&taker_only=false|true`, cursor pagination. **Data API v1 returns HTTP 410 (retired 2026-11-02)**; `market=` and `offset=` are rejected on v2 (use `condition=`, max 20 ids, or `event_id=`, max 20).

- `taker_only=true`: exactly one row per transaction, the aggressor, with the volume-weighted average price of the whole sweep. `taker_only=false` adds one row per maker fill (sample event: 834 taker rows, 2,265 total rows, 2.72 rows per transaction).
- The cache was pulled with `taker_only=false` only, so it has no taker flag. Rule verified on the live sample: taker = largest-size row in the transaction (100% of 834). On the cache the largest row equals the sum of the others in 99.6% of transactions.
- Gamma `volume` = taker shares, not USD (sample event: 64,613.0 taker shares vs Gamma 64,612.95; taker USD was $33,996). Monthly ratio of tape shares to Gamma volume is 0.98-1.01 except March 2026 (see section 7).
- Tape totals for the 182 cached events: taker notional $4.53M; all-rows notional $6.64M.

| family | rank | events | taker USD total | median per event | 10th pct | max | median fills | median takers |
|---|---|---|---|---|---|---|---|---|
| billboard_hot100 | 1 | 42 | 1,331,039 | 10,719 | 3,284 | 297,823 | 286 | 88 |
| billboard_hot100 | 2 | 18 | 167,609 | 8,453 | 3,784 | 20,390 | 288 | 80 |
| spotify_global | 1 | 47 | 1,568,127 | 11,928 | 5,177 | 231,299 | 402 | 112 |
| spotify_global | 2 | 15 | 97,242 | 5,459 | 3,184 | 10,521 | 164 | 57 |
| spotify_us | 1 | 45 | 1,226,802 | 11,520 | 4,233 | 124,272 | 375 | 114 |
| spotify_us | 2 | 15 | 141,086 | 7,238 | 3,141 | 19,335 | 194 | 63 |

- **Liquidity collapsed after Q1 2026.** Median taker USD per #1 event by quarter: Billboard 62,550 (2026Q1) to 9,723 / 5,153 / 5,972 (Q2-Q4); Spotify Global 63,576 (2025Q4), 46,521, 8,616, 6,517, 11,057; Spotify US 40,797, 44,756, 11,482, 5,273, 5,876.
- Median taker fill is $7.66; 90th percentile $77; 99th $762.
- 64.1% of taker USD is BUY No, 26.1% BUY Yes, 5.4% SELL No, 4.4% SELL Yes. 55.6% of taker USD trades at Yes price <= 0.02 (buying No on long shots near 0.98-0.999) and 12.0% at >= 0.98.
- Timing: 39.6% of taker USD trades 4-7 days before the market's `closedTime`, 26.8% at 2-4 days, 12.3% at 1-2 days, 6.3% at 6-24 h, 10.9% in the last 6 h.

## 5. Fees, tick, minimum size, neg-risk (gap d)

Source: Gamma market fields, CLOB `/markets/{cid}`, `/fee-rate`, docs.polymarket.com `trading/fees.md` and `concepts/negative-risk.md` (fetched during the probe).

- **Fee**: `feeType = culture_fees`, `feeSchedule = {rate: 0.01, exponent: 1, takerOnly: true, rebateRate: 0.25}`. Docs formula: `fee = C x feeRate x p x (1 - p)` in USDC, C = shares; makers pay nothing; fees round to 5 decimals. At p = 0.50 that is 0.25 cents per share (0.5% of notional); at 0.95, 0.0475 cents; at 0.99, 0.0099 cents. `/fee-rate` returns `base_fee: 1000` (same as Gamma `makerBaseFee/takerBaseFee = 1000`); treat the `feeSchedule` as authoritative.
- **Fee regime by event start**: none before 2026-04-10; `culture_fees` from then on, with exceptions (30 fee-free traded markets and 15 `zero_fees` markets in events starting Oct 2026, last fee-free event start 2026-10-23). Gamma shows the flag as of today only; I could not verify that fees were actually charged on each historical fill.
- **Tick size**: 0.001 on 1,686 of 1,689 traded markets (final state). Live books showed 0.01 on three mid-priced tokens (0.295, 0.885, 0.95) and 0.001 elsewhere; the tick tightens when price goes to an extreme. Historical tick per timestamp is not recorded.
- **Minimum order**: 5 shares on every market. Liquidity-reward parameters: `rewardsMinSize` 20 or 50 shares, `rewardsMaxSpread` 4.5 cents on most.
- **Neg-risk**: every event is `negRisk = true` and `negRiskAugmented = true`. 1 No share in one song converts to 1 Yes share in every other outcome of the event. Each event has named songs, pre-created placeholders ("Song 1..7", "Song A.."; 1,808 in total, none ever traded) and an explicit "Other" (205 of 206 events).
- Docs warning, verified: placeholders and Other have `active = false`, `acceptingOrders = false` and `/book` 404. You cannot buy "Other"; the only way to be long "the winner is unlisted" is to hold No on the named songs.
- Conversion events are not exposed by any market-level endpoint (`/v2/activity` requires `user`). Conversion fee, if any, was not verified.
- Resolution: UMA oracle, `umaBond` 500, `umaReward` 5, `customLiveness` 0 (default liveness). `/v2/resolutions?event_id=` returns per-condition status, dispute flag and last update time.

## 6. Resolution rules (gap e)

Full text per template is in `event_description_templates.json` (30 templates across the 6 family/rank pairs, with first/last date and example event). Market-level descriptions equal the event description.

| | Spotify Global | Spotify US | Billboard Hot 100 |
|---|---|---|---|
| Source | "official information from Spotify", weekly top songs chart on open.spotify.com Charts | same, "Weekly Top Songs - USA" | official Billboard Hot 100 chart on billboard.com "or through other official Billboard channels" (since 2026-02-24) |
| Data week | Friday to Thursday | Friday to Thursday | Friday to Thursday; chart published Tuesday, titled with the following Saturday |
| Market label | "week labeled <Friday date in title>" | same | chart "Week of <Saturday>" |
| Fallback | resolves "Other" if not released by title date + 1 day, 11:59 PM ET | same | "Other" if not published within 14 calendar days of expected release |
| Tie rule | #2 markets: alphabetical by listed title. #1 template has no tie clause | same | alphabetical by listed title, in both #1 and #2 since 2026-08-18 |
| Unlisted song wins | resolves "Other" (neg-risk augmented) | same | same |

- Early US template (24 events to 2026-05-29) says "most streamed songs globally" in its first sentence while resolving on the US chart; classification by title is still correct (checked all 138 Spotify events: title-based family agrees with "in the U.S." in the description, 0 mismatches).
- "Other" won 5 events: Spotify US and Global "(March 6)", Spotify Global "(March 20)", Billboard "Week of June 13", Spotify US "(October 16)". All 200 resolved events have exactly one winner; all closed prices are exactly 0 or 1 (no 50/50 resolutions).
- **Actual resolution time** (winner market `closedTime`, ET): Spotify on Friday in 132 of 134 events, a median 5.3-5.4 h before the event `endDate`. Billboard on Monday in 53 of 66 events (Tuesday 10), a median 25 h before `endDate`.
- **Event timing**: Spotify events run a median 6.5-7.0 days. Billboard events run a median 11.0 days (4.0 to 14.1). The first Billboard event opened 2026-01-08 for the chart dated 01-17, which by the stated rules covers the tracking week ending that same day, so some Billboard markets traded only after the tracking week was over.

## 7. Puller script review (`pull_polymarket_history.py`)

Confirmed correct: `clobTokenIds[0]` is always the Yes token (`outcomes[0] == "Yes"` on all 3,783 markets); `won` (final Yes price > 0.5) gives exactly one winner per resolved event; timestamps are UTC; offset pagination of the tag listing is stable (843 closed events on two differently ordered pulls).

Bugs and biases:

1. **`volume_shares = 0` is not a placeholder test.** Gamma returns `volume: null` for 79 traded markets in 9 events (Billboard #1 weeks of March 21 and 28; Spotify Global March 6/13/20/27; Spotify US March 6/13/20). They have 447-1,192 price rows each and up to 216,027 tape shares. Following the README filter removes them, including winners. Use the label pattern (`^Song [A-Z0-9]+$`) and `negRiskOther`, or presence of price/trade rows.
2. **"Other" is stored as an ordinary song row** with `won = 1` in 5 events and no prices. A model that normalises probabilities over listed songs ignores a 2.5% base-rate outcome (5 of 200).
3. **`week_end_date` is the event `endDate` cut to a UTC date and is not a consistent key.** End times use four different clock conventions (00:00, 23:59, 03:59, 04:59 UTC) and several weekdays per family. Versus the date in the title, Spotify is off by -1 to +1 days (19 of 138 events non-zero) and Billboard by -5 to 0 days (50 at -4, 10 at -3, 6 at -5). Parse the date from the title instead.
4. **Prices are mids** (section 2), fetched from the market `startDate` to `closedTime`: includes the 0.5 opening artefact and the post-announcement tail.
5. **`fidelity=10` was a choice, not a limit.** `fidelity=1` works for all history. Maximum window is 14 days per request with explicit timestamps (30 days returns 400); the script's 7-day chunking is safe. `interval=max` returns nothing for markets closed more than a few weeks.
6. **Trades are pulled with `taker_only=false` only**, so the taker cannot be flagged without the size heuristic, and `top10_traders.csv` volume mixes maker and taker fills. Open events are never cached, so the 6 events open on 11-13 had no trades saved.
7. **Discovery depends on `tag_id=100`.** The Gamma `series` object is a cleaner key: `1-spotify-song`, `top-us-spotify-song`, `2-spotify-song`, `2-us-spotify-song`, `billboard-1-song`, `billboard-2-song` (`/events?series_id=10770` returned all 48 US #1 events). Three early Spotify Global events carry no series, so use both.
8. `classify()` relies on "Spotify" appearing in title or description; 8 events are titled just "#1 song this week?" / "#2 song this week?" and pass only through the description. Fine today, fragile if wording changes.
9. Minor: 0.6% of losing markets closed more than 24 h after their event's winner (stragglers up to 6,941 h), which pads their price series with dead rows.

## 8. Other music markets not being collected (gap f)

**Polymarket** (same tag, already resolvable with the same code):

| series | events | volume (shares) | note |
|---|---|---|---|
| Billboard 200 #1 Album, weekly (`billboard-1-album`) | 46 | 1,123,657 | 2026-01 to open "Week of December 12"; closest sibling |
| First Week Album Sales (`first-week-album-sales`) | 24 | 816,068 | bracket markets |
| Top Spotify Artist monthly / #2 monthly | 6 | 256,514 | |
| Monthly listeners (per artist) | 5 | 176,166 | |
| Annual: Top Spotify Song 2026, Top US Spotify Song 2026, #2 versions | 4 | 874,963 | resolve early 2027 |
| "Which artists will have a Billboard #1 song this year?" | 1 | 217,059 | |
| YouTube weekly/daily view-count markets | 6 | about 50,000 | |

No Apple Music, Shazam, UK chart or TikTok chart markets were found by search.

**Kalshi** (public API `https://api.elections.kalshi.com/trade-api/v2`, no key):

| series | what | events | status |
|---|---|---|---|
| `KXTOPSONG` | Billboard Hot 100 #1, weekly | 182 | active; open event for Dec 12 chart, 29 markets, volume 2,033 contracts |
| `KXBILLBOARDRUNNERUPSONG` | Hot 100 #2, weekly | 82 | active since 2025-05-24; open event volume 4,139 |
| `KXTOPALBUM` | Billboard 200 #1 | 107 | active |
| `KXRANKLISTSONGTOP10`, `KXBBSINGLE` | Hot 100 top-10 / rank of a single | 54 / 21 | active; `KXBBSINGLE` total volume 648,440 |
| `KXSPOTIFYW` | Weekly Top Songs USA #1 | 72 | 2025-01-31 to 2026-07-02, none since |
| `KXSPOTIFYD`, `KXSPOTIFY2D` | daily US Spotify #1 / #2 | 592 / 447 | last event 2026-07-01 |
| `KXSPOTIFYGLOBALD` | daily global Spotify #1 | 510 | 2025-01-11 to 2026-07-01 |

- Kalshi's Billboard #1 and #2 weekly markets resolve on the same chart as Polymarket's, so cross-venue price comparison is possible every week.
- Kalshi candlesticks carry `yes_bid` and `yes_ask` OHLC, so **Kalshi has historical bid/ask** where Polymarket does not. Markets settled before 2026-10-01 are under `/historical/markets` and `/historical/markets/{ticker}/candlesticks` (tested: 200). 1-minute candles are capped at 5,000 per request.
- Kalshi series fee type is `quadratic`, multiplier 1. Volumes on the sampled old Spotify events were small (0 to 174 contracts).

## 9. Recipes for the follow-up pull

Working code: `strategy/scripts/p09_pull_gap.py` (`--all` for every event, `--fidelity 1` for minute bars). Measured rate about 0.2 s per request sequential with a 0.05 s sleep; documented limits are far higher (CLOB `/prices-history` 1,000 per 10 s, `/v2/trades` 300 per 10 s, Gamma `/events` 500 per 10 s).

| job | call | requests | time | output size |
|---|---|---|---|---|
| Discovery | `GET gamma/events?tag_id=100&closed={true,false}&limit=50&offset=k&order=id&ascending=true` | about 21 | 4 s | 206 events / 3,783 markets |
| Weekly refresh (as run) | script default | 261 | 58 s | 24 events |
| 1-minute mids, all history | `GET clob/prices-history?market=<yes_token>&startTs=&endTs=&fidelity=1`, window <= 14 days, for the about 1,770 named markets | about 1,800-2,200 | 7-8 min | about 9,600 rows per market-week, roughly 17M rows; write parquet |
| Trades for history | none: read `polymarket-history/cache/trades/*.json` | 0 | - | 256,137 rows |
| True taker flags for history | `GET data-api/v2/trades?event_id=&limit=1000&taker_only=true` for 182 events | about 250 | 1-2 min | 102,174 rows |
| Resolution metadata | `GET data-api/v2/resolutions?event_id=<up to 20 ids>` | 11 | seconds | dispute flags, timestamps |
| Forward book snapshots | `POST clob/books` with `[{"token_id":..}]`, 50 per call, Yes tokens of open events | 3 per snapshot; 4,320 per day at 1-minute cadence | continuous | about 85 KB per snapshot raw |
| Kalshi Billboard history | `GET /events?series_ticker=KXTOPSONG&with_nested_markets=true`, then `/historical/markets?event_ticker=`, then candlesticks | about 600-1,000 | 5-10 min | not sized |

Notes for the puller: send `taker_only` both ways and join on (transaction_hash, proxy_wallet, token_id, side, size, price); convert No-token prices to Yes terms with `1 - price`; store `no_token_id`; a websocket client is not installed in `.venv-quant`, so forward collection should poll `/books`.

## 10. Not verified

- Whether fees were charged on each historical fill (only today's flags are visible).
- Any fee or gas cost on neg-risk conversion, and the on-chain conversion history.
- Third-party historical order-book archives.
- Which calendar week a Spotify title date refers to (the description says "week labeled <Friday>", Spotify labels weekly charts by the Thursday end date); needs a check against the chart data.
- Kalshi per-event volumes for events settled before 2026-10-01 beyond the handful sampled.
- The gap-fill pull overlaps the cache for the 6 events that were open on 11-13; their trade rows start 2026-11-06 and were not reconciled row-by-row against a second pull.

## 11. Files

Scripts (`strategy/scripts/`): `p09_common.py`, `p09_a_discover.py`, `p09_b_classify.py`, `p09_c_meta.py`, `p09_c2.py`, `p09_d_cache.py`, `p09_e_clob_live.py`, `p09_f_history.py`, `p09_g_trades_live.py`, `p09_h_audit.py`, `p09_i_tape.py`, `p09_j_tape2.py`, `p09_k_zero_vol.py`, `p09_l_misc.py`, `p09_m_cov.py`, `p09_n_gaps.py`, `p09_o_cls.py`, `p09_p_kalshi.py` to `p09_s_kalshi4.py`, `p09_t_infotime.py`, `p09_pull_gap.py`.
Scripts a, b, c, e, f, g, j (live part), l and o read `_all_music_events.pkl`, which I deleted to save 42 MB; rerun `p09_a_discover.py` first to recreate it.

Data (`strategy/data_ext/probe_polymarket/`):
- `gap_fill/markets.parquet`, `gap_fill/prices_fid10.parquet`, `gap_fill/trades_all_rows.parquet`
- `_cache_trades_all.parquet` (the 182-event tape flattened, 12.6 MB)
- `gamma_song_markets_full_fields.csv` (all 3,783 markets with fee, tick, Other, timing fields)
- `music_events_classified.csv`, `gamma_music_events_index.json`, `music_series_index.csv`, `other_chart_like_event_patterns.csv`
- `event_description_templates.json`, `sample_open_event_1469995.json`
- `open_markets_book_snapshot.csv`, `sample_books_raw_first5.json`
- `endpoint_probe_results.json`, `endpoint_probe_results_2.json`, `prices_history_availability_matrix.csv`
- `sample_clob_prices_fid1_*.json`, `sample_datav2_prices_60s_*.json`, `sample_trades_event_1434538_*.parquet`
- `kalshi_music_series.csv`, `kalshi_open_music_events.csv`, `kalshi_chart_series_summary.csv`, `kalshi_chart_series_date_ranges.json`, `kalshi_sample_*.json`
