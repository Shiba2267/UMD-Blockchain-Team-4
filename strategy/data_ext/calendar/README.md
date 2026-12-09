# calendar/ - release dates, catalysts, debut features (worklist G14)

Built 2026-12-01. All numbers below were printed by `scripts/gapfill/g14_10_summary.py` (log: `logs/g14_10_summary.log`).
Sources are free and keyless: iTunes Search/Lookup API, MusicBrainz WS2, Wikipedia (MediaWiki API), Polymarket Gamma (open-event list only),
plus the team files `YoutubeSpotify-data/spotify_daily.csv` and `polymarket-history/data/markets.csv` (read only).
No Polymarket prices are used anywhere in this folder, so nothing here touches the holdout (events titled after 2026-11-13) beyond listing
their contenders.

## 1. releases.csv - one row per song (310 rows)

Universe (`song_universe.csv`): 127 Polymarket contenders (all families, repo markets + 09 gap fill + Gamma open events on 2026-12-01; every named
market in `pm/markets_all.parquet` maps to a key), 156 songs that reached the Spotify Global daily top 10 (155 from `spotify_daily.csv`
2025-10-01..2026-11-07 plus 1 from the G02 file for 2026-11-08..11-29), 85 Hot 100 top-10 songs (chart dates 2025-10-04..2026-11-28).
Union = 206 "core" songs. 104 further rows are the worklist extension "every top-50 debut" (songs whose first day in `spotify_daily.csv`
was at rank <= 50) - `in_sp_top50_debut` and not core.

| column | meaning |
|---|---|
| `key` | song key = normalised title + `|` + primary-artist key (`g14_common.tkey/akey`; a `~remix` tag keeps remixes separate). `canonical_key` merges 3 label variants of the same song |
| `title`, `primary_artist`, `artist_full` | display names (Spotify file first, then Polymarket label, then Billboard) |
| `release_date`, `release_dow` | first public release of the recording (album-track date if it was an album track before it was a single) |
| `release_date_source` | `itunes+musicbrainz`, `itunes`, `musicbrainz`, or `manual:wikipedia` (hand check changed the date) |
| `confidence`, `confidence_reason` | **quality flag.** `high` = two sources within 3 days, or hand-checked against Wikipedia; `medium` = one source consistent with the first Spotify chart day, or a catalog song where sources agree on the year only; `low` = one unconfirmed source |
| `album_name`, `album_release_date`, `album_type`, `album_source`, `album_track_count` | parent album / EP (earliest non-compilation collection containing the track in iTunes; MusicBrainz fallback); `album_type` in album / ep / single / compilation_or_other |
| `released_with_album`, `is_catalog` | release date equals album date; release before 2025-07-01 |
| `single_release_date` | later promotion to single / radio where the hand check found one (11 rows) |
| `release_date_itunes`, `release_date_musicbrainz`, `mb_date_precision` | the raw per-source dates |
| `sp_first_chart_date`, `bb_first_chart_date`, `days_release_to_sp_first_chart` | first day in `spotify_daily.csv` (2025-10-01 = left-censored) / first Hot 100 chart date in the 2025-10.. file |
| `in_polymarket`, `in_spotify_top10`, `in_hot100_top10`, `in_sp_top50_debut`, `pm_taker_usd`, `pm_volume_rank` | universe membership and traded volume |
| `hand_checked`, `hand_check_note`, `hand_check_url` | hand check (see below) |
| `n_itunes_matches`, `n_mb_matches`, `mb_fetched`, `itunes_*`, `mb_recording_id` | provenance ids |
| `source`, `built_at` | combined source string, build time (UTC) |

Coverage (core, n=206): release_date 206/206, album_name 202/206, album_release_date 202/206; confidence high 150, medium 54, low 2.
Polymarket contenders (n=127): release_date 127/127, album 124/127; high 94, medium 32, low 1.
Extension (n=104): release_date 104/104; high 75, medium 27, low 2.
iTunes matched 199/206 core songs, MusicBrainz was queried for all 310 and matched 201/206 core.

