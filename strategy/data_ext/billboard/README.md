<!-- BEGIN G15/G16/G21 (Billboard component data) - written 2026-12-01 -->
# Billboard component data (worklist G15, G16, G21)

Built 2026-12-01 by `strategy/scripts/gapfill/g15_*.py`, `g16_*.py`, `g21_*.py`. All numbers below were printed by those scripts.
Week keys follow audit convention 8.2: chart Saturday `S` (the date in the Polymarket title), tracking week Fri `S-15` .. Thu `S-9`.
Rows with `holdout = True` (chart_date after 2026-11-13) are collected but must not be used for model-vs-price analysis.
The mirror file `hot100_weekly.parquet` (G13, other owner) is used here only to attach Hot 100 ranks.

## 1. `radio_daily.parquet` (G15) - kworb "Billboard Radio Songs Estimates", daily

Source: `https://kworb.net/radio/archives/<YYYYMMDD>.html`, one page per day. Raw HTML in `raw/kworb_radio/`.

Coverage: 2025-10-01 .. 2026-11-30, **424 of 426 days**, 56,778 rows, 924 distinct song names.
Every day has exactly 100 ranked rows plus an unranked tail (4-91 rows; 104-191 rows per day in total).

| column | meaning |
|---|---|
| `date` | date of the archive page (key). The page does not say which broadcast days the audience covers - treat `date` as "as published on" |
| `bb_tracking_week_thu`, `bb_chart_date` | calendar mapping only: the Thursday that ends the Fri-Thu week containing `date`, and that Thursday + 9 days |
| `pos`, `in_ranked_list`, `row_order` | kworb position 1-100; rows below the top 100 have no position (`in_ranked_list = False`) |
| `artist`, `title`, `artist_title_raw` | split of kworb's "Artist - Title" on the first " - " (raw string kept) |
| `title_key`, `artist_key` | normalised keys, same rule as `scripts/c00_common.py` (`ntitle`, `nartist`) |
| `audience_m` | kworb "Aud": audience estimate in millions |
| `audience_change_m` | kworb "Aud+": change vs previous day, millions |
| `audience_prev_day_m`, `audience_change_check` | previous day's audience for the same name, and `audience_m - prev - audience_change_m` (0 when consistent) |
| `peak_audience_m`, `n_formats`, `pos_change`, `days_on_chart`, `peak_pos`, `days_at_peak` | kworb PkAud, Formats, P+, Days, Pk, (x?) |
| `itunes_rank`, `itunes_rank_raw`, `spotify_rank`, `apple_music_rank`, `shazam_rank` | that day's US rank on each platform as shown by kworb (blank = not charting). iTunes can show two versions ("3/49"): `itunes_rank` is the better one, raw string kept |
| `source`, `quality` | page URL; `ok` / `unranked_row` / `page_identical_to_prev_day` / `duplicate_name_same_day` |

`radio_daily_pages.csv`: one row per calendar day (`page_status`, row counts, header check).

Checks run: header identical on all 424 pages; page title date equals the file date on all pages; no page identical to the previous day;
`audience_change_check` within 0.011 on 54,074 of 54,074 comparable rows; no duplicate names within a day.
Non-null share of the cross-platform columns: iTunes 30.4%, Spotify 26.5%, Apple Music 24.3%, Shazam 44.4% (blank means not on that chart).

