# 04 - Audit of `YoutubeSpotify-data/spotify_daily.csv`

Audit date 2026-11-30. All numbers below come from scripts in `strategy/scripts/` (`04_common.py`, `04a_explore.py`, `04b_match.py`, `04c_weekly.py`, `04d_sanity.py`, `04e_analytics.py`). Intermediate tables are in `strategy/data_ext/04_*.csv`. No repo file outside `strategy/` was touched.

## 0. Bottom line

1. **The file reconstructs the Polymarket Spotify Global outcome almost perfectly.** Summing daily streams Friday-Thursday picks the Polymarket #1 in **43/45** named-winner weeks and the #2 in **14/15** weeks as-is; after filling short internal gaps it is **45/45 and 15/15**. Every failure is a hole in our data, not a disagreement with Spotify.
2. **The README claim "the top of the chart is there almost every day" is not safe.** On 44 of 403 days at least one official top-10 song is missing; on 18 days an official top-3 song is missing. These holes caused all raw reconstruction misses.
3. **`track_id` is not a stable song key.** 99 songs have more than one track id (18 of the 79 Polymarket-listed songs), including most winners. A normalised title+artist key is required; it matches **534/536 (99.6%)** of real spotify_global markets.
4. **Tracking week = Friday..Thursday ending on the last Thursday on or before the date in the event title.** `week_end_date` is inconsistent (Thu/Fri/Sat) and must not be used directly. Verified empirically by shifting the window.
5. **The winner is highly predictable early.** After Friday alone the cumulative leader is the final #1 in 84% of 57 weeks; after 4 days 90%; when the leader's cumulative margin is >=15% after 2 days it won 29/30.
6. **Spotify US cannot be modelled from this file.** Only 20.7% of rows have `us_streams`; the true US #1 has zero US data in its week for 16 of 43 weeks. A dedicated US daily chart source is needed.
7. Data ends Sat 2026-11-07; Polymarket prices run to 2026-11-13 05:42 UTC. The open week (Nov 6-12) has only 2 of 7 days.

## 1. Coverage

| Item | Value |
|---|---|
| Rows / columns | 68,006 / 15 |
| Date range | 2025-10-01 .. 2026-11-07, 403 calendar days, **no missing day** |
| Rows per day | median 194, mean 168.7, min 14, max 200 |
| `full_chart_day = True` | 175 days (199-200 rows each); never mixed within a day |
| Non-full days | 228 days, median 181 rows, **42 days < 50 rows, 51 days < 100 rows** |
| Distinct `track_id` | 1,258 (no nulls) |
| Rank | contiguous 1..n every day; streams non-increasing in rank on all 403 days |

Thinnest days (rows): 2026-01-05..08 (14-16), 01-11/12 (18-19), 01-17/18 (20-23), 03-09..11 (29-32), 03-16/17 (33), 03-23..27 (34-37), 04-01/02, 04-25..28, 05-02..05, 05-24..26, 05-31, 06-01, 07-25..28, 08-02..04, 09-24/25, 09-30..10-07, plus 2025-12-07..10 (59-67).

Full-chart days per month range from 9 (Oct 2026) to 19 (Sep 2026). Full-chart days are skewed to weekends: Fri 36, Sat 28, Sun 27, Mon 21, Tue 19, Wed 20, Thu 24.

Source mix (matches README): chart_snapshot 40.4%, derived_prev_day 19.8%, archived_track_page 16.8%, derived_prev_week 10.5%, track_page 9.4%, derived_7day_total 3.2%. All `derived_*` rows sit on non-full days. For the top 3 ranks, about 80% of rows come from per-track pages (archived_track_page / track_page), i.e. the #1 race mostly rests on track pages, not chart snapshots.

## 2. Duplicates and keys

- `(date, track_id)`: 0 duplicates. `(date, rank)`: 0 duplicates.
- `(date, artist, title)`: 12 duplicate rows. These are two track ids of the same song charting on the same day.
- **Track id instability**: 87 raw artist+title pairs map to more than one track id. Two patterns:
  - *Sequential switch* (id changes on a date, same song): e.g. `SWIM` (BTS) 2026-03-20/21 on one id, then another from 03-22; `back to friends` switches 2025-12-29; `The Fate of Ophelia` uses three ids in Oct 2025; `Drop Dead`, `hate that i made you love me`, `I Just Might`, `Choosin' Texas`, `Die`, `the cure` similar.
  - *Concurrent versions* (both chart on the same day with their own official rank): `expectations` (Olivia Rodrigo) 2026-10-16..27, `Training Season` (Dua Lipa) 2026-09-02..29, and remix/original pairs (`Dracula` vs `Dracula - JENNIE Remix`, `Cuando No Era Cantante` vs `- Remix`).
