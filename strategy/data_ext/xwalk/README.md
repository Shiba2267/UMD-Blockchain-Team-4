# xwalk/ - song crosswalk (worklist G07)

Built 2026-12-01. **Refreshed 2026-12-07 03:1x UTC** against the refreshed `pm/market_master.csv` (1,847 named markets): the 62 new
markets (Spotify Global "December 11" #1/#2 = 21, Spotify US 23, Billboard "December 19" 18) all carry labels already in the crosswalk,
so there is no new song and no unmapped market; all 21 new Spotify Global markets have a `song_key` and at least one Spotify track id.
Now: 124 songs, 1,847 markets (100% mapped; 238 holdout; quality ok 1,622 / ok_see_version_policy 221 / song_identified_no_spotify_id 4),
173 track-id rows (named 161, other 12). The catalog rebuild picked up 5 extra named-version ids from Spotify files written after the first
build, attached automatically (exact title + artist) and NOT hand-reviewed: `26m4l5G7Uw92v6vmmtlwhi` expectations (feat. Chappell Roan),
`7eYzn1CuiJK6VvUhf8zA6k` WHERE IS MY HUSBAND!, `4ek0oGBCJal4Gxz8zEnMjn` iloveitiloveitiloveit, `61Oyg0lrAOMjBpEStqfOZ1` Hit the Wall,
`3LzQnKyOaYOfmroOwIvKUS` Bass Persuades (`spotify_track_ids` changed on 90 old markets of 6 songs; no `song_key` changed). Winner validation
on the refresh: 179 of 179 non-holdout named winners match chart truth (Billboard 57, Spotify Global 62, Spotify US 60; the 6 former
"no truth row" cases now resolve). `reviewed_on` is still the 2026-12-01 hand review. Earlier tables: `work/backup_before_refresh_20261206/`.
The counts in the sections below are from the 2026-12-01 build unless restated here.

One row per distinct song that was ever a named Polymarket outcome in the three music families, with the
identifiers needed to join Polymarket labels to Spotify, Billboard, kworb radio and Apple data. All numbers below were printed
by the scripts on the final run.

## Files

| file | rows | grain |
|---|---|---|
| `song_crosswalk.csv` | 124 | one row per song (`song_key`) |
| `market_to_song.csv` | 1,785 | one row per named Polymarket market (`market_id`), 100% mapped; 176 of them are holdout markets |
| `song_track_ids.csv` | 168 | one row per (song, Spotify track id) with role and evidence |
| `validation_winners.csv` | 179 | named winners (non-holdout) checked against chart truth |
| `validation_vs_g02.csv` | 166 | label-by-label comparison with the G02 label matcher |
| `work/review_dump.txt` | - | every automatic and hand decision per song; this is what was read for the hand review |
| `work/*_catalog.csv` | - | source catalogs built from disk (18.5k Spotify track ids, 5,622 Hot 100 strings, 924 radio strings, 549 Apple ids) |
| `raw/kworb_artist_*_songs.html` | 3 | the only requests made (kworb artist song lists for Cardi B, Drake, Gunna) |

## How the join works (read this before using the ids)

- `song_key` = normalised title + `|` + normalised lead artist, e.g. `choosintexas|ellalangley`. It is stable and is the same style
  as the `key` in `calendar/releases.csv` (the exact G14 keys are in `g14_release_keys`; 12 hand merges or renames are in `g07_hand.KEY_MERGE`).
- `spotify_track_ids` (pipe-separated, current id first) = every track id of the **version the Polymarket label names**.
  When there is more than one id (31 songs) they are re-issue ids of the same recording. **They are one chart row at any time:
  take the max per date, never the sum.** Around an id switch the kworb mirrors repeat the same value under both ids
  (checked: hate that i made you love me 2026-10-30 and 11-01, Stop The Wedding! 4 days, Ghostbusters 2 days are identical under both ids).
- `spotify_other_version_track_ids` (10 songs) = remix / duet / solo / edit / re-record of the same song that is a **separate
  Spotify chart row**. Not part of a Spotify market. Billboard merges versions into one Hot 100 entry, so for Billboard features
  add them. The two cases that matter:
  - **Dracula (Tame Impala)**: original and "JENNIE Remix" chart side by side since 2026-02-06 (208 overlapping days with
    different values). Spotify labels name the remix; Billboard labels are the merged entry.
  - **expectations (Olivia Rodrigo)**: solo album track and the duet with Chappell Roan chart side by side since 2026-10-16.
    Every label names the duet.
- `billboard_title` / `billboard_artist` = the Hot 100 string with the latest chart date; `billboard_variants` lists all strings
  (`title ~ artist`, separated by ` || `) because Billboard changes credits (5 songs).
- `kworb_radio_name` = the "Artist - Title" string with the most days in `billboard/radio_daily.parquet`; all spellings in
  `kworb_radio_name_variants`.
- `apple_id` = first of `apple_ids`, preferring ids seen on a chart source; `apple_id_basis` says whether the id was seen on an
  Apple/iTunes chart (58 songs) or only returned by the G14 iTunes search (57 songs, lower trust).
- `release_date*` are passed through from `calendar/releases.csv` (G14), earliest dated row per song. `release_date_note` carries
  what the review found doubtful.
- `version_policy` is the per-song note (re-issue ids, other versions, same title by other artists, seasonal behaviour).
- `review_flag`: `ok` (104 songs), `caution` (18 songs: read `version_policy` before using), `unresolved` (2 songs).
  `review_codes` lists the reasons. Every song was hand-reviewed (`hand_reviewed`, `reviewed_on`).

## Schema

`song_crosswalk.csv`: `song_key`, `canonical_title`, `primary_artist`, `featured_artists`, `pm_labels` (pipe-separated, most used
first), `n_pm_label_variants`, `n_markets`, `n_events`, `n_markets_spotify_global`, `n_markets_spotify_us`, `n_markets_billboard`,
`first_title_date`, `last_title_date`, `n_wins`, `n_holdout_markets`, `pm_taker_usd`, `spotify_track_ids`, `n_spotify_track_ids`,
`spotify_current_track_id`, `spotify_title`, `spotify_other_version_track_ids`, `spotify_other_version_titles`,
`spotify_first_date_seen`, `spotify_last_date_seen` (first/last dated chart row on disk for the named ids), `billboard_title`,
`billboard_artist`, `billboard_variants`, `billboard_first_chart_date`, `billboard_last_chart_date`, `billboard_peak`,
`kworb_radio_name`, `kworb_radio_name_variants`, `apple_id`, `apple_ids`, `apple_id_basis`, `release_date`,
`release_date_confidence`, `release_date_source`, `release_date_note`, `is_catalog`, `g14_release_keys`, `seasonal`,
`same_title_other_artists`, `version_policy`, `review_flag`, `review_codes`, `hand_reviewed`, `reviewed_on`, `source`.

`market_to_song.csv`: `market_id`, `event_id`, `family`, `rank`, `event_title`, `title_date`, `tracking_week_fri`,
`tracking_week_thu`, `is_holdout`, `has_price_history`, `label`, `pm_song_parsed`, `pm_artist_parsed`, `song_key`,
`canonical_title`, `primary_artist`, `spotify_track_ids`, `billboard_title`, `billboard_artist`, `review_flag`, `resolves_on`,
`match_method`, `source`, `quality` (`ok` 1,607 markets; `ok_see_version_policy` 174; `song_identified_no_spotify_id` 4).

`song_track_ids.csv`: `song_key`, `track_id`, `role` (`named_version` 156, `other_version` 12), `spotify_title`, `spotify_artist`,
`spotify_featured`, `first_date_seen`, `last_date_seen`, `has_dated_rows`, `n_sources`, `in_team_daily_csv`, `max_streams_seen`,
`best_rank_seen`, `decision_basis` (automatic rule or hand), `note`, `sources`, `team_daily_days` / `team_daily_first` /
`team_daily_last` / `team_us_days` (coverage in `YoutubeSpotify-data/spotify_daily.csv`), `g02_recent_rows` / `g02_first` /
`g02_last` (coverage in `spotify/daily_recent_global_us.parquet`), `source`, `quality`.

## Coverage

- Markets: 1,785 of 1,785 named markets in `pm/market_master.csv` mapped (632 Spotify Global, 592 Spotify US, 561 Billboard);
  167 distinct labels -> 124 songs (29 songs have more than one label spelling).
- Songs with at least one Spotify track id: 122 of 124. With a Hot 100 string: 115. With a kworb radio name: 70. With an Apple id:
  115. With a release date: 113.
- Sources searched for track ids: `YoutubeSpotify-data/spotify_daily.csv` (1,258 ids), every parquet under `spotify/`
  (G02 daily, G03 weekly rows), the live collector parquets, `holiday/holiday_track_ids.csv`, and 1,044 raw kworb HTML files on disk
  (238 chart pages, 793 track pages).

## Validation (run by `g07_d_validate.py`)

- Winners, non-holdout: 179 named winning markets. 173 have a chart-truth row and **all 173 match** (Billboard 57 of 57 against
  `billboard/hot100_weekly.parquet` at the market's rank on the title Saturday; Spotify Global 58 of 58 and Spotify US 58 of 58
  against the kworb weekly chart row at the market's rank in the tracking week, by track id). 6 Spotify winners have no truth row
  yet because the interim G03 weekly table has no rows for the weeks ending 2026-10-08 and 2026-10-15 (title dates Oct 9 and Oct 16);
  the script reads `spotify/weekly_top200_*.parquet` automatically once G03 writes it.
- Against G02's label matcher (166 labels): for 151 labels every G02 id is one of my named ids; for 12 labels G02 also attached an
  id I classify as another version (Dracula original, expectations solo, Rockin' re-record, Thriller 2003 Edit and Steve Aoki
  remix, Santa Tell Me Naughty Version, All I Want Original Version, Every Breath You Take Remastered 2003, plain Wonderwall);
  3 labels had no G02 id; no G02 id is unknown to this crosswalk; for 42 labels this crosswalk adds re-issue ids G02 lacks.
- Uniqueness: no label maps to two songs; no track id, Billboard string, radio string or Apple id belongs to two songs.

## Known holes

1. **Lemon Pound Cake - Afroman** (3 markets, 2026-03-27..04-04, never won): no Spotify id, Hot 100 row, radio row or Apple id in
   any on-disk source. `unresolved`.
2. **Hate Sleeping Alone - Drake** (1 market, sealed Spotify US 2026-11-20 event): no Spotify id on disk and not in kworb's Drake
   song list (500 rows) fetched 2026-12-01. `unresolved`. An Apple id from the G14 iTunes search is present.
3. **Don't Chart - Cardi B** and **Pop It - Gunna**: track ids come only from kworb artist/track listings; there is no dated chart
   row on disk to confirm them (`spotify_id_without_dated_rows`).
4. 8 named ids and 6 other-version ids are "undated listing only" (`quality` in `song_track_ids.csv`): same title and artist, seen
   on a track or artist page but never in a dated chart row. They are harmless under the max-per-date rule but unverified.
5. Radio names exist for 70 songs only: the kworb radio archive lists roughly the top 100 by audience, so Spotify-only album
   tracks and the Christmas catalogue songs are absent.
6. Apple: 57 songs have an id only from the G14 iTunes search (not seen on a chart source), 9 songs have none. Four wrong G14
   matches were removed by hand (Golden REM/X, Mr. Brightside dub, "Rain Dance" by Dave Ball, Dracula instrumental).
7. Release dates are G14's, not re-verified: 11 songs have none; Raindance was blanked (G14 matched a different song);
   Billie Jean (1966-01-01) and Pop It (2020-03-06) are flagged in `release_date_note`.
8. The Christmas Song (Nat King Cole): the charting track id and title changed between the 2025 and 2026 seasons
   ("Remastered 1999"). Treated as one row; re-check in December that the two ids never chart on the same day.
9. Whether Billboard merges the Brenda Lee "Rerecorded Version" and the Thriller "2003 Edit" into the main entry is not verified.
10. How Spotify's weekly chart treats a mid-week track-id switch is still unverified (audit section 4, item 14); the max-per-date
    rule is consistent with the 173 winner matches but was not tested on switch weeks specifically.

## How to refresh

```
cd strategy/scripts/gapfill
python g07_a_catalogs.py       # rebuild source catalogs from everything on disk (no requests)
python g07_b_fetch_missing.py  # optional; 3 cached kworb artist pages, >= 3s apart, skipped when cached
python g07_c_build.py          # song_crosswalk.csv, market_to_song.csv, song_track_ids.csv, work/review_dump.txt
python g07_d_validate.py       # validation_winners.csv, validation_vs_g02.csv
```

When new markets appear, `g07_c_build.py` keys each new label automatically. Then read the new blocks in `work/review_dump.txt`
and record any correction in `g07_hand.py` (`KEY_MERGE` for label clusters, `TRACK_ROLE` for version decisions, `POLICY` for
notes). A new label spelling of an existing song that the automatic key splits shows up as a new one-market song: check the
song count after each rebuild.
