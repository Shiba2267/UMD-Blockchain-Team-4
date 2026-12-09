# strategy/ - Polymarket "Spotify Global #1 / #2 song" research

One-page map of this folder and the commands that re-run each stage.

**Result in one line:** no trade. On 64 resolved events (48 weeks) no model beats the market mid on the
pre-declared tests, and the one frozen candidate rule was inconclusive on the sealed holdout (3 weeks, 1 position).
Read `report/REPORT.md` first.

## Map

| Folder | What it holds | Start with |
|---|---|---|
| `report/` | **Final report**, its figures and tables, the frozen specification and the one holdout run | `report/REPORT.md`, then `FREEZE.md`, `HOLDOUT.md` |
| `report/figures/`, `report/tables/` | PNG figures and CSV tables cited by the report | built by `report/build/build_report_assets.py` |
| `report/holdout/` | Raw outputs of the five frozen holdout scoring calls | `HOLDOUT.md` section 7 |
| `audit/` | Data audit: ten analyst reports (`01`..`10`) and the cross-check (`00`) with the binding conventions (section 8) | `audit/00_data_audit_summary.md` |
| `backtest/` | Backtest harness: loaders (`data.py`), point-in-time stream view (`pit.py`), decision grid (`grid.py`), fills (`fills.py`), scoring (`evaluate.py`), suites (`report.py`, `baselines.py`), tests | `backtest/README.md` |
| `backtest/out/` | Decision grids, training scoreboards, cost table, `comparisons_log.csv` (every scoring call ever made) | `train_scoreboard_pooled.csv` |
| `models/` | `m1_projection`, `m2_dynamics`, `m3_market_blend` and two references (`baseline_mid`, `baseline_rank_rule`); each has `model.py`, `preds.parquet`, `results/`, `RESULTS.md` | `models/<model>/RESULTS.md` |
| `review/` | The three reviews (`leakage/`, `execution/`, `statistics/`), the pre-review state (`before/`) and the resolution of all 23 findings | `review/RESOLUTION.md` |
| `data_ext/` | All data: `pm/` (Polymarket events, mids, tape), `spotify/` (daily and weekly streams), `xwalk/` (market-to-song), `history/`, `holiday/`, `calendar/`, `live/` (order books, publication log), plus out-of-scope families (`billboard/`, `apple/`, `kalshi/`) | the `README.md` inside each subfolder |
| `scripts/` | Audit scripts (`c0*.py` and the numbered analyst scripts) | `scripts/c00_common.py` |
| `scripts/gapfill/` | Data pulls and builds for worklist items G01-G21 | the README of the matching `data_ext/` subfolder |
| `collectors/` | Forward-only collectors (order books, publication times, daily charts). Nothing is installed as a service | `collectors/README.md` |

## Rules that bind anyone who continues

1. Follow `audit/00_data_audit_summary.md` section 8 (universe, week key, coherent-book filter 0.90-1.10, both
   feeds, missing is not zero, "Other" is a real outcome, tape-based fills, cluster by week).
2. The holdout was scored once. Do not re-run `report/holdout_a_predict.py` or `report/holdout_b_score.py`.
3. Models read streams only through `backtest/pit.py`.
4. Every `evaluate()` call is logged in `backtest/out/comparisons_log.csv`. Do not edit that file.
5. Be polite to external hosts: kworb at 2.6 s or more between requests, Wayback at 5 s.
6. Never print or commit a token file. `data_ext/spotify/official/` was pulled with a personal charts.spotify.com
   token that is kept outside the repository.

## Commands

PowerShell, from `strategy/`. Write Python to a `.py` file and run the file; do not use `python -c` (PowerShell
strips the quotes).

```powershell
$PY = "C:\Users\Sheam\Blockchain Project\.venv-quant\Scripts\python.exe"
cd "C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy"
```

| Stage | Command | Time | Writes |
|---|---|---|---|
| 0a. Refresh Polymarket data (network) | `cd scripts\gapfill; & $PY g01_c_snapshot.py before; & $PY g01_a_pull.py; & $PY g01_b_build.py; & $PY g10_resolutions.py; & $PY g01_b_build.py; & $PY g09_a_pull_1m.py; & $PY g09_b_build_1m.py; & $PY g01_c_snapshot.py after; cd ..\..` | 5 min | `data_ext/pm/` |
| 0b. Refresh Spotify daily data (network, then local) | `cd scripts\gapfill; & $PY G02_daily_snapshot.py; & $PY g04_run_all.py; cd ..\..` | 30+ min | `data_ext/spotify/` |
| 0c. Collectors, one pass | `& $PY collectors\run_collectors.py --once` | 1 min | `data_ext/live/` |
| 1. Audit re-computation | `& $PY scripts\c01_week_mapping.py` (same for `c02_weekly_recon.py`, `c03_calibration.py`, `c04_extra_checks.py`, `c05_fees_kworb_clock.py`) | minutes | `audit/tables_00/` |
| 2. Decision grids, four timings | `& $PY -m backtest.grid all` | 1 min | `backtest/out/decision_grid*.parquet` |
| 3. Training predictions of one model | `& $PY -m backtest.run_model <model> [base\|d30\|d60\|late] [keep\|mask]` | 1.5-5 min | `models/<model>/preds_variants/`, `preds.parquet` |
| 4a. Evaluation suite of one model (logged) | `& $PY -m backtest.report <model>` | 4-7 min | `models/<model>/results/`, `RESULTS.md` |
| 4b. Rebuild a `RESULTS.md` without scoring | `& $PY -m backtest.report <model> --report-only` | seconds | `RESULTS.md` |
| 4c. Reference predictors (logged) | `& $PY -m backtest.baselines` | 25 min | `models/baseline_*/`, `backtest/out/baseline_*.csv` |
| 4d. Scoreboards | `& $PY -m backtest.scoreboard` | 5 s | `backtest/out/train_scoreboard*.csv` |
| 5. Leakage and accounting tests | `& $PY -m backtest.tests.test_leakage` | 4 min | console |
| 6. Report tables and figures | `& $PY report\build\build_report_assets.py` | 1 min | `report/tables/`, `report/figures/` |
| 7. Holdout | **Do not re-run.** Record of the commands: `report/REPORT.md` section 9 | - | - |

`<model>` is one of `m1_projection`, `m2_dynamics`, `m3_market_blend`. The full prediction set per model is
`base keep`, `base mask`, `d30 keep`, `d60 keep`, `late keep` (plus `base keep mid_only` for m3).

Stages 3 and 4 reproduce the stored numbers only while `data_ext/` is unchanged. Stages 4a and 4c append rows to
`backtest/out/comparisons_log.csv` every time they run.

## Housekeeping

- **What is in git:** all code, the report, the audit, the reviews and the built datasets (about 185 MB),
  including `data_ext/pm/prices_1m/spotify_global.parquet`, which the decision grid reads.
- **What is not in git** (`.gitignore`, about 2.1 GB): raw downloads (`data_ext/*/raw/`, `raw_kworb/`), interim
  caches, audit probe folders, run logs, the 1-minute mids of the out-of-scope families, and two files of wallet
  addresses. `GITIGNORE_PROPOSAL.txt` gives the size and the reason for each. A fresh clone can re-run stages 1 to 6
  below; stage 0 (re-pulling data) rebuilds the raw folders.
- Loose files directly under `data_ext/` (`03_*`, `04_*`, `05_*`, `event_ref.csv`, `top10_enriched.parquet`) are
  outputs of the audit scripts with the same number in `scripts/`. They stay where those scripts write them.
- `report/build/folder_sizes.py` recomputes the sizes quoted in the proposal.
