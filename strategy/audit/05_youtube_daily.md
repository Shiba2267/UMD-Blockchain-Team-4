# 05 - YouTube daily data audit and first test of H1 (does YouTube lead Spotify?)

Audit date 2026-11-30. File audited: `YoutubeSpotify-data/youtube_daily.csv` (81,600 rows), joined to `YoutubeSpotify-data/spotify_daily.csv` and `polymarket-history/data/markets.csv`.
Every number below was produced by the scripts listed at the end. Nothing in the repo outside `strategy/` was modified.

## Verdict

1. **H1 as stated ("YouTube moves first, by 1-7 days") is not supported in a form that is useful for trading.** There is a strong *same-day* co-movement between a song's YouTube views and its Spotify streams (correlation of daily log-changes about 0.43 for all matched songs, 0.45-0.49 for Polymarket contenders). The apparent 1-day lead is small, does not improve out-of-sample forecasts, and its sign and size follow the time of day at which the YouTube snapshot was taken, which is the signature of a window-alignment artifact rather than a behavioural lead. The apparent 6-7 day "lead" is shared weekly seasonality (it is symmetric at -7 and +7 and collapses when song-specific weekday effects are removed).
2. **What does survive is a nowcast, not a lead.** YouTube views for day t help explain Spotify streams for the *same* day t (for contenders, after winsorising, R-squared rises from about 0.18-0.21 with Spotify's own lags to 0.33-0.35 with YouTube added; out-of-sample RMSE is 2-7% lower in most specifications). Because YouTube counts are visible in near real time while Spotify's day-t chart is published the next day, this is a possible ~1-day information edge. That edge can only be captured with live intraday YouTube collection; the historical file cannot prove it because its snapshots are irregular.
3. **For WHO WINS the week, YouTube adds nothing measurable in this data.** In a direct weekly test (top-2 songs, checkpoints after 2, 3, 4 days) relative YouTube momentum is not significant (p = 0.34, 0.19, 0.96) and makes leave-one-out forecasts *worse* at all three checkpoints. Spotify's own partial-week numbers already call the winner in 49 of 57 weeks after three days; in the 8 flips, Spotify's own relative momentum pointed at the challenger in 7 of 8, while YouTube data for both songs existed in only 3 of 8.
4. **The file itself has structural problems that must be fixed before any YouTube feature goes into a model**: 19% of days are interpolated from the *following* day (look-ahead), the snapshot time wanders across a 23-hour range, only 52 of 76 contender songs have any YouTube rows, and a join on `spotify_track_id` silently drops major contenders (The Fate of Ophelia, SWIM and others) because their Spotify track ID changed mid-history.

## 1. Coverage

| Item | Value |
|---|---|
| Rows / days | 81,600 rows, 408 dates, exactly 200 videos on every date, no duplicate (date, video_id) |
| Date range | 2025-10-01 to 2026-11-13 (409 calendar days; 2026-10-18 absent) |
| Real days | 331 |
| Estimated days | 77 (18.9% of days); run lengths: 41 single days, 9 two-day runs, 6 three-day runs |
| Real days whose previous calendar day is also real | 274 (these are the only days where a true day-on-day change exists) |
| Distinct videos | 3,329; matched to a Spotify song: 295 videos, 211 Spotify track IDs |
| Rows matched to a Spotify song | 20.9% (README says "about 21%") |
| `likes_24h`, `as_of_eastern` | present on all real rows, blank on all estimated rows |
| Rank-200 cut-off (real days) | 438k to 705k views, median 512k. A video below roughly half a million views/day is invisible |
| Mojibake | 53 rows contain U+FFFD in `video_title` (cosmetic) |

Estimated days are spread across the week (15-21% of each weekday, 29% of Wednesdays). Of the 51 Fri-Thu tracking weeks between 2025-11-14 and 2026-11-05, **39 contain at least one estimated or missing day and 21 contain two or more.**

### Estimated days are a look-ahead trap
For single-day gaps, the estimated value equals the exact midpoint of the previous and next real day (median relative error 0.0, 100% of 7,115 checkable rows within 0.1%). An estimated row for day t therefore **contains day t+1 information**. In addition:
- 1,085 of 8,200 single-gap estimated rows have no real value on one side for that video (the video was outside the Top 200), so those rows are not true interpolations at all.
- 16.7% of the `change_vs_prev_day` values on *real* rows are computed against an estimated previous day, i.e. they are half of a two-day change, not a one-day change. For a further 5.5% the video has no row on the previous calendar day in this file, so the shipped change cannot be reproduced from the file.

Rule for the backtest: drop `estimated == True`, and recompute changes only between consecutive real days. Do not use the shipped `change_vs_prev_day` / `pct_change_vs_prev_day` columns.

## 2. Timing jitter (`as_of_eastern`)

The view number is a rolling 24-hour count taken at `as_of_eastern`. Offset of the snapshot from the end of the labelled day (midnight ET):

| Statistic | Hours |
|---|---|
| min / 5% / 25% | -11.75 / -9.75 / -5.75 |
| median | -1.75 |
| 75% / 95% / max | +0.27 / +8.76 / +11.27 |

- 64.7% of real days are stamped on the labelled date, 35.3% on the following calendar date.
- Only 27.2% of snapshots are within 2 hours of midnight ET; 66.5% within 6 hours.
- Between consecutive real calendar days (274 pairs) the spacing of snapshots ranges from 6.0 to 46.0 hours (median 24.0). **55 pairs are less than 18 hours apart (the two 24h windows overlap by more than 6 hours) and 57 pairs are more than 30 hours apart (more than 6 hours of activity is never observed).**

Consequences: (a) a "day t" YouTube number can cover anything from midday t-1 to midday t+1; (b) a raw day-on-day change mixes real change with window overlap and time-of-day effects; (c) any lead/lag estimated at a 1-day horizon is contaminated. In the analysis below the common component is removed by subtracting each date's median log-change across all ~200 videos, and the residual problem is tested directly in section 5.3.

Not verifiable from the data: the exact boundary of Spotify's chart "day" and the wall-clock time at which a Spotify daily chart becomes public. Both matter for the nowcast claim and need to be confirmed against a live source.

## 3. Quality of the video to Spotify-song matching

**Precision is high.** For all 295 matched videos every title token of the Spotify song appears in the video title, and for 292 (98.98%) every artist token does too. The three exceptions are correct matches under an alias ("YE" = Kanye West, twice; a Bizarrap session titled with the guest's name). No video maps to more than one track; no video is matched on some days and unmatched on others; all matched track IDs exist in the Spotify file.

Matched videos that are **not the studio recording** (keyword scan of titles): 26 "live", 6 "version", 5 "dance practice", 5 "performance", 4 "behind", 3 "stage", 2 "cover", 2 "remix", 2 "ver.", 2 "choreography". Some of the "live" hits are false alarms of the scan ("Life Goes On"), but real examples include a cover video by other artists counted as Lady Gaga's "Die With A Smile", a Grammy live performance counted as "I Just Might", and five BTS "SWIM" clips (MV, performance, dance practice, two live clips, a stage cam). These views are real interest in the song but they are event-driven and should not be read as organic listening.

**Recall is the problem.**
- The matcher requires the artist name in the video title. Auto-generated "Topic"/audio uploads titled only with the song name are missed. Unmatched contender videos found by exact-title search include: "Golden" lyric video (382 days, 1.23 billion views in file) and a plain "Golden" audio (279 days, 282M), "Body to Body" (95 days, 98M), "The Fate of Ophelia" (132 days, 93M), "Die With A Smile" (152 days, 85M), "Risk It All" (69 days, 54M), "hate that i made you love me" (70 days, 45M). HUNTR/X "Golden", one of the most frequent #1 songs, has **one** matched YouTube day in the repo file.
- The matcher appears to consider only songs that reached about the Spotify Top 50: 99.5% of matched track IDs have peak rank <= 50 (worst 74). 226 unmatched videos contain the full artist and title of a Spotify-file song, but only 9 of those 177 songs peaked inside the Top 50, so this matters little for the #1 race.

**Multiple videos per song.** 165 tracks have 1 video, 27 have 2, 9 have 3, 5 have 4, 2 have 5, 2 have 6, 1 has 7 (46 of 211 tracks have more than one). Because each video is only present while it is above the ~0.5M cut-off, a song's summed views jump when a secondary video enters or leaves the Top 200. A naive "sum by song" series has artificial steps; the analysis below only compares the same set of videos across two days.

**Track-ID fragmentation (bad-join trap).** 87 of 1,168 (artist, title) pairs in the Spotify file are split across more than one `track_id`, in 86 cases with non-overlapping date ranges (the ID changed over time). The YouTube file is matched to only one of the IDs, and `polymarket_contender` is set on only one of them. Result:
- 17 matched videos are flagged `polymarket_contender = True` in the YouTube file while their track ID is flagged `False` in the Spotify file, and 2 the other way round.
- Joining on `spotify_track_id`, 30 of 77 contender track IDs have no YouTube rows; joining on artist + title, 24 of 76 contender songs have none. Contender songs whose YouTube rows sit on a different track ID from the one carrying the contender flag include The Fate of Ophelia, SWIM, Die With A Smile, I Just Might, the cure, hate that i made you love me and Lush Life; a track-ID join loses their YouTube history.
- Always key songs on artist + title (or a curated song ID), never on `track_id` alone.

**Contenders with no YouTube rows at all** (repo matching, artist + title key, 24 songs): ADELA "Ain't In LA" and "Nicole Kidman", Alex Warren "Ordinary", Ashe "Stop The Wedding!", BTS "Aliens", "Body to Body", "FYA", "Like Animals", Bad Bunny "VOY A LLeVARTE PA PR", Beyonce "MORNING DEW (DONK)", Bobby Helms "Jingle Bell Rock", Brenda Lee "Rockin' Around The Christmas Tree", Drake "Make Them Cry", Justin Bieber "DAISIES", Malcolm Todd "Earrings", Miley Cyrus "Bass Persuades", Olivia Dean "Man I Need" and "So Easy (To Fall In Love)", Olivia Rodrigo "honeybee", Steve Lacy "oh yeah?", Tame Impala "Dracula - JENNIE Remix", Tyla "SHE DID IT AGAIN", sombr "Potential" and "back to friends". Malcolm Todd "Earrings" and ADELA "Nicole Kidman" each won Polymarket markets (3 winning market rows each across #1/#2).

Against Polymarket directly: of 80 distinct songs listed in real (volume > 0) `spotify_global` markets, 79 are found in the Spotify file by title and 56 have any matched YouTube rows; of the 18 songs that won at least one market, 16 have some YouTube rows.

**Coverage where it matters.** Share of Spotify song-days with a YouTube level (any) for songs at that Spotify rank: rank 1: 59.1%, rank <= 3: 48.5%, rank <= 5: 39.8%, rank <= 10: 31.4%, whole Top 200: 15.5%. For contender song-days at rank <= 3, a *real* YouTube level exists on 50.2% and a usable day-on-day change on 39.6% (45.2% with the augmented matching described next).

**Augmented matching used for the analysis.** To give H1 its best chance, a second mapping ("variant B") was built in `strategy/scripts/05_yt_build_panel.py`: repo matches, plus unmatched videos whose normalised title equals a unique Spotify song title or contains title + artist/featured-artist tokens, limited to within 14 days of the song's presence in the Spotify file, plus one documented manual override (the "Golden" lyric video). It adds 261 videos (23 for contenders), raises contender songs with any YouTube data from 52 to 56 of 76, and song-days with a usable change from 7,477 to 9,917. Exact-title matching is looser than the repo rule and was not hand-verified video by video (list in `strategy/data_ext/05_yt_augmented_matches.csv`). Results are reported for both variants and do not differ in substance.

## 4. Method for the lead/lag test

- Song key: artist + title. Spotify streams summed across fragmented track IDs.
- `dS(t)`: log change in Spotify streams from day t-1 to t (consecutive days only), minus that date's median across all songs.
- `dY(t)`: log change in YouTube views from day t-1 to t using **only videos present on both days, both days real and consecutive**, minus that date's median log-change across all videos (removes the common snapshot-window and weekday effect).
- Samples: all matched songs; Polymarket contenders; new releases (first 28 days after first appearance in the Spotify file, first appearance on or after 2025-10-15, so "new to the chart" rather than a verified release date); contenders that are new releases; established songs (more than 60 days on chart).
- Standard errors clustered by song. Out-of-sample: fit before 2026-06-01, score after.
- What is known when: the YouTube row for day t is stamped no later than 11:16 ET on day t+1, and YouTube counts are public in real time; Spotify day t is published during day t+1. So using `dY(t)` to forecast `dS(t+1)` and later is legitimate, and using `dY(t)` to nowcast `dS(t)` before its publication is legitimate only for a trader collecting YouTube live.

## 5. Results

### 5.1 Cross-correlations of daily log-changes, corr(dY(t), dS(t+L)); L > 0 means YouTube first

| Sample (variant A, repo matching) | L=-7 | L=-2 | L=-1 | L=0 | L=+1 | L=+2 | L=+7 | n at L=+1 |
|---|---|---|---|---|---|---|---|---|
| All matched (160 songs) | +0.212 | -0.060 | +0.115 | **+0.428** | +0.138 | -0.079 | +0.200 | 7,028 |
| Contenders (46 songs) | +0.227 | -0.022 | +0.156 | **+0.450** | +0.225 | -0.001 | +0.191 | 2,521 |
| New releases (96 songs) | +0.230 | -0.049 | +0.077 | **+0.461** | +0.041 | -0.070 | +0.131 | 813 |
| Established (86 songs) | +0.168 | -0.083 | +0.095 | **+0.316** | +0.118 | -0.074 | +0.198 | 4,565 |

Variant B gives the same picture (all: L-1 +0.129, L0 +0.428, L+1 +0.133; contenders: +0.181, +0.487, +0.233). Lags 3 to 5 are within about +/-0.03 of zero for all-matched and contenders.

Reading: the relationship is overwhelmingly contemporaneous. The lag +1 and lag -1 correlations are of similar size (symmetric), and so are lag +7 and lag -7. A genuine lead would be one-sided. The +/-7 peak is weekly seasonality: after removing each song's own weekday means it drops from about 0.25 to 0.07-0.08 (all) and 0.12-0.13 (contenders).

For new releases, H1 predicted the *strongest* lead. The opposite shows: lag +1 is +0.041 (t = 0.7), below the lag -1 value and far below established songs.

### 5.2 Granger-style regressions

`dS(t+k)` on own lags `dS(t), dS(t-1), dS(t-2)` with and without `dY(t), dY(t-1)`. Raw (unwinsorised) series, variant A:

| Sample | k | n | coef on dY(t) (t-stat) | joint p (YouTube lags) | R2 own -> with YouTube |
|---|---|---|---|---|---|
| All matched | 1 | 5,052 | +0.166 (3.69) | 0.001 | 0.051 -> 0.089 |
| All matched | 2 | 4,936 | +0.059 (1.94) | 0.146 | 0.004 -> 0.011 |
| All matched | 3 | 4,814 | +0.033 (2.84) | 0.005 | 0.011 -> 0.014 |
| All matched | 4 | 4,762 | -0.003 (-0.18) | 0.933 | 0.022 -> 0.022 |
| All matched | 5 | 4,729 | +0.006 (0.47) | 0.154 | 0.156 -> 0.157 |
| Contenders | 1 | 1,929 | +0.129 (2.22) | 0.061 | 0.123 -> 0.150 |
| Contenders | 2 | 1,903 | +0.077 (2.01) | 0.042 | 0.005 -> 0.019 |
| Contenders | 3 | 1,876 | +0.034 (2.31) | 0.049 | 0.025 -> 0.029 |
| Contenders | 4 | 1,867 | +0.015 (0.85) | 0.669 | 0.034 -> 0.035 |
| New releases | 1 | 529 | +0.153 (1.93) | 0.141 | 0.013 -> 0.049 |
| New releases | 3 | 497 | +0.038 (2.85) | 0.008 | 0.010 -> 0.022 |
| Contender new releases | 1 | 231 | +0.096 (1.85) | 0.167 | 0.132 -> 0.171 |

In-sample, the null "YouTube adds nothing at k=1" is rejected for all matched songs and is borderline for contenders (p = 0.061 with repo matching, 0.028 with augmented matching). It is not rejected for new releases at k=1. Effects at k=6-7 are significant but are the weekly seasonal echo. So far this looks like mild support for H1 at a 1-3 day horizon. It does not hold up:

**Out-of-sample (train before 2026-06-01, test after), change in RMSE from adding YouTube lags:**

| Sample | target | raw | winsorised 1/99% | song-weekday effects removed |
|---|---|---|---|---|
| All matched (A) | next-day dS | +0.75% (worse) | -1.71% | +0.44% |
| All matched (A) | next-3-day cumulative | +0.40% | -0.21% | +0.43% |
| Contenders (A) | next-day dS | +1.04% | -1.57% | +0.71% |
| Contenders (A) | next-3-day cumulative | +2.77% | +0.36% | +0.24% |
| Contenders (B) | next-day dS | +1.41% | -1.64% | +0.01% |
| New releases (A) | next-day dS | +18.82% | -3.82% | -0.10% |

The sign of the out-of-sample effect flips with the specification and stays within 2% for contenders in the full sample once outliers are handled. That is not a forecasting edge. (The +18.8% for raw new releases is driven by a handful of extreme release-week observations; it shows how fragile the coefficient is.)

**Reverse direction.** `dY(t+1)` on its own lags plus `dS(t), dS(t-1)`: Spotify also "predicts" YouTube in the raw data (all matched variant B: coef +0.125, t = 3.22, joint p < 0.001; contenders B: +0.179, t = 2.83, p = 0.004). Two series that each "Granger-cause" the other with a 1-day lag are co-moving with misaligned clocks, not one leading the other. After removing song-weekday effects the reverse effect disappears for all-matched songs and contenders (|t| below 0.4) while the forward one remains in-sample (contenders: coef +0.15, t = 3.6), which is why the next test matters.

### 5.3 The 1-day "lead" follows the snapshot clock

If YouTube genuinely led by a day, the lead would not depend on what time of day the archive happened to capture the page. Splitting the same regressions by snapshot time (winsorised; "early" = both snapshots at least 4 hours before midnight ET, so the 24h window cannot contain next-day activity):

| Sample | Snapshot bucket | n | corr L=-1 | corr L=0 | corr L=+1 | k=1 coef on dY(t) (t) |
|---|---|---|---|---|---|---|
| All (B) | early | 911 | +0.280 | +0.243 | +0.093 | +0.139 (4.38) |
| All (B) | middle (-4h to +1h) | 1,562 | +0.122 | +0.482 | +0.200 | +0.126 (4.24) |
| All (B) | late (after 01:00 ET next day) | 244 | +0.000 | +0.245 | +0.235 | +0.150 (2.93) |
| Contenders (B) | early | 350 | +0.382 | +0.360 | +0.075 | +0.155 (2.71) |
| Contenders (B) | middle | 570 | +0.188 | +0.599 | +0.371 | +0.183 (3.91) |
| Contenders (B) | late | 101 | +0.149 | +0.366 | +0.245 | +0.116 (1.25) |
| Contenders (B), weekday effects removed | early | 336 | +0.282 | +0.274 | **-0.045** | **+0.010 (0.27)** |
| Contenders (B), weekday effects removed | middle | 543 | +0.190 | +0.564 | +0.357 | +0.198 (2.56) |
| All (B), weekday effects removed | early | 827 | +0.165 | +0.089 | +0.025 | +0.047 (1.59) |

With early snapshots the correlation mass sits at lag -1 (YouTube appears to *follow* Spotify) and the lag +1 correlation is near zero; with later snapshots it moves to lag +1. Once weekday effects are removed, the "lead" coefficient for contenders with early snapshots is +0.010 (t = 0.27). The lag structure is being set by where the 24-hour window falls relative to the Spotify day. **I therefore cannot distinguish the estimated 1-day lead from a window-alignment artifact, and the evidence leans toward artifact.** A clean test needs snapshots taken at a fixed clock time (the live tracker).

### 5.4 Nowcasting the not-yet-published Spotify day

`dS(t)` on own lags `dS(t-1), dS(t-2), dS(t-3), dS(t-7)` with and without `dY(t), dY(t-1)`:

| Sample | n | coef on dY(t) (t) | R2 own -> with YouTube | OOS RMSE change |
|---|---|---|---|---|
| All matched (A, winsorised) | 4,415 | +0.242 (10.1) | 0.162 -> 0.279 | -5.55% |
| Contenders (A, winsorised) | 1,758 | +0.268 (6.6) | 0.175 -> 0.326 | -6.25% |
| Contenders (B, winsorised) | 2,058 | +0.263 (6.7) | 0.214 -> 0.346 | -6.97% |
| Contenders (A, raw) | 1,758 | +0.426 (3.7) | 0.154 -> 0.422 | +2.14% (worse) |
| Contenders (B, weekday effects removed) | 1,992 | +0.266 (6.1) | 0.063 -> 0.209 | -2.50% |
| New releases (A, winsorised) | 369 | +0.219 (3.7) | 0.233 -> 0.324 | -8.83% |

This is the one YouTube result that is stable across matching variants and most specifications: same-day YouTube explains a meaningful part of same-day Spotify, with an elasticity of about 0.25 (a 10% surprise in a song's YouTube views goes with about a 2.5% surprise in its Spotify streams that day). It is a statement about simultaneity plus publication delay, not about YouTube moving first. Caveats: one raw specification gets worse out of sample; the snapshot jitter means part of "day t" YouTube is day t+1 activity in a third of the rows; and it presumes Spotify's day-t chart is not yet public when the YouTube number is read.

### 5.5 Is it big enough to change who wins?

Weekly winners were rebuilt from the Spotify file (Fri-Thu sums by song, 57 complete weeks from the week ending 2025-10-09 to 2026-11-05). Mapping check against Polymarket: taking the tracking Thursday as the last Thursday on or before `week_end_date`, all 47 resolved `spotify_global` #1 events map to a complete week and **the summed-daily winner agrees with the Polymarket resolution in 43 of 47 (91.5%)**. The four disagreements (weeks ending 2025-12-11, 2026-03-05, 2026-03-19, 2026-05-07) include two weeks with margins of 0.6% and two with margins of 3.5-3.8%; one involves a song with missing days in the Spotify file. These need to be resolved by the Spotify-data audit; they are not YouTube issues, but they cap how well any daily-sum model can score.

Size of the prize versus size of the signal:

| Weekly margin, winner vs runner-up (log) | Value |
|---|---|
| Median | 18.4% |
| 25th percentile / 10th percentile / minimum | 7.5% / 3.5% / 0.6% |
| Weeks with margin under 2% / 3% / 5% / 10% | 4 / 5 / 13 / 21 of 57 |

A one-standard-deviation YouTube move for a contender is about 0.11 in log terms. Using the *in-sample, optimistic* coefficients (0.15 at one day, about 0.29 cumulative at seven days), that corresponds to a 1.6% to 3.2% move in the song's daily stream level, hence under about 3% of a weekly total. Even taken at face value, that could only matter in the 5 of 57 weeks decided by less than 3%; and the out-of-sample evidence says the coefficient should not be taken at face value.

Does Spotify alone already know the winner?

| Days of the week known | Partial-week leader goes on to win | Flips |
|---|---|---|
| 1 (Fri) | 45 / 57 = 78.9% | 12 |
| 2 | 48 / 57 = 84.2% | 9 |
| 3 (Fri-Sun) | 49 / 57 = 86.0% | 8 |
| 4 | 53 / 57 = 93.0% | 4 |
| 5 | 55 / 57 = 96.5% | 2 |

Is YouTube even available for the two songs that matter?

| Days known | Both songs have a usable YouTube change (augmented / repo matching) | In flip weeks | In close weeks (partial gap under 10%) |
|---|---|---|---|
| 1 | 21 / 57 (16 / 57) | 4 / 12 | 9 / 19 |
| 2 | 28 / 57 (18 / 57) | 5 / 9 | 6 / 15 |
| 3 | 31 / 57 (21 / 57) | 3 / 8 | 10 / 19 |
| 4 | 34 / 57 (25 / 57) | 2 / 4 | 13 / 21 |
| 5 | 36 / 57 (28 / 57) | 0 / 2 | 12 / 20 |

Direct test: rest-of-week log gap between leader and challenger, regressed on the partial-week gap and relative Spotify momentum, with and without relative YouTube momentum (augmented matching):

| Checkpoint | Weeks | coef on relative YouTube momentum (t, p) | R2 without -> with | Leave-one-out RMSE without -> with |
|---|---|---|---|---|
| after 2 days | 25 | +0.188 (0.96, p = 0.336) | 0.696 -> 0.720 | 0.159 -> 0.194 |
| after 3 days | 29 | +0.361 (1.31, p = 0.190) | 0.633 -> 0.679 | 0.169 -> 0.181 |
| after 4 days | 34 | -0.008 (-0.06, p = 0.955) | 0.619 -> 0.619 | 0.125 -> 0.147 |

YouTube is not significant at any checkpoint and makes held-out predictions worse at all three. At the 3-day checkpoint, of the 8 flips only 3 have YouTube for both songs; YouTube pointed at the eventual winner in 2 of those 3, but it also pointed at the challenger in 17 of 28 weeks where the leader held (a 61% false-alarm rate). Spotify's own relative momentum pointed at the challenger in 7 of 8 flips. With 25-34 weeks the test has little power, so this is "no evidence of value", not "proof of no value".

## 6. Honest conclusion on H1

| Question from the Hypothesis file | Answer from this data |
|---|---|
| Does YouTube at t improve the forecast of Spotify at t+k, k = 1..7? | In-sample, weakly at k = 1-3 (R2 gain 3-4 points at k=1). Out-of-sample, no consistent gain (between -1.7% and +2.8% RMSE for contenders). The k=1 effect tracks snapshot timing and is probably an alignment artifact. k = 6-7 is seasonality. |
| Stronger for breakout / new songs? | No. New releases show the weakest lag +1 correlation (+0.04) and no significant k=1 effect; "unknown artist" breakouts cannot be tested at all because a video only enters the file above about 0.5M views/day and the matcher only covers songs that reached the Spotify Top 50. |
| 1. Big enough to matter? | No. Best-case effect is under about 3% of a weekly total against a median winning margin of 18%. |
| 2. Already priced in? | Not tested here (needs the price series). Given point 1 it is moot for a lead signal. Worth testing for the same-day nowcast once live data exists. |
| 3. Survives costs? | Not tested; nothing to cost yet. |

Recommendation: do not build the strategy around "YouTube leads Spotify". Build it around Spotify's own partial-week arithmetic (H2), which already identifies the winner in 86% of weeks after three days, and treat YouTube as (a) a possible same-day nowcast input, to be validated on live fixed-time snapshots, and (b) a release-week event flag (music video drop, live performance) rather than a continuous predictor.

## 7. Limitations of this audit

- Daily frequency only, with irregular snapshot times; a true intraday lead (hours) cannot be seen or ruled out.
- Selection: a song has YouTube data only while a video is in the worldwide Top 200 (about 0.5M+ views/day). Early, small, pre-breakout activity, the part H1 cares most about, is unobserved by construction.
- "New release" is defined from first appearance in the Spotify file, not a verified release date.
- Song-weekday deseasonalising uses full-sample means (a diagnostic, not a tradable transform).
- Augmented matching was rule-based and not hand-verified per video.
- Spotify's day boundary and publication time were not verified.
- The weekly test has 25-34 usable weeks.
- No multiple-testing correction was applied; many specifications were run, which argues for more scepticism about the in-sample positives, not less.

## 8. Scripts and outputs

Scripts (`strategy/scripts/`):
- `05_yt_explore.py` - structure, coverage, estimated days
- `05_yt_quality.py`, `05_yt_quality2.py`, `05_yt_falseneg.py`, `05_yt_ids.py` - timing jitter, match precision/recall, contender coverage, interpolation check, track-ID fragmentation
- `05_yt_build_panel.py` - song-day panel, repo matching (A) and augmented matching (B)
- `05_yt_leadlag.py` - cross-correlations, Granger, nowcast, reverse, out-of-sample
- `05_yt_robust.py` - winsorising, seasonal controls, timing-clean subset
- `05_yt_offset_split.py` - lead versus snapshot time of day
- `05_yt_whowins.py` - weekly winner reconstruction, margins, checkpoints, weekly YouTube test

Outputs (`strategy/data_ext/`): `05_panel_A.parquet`, `05_panel_B.parquet`, `05_yt_video_match_audit.csv`, `05_yt_false_negative_candidates.csv`, `05_yt_augmented_matches.csv`, `05_yt_date_factor.csv`, `05_leadlag_results.csv`, `05_robust_results.csv`, `05_offset_split.csv`, `05_whowins_checkpoints.csv`, `05_weekly_winners_from_spotify.csv`.
