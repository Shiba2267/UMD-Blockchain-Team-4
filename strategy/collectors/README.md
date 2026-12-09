# Forward-only collectors (worklist G05, G06, G18)

Three collectors for data that cannot be backfilled. Nothing here is installed or scheduled: you start it, it runs
in the foreground, it stops. Scheduling recipes are in `SCHEDULING.md`. Output and schema: `../data_ext/live/README.md`.

```
PY="C:\Users\Sheam\Blockchain Project\.venv-quant\Scripts\python.exe"
%PY% run_collectors.py --once                               # everything once
%PY% run_collectors.py --once --only books                  # one order-book snapshot (about 3 s)
%PY% run_collectors.py --once --only publication            # one publication poll (about 25 s, kworb spacing)
%PY% run_collectors.py --once --only publication --window-only   # same, but no-op outside 12:00-22:00 UTC
%PY% run_collectors.py --once --only daily                  # daily chart snapshots not yet taken today (UTC)
%PY% run_collectors.py --loop                               # foreground loop, Ctrl+C to stop
%PY% run_collectors.py --loop --max-minutes 350             # loop that ends by itself
```

| file | task | cadence in `--loop` | output |
|---|---|---|---|
| `books.py` | G06 order books: Gamma discovery of open weekly song events (tag 100 + series slugs, cached 15 min), `POST clob/books` and `POST clob/midpoints` for every Yes token, 50 per call | every 60 s (`--books-interval`) | `data_ext/live/books/<UTC date>.parquet` |
| `publication.py` | G05 publication-time log: 4 kworb Spotify chart pages (HEAD, GET only when `Last-Modified` changed), Spotify public charts endpoint, 4 Spotify chart-playlist embed pages (`last_updated` stamp), Billboard Hot 100 page | every 300 s inside 12:00-22:00 UTC (`--pub-interval`, `--pub-hours`) | `data_ext/live/publication_log.csv`, `publication_first_seen.csv` |
| `daily_charts.py` | G18 daily snapshots of 19 chart sources, then `scripts/gapfill/G02_daily_snapshot.py` if it exists | once per UTC day at or after 20:00 UTC (`--daily-hour`); failed sources retried every 30 min | `data_ext/live/charts/<source>/<UTC date>.parquet` |
| `common.py` | paths, logging, polite HTTP (per-host spacing, back-off on 429/5xx), atomic parquet/CSV append | | `data_ext/live/collector.log`, `state/`, `raw/` |
| `run_collectors.py` | entry point | | |

Behaviour worth knowing:

- **Failure isolation.** Each task and each source is wrapped separately; an error is written to `collector.log`
  (and to the `error` column of the publication log) and the rest continues. `--once` exits 1 if anything failed.
- **Politeness.** User-Agent `Mozilla/5.0 research-script`, no cookies, keys or personal data. kworb at >= 2.6 s
  between requests, Billboard 2 s, Spotify embed / Shazam / Genius 1 s. A publication round is 4 kworb HEADs
  (plus GETs only when a page changed), 1 Spotify API call, 4 embed pages and at most 1 Billboard page. The
  Billboard page is about 3 MB and has no `Last-Modified`, so it is polled every 5 min on Mondays and Tuesdays (UTC)
  and hourly otherwise. Retries: exponential back-off (2 s, 4 s, 8 s; `Retry-After` honoured), then the source is
  reported as failed for that round.
- **Idempotence.** Daily sources are skipped when already collected today (`state/daily_state.json`); `--force`
  re-fetches and appends a second snapshot with its own `fetched_at_utc`. Raw bodies are never overwritten.
- **Raw cache.** `raw/charts/<source>/<fetch time>.<ext>.gz` for every daily fetch; `raw/kworb_spotify/`,
  `raw/spotify_embed/`, `raw/spotify_public/`, `raw/billboard/` one copy per new version seen by the publication
  poll; `raw/books/` one full-depth JSON per UTC hour (the parquet keeps the top 5 levels of every snapshot).
- **Clock.** All timestamps are UTC from the local machine clock; keep Windows time sync on.
- The loop keeps book snapshots on the main thread and everything slow on a worker thread, so a slow chart host
  cannot delay a book snapshot.

Tested once on 2026-12-01 (`--once`, plus a 2.2-minute bounded `--loop` to check the loop path). Not daemonized.
`scripts/gapfill/G06_book_summary.py [date] [--ts first|last]` prints the spread/depth summary of a snapshot.
