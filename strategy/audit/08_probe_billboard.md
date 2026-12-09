# 08 - Gap probe: Billboard Hot 100

Probe run 2026-11-30 / 12-01 (local). All numbers below come from scripts in `strategy/scripts/p08_*.py`; samples are in
`strategy/data_ext/probe_billboard/`. Nothing outside `strategy/` was modified.

## 0. Bottom line

- The repo has 62 Billboard events (43 for #1, 19 for #2; 60 resolved) and zero Billboard data. That gap is **closable for free**:
  the full weekly Hot 100 (top 100, last week, peak, weeks on chart) was downloaded for all 61 chart weeks 2025-10-04..2026-11-28
  and reproduces **60/60** resolved Polymarket outcomes.
- The resolution chart is fully explained by a **Fri-Thu tracking week that ends 8-9 days before the chart date** in the event title.
  Polymarket's `week_end_date` is NOT the tracking-week end and is not even a consistent weekday. Use the Saturday in `event_title` as the key.
- The market is mostly decided before the official announcement: the eventual winner's price has a median of 0.972 at the
  moment the tracking week ends (Fri 00:00 ET), and only 23% of winners are still below 0.90 at that point. Any edge has to come
  from **forecasting during the tracking week** (and in debut/contested weeks), not from reacting to the Monday article.
- Leading components: radio audience has a clean free daily archive (kworb, every day back to at least 2025-10-01). US streaming
  history is the weak spot: live pages work, but history depends on the Wayback Machine, and `web.archive.org` could not be reached
  from this machine during the probe. Digital sales have no usable free quantitative history (the kworb iTunes "popularity bars"
  archive is frozen on 2022 content).

## 1. What the repo's Billboard events look like

Script: `p08_markets_bb.py`, `p08_align.py`.

| item | value |
|---|---|
| Billboard rows in `markets.csv` | 1,109 (incl. placeholder slots) |
| events | 62 = 43 (#1) + 19 (#2); 60 resolved, 2 open at pull time (chart of Nov 21) |
| chart dates covered (#1) | Sat 2026-01-17 .. 2026-11-21; **missing: 2026-03-14 and 2026-10-31** |
| chart dates covered (#2) | 2026-04-25, then 2026-07-18 .. 2026-11-21; missing 2026-10-24 (and everything 05-02..07-11) |
| events with no usable trading | chart 03-21 (1 market with volume), 03-28 (0 markets with volume), 06-13 winner "Other" has no price rows |
| `week_end_date` weekday | Tuesday 44, Wednesday 10, Monday 6, Saturday 1, Thursday 1 |
| `week_end_date` minus chart date | -4 days in 44 events, -3 in 10, -5 in 6, -2 in 1, 0 in 1 |

`week_end_date` is Polymarket's scheduled `endDate` (roughly "the Tuesday the chart is posted"), and it drifts. It must not be
used as a week key or as a data cut-off. Parse the Saturday out of `event_title` ("Week of November 14" -> 2026-11-14).

Label quality issue: one winner label is stored with a broken character (`Choosin� Texas`, chart 02-14), and titles differ
in case from Billboard (`DtMF` vs `DTMF`, `SWIM` vs `Swim`). A normalised join (lowercase, strip punctuation) matched 60/60.

## 2. Polymarket rules for the Billboard market (Gamma API)

Fetched `https://gamma-api.polymarket.com/events?slug=<event_slug>` for 4 events (Jan 17, Jun 13, Nov 14 #1, Nov 14 #2);
raw JSON saved as `gamma_*.json`.

Exact wording, Nov 14 #1 event (current template):

> Billboard updates its Hot 100 songs chart each Tuesday (with adjusted release schedules on some holiday weeks), reflecting data
> from the previous week (Friday-Thursday). Each Billboard chart is then titled "Week of (date of the upcoming Saturday)".
>
> This market will resolve according to the number 1 song on the Billboard Hot 100 chart titled "Week of November 14, 2026".
> Songs will be primarily ranked by order on the specified chart. If two or more songs are tied for any position, ties will be
> broken by alphabetical order of the songs' listed titles. This market will resolve to the song that occupies the highest
> finishing position after applying this ranking.
>
> This market will resolve as soon as the relevant chart is published. If the Billboard Hot 100 chart for the specified week is
> not published within 14 calendar days of the expected release date, this market will resolve to "Other".
>
> The resolution source for this market will be the official Billboard Hot 100 chart, published on the Billboard website
> (https://www.billboard.com/charts/hot-100/) or through other official Billboard channels.

The #2 event is identical except "number 2 song" and "second-highest finishing position".

Rule changes over time (verified by reading the three templates):

| template | tie-break sentence | resolution source |
|---|---|---|
| Jan 17 | none | "the Billboard Hot 100 chart (billboard.com/charts/hot-100/)" |
| Jun 13 | none | adds "or through other official Billboard channels" |
| Nov 14 | alphabetical by listed title | same as June |

Other facts from the same JSON:

- All events are `negRisk: true`, `negRiskAugmented: true`, tick size 0.001. An "Other"/"another song" outcome exists and won
  once (chart 06-13, Ariana Grande debut that was not listed by name).
- **Fees changed.** Jan 17 and Jun 13 markets: `feesEnabled: false`. Nov 14 markets: `feesEnabled: true`,
  `feeType: culture_fees`, `feeSchedule: {exponent: 1, rate: 0.01, takerOnly: true, rebateRate: 0.25}`, `makerBaseFee/takerBaseFee: 1000`.
  I did not determine the date the switch happened or the exact fee formula; a backtest that assumes zero fees for late-2026 is wrong.
- "Through other official Billboard channels" matters in practice: 46 of 59 timed resolutions closed on **Monday** ET (10 Tuesday,
  2 Wednesday, 1 Friday), i.e. on the Monday top-10 article, before the chart page itself updates on Tuesday.

## 3. Hot 100 timeline, verified against real events

Billboard's own definition (as quoted in the Polymarket rules, and consistent with every date checked below): tracking week runs
Friday-Thursday; chart is posted Tuesday; chart is titled with the following Saturday. So for a chart dated Saturday S:

| step | date relative to S | example: chart "Week of November 14, 2026" |
|---|---|---|
| tracking week starts | Fri S-15 | Fri Oct 30 |
| tracking week ends | Thu S-9 | Thu Nov 5 |
| top-10 article (the de-facto resolution trigger) | Mon S-5 | published 2026-11-09 18:37 UTC (13:37 ET) per article metadata |
| Polymarket resolves | Mon S-5 evening | `close_time_utc` 2026-11-10 00:02 UTC (Mon 19:02 ET) |
| full chart page updates | Tue S-4 | - |
| community mirror commit | Tue S-4 | 2026-11-10 12:11 UTC |
| chart date label | Sat S | Nov 14 |

Evidence:

- The Monday article text itself confirms the tracking week: the Nov 14 article reports totals for "Oct. 30-Nov. 5"
  (the string "Oct. 30-Nov. 5" appears twice in `bb_articles/2026-11-14.html`), and the Nov 14 chart shows the Halloween spike ("Thriller" 20 -> 2),
  which only fits a tracking week containing Oct 31.
- Wikipedia's "List of Billboard Hot 100 number ones of 2026" cites the announcement article for 44 of 49 chart weeks: **40 are
  dated Monday (S-5), 4 Tuesday (S-4)** (charts 01-24, 02-21, 09-12, 09-26; these follow US Monday holidays - MLK Day, Presidents'
  Day, Labor Day - plus one unexplained Tuesday).
- Article publish times read from page metadata for 6 weeks: 16:49-18:54 UTC (roughly 12:00-14:00 ET).
- Polymarket market open time relative to tracking-week start (Fri 00:00 ET): median 0.9 days after, mean 2.7, max 7.6. In the early
  months (Jan-Apr) markets opened ~4.8 days into the tracking week; since about July they open on day 1. For a few events the
  market opened after the tracking week had already ended (7.6 days).

Price path of the eventual winner (59 resolved events with price rows; `pm_billboard_timing.csv`):

| moment | median price | mean | share below 0.50 | share below 0.90 |
|---|---|---|---|---|
| first price row | 0.495 | 0.490 | 72% | 98% |
| tracking week ends (Fri 00:00 ET, S-8) | 0.972 | 0.887 | 8% | 23% |
| Sunday noon ET (S-6) | 0.988 | 0.968 | 0% | 3% |
| Monday 09:00 ET (S-5) | 0.988 | 0.973 | 0% | 7% |

The first price row (~0.49 for most markets) looks like a no-book placeholder midpoint, not a tradable price - do not treat it as an entry.

Reaction to the Monday article (6 articles, 8 winner markets with prices; `p08_article_reaction.py`): in 6 of 8 the winner was
already above 0.96 ten minutes before publication. The two real moves: chart 11-14 #2 ("Thriller") went 0.578 (24h before) ->
0.888 (3h before) -> 0.9025 (10 min before) -> 0.95 (10 min after) -> 0.9975 (30 min after); chart 02-14 #1 went 0.605 (24h
before) -> 0.915 (3h before) -> 0.93 -> 0.96 (30 min after). Most of the repricing happened *before* the article, which is
consistent with public mid-week/weekend forecasts (not verified which ones) being priced in. Resolution followed the article by
2.6-5.4 h in the same-day cases.

## 4. Dataset-by-dataset: source, proven or not, coverage, recipe

### 4a. Weekly Hot 100 chart history (the resolution source) - PROVEN

| source | status | notes |
|---|---|---|
| GitHub mirror `mhollingshead/billboard-hot-100` | **Proven, recommended for history** | `https://raw.githubusercontent.com/mhollingshead/billboard-hot-100/main/date/<YYYY-MM-DD>.json`; fields `song, artist, this_week, last_week, peak_position, weeks_on_chart`; `valid_dates.json` lists 3,565 chart dates 1958-08-04..2026-11-28 |
| billboard.com chart page by date | **Proven, recommended for live + audit** | `https://www.billboard.com/charts/hot-100/<YYYY-MM-DD>/` returned HTTP 200 with all 100 rows for 2026-01-17, 2026-11-14 and current (2026-11-28) with a plain browser User-Agent, no login |
| Wikipedia list of 2026 number ones | Proven for #1 only | `index.php?title=List_of_Billboard_Hot_100_number_ones_of_2026&action=raw`; needs a descriptive User-Agent (first try with a browser UA got HTTP 429); also yields the announcement-article URL and date for 44 weeks |

Downloaded: 61 weekly files, 6,100 rows, exactly 100 per week, all 7 days apart -> `hot100_weekly_2025-10_to_2026-11.csv`.

Validation:
- vs billboard.com: 100/100 titles match at every position for the three dates fetched. Last-week/peak/weeks fields match on all rows
  whose HTML layout I parsed correctly (11 rows on the 11-14 page carry a NEW / RE-ENTRY badge that shifts the cell index; those were
  inspected by eye and agree).
- internal: `last_week` equals the song's position in the previous file for 5,010 of 5,019 checkable rows (9 mismatches, not investigated;
  likely artist-credit changes).
- vs Polymarket: #1/#2 from the mirror equals the Polymarket winner in **60/60** resolved events (`pm_vs_billboard_winners.csv`).
- no two consecutive weeks are identical (no stale copies).

Caveats:
- Mirror latency: files are committed Tuesday-Wednesday 04:00-12:00 UTC (59 dates checked via the GitHub commits API before hitting
  the unauthenticated rate limit). That is **after** Polymarket resolves. Fine for history, useless as a live signal.
- Several date files have 2-3 commits (e.g. 2026-09-19: first 09-16, last 09-24), so a file can be revised after first publication.
- billboard.com HTML parsing: positions 2/3/4-5 of the `span.c-label` list shift when a row has a NEW/RE-ENTRY badge or a peak of 1
  (extra "weeks at no. 1" cell). Row lengths seen: 8, 10, 12.

Recipe: run `strategy/scripts/p08_fetch_hot100.py` (61 small GETs, 0.4 s apart). Join to `markets.csv` on the Saturday parsed
from `event_title` and on normalised song title.

### 4b. Billboard component charts (Radio Songs, Streaming Songs, Digital Song Sales) - PROVEN, ranks only

`https://www.billboard.com/charts/{radio-songs|streaming-songs|digital-song-sales}/<YYYY-MM-DD>/` returned 50 / 50 / 25 rows for
2026-11-14. Ranks only, no audience/stream/sales values, and published at the same time as the Hot 100, so they are explanatory
(why a song won), not leading. Dated-URL history was only tested for that one date.

### 4c. Billboard Monday article (component totals for the top songs) - PROVEN on 6 weeks

The article gives official streams, radio audience and sales for #1 and often several top-10 songs, e.g. chart 11-14:
"Choosin' Texas ... 18.8 million official streams (down 2%), 53 million radio airplay audience impressions (down 8%) and 4,000 sold".
Fetched 6 of 6 attempted article URLs (HTTP 200, no paywall hit) and extracted publish time from `article:published_time`.
URLs come from the Wikipedia references (44 weeks of 2026; 5 weeks had no article reference: 05-30, 06-20, 10-03, 10-31, 12-05).
Extraction of numbers is free-text regex - proven only to the extent of pulling the sentences, not a structured table.
The WordPress REST endpoint `billboard.com/wp-json/wp/v2/posts` responds (HTTP 200) but its `search` parameter returned unrelated
latest posts, and the chart-beat RSS feed only holds the latest 10 items, so neither is a history source.

Use: ground truth for calibrating a points model (how many streams offset how much airplay), and exact announcement timestamps.

### 4d. Radio airplay - PROVEN, daily archive

Best source: kworb "Billboard Radio Songs Estimates", `https://kworb.net/radio/` (live) and
`https://kworb.net/radio/archives/<YYYYMMDD>.html` (daily archive). Fetched 2025-10-01, 2026-01-15, 2026-11-05 and 47 further day files (the six tracking weeks used below):
100-177 rows per day with `Pos, Artist and Title, Days, Pk, Aud (millions), Aud+ (daily change), Formats, PkAud`, plus that
day's iTunes / Spotify / Apple Music / Shazam US rank for each song.

Calibration against Billboard's reported weekly audience (6 song-weeks, `calib_radio_streams_vs_billboard.csv`):

| chart | song | Billboard audience (M) | kworb Aud on tracking-week Thursday (M) | ratio |
|---|---|---|---|---|
| 01-24 | I Just Might (debut week) | 32.6 | 29.65 | 1.10 |
| 02-14 | Choosin' Texas | 34.4 | 44.17 | 0.78 |
| 06-13 | Hate That I Made You Love Me (debut) | 18.9 | 13.50 | 1.40 |
| 10-10 | Patient Zero (debut) | 28.5 | 27.68 | 1.03 |
| 11-07 | Choosin' Texas | 57.8 | 46.24 | 1.25 |
| 11-14 | Choosin' Texas | 53.0 | 43.29 | 1.22 |

So kworb's figure is the right order of magnitude but is not Billboard's number (ratio 0.78-1.40 on six points). Use it as a
relative/ranking and trend feature, and calibrate before treating it as points. Songs that are big on radio but absent from
streaming charts only appear here. Mediabase's own site was not reachable at the URL tried (404); All Access was not tested.

Recipe: one GET per day per archive page; 426 days for 2025-10-01..2026-11-30 at ~1 req/s.

### 4e. US streaming

| component | live source | proven live | history |
|---|---|---|---|
| Spotify US daily (streams) | `kworb.net/spotify/country/us_daily.html` | yes: 200 rows, daily streams + rolling 7-day sum, dated 2026-11-29 | page keeps only the latest day. History = Wayback snapshots (see 4h) or per-track pages |
| Spotify US weekly (Fri-Thu streams) | `kworb.net/spotify/country/us_weekly.html` | yes: 200 rows, week ending Thu 2026-11-26 | same |
| Spotify per-track US history | `kworb.net/spotify/track/<track_id>.html` | yes for 1 track: weekly table with a US column going back to 2025-10-23 | **the page tested (Choosin' Texas, id from `spotify_daily.csv`) stops at 2026-07-03** although the song is still #1 - stale or superseded track id; needs investigation before relying on it |
| Spotify official | `charts.spotify.com` | page shell returns 200 (8 KB) - data needs login; not usable unauthenticated | - |
| Apple Music US | Apple RSS `rss.marketingtools.apple.com/api/v2/us/music/most-played/100/songs.json`; `kworb.net/charts/apple_s/us.html` (200 rows) | yes, both | ranks only, no play counts; no archive at source |
| YouTube US | `kworb.net/youtube/insights/us.html` (weekly, 100 rows with streams), `.../us_daily.html` (20 rows) | yes | weekly page was showing week ending 2026-11-12 on 11-30 (about two weeks behind); `charts.youtube.com` returns a JS shell |

Repo data relevant here: `spotify_daily.csv` has `us_streams` for a minority of rows (11-46% by month; 57-97% of global-top-10
rows by month). For the 4 song-weeks where all 7 days had `us_streams`, Spotify US was **38-56% of Billboard's "official
streams"** (7.2 of 18.8M, 7.4 of 19.2M, 10.8 of 23.5M, 19.2 of 34.5M). Spotify US is the largest single component but leaves
roughly half of streaming unobserved (Apple Music, YouTube, Amazon, others), and the share differs by song type.

Coverage of Hot 100 contenders by the existing Spotify file (title match): of 61 distinct songs that reached the Hot 100 top 10
since 2026-01-17, 60 appear in `spotify_daily.csv` (missing: "Mutt" - Leon Thomas); all 41 top-5 songs appear. Appearing in the
file does not mean US streams are present for the dates needed.

### 4f. Digital sales - NOT PROVEN (ranks only, no history)

- `kworb.net/pop/` (iTunes US "popularity bars", the only free quantitative sales proxy) and its `pop/archive/<YYYYMMDD>.html`
  directory (4,842 daily files, none missing since 2025-10-01) **serve frozen 2022 content**: both the live page and the
  2026-11-05 archive list "Nicki Minaj - Super Freaky Girl" at #1 with identical bar values. Unusable; a trap because the page
  header shows today's date.
- Working, ranks only: `kworb.net/charts/itunes/us.html` (200 rows) and Apple's `itunes.apple.com/us/rss/topsongs/limit=100/json`
  (92 entries returned, with price - useful because $0.69 discounting is a known sales lever). No history at source.
- Billboard Digital Song Sales chart (25 ranks) is available after the fact (4b); sales counts for top songs are in the Monday article (4c).
- Sales are small for incumbents (3,000-4,000 for the #1 song in Nov) but large in debut weeks (65,000-70,000 for two #1 debuts),
  so this gap matters most in exactly the weeks that are hardest to call.

### 4g. Mid-week predictions - NOT PROVEN

- HITS Daily Double: `hitsdailydouble.com/charts/song-revenue` returns a 50-row table (streams and sales per song) but the chart
  shown is dated **2025-10-22** - apparently discontinued or stale. Its other charts (`hits-top-50`, `midweek-20`) are albums.
- Talk of the Charts: `talkofthecharts.com` did not connect; `x.com/talkofthecharts` returns a JS shell (no content without a
  logged-in session/API); `nitter.net` returns a shutdown notice. No free machine-readable archive found.
- I did not find or test any other prediction archive. This remains a gap; given that prices move before the Monday article,
  these forecasts are likely what the market is trading on.

### 4h. Wayback Machine as the history backfill - PARTIALLY TESTED

`web.archive.org` refused connections from this machine (both the CDX API and snapshot URLs; curl exit 7), so no archived page
could be downloaded in this probe. `archive.org/wayback/available` does respond and confirmed snapshots exist near 2026-06-01 for
`kworb.net/spotify/country/us_daily.html` (20260601195053) and `kworb.net/charts/itunes/us.html` (20260605000345).
A density probe over 2025-10-03..2026-11-27 using that availability API (`p08_wayback_avail.py` -> `wayback_availability_probe.csv`;
one query per target date, asking for the closest snapshot) gave:

| page | target dates probed (spacing) | closest snapshot within 1 day | within 3 days | distinct snapshots returned | worst gap (days) |
|---|---|---|---|---|---|
| kworb Spotify US daily | 141 (every 3 days) | 79 | 132 | 93 | 7 |
| kworb Spotify US weekly | 61 (weekly) | 12 | 43 | 51 | 6 |
| kworb Apple Music US | 61 (weekly) | 31 | 46 | 51 | 8 |
| kworb iTunes US | 61 (weekly) | 27 | 36 | 40 | 24 |
| kworb YouTube US weekly | 61 (weekly) | 17 | 40 | 45 | 12 |
| HITS song-revenue | 31 (every 14 days) | 29 | 29 | 30 | 4 |
| billboard.com Hot 100 | 61 (weekly) | 59 | 59 | 59 | 1 |

Reading: snapshots exist throughout the period but are not daily. Spotify US daily has a snapshot within a day for only 79 of 141
sampled dates, so a complete Fri-Thu daily series cannot be assumed; the weekly US page (one snapshot per week is enough, and the
daily page's rolling 7-day column can also recover a week when captured on the right day) looks recoverable for most but not all
weeks (51 distinct snapshots across 61 weeks). iTunes US ranks have holes of up to 24 days. These are availability-index results
only - **no snapshot content was downloaded or parsed**, because `web.archive.org` was unreachable. The repo's existing
`spotify_daily.csv` was itself rebuilt from Wayback copies of kworb pages, so the route worked for whoever built it.

## 5. How the chart behaves (base rates from the 61 downloaded weeks)

- #1 song 2025-10-04..2026-11-28: "Choosin' Texas" 29 weeks, "The Fate Of Ophelia" 10, "All I Want For Christmas Is You" 4,
  11 other songs 1-3 weeks each.
- Week-to-week: the #1 is the previous #1 in 65.6% of weeks; a debut in 14.8%; the previous #2 in 11.5%; from #3 or lower in 8.2%.
- #2 is stickier than it looks only half the time: previous #2 in 44.3%, previous #1 dropping in 11.5%, from #3-5 in 27.9%,
  from #6 or lower in 9.8%, debut in 6.6%.
- Within the Polymarket sample: incumbent #1 won 26/41 listed cases (63.4%); incumbent #2 won 11/18 (61.1%).

Market vs incumbent (`incumbent_price_vs_outcome.csv`, small samples):

| incumbent price 24h after market open | n (#1) | mean price | win rate |
|---|---|---|---|
| below 0.20 | 13 | 0.060 | 7.7% |
| 0.20-0.80 | 10 | 0.566 | 70.0% |
| 0.80 and above | 18 | 0.950 | 100% |

By the end of the tracking week the incumbent is priced below 0.20 or above 0.80 in 39 of 40 #1 cases, and those extremes were
right 38 times (one incumbent at 0.88 lost: "The Fate Of Ophelia", chart 01-24, to a Bruno Mars debut).

## 6. Traps found

1. `week_end_date` is not the tracking-week end and varies by weekday; the tracking week ends 8-9 days before the chart date in the title.
2. Chart-dated data is not available on the chart date: a chart "dated" Nov 14 is public on Nov 9. Any feature keyed on chart date
   and joined to prices by date leaks 5 days of future. Conversely the daily component data for that chart stops on Nov 5.
3. Daily data published for day D arrives on D+1 or later (kworb Spotify US page showed 11-29 data late on 11-30 ET; YouTube US
   weekly was two weeks behind). Timestamp features by availability time, not by the day they describe.
4. First price row of each market (~0.49) is a placeholder, not an executable price.
5. Resolution usually happens Monday evening ET off the article, not Tuesday; holiday weeks slip a day (4 Tuesday articles) and
   three events closed days or weeks late (01-17 event closedTime 2026-02-05; several September events show `close_max` of 2026-09-28).
   `close_time_utc` is therefore not a clean "information time".
6. Fees: late-2026 Billboard markets have taker fees enabled; early-2026 ones did not.
7. kworb iTunes popularity pages are frozen on 2022 data while displaying a current date.
8. kworb radio "Aud" is not Billboard's audience number (0.78-1.40x on six checks).
9. "Other" can win (06-13) and has no price history in the repo; unnamed debuts are a real outcome.
10. Song identity: label encoding damage, case differences, remix/version naming (kworb radio lists "Dracula - JENNIE Remix",
    Billboard lists "Dracula" by "Tame Impala & JENNIE"); versions are merged by Billboard, so component data must be summed across versions.
11. Sample size: 60 resolved events, 42 for #1, and one song won 26 of the 42. Anything fitted here is fragile.
12. Holiday season: Christmas catalogue songs already top Spotify US daily on 2026-11-29; Billboard's recurrent rules and seasonal
    surges change the contender set in December-January. Not analysed here.

## 7. Not verified / open items

- Hot 100 points formula (relative weights of paid vs ad-supported streams, airplay, sales) - not derived; nothing in this probe
  measures it. The Monday articles (4c) are the data to fit it on.
- The date Polymarket turned fees on, and the fee formula.
- Whether dated URLs for the Billboard component charts work for all 2026 weeks (one date tested).
- Whether the Wayback snapshots of kworb US pages actually parse into complete Fri-Thu US streams for every tracking week (index probed, content not downloaded - web.archive.org unreachable here).
- Why the kworb track page for "Choosin' Texas" stops at 2026-07-03.
- The 9 `last_week` inconsistencies in the mirror and the multi-commit date files.
- Which public forecast moves the market before the Monday article.