Hand check: the 30 most-traded songs by taker USD (evidence table `releases_handcheck_top30.csv`: iTunes date, MusicBrainz date, Wikipedia
infobox dates with revision URL, first chart day) plus 7 low/none-confidence core songs (`releases_handcheck_lowconf.csv`).
Verdicts are in `releases_manual_overrides.csv` (38 rows, each with note and URL); `g14_03` applies them. 39 rows carry `hand_checked`
(one label-variant row inherits), 9 dates were changed by the check (e.g. Ordinary 2024-09-26 -> 2025-02-07, Stateside + Zara Larsson
2025-05-09 -> 2025-10-10, Rockin' Around the Christmas Tree 1958-12-31 -> 1958-11-24, Pop It 2020-03-06 -> 2026-10-09).

Known holes / caveats
- Low confidence, core: `ahhyea|playboicarti` (MusicBrainz only, no chart debut to confirm), `possoatenaotedarflores|djjapank` (MusicBrainz only).
  Extension: `bangaranga|dara`, `punkrocky|aaprocky`.
- No album for 4 core songs: `4raws|esdeekid`, `ahhyea|playboicarti`, `rhyno|travisscott`, `possoatenaotedarflores|djjapank`.
- iTunes often shows the eve (Thursday) of a Friday release. Rule: a 1-day gap between sources resolves to the later date; an iTunes-only eve
  is shifted to the first chart day (stated in `confidence_reason`). Treat `release_date` as accurate to +-1 day unless hand-checked.
- Catalog songs (`is_catalog`, pre-2025-07): the date is good to the year, not the day (e.g. Billie Jean shows 1985-01-01 from a year-only
  MusicBrainz date; Baby 2010-10-25 vs iTunes 2010-01-18). Use `is_catalog`, not the exact date, for these.
- `album_release_date` comes from iTunes and can be the eve or a re-issue date; album choice is heuristic for songs that sit on several collections.
- The G07 crosswalk (`xwalk/song_crosswalk.csv`) copied `release_date` from an earlier build of this file; 46 of 124 dates differ from the current
  file (mostly 1-day eve shifts and newly filled rows). Rebuild G07 or join on `g14_release_keys` to this file.

## 2. catalysts.csv - dated events 2025-10-02 .. 2027-02-19 (543 rows; 539 inside 2025-10..2027-01)

| column | meaning |
|---|---|
| `date`, `date_end`, `dow` | event day (and end of a range / window) |
| `type` | album_release_friday 163, song_release 98, remix_or_alt_version_drop 51, album_release_itunes_only 38, deluxe_edition_drop 33, album_release_other_day 24, album_release_note 22, award_show 18, holiday 17, live_album_release 14, holiday_season_boundary_observed 14, artist_death 9, holiday_season_boundary 8, film_series_release 8, single_promotion 6, news_event 6, soundtrack_release 5, festival 4, platform_event 2, super_bowl_halftime 2, sports_event 1 |
| `name`, `detail` | what happened |
| `artists_affected`, `songs_affected`, `artist_tier` | chart artists linked to the event; tier A = Polymarket contender / top-10 artist, B = other Spotify-file or Hot 100 top-50 artist, C = any other artist in the two files |
| `source`, `source_url`, `source_revid`, `source_rev_timestamp` | where the row comes from; Wikipedia rows link the exact revision |
| `first_listed_snapshot`, `first_listed_note` | for album rows: first 1st/15th-of-month snapshot of the Wikipedia list that already contained the album (an upper bound on when the date was public) |
| `date_quality`, `quality_flag` | `ok`/exact, `itunes_date (often the eve of a Friday release)`, `source_date_unconfirmed`, `computed`, `observed_from_chart`, `text_extracted`, `range`, `window`, `artist_match_unverified` |
| `spotify_week_end_thu`, `billboard_chart_date` | the Spotify tracking week (Fri..Thu) and Hot 100 chart date the day falls in (audit section 8 convention) |
| `is_upcoming`, `in_holdout_period`, `in_requested_window` | date > build day; date > 2026-11-13; date <= 2027-01-31 |

Sources: Wikipedia album lists (187 rows; only albums by artists present in our chart files are promoted to catalysts - the full lists are in
`album_releases_wiki.csv`), iTunes artist album lists for 92 core artists (135 rows: deluxe / remix / live editions and albums missing from
Wikipedia), `releases.csv` (103 song-release / soundtrack rows), Wikipedia year pages "20xx in American music" (32), event pages (36: Grammys,
VMAs, AMAs, CMA, ACM, BET, BRITs, Latin Grammys, MAMA, iHeart, Oscars, Golden Globes, Super Bowl LX / LXI halftime, Coachella, Eurovision,
World Cup, Wicked: For Good, Stranger Things 5, Michael, GTA VI, Spotify Wrapped), computed calendar holidays (25), and holiday-season
boundaries measured on the Spotify Global daily chart for 2025-26 (9 rows) and for 2026-27 so far (5 rows, data to 2026-11-29).

Upcoming (date > 2026-12-01): 23 rows, among them Don Toliver - Nitrous (2026-12-04), Noah Kahan - Live from The Great Divide and GTA VI
Original Score (2026-12-11), Ariana Grande live album (2026-12-12), Kacey Musgraves (2027-01-15), Teddy Swims - Ugly (2027-01-22),
Grammy Awards 2027 (2027-02-07), Super Bowl LXI halftime (2027-02-14).

Known holes / caveats
- No Wikipedia page was found for: 2026 MTV Europe Music Awards, 2025 and 2026 Billboard Music Awards, Lollapalooza 2026 - not in the table.
- Spotify Wrapped is a window (Nov 29 - Dec 6), the exact day is not on the page.
- 20 rows have no `source_url` (14 chart-observed boundaries, 6 MusicBrainz-only song releases).
- `artist_death` / `news_event` rows are name-matched from year pages; 5 are flagged `artist_match_unverified` (e.g. the Andy Williams who
  died 2026-09-05 is a rock guitarist, not the Christmas-catalogue singer). Check before using.
- Upcoming releases are only what the Wikipedia lists showed on 2026-12-01; surprise drops are by definition absent. 37 announced-but-undated
  albums (Cardi B, The Killers, Post Malone, ...) are in `album_releases_wiki.csv` with `date_quality = unscheduled`.
- Film/series list is a hand-picked page list in `g14_04_wiki_fetch.py` (`EVENT_PAGES`); add pages there.
- The table says what was scheduled, not when it became known, except for `first_listed_snapshot` on album rows (184 catalyst rows have one; in `album_releases_wiki.csv` the
  median lead from first listing to release is 32 days). For point-in-time use, do not use a row before its `first_listed_snapshot` (or, without one, before its date).

Side tables: `album_releases_wiki.csv` (4,072 rows: every album on the 2025, 2026 and 2027 Wikipedia lists; 4,035 dated; upcoming dated 273,
of which Dec 2026: 33, Jan 2027: 81), `artist_albums_itunes.csv` (6,495 collections for 92 artists).

## 3. debuts.csv - one row per song in spotify_daily.csv (1,150 rows) and debuts_daily_first14.csv (7,883 rows)

Key: `key` + `first_chart_date` (first stream date in the Spotify Global daily file). One value per song-day = the track id with the most
streams (audit convention: max over track ids, never the sum). Missing song-days stay missing (never zero).

Main columns: `first_chart_date`, `first_chart_dow`, `debut_rank`, `debut_streams`, `debut_us_streams`, `debut_us_share`,
`d2_streams..d7_streams`, `d2_ratio..d7_ratio` (day k streams / debut-day streams), `n_days_present_d1_d7`, `complete_7d`, `sum_d1_d7`,
`sum7_over_d1`, `week2_over_week1`, `first_tracking_week_end_thu`, `days_in_first_tracking_week`, `first_tracking_week_streams`,
`peak_streams`, `peak_date`, `days_to_peak`, `best_rank`, `n_chart_days`, `release_date`, `release_confidence`,
`days_release_to_first_chart`, `debut_type` (new_release = charted within -2..+7 days of release; recent_release_late_entry <= 60 days;
catalog_entry; unknown_release_date; left_censored), `left_censored` (first day = file start 2025-10-01, 200 songs), `quality_flag`, `source`.
`debuts_daily_first14.csv` is the long form: `key`, `stream_date`, `day_n` (1..14), `streams`, `ratio_to_d1`, `rank`, `streams_source`, `dow`.

Coverage: 950 debuts after the file start (2025-10-02..2026-11-06); 204 have all of days 1-7; debut rank <= 10: 74 (65 complete);
rank <= 50: 199 (114 complete, all 199 have a release date). Release dates exist only for the 310-song universe, so 688 lower-ranked debuts
are `unknown_release_date`.
Friday new releases debuting in the top 50 (n=168): median d2 0.618, d3 0.520, d4 0.575, d5 0.558, d6 0.559, d7 0.519 of day 1;
median 7-day sum = 4.41 x day 1 (n=104); week 2 / week 1 = 0.676 (n=57). Top-10 Friday debuts (n=72): d2 0.603, d7 0.483, 7-day sum 4.03 x.
Catalog entries (n=58): flat to rising (median d2 1.04, d7 1.15).

Quality flags (a row can carry several): `missing_days_in_d1_d7` 742, `prev_day_chart_partial` 473 (the day before the "debut" has < 195 rows
in the file, so the true first day may be earlier), `has_derived_cells` 420, `debut_day_derived` 207, `right_censored` 4, `ok` 42.
Known holes: the file is not a complete top 200 on every day, so songs below roughly rank 50 often have gaps and a "debut" can be a re-entry;
filter on `complete_7d` and `debut_rank <= 50`. The file ends 2026-11-07; debuts after that (e.g. the GTA VI album tracks of 2026-11-20) are
not in this table - re-run after G02/G04 extend the daily panel (the script reads only `spotify_daily.csv`).

## 4. How to refresh

All scripts are in `strategy/scripts/gapfill/`, cache raw responses under `calendar/raw/{gamma,itunes,musicbrainz,wiki}/` and skip what is
cached. Run in this order with the project Python:

1. `g14_01_universe.py`, `g14_01b_universe_ext.py`, `g14_01c_universe_recent.py` - rebuild `song_universe.csv` (Gamma open events are cached per day).
2. `g14_02_releases_fetch.py both` - iTunes (3.1 s spacing) + MusicBrainz (1.2 s spacing, retries on 503); then `g14_02b_itunes_album_fallback.py`.
   MusicBrainz answers 503 "busy" often; just re-run, failures are not cached. A full cold run is about 45 minutes.
3. `g14_03_releases_build.py` (no network; applies `releases_manual_overrides.csv`). `g14_09_handcheck_wiki.py 30` and
   `g14_09_handcheck_wiki.py lowconf` rebuild the evidence tables; edit the overrides file by hand, then re-run step 3.
4. `g14_04_wiki_fetch.py` (delete `raw/wiki/` files of pages to re-pull - the album lists change daily), `g14_05_wiki_snapshots.py`,
   `g14_07_artist_albums_fetch.py` (delete `raw/itunes/artist_albums_*.json` to refresh).
5. `g14_06_debuts.py`, `g14_08_catalysts_build.py`, `g14_10_summary.py` (no network).

For new weekly events: step 1-3 picks up new contenders automatically; re-pull the two current album-list pages weekly for upcoming releases.