- A join on `track_id` alone would split 18 of 79 Polymarket-listed songs across ids.

## 3. Stream sanity

- `streams`: all integers, all positive, min 1.02M, max 30.99M.
- `change_vs_prev_day` filled for 87.07% of rows; it is filled exactly when the previous day's row for the same `track_id` exists, and equals `streams - previous streams` in **59,216/59,216** cases. `pct_change` consistent to 0.005pp. **This means the change column is recomputed from the file itself and gives no independent check of derived values.**
- `official_rank` known for 66.6% of rows (100% on full days, 31.1% on non-full days). `rank == official_rank` 99.48% on full days but only **66.6% on non-full days**, because missing songs shift our rank upward. Never use `rank` as the official rank on non-full days.
- Derived vs snapshot quality (I could not test derived values against an independent copy; I tested local smoothness instead: |log v_t - mean(log v_t-1, log v_t+1)|):

| source | n | mean abs dev | p95 | p99 |
|---|---|---|---|---|
| chart_snapshot | 27,472 | 0.045 | 0.128 | 0.207 |
| archived_track_page | 11,398 | 0.040 | 0.112 | 0.173 |
| derived_prev_day | 13,472 | 0.038 | 0.107 | 0.165 |
| derived_prev_week | 7,113 | 0.047 | 0.124 | 0.164 |
| derived_7day_total | 2,147 | 0.033 | 0.104 | 0.146 |
| track_page | 6,368 | 0.059 | 0.173 | 0.498 |

  Derived rows are as smooth as snapshot rows; no sign of bad derivations. The largest deviations are genuine events (Halloween songs on Oct 31, Christmas Day, July 4, release days). The README's "match exactly" claim for derived methods remains **unverified by me**.

### 3.1 Holes at the top of the chart (most important data defect)

Using `official_rank` where known: a row with `official_rank > rank` proves a higher-ranked song is absent that day.

| Official top-N | Days with a missing higher song |
|---|---|
| top 3 | 18 |
| top 5 | 28 |
| top 10 | 44 |
| top 20 | 54 |
| top 50 | 62 |

Independent check (song is top-N on the adjacent days, absent on the day, present within 7 days either side): top-1 holes on 4 days, top-2 on 13 days, top-5 on 23 days (31 song-days), top-10 on 35 days (82 song-days). All top-5 hole days are non-full days (median 36 rows). Most affected songs: `The Fate of Ophelia` (8 song-days, Dec 2025 and Jan 2026), `Beauty and a Beat` (7), `SWIM` (4), `Golden` (3).

Among the 156 songs that ever reached the daily top 10 there are 644 internal gaps; 525 are 4 days or shorter (some are genuine exits from the Top 200).

## 4. KEY TEST - weekly reconstruction vs Polymarket

### 4.1 Mapping `week_end_date` to the tracking week (verified, not assumed)

`week_end_date` falls on Friday for 55 of 64 spotify_global events, Saturday for 7, Thursday for 2. The date in the event title is a Friday for 61 events and a Thursday for 3. Rule adopted: **`thu` = last Thursday on or before the title date; tracking week = `thu-6` (Friday) .. `thu`.**

Empirical check: shift the 7-day window by o days and count events where the Polymarket winner has the matching reconstructed rank.

| shift (days) | -7 | -3 | -2 | -1 | **0** | +1 | +2 | +7 |
|---|---|---|---|---|---|---|---|---|
| #1 accuracy (n=45) | 0.600 | 0.844 | 0.844 | 0.933 | **0.956** | 0.867 | 0.800 | 0.545 |
| #2 accuracy (n=15) | 0.333 | 0.467 | 0.467 | 0.667 | **0.800** | 0.600 | 0.400 | 0.214 |

Shift 0 is the unique maximum for both markets. The market typically opens on the Friday the tracking week starts and resolves on the Friday after it ends (about 16:00-18:00 UTC; four late-August/September events resolved late on 2026-09-28).

Polymarket has no spotify_global event for tracking weeks ending 2025-11-27, 2026-06-04, 2026-07-09 and 2026-10-22.

### 4.2 Accuracy

48 rank-1 events: 47 closed, 1 open. Of 47 closed, 2 resolved to **"Other"** (weeks ending 2026-03-05 and 2026-03-19, both events have zero-volume markets only), leaving 45 named winners. 16 rank-2 events: 15 closed.

