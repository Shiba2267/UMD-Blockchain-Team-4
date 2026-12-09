# Scheduling the collectors (examples only - nothing below has been installed)

Three independent schedules are needed:

| task | command | cadence |
|---|---|---|
| order books | `run_collectors.py --once --only books` | every minute, all day |
| publication log | `run_collectors.py --once --only publication --window-only` | every 5 minutes; the script itself skips polls outside 12:00-22:00 UTC, so the schedule needs no time-zone or DST handling |
| daily charts | `run_collectors.py --once --only daily` | once a day at about 20:30 UTC (after the kworb refresh), plus one catch-up run |

Alternative to the first two: one long-running `run_collectors.py --loop` (books every 60 s, publication every 300 s
in the UTC window, daily charts at 20:00 UTC). The loop gives exact 60 s spacing and reuses the HTTP connection;
the scheduler route survives reboots and crashes without supervision.

## A. Windows Task Scheduler

`pythonw.exe` is used so no console window flashes every minute; all output goes to `data_ext\live\collector.log`.
Run these in a normal (non-admin) Command Prompt. Tasks run only while the user is logged on; the PC must not sleep
(`powercfg /change standby-timeout-ac 0`).

```bat
set PYW=C:\Users\Sheam\Blockchain Project\.venv-quant\Scripts\pythonw.exe
set RUN=C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\collectors\run_collectors.py

:: 1. order books, every minute
schtasks /Create /F /TN "PMMusic\books_1min" /SC MINUTE /MO 1 /TR "\"%PYW%\" \"%RUN%\" --once --only books"

:: 2. publication poll, every 5 minutes (script no-ops outside 12:00-22:00 UTC)
schtasks /Create /F /TN "PMMusic\publication_5min" /SC MINUTE /MO 5 /TR "\"%PYW%\" \"%RUN%\" --once --only publication --window-only"

:: 3. daily charts. /ST is LOCAL time: 15:30 = 20:30 UTC while the PC is on EST (UTC-5); use 16:30 during EDT.
schtasks /Create /F /TN "PMMusic\daily_charts" /SC DAILY /ST 15:30 /TR "\"%PYW%\" \"%RUN%\" --once --only daily"
::    catch-up run 3 hours later (sources already collected that UTC day are skipped)
schtasks /Create /F /TN "PMMusic\daily_charts_retry" /SC DAILY /ST 18:30 /TR "\"%PYW%\" \"%RUN%\" --once --only daily"
```

Check, run by hand, remove:

```bat
schtasks /Query /TN "PMMusic\books_1min" /V /FO LIST
schtasks /Run   /TN "PMMusic\books_1min"
schtasks /Delete /F /TN "PMMusic\books_1min"
schtasks /Delete /F /TN "PMMusic\publication_5min"
schtasks /Delete /F /TN "PMMusic\daily_charts"
schtasks /Delete /F /TN "PMMusic\daily_charts_retry"
```

Notes
- Two overlapping runs of the same task could both rewrite the day's parquet. Task Scheduler's default for a task
  that is still running is "do not start a new instance", which is what we want; do not change it.
- The daily task also runs `scripts\gapfill\G02_daily_snapshot.py` (several minutes at kworb spacing).
- On a laptop, tasks created by `schtasks` start only on AC power by default (Task Scheduler GUI, Conditions tab).
- Loop alternative as a single task that is restarted every 6 hours:
  `schtasks /Create /F /TN "PMMusic\loop" /SC HOURLY /MO 6 /TR "\"%PYW%\" \"%RUN%\" --loop --max-minutes 359"`
  (do not combine it with tasks 1-3).

## B. GitHub Actions (example workflow, not committed anywhere)

Caveats before using it:
- Cron in Actions has a 5-minute minimum and start times slip by several minutes under load, so 1-minute books need
  the `--loop --max-minutes` pattern below (a job may run up to 6 hours). Expect gaps of a few minutes between jobs.
- The runner's disk is discarded, so data and `state/` must be pushed somewhere. The example commits to a `live-data`
  branch; first-seen logic depends on `state/` being restored at job start.
- Whether Polymarket, kworb, Spotify and Billboard answer GitHub's datacenter IP ranges the same way they answer a
  home connection has NOT been tested. Run the job once with `workflow_dispatch` and read `collector.log` first.
- Public repositories get free minutes; a private repository would use about 43,000 runner-minutes a month for a
  continuous loop, far above the free allowance.
- `G02_daily_snapshot.py` (a teammate's script) has not been checked on Linux; the example passes `--no-g02`.

```yaml
# .github/workflows/collectors.yml
name: music-collectors
on:
  workflow_dispatch:
  schedule:
    - cron: "0 */6 * * *"      # restart the loop every 6 hours (00, 06, 12, 18 UTC)
concurrency:
  group: music-collectors
  cancel-in-progress: false     # never run two loops at once
permissions:
  contents: write
jobs:
  loop:
    runs-on: ubuntu-latest
    timeout-minutes: 358
    steps:
      - uses: actions/checkout@v4
        with:
          ref: live-data          # branch that holds strategy/collectors and strategy/data_ext/live
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - run: pip install pandas pyarrow requests beautifulsoup4 lxml tzdata
      - name: run collectors (books 60 s, publication 300 s in 12-22 UTC, daily at 20 UTC)
        working-directory: strategy/collectors
        run: python run_collectors.py --loop --max-minutes 345 --no-g02
      - name: save data
        if: always()
        run: |
          git config user.name  "collector-bot"
          git config user.email "collector-bot@users.noreply.github.com"
          git add strategy/data_ext/live
          git commit -m "collector data $(date -u +%Y-%m-%dT%H:%MZ)" || echo "nothing to commit"
          git push
```

A lighter variant that only keeps the 5-minute publication poll and the daily snapshot (no order books): replace the
`schedule` block and the run step with

```yaml
on:
  schedule:
    - cron: "*/5 12-21 * * *"   # publication poll, 12:00-21:55 UTC
    - cron: "30 20 * * *"       # daily charts, 20:30 UTC
# ...
      - name: publication poll
        if: github.event.schedule != '30 20 * * *'
        working-directory: strategy/collectors
        run: python run_collectors.py --once --only publication --window-only
      - name: daily charts
        if: github.event.schedule == '30 20 * * *'
        working-directory: strategy/collectors
        run: python run_collectors.py --once --only daily --no-g02
```