Known holes and limits:
- **2026-08-08 and 2026-11-11: kworb serves an empty page** (valid shell, no table; shells kept in `raw/kworb_radio/_empty_at_source/`). 2026-11-11 falls in the tracking week of holdout chart 2026-11-21.
- 2026-12-01 returned 404 at crawl time (page not published yet).
- **No spins column** exists on these pages; audience only.
- **No catalogue holiday songs**: "All I Want for Christmas Is You" is absent from every page in Dec 2025 although Billboard reported 22-38M audience for it in those weeks. The list also drops songs with small audience (the #1 songs "DTMF", 5.3M, and "Janice STFU", 2.1M, are not on the Thursday page).
- **kworb audience is not Billboard's weekly audience.** `radio_vs_article_check.csv` (non-holdout weeks, #1 song): Billboard figure / kworb `audience_m` on the tracking-week Thursday page, n = 51: min 0.73, p25 0.90, median 1.06, p75 1.38, max 2.85; 15 of 51 within +-10%. Week-over-week % change, Billboard vs kworb Thursday-to-Thursday, n = 40: Pearson r 0.425, same sign in 32. Use as a rank/trend feature, not as points.
- Versions are separate rows on kworb ("Dracula - JENNIE Remix"); Billboard merges versions.

Refresh: `python scripts/gapfill/g15_radio_fetch.py` (skips cached days, >= 2.6 s between requests, retries 404s of the last 5 days; `--retry-empty` re-tries the empty days), then `python scripts/gapfill/g15_radio_parse.py`, then `python scripts/gapfill/g15_g16_crosscheck.py`.

## 2. `article_components.csv` + `article_times.csv` (G16) - Billboard Hot 100 announcement article

Source: Billboard WordPress REST `wp-json/wp/v2/pmc_list` filtered by publish window (finds the article URL; the `search` parameter is broken, date filters work), then the article HTML. Raw JSON in `raw/wp_pmc_list/`, raw HTML in `raw/articles/<chart_date>.html`.

Coverage: **62 of 62 chart weeks 2025-10-04 .. 2026-12-05** have an article, a publish time and a #1 row. (The audit expected 5 weeks without a URL from Wikipedia; the WP route found all of them.)

`article_times.csv` - one row per chart week:
`chart_date`, `tracking_week_fri/thu`, `article_url`, `article_title`, `published_utc` and `modified_utc` (page meta `article:published_time` / `modified_time`; equal to the WP API `date_gmt` in all 62), `published_et`, `published_weekday_et`, `publish_lead_days_before_chart_date`, `tracking_week_text` (date range as written in the article), `tracking_week_text_end_ok`, `chart_dated_text`, `chart_page_update_text`, `select_quality`, `holdout`, `quality`.
- Published Monday in 56 weeks, Tuesday in 6 (charts 2025-11-22, 2026-01-24, 2026-02-21, 2026-05-30, 2026-09-12, 2026-09-26). Publish time 15:16-21:30 UTC, median 17:49 UTC.
- The date range written in the article ends on the expected Thursday (S-9) in 61 of 62 weeks. The exception, chart 2026-01-17, repeats the previous week's range ("Dec. 26-Jan. 1") while its figures are week-over-week against the 01-10 article - looks like a typo in the article.
- `modified_utc` can be later than `published_utc`; the cached text is the version live on 2026-12-01, not necessarily the first version.

`article_components.csv` - one row per chart week x song x sentence that states a figure (203 rows):

| column | meaning |
|---|---|
| `chart_date`, `tracking_week_fri`, `tracking_week_thu`, `holdout` | keys |
| `hot100_rank`, `hot100_title`, `hot100_artist` | Hot 100 position of the song that week (from `hot100_weekly.parquet`; for 2026-12-05 the mirror had no file yet, so only the #1 row carries a rank, flagged) |
| `song_in_text` | nearest quoted title before the number (how the song was attributed) |
| `streams_m`, `airplay_audience_m`, `sales_units` | official US streams (millions), radio airplay audience impressions (millions), units sold |
| `streams_pct`, `airplay_pct`, `sales_pct` | week-over-week % change as stated ("essentially even" = 0); blank when not stated (debut weeks) |
| `sales_digital_units`, `sales_physical_units` | only where the article splits them (hand-entered) |
| `use_row` | True for rows a model may read (hand-checked, hand-corrected, or unreviewed with no warning flag) |
| `quality` | `hand_checked`, `hand_corrected`, `hand_rejected`, `hand_duplicate`, `unreviewed_auto`, `unreviewed_check_context`, `unreviewed_check_ambiguous`, `unreviewed_check_song_not_matched_to_hot100` |
| `flags`, `review_note` | regex warnings; reviewer note |
| `raw_sentence`, `raw_paragraph`, `section_heading`, `paragraph_no`, `song_ref` | the text the numbers came from, for hand-checking |
| `published_utc`, `article_url`, `tracking_week_text`, `source` | provenance |

Coverage of usable rows (`use_row`): **#1 song: 62 weeks with streams, 62 with airplay, 61 with sales** (chart 2025-10-18 states no sales figure). **#2 song: 15 weeks have any figure (streams 9, airplay 9, sales 6; all three in 4)** - Billboard usually does not state the #2 song's totals. Ranks 3 and lower: 82 usable rows, 81 of them unreviewed.

Hand-check (`article_components_review.csv`, 90 rows; done by reading each `raw_sentence` against the extracted numbers): all 62 #1 main sentences, every row matched to rank 2, and the unmatched rows through 2026-11-28. 73 accepted, 6 corrected, 9 rejected, 2 duplicates. Corrections: 2026-10-17 and 2026-10-24 (#1 sold downloads plus physical copies; `sales_units` is their sum, `sales_pct` is for downloads only), 2026-02-28 and 2026-07-04 (digital/physical split added), 2026-08-15 and 2026-10-24 (figure attributed to the wrong song by the regex). Rows for ranks 3+ and five 2026-12-05 rows are NOT hand-checked.
`article_components_auto.csv` is the raw regex output before review.

Known limits: figures are rounded as published (streams/airplay to 0.1M, sales to 1,000); sales of the 2026-06-20 #1 may or may not include 17,000 CD singles (see `review_note`); one row per sentence, so a song can have several rows in a week (streams in one sentence, Radio Songs audience in another) - aggregate with max per metric over `use_row` rows.

Refresh (weekly, after the Monday article): `python scripts/gapfill/g16_article_discover.py` -> `python scripts/gapfill/g16_g21_bb_fetch.py --only articles` -> `python scripts/gapfill/g16_article_parse.py`; read the new week's rows and add verdicts to `article_components_review.csv` (key columns `chart_date, paragraph_no, sentence_prefix` = first 40 characters of `raw_sentence`; `verdict` = ok / fix / reject / duplicate; optional `set_*`), then run the parser again. `g16_article_review_seed.py` holds the 2026-12-01 verdicts and only appends.

## 3. `component_ranks.parquet` / `.csv` (G21) - Billboard Streaming Songs, Radio Songs, Digital Song Sales

Source: `https://www.billboard.com/charts/{streaming-songs|radio-songs|digital-song-sales}/<YYYY-MM-DD>/`. Raw HTML in `raw/component/` (about 330 MB).
billboard.com did not block: 248 page requests (articles + charts) at one per 4.2 s or slower, all HTTP 200.

Coverage: **61 of 62 chart Saturdays, 2025-10-04 .. 2026-11-28**, 183 pages, 7,625 rows (Streaming 50 x 61, Radio 50 x 61, Digital Song Sales 25 x 61 - the full published depth, not only the top 25; filter on `in_top25`).
Missing: **2026-12-05** - on 2026-12-01 the three pages returned an empty shell (chart not posted yet; shells in `raw/component/_not_published_yet/`).

Columns: `chart_date`, `tracking_week_fri`, `tracking_week_thu`, `chart`, `rank`, `title`, `artist`, `last_week`, `peak`, `weeks_on_chart`, `weeks_at_no1` (only shown for songs that peaked at 1), `badge` (NEW / RE-ENTRY), `in_top25`, `hot100_rank` + `hot100_match` (same-week Hot 100 position; `not_on_hot100` for 1,971 rows), `holdout`, `source`, `quality`.
Ranks only - no stream, audience or sales values on these pages. They are posted with the Hot 100 (Tuesday S-4), i.e. after the market usually resolves: explanatory, not leading.

Checks run: every page states the requested "Week of" date; all pages have the full row count; rank label equals row order on all rows; `last_week` equals the previous week's rank on 6,092 of 6,092 comparable rows.
`component_ranks_pages.csv`: one row per page.

Refresh: `python scripts/gapfill/g16_g21_bb_fetch.py --only component` (skips cached pages; does not cache a page that has no rows for the requested week), then `python scripts/gapfill/g21_component_parse.py`.
<!-- END G15/G16/G21 -->

<!-- BEGIN G13 (Hot 100 weekly) - written 2026-12-01 -->
# Billboard Hot 100 weekly charts (worklist G13, Hot 100 part)

Built 2026-12-01 by `strategy/scripts/gapfill/G13_hot100_fetch.py`, `G13_c_hot100_latest_bbcom.py`, `G13_b_hot100_verify.py`. All numbers below were printed by those scripts.

## `hot100_weekly.parquet`

Source: GitHub JSON mirror `https://raw.githubusercontent.com/mhollingshead/billboard-hot-100/main/date/<YYYY-MM-DD>.json` (list of dates from `valid_dates.json`), raw JSON in `raw/gh/`.
Weeks the mirror has not committed yet are added from `https://www.billboard.com/charts/hot-100/<YYYY-MM-DD>/` (raw HTML in `raw/bbcom/`) and flagged.

Coverage: **466 consecutive chart Saturdays, 2018-01-06 .. 2026-12-05, 100 rows each, 46,600 rows; no missing Saturday.** 465 weeks from the mirror, 1 week (2026-12-05) from billboard.com.

| column | meaning |
|---|---|
| `chart_date` | chart date, always a Saturday (the date in the Polymarket title) |
| `tracking_week_fri`, `tracking_week_thu` | `chart_date - 15 days` and `chart_date - 9 days` (audit convention 8.2) |
| `rank` | 1-100 |
| `title`, `artist` | as published (mirror: `song`, `artist`) |
| `last_week` | previous week's rank; empty for debuts and re-entries |
| `peak` | peak position to date |
| `weeks_on_chart` | weeks on chart including this one |
| `source` | `github:mhollingshead/billboard-hot-100` or `billboard.com chart page` |
| `quality` | `ok`; `bbcom_supplement_mirror_missing` (week taken from billboard.com because the mirror had no file yet); `week_incomplete` / `chart_date_not_saturday` (never raised so far) |

Checks run:
- Every week has ranks 1..100; all 465 gaps between chart dates are 7 days; no two consecutive weeks are identical.
- `last_week` equals the rank in the previous week's file on 39,267 of 39,267 carried songs (mirror weeks).
- vs billboard.com (`verify_vs_billboardcom.csv`): chart pages for 2026-11-21 and 2026-11-28 state those "Week of" dates and match the mirror on title 100/100 and artist 100/100 each.
- billboard.com row parser (used for the supplement week) checked against the mirror on those two dates: title, `last_week`, `peak`, `weeks_on_chart` all 100/100.
- Supplement week 2026-12-05: page states "Week of December 5, 2026", 100 rows; `last_week` empty on 16 rows (5 debuts with `weeks_on_chart` = 1, 11 re-entries); `last_week` equals the 2026-11-28 rank on 84 of 84 songs present in both weeks (matched on title and artist).
- vs Polymarket (`verify_vs_polymarket.csv`, non-holdout only): `audit/tables_00/events_mapping.csv` has 62 Billboard events; 4 have a title date after 2026-11-13 (holdout, not checked); of the 58 non-holdout events, all resolved, 57 named winners equal the Hot 100 #1/#2 of the title Saturday and 1 resolved "Other" (June 13 2026, chart #1 Hate That I Made You Love Me was not a listed song). No mismatch.

Known holes / limits:
- Ranks only. No chart points, streams, airplay or sales (see `article_components.csv` for the #1 song's published totals).
- The mirror commits a new week Tuesday-Wednesday (report 08); until then the newest week comes from billboard.com and carries the supplement flag. Once the mirror has it, re-running the two scripts replaces the supplement rows with mirror rows.
- Titles and artists are Billboard's strings ("Featuring", "&"), not Spotify's; join through `xwalk/song_crosswalk.csv` or a normalised title key.
- 2026-12-05 belongs to Polymarket holdout events (title date after 2026-11-13): chart facts only.

Refresh (weekly, Tuesday evening UTC or later): `python scripts/gapfill/G13_hot100_fetch.py` (re-downloads the newest 3 mirror weeks, everything else is cached) -> `python scripts/gapfill/G13_c_hot100_latest_bbcom.py` -> `python scripts/gapfill/G13_b_hot100_verify.py`. Holiday tables derived from this file: `../holiday/README.md`.
<!-- END G13 -->