| Panel variant | #1 correct | #2 correct |
|---|---|---|
| Sum over track ids per song key | 43/45 (95.6%) | 12/15 (80.0%) |
| Max over track ids per song key (recommended) | 43/45 (95.6%) | 14/15 (93.3%) |
| Max + log-linear fill of internal gaps <= 4 days | **45/45** | **15/15** |

Both #1 and #2 correct jointly in 15/15 weeks with the filled panel. Restricted to winners with all 7 raw days present: 43/43.

### 4.3 Why it fails

| Week ending | Market | True winner | Cause |
|---|---|---|---|
| 2025-12-11 | #1 | The Fate of Ophelia | Song has only 3/7 days; absent 12-07..12-10 (59-67 row days) |
| 2026-05-07 | #1 | Beauty and a Beat | 5/7 days; absent 05-04, 05-05 |
| 2026-07-30 | #2 | Beauty and a Beat | 3/7 days; absent 07-25..07-28 |
| 2026-09-10, 09-17 | #2 | Earrings | **Key bug, not data**: summing two concurrent `Training Season` track ids double-counted it into #2. Fixed by taking the max per day. |

No failure came from title matching, and no winner was absent from the file entirely. The two "Other" weeks: our reconstruction gives margins of 0.6% for both (`DtMF` vs `Stateside`, `Babydoll` vs `Stateside`), and no listed market had volume, so these are untradeable weeks.

Contender coverage: of 522 real, matched contender-weeks inside the data range, 454 (87.0%) have all 7 days, 13 (2.5%) have zero days (song outside the Top 200 that week), 55 have 1-6 days.

## 5. Song key

Implemented in `strategy/scripts/04_common.py`:

- `song_key = norm(title) | anorm(primary artist)`.
- `norm`: NFKD accent strip, lower-case, drop U+FFFD, drop bracketed text and `feat/ft`, drop ` - <suffix>` (remaster, year version), drop the words remix/remaster, keep alphanumerics. A version tag (`~remix`, `~slowed`, `~festival`, `~aovivo`, ...) is appended so remixes stay separate songs.
- Polymarket side: same `norm` on `song`; artist must share a token with the Spotify `artist` or `featured` list (substring or difflib ratio >= 0.85). Fallbacks: swapped "Artist - Song" labels, and fuzzy title (cutoff 0.88).
- Daily value per key = **max** over track ids (handles id switches and avoids double counting concurrent versions).

Results: 1,153 song keys from 1,258 track ids.

| Family | Real markets (volume>0) | Matched | Volume-weighted | Unmatched |
|---|---|---|---|---|
| spotify_global | 536 | **534 (99.63%)** | 99.99% | `Don't Chart (from GTAVI: The Album) - Cardi B` x2 (never in Global Top 200) |
| spotify_us | 505 | 502 (99.41%) | 99.87% | `Lemon Pound Cake - Afroman`, `Pop It - Gunna` x2 |

94 distinct spotify_global labels collapse to 79 songs; 11 songs appear under more than one label spelling ("by" vs "-", "ft." vs ","). Mojibake `AD?LA` in `markets.csv` matches because U+FFFD is dropped.

Caveats:
- An unqualified label such as `Dracula - Tame Impala` matches the original, while the file's `polymarket_contender` flag is on the JENNIE remix. Which version Polymarket means is **unresolved**; check the market rules text.
- The `polymarket_contender` flag disagrees with my match for 4 keys (`Opalite`, `Pink Clouding`, `Tarantino`, `Dracula` original are matched but not flagged). Do not rely on the flag.
- How Spotify's weekly chart treats a mid-week track id switch (sum or separate) is not verifiable from this file. In the one high-stakes case (`SWIM`, week ending 2026-03-26) the margin was 39.5%, so it did not matter.

## 6. Predictability from partial weeks

57 complete Fri-Thu weeks (2025-10-03 .. 2026-11-05). Features use the raw panel (no gap filling, no look-ahead). Label = final reconstructed #1/#2 from the filled panel. k = days of the tracking week observed; k=0 uses only the Thursday before the week.

| k | cumulative leader = final #1 | run-rate projection = final #1 | cumulative 2nd = final #2 | final #1 in top 2 |
|---|---|---|---|---|
| 0 | 0.702 | 0.702 | 0.526 | 0.825 |
| 1 (Fri) | 0.842 | 0.842 | 0.614 | 0.947 |
| 2 | 0.842 | 0.860 | 0.632 | 0.930 |
| 3 | 0.860 | 0.895 | 0.737 | 0.930 |
| 4 | 0.895 | 0.930 | 0.737 | 0.965 |
| 5 | 0.930 | 0.930 | 0.772 | 0.965 |
| 6 | 0.947 | 0.965 | 0.807 | 0.965 |
| 7 | 0.965 | 0.965 | 0.895 | 0.965 |

Run-rate projection = cumulative + (7-k) x latest day. k=7 is below 1.0 only because of the data holes in section 3.1. Baseline "last week's #1 repeats": 0.643 (36/56).

Leader win rate by the leader's cumulative margin over second place:

| k | margin < 5% | 5-15% | >= 15% |
|---|---|---|---|
| 1 | 7/10 | 12/14 | 29/33 |
| 2 | 3/7 | 16/20 | 29/30 |
| 3 | 6/11 | 16/18 | 27/28 |
| 4 | 5/10 | 17/18 | 29/29 |

The 9 weeks where the Friday leader lost: in 6 the Friday leader was a new release that spiked on day 1 and decayed (`Aperture`, `Drop Dead`, `Make Them Cry`, `the cure`, `I Knew It, I Knew You`, `NORMAL`); 3 were near-ties (final margin <= 8%).

### 6.1 Leader vs Polymarket price (indicative only, small n)

Rank-1 events, pick = cumulative leader after k days, price read from `prices_spotify_global.csv` at the time the k-th day is assumed usable (day d data usable at d+1 24:00 UTC, a conservative assumption; the real publish time is **unverified**).

| k | n priced | pick wins | mean Yes price | mean (won - price) |
|---|---|---|---|---|
| 0 | 29 | 0.759 | 0.521 | +0.238 |
| 1 | 35 | 0.829 | 0.737 | +0.092 |
| 2 | 37 | 0.838 | 0.788 | +0.050 |
| 3 | 42 | 0.881 | 0.843 | +0.038 |
| 4 | 45 | 0.911 | 0.855 | +0.056 |
| 5 | 45 | 0.956 | 0.923 | +0.033 |
| 6 | 45 | 0.956 | 0.923 | +0.033 |

Treat with caution: n is 29-45, the standard error of each edge is roughly 0.05-0.08, the price series is sampled mid/last (not an executable ask), and the k=0 median price of 0.495 looks like freshly opened markets sitting at a default price rather than tradable quotes. For the rank-2 market the edges are within noise (-0.06 to +0.07, n=9-15).

## 7. Margins

57 weeks, filled panel.

- #1 vs #2 margin `(w1-w2)/w1`: median 16.8%, mean 17.5%, min 0.6%, max 46.1%. Below 2% in 7.0% of weeks, below 5% in 19.3%, below 10% in 35.1%, above 20% in 40.4%.
- #2 vs #3 margin: median 5.7%, mean 9.5%. Below 2% in 17.5% of weeks, below 5% in 42.1%, below 10% in 70.2%. **The #2 market is structurally much tighter than #1.**
- Weekly #1 streams: median 44.8M, range 25.1M - 128.9M.
- 16 distinct #1 songs in 57 weeks. The #1 was last week's #1 or #2 in 73.2% of weeks. The #1 was a song that debuted that same week in 7 of 57 weeks.

## 8. Day-of-week seasonality

Mature songs (>= 28 days old, all 7 days present, December excluded; 4,291 song-weeks). Share of weekly streams x 7 (1.00 = flat):

| Fri | Sat | Sun | Mon | Tue | Wed | Thu |
|---|---|---|---|---|---|---|
| 1.050 | 1.019 | 0.921 | 0.986 | 1.003 | 1.009 | 1.013 |

Sunday is the trough (about 8% below average), Friday the peak. For weekly top-5 mature songs (n=213): Fri 1.022, Sat 1.014, Sun 0.926, Mon 0.986, Tue 1.001, Wed 1.035, Thu 1.016. Cumulative share of the week for a mature song: 15.0% after Fri, 29.6% Sat, 42.7% Sun, 56.8% Mon, 71.1% Tue, 85.5% Wed.

Top-200 total by day on full-chart days: Fri 392.5M, Sat 369.2M, Sun 329.1M, Mon 361.1M, Tue 363.3M, Wed 389.0M, Thu 362.7M (not seasonally clean: the full-chart days are an uneven sample and include December).

## 9. Decay of a new release

161 songs whose first appearance is a Friday on or after 2025-10-10 with debut daily rank <= 50 (63 at rank <= 10, 12 at #1).

Median streams relative to release Friday:

| Day | +1 | +2 | +3 | +4 | +5 | +6 | +7 | +13 | +20 |
|---|---|---|---|---|---|---|---|---|---|
| All top-50 debuts | 0.62 | 0.53 | 0.59 | 0.59 | 0.57 | 0.54 | 0.50 | 0.42 | 0.37 |
| Debut rank <= 10 | 0.62 | 0.52 | 0.59 | 0.57 | 0.56 | 0.51 | 0.48 | 0.38 | 0.34 |

- First-week total / (7 x Friday): median 0.644, p10 0.458, p90 0.853. **Extrapolating a debut Friday flat over the week overstates the week by about 55% at the median.**
- Week 2 / week 1: median 0.692 (IQR 0.61-0.83, n=49). Week 3 / week 2: median 0.78 (n=42).
- Dispersion is wide: day +6 ratio ranges from 0.15 (`Make Them Cry`) and 0.19 (`Dust`) to 1.27 (`Housewife`) and 1.06 (`I Just Might`). Album-track debuts by superstar artists decay fastest; singles that grow are the ones that win later weeks.
- A Friday debut at daily #1 won that week in **6 of 12** cases; a Friday debut at daily rank <= 3 won in 6 of 23 and finished #1 or #2 in 10 of 23.
- Survivorship caveat: on non-full days only songs that ever reached the Global Top 50 are present, and the later-day medians are computed only on songs still in the data (73% at day +6, 43% at +13, 34% at +20 for all debuts), so true decay for weak debuts is steeper than shown.

## 10. How late the data ends

- Spotify file ends **Saturday 2026-11-07**. Polymarket prices end 2026-11-13 05:42 UTC; the pull was 2026-11-13. Today is 2026-11-30.
- Last fully covered tracking week: Oct 30 - Nov 5 (event "November 6", resolved 2026-11-06 16:04 UTC).
- Open event "November 13" (tracking week Nov 6-12): only Nov 6 and Nov 7 are in the file. After those 2 days `BbY WOW` leads `Housewife` by 3.5% cumulative; Polymarket's last price for `BbY WOW` was 0.996. The outcome is not in `markets.csv` (`won` blank).
- Three further weeks (ending Nov 19, Nov 26, and the current one) have no data on either side.

## 11. Spotify US

- `us_streams` present on 14,075 rows (20.7%); `us_rank` never present without `us_streams`; no duplicate `us_rank` within a day; `us_streams <= streams` always; median US share of global 23.3%.
- US rows come only from per-track pages (archived_track_page 9,419, track_page 4,656), so they exist only for songs whose page was captured.
- Every day has some US rows (median 31) but **US #1 is present on only 244 of 403 days**, the full US top 3 on 138 days, the full top 10 on 38 days. Coverage is good in Nov-Dec 2025 and Oct-Nov 2026, and near zero for the top 3 in Mar-May and Jul-Sep 2026.
- Reconstructing the US weekly #1 from `us_streams`: **24/43 (55.8%)**; #2: 5/15. Where the winner has all 7 days it is 23/23. In 16 of the 19 misses the true winner has zero US rows that week (`Choosin' Texas` for 13 weeks, `The Great Divide`, `Doors`, `The Fate of Ophelia`); the other 3 have 3-5 days.
- Contender coverage: 275 of 490 real US contender-weeks (56.1%) have all 7 days; 152 (31.0%) have none.
- Structural limit: this is a *Global Top 200* file. A song big in the US but outside the Global Top 200 can never appear (e.g. `Pop It`, `Lemon Pound Cake`, country tracks).

**Needed for Spotify US:** the Spotify US daily Top 200 (kworb `spotify/country/us_daily` and its Wayback copies, or Spotify Charts CSV exports with a login) for every day from 2025-12-12 onward, keyed by track id, plus the US weekly chart as ground truth. Until then spotify_us markets can only be traded in weeks where every plausible contender has 7/7 US days.

## 12. Gaps to fill (priority order)

1. Top-of-chart holes on about 44 non-full days (section 3.1).
2. Spotify US daily Top 200 (section 11).
3. Days 2026-11-08 onward and the Nov 13 outcome.
4. Official Spotify weekly chart totals as ground truth (Polymarket winners give only rank 1/2 identity, not streams).
5. Actual publish time of each day's data (needed to timestamp features without look-ahead).
6. Polymarket rules text for version handling (remix vs original, track id merges).

## 13. Things I could not verify

- That `derived_*` values "match exactly" (README claim); only smoothness was tested.
- When each day's numbers became publicly available. All price-timing results assume a lag.
- How Spotify's weekly chart combines versions or track id switches.
- Whether the "Other" resolutions (weeks ending 2026-03-05, 2026-03-19) reflect a winner not listed or a market convention.
- That prices in `prices_spotify_global.csv` were executable.
