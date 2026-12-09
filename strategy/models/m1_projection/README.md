# m1_projection - week-to-date projection with a simulated remainder

Probability model for the Polymarket weekly "Spotify Global #1 song" / "#2 song" markets. Results: `RESULTS.md`.

```python
import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m1_projection")
import model
preds = model.predict(event_ids)                     # training events
# holdout phase only: model.predict(event_ids, holdout_unlock="<harness unlock phrase>")
```

`predict(event_ids, holdout_unlock=None, approx_policy="keep")` returns one row per decision-grid row
(`event_id, market_id, feed, days_known, p_model` + diagnostics: `p_other, p_raw, p_other_raw, tau, p_late, cls,
basis, proj_total, known_wtd, k_eff, any_listed_hole, sim_top_song, sim_top_listed, n_pool_weeks, n_cal_events`).
For every decision the listed `p_model` values plus `p_other` sum to 1 (in the #2 market too).

| file | content |
|---|---|
| `model.py` | the model; `predict`, `predict_raw`, `fit`, `calibrate` |
| `run_predict.py [timing] [keep/mask]` | walk-forward predictions through `backtest.run_model` -> `preds_variants/`, `preds.parquet` (about 4 minutes per run) |
| `run_eval.py` | fixed evaluation suite of `backtest/report.py` (logged) -> `results/*.csv`, `RESULTS.md`; `--report-only` rebuilds the report |
| `raw_train[_<timing>][_mask].parquet` | uncalibrated training predictions per timing scenario and cell policy; the calibration step of `predict` reads them |
| `preds.parquet` | training predictions in the harness format |
| `NOTES.md` | model notes inserted into `RESULTS.md`; `v1_archive/` holds the pre-review scripts and outputs |

## Method

For a decision (event, feed, days_known = k) at time t, tracking week Friday F:

1. **Data.** In-week streams: `pit.streams_known(event, t, feed)`. History before F: `pit.daily_history(t0, feed,
   event=...)`. Weekly history (new-entry prior only): `pit.weekly_history`. Holiday seasons 2023 and 2024:
   `pit.holiday_history`. No stream file is read directly.
2. **Day factors.** Share of the weekly total per weekday, median over the 50 largest established non-holiday
   songs of each of the 6 most recent normal weeks before F.
3. **Level and projection.** level = weighted mean over known in-week days of streams / day factor (weights 1..k);
   at k = 0 the mean over last week's seven days. Projected remainder P = level x sum of the factors of the unknown
   days. Curated holiday songs (`holiday/holiday_track_ids.csv`) in weeks whose Friday is 40 days before to 7 days
   after 25 December use a calendar profile instead of the weekday factor: cumulated median daily growth by days
   to 25 December over earlier complete seasons (2023, 2024; 2025 is added for weeks after 2026-01-10).
4. **Classes.** established; recent (first charted 2-21 days before F); debut (first charted in the week or the
   day before); holiday.
5. **Residuals.** For every past complete week of the panel the same projection is run at every k as it would
   have been run then; error e = log(actual remainder / P) for the 20 largest non-holiday and 15 largest holiday
   songs. Week-common shock = median e of established songs (holiday songs: their own median); idiosyncratic part
   = e - common; class median m. Holiday pools also contain leave-one-season-out errors of seasons 2023 / 2024.
   Simulated weekly total = known + P x exp(m + common draw + idiosyncratic draw), 20,000 draws, common shock
   shared by all non-holiday songs of a draw (holiday songs share a separate one).
   Wider where the task asks for it: debuts and holiday songs have their own pools (debut log-error sd about 0.29
   at k = 1 against 0.09 for established songs); non-holiday songs in weeks touching 18 Dec - 1 Jan use residuals
   x 1.5 and common shocks x 2 until 40 such residuals exist; a class pool under 30 rows falls back to the
   established residuals x 2.
6. **k = 0.** Last week's seven days and persistence (class medians carry the average decay of last week's
   debuts). A listed song that never charted draws its weekly total as (previous week's #1) x (ratio drawn from
   the history of top-20 chart debuts). 1% is reserved for an unlisted song that has not charted yet.
7. **Missing is not zero.** A day known to be below the daily Top 200 counts 0.85 x that day's cutoff (the
   upper bound in the panel, else the lowest printed value of a full chart). An unknown day of a song is imputed
   as level x factor and flagged (`any_listed_hole`).
8. **Outcome probabilities.** P(#1) / P(#2) = share of draws in which the song is first / second among the
   listed songs and the 25 largest other chart songs. Unlisted mass goes to "Other". Late-chart "Other":
   (late weeks so far + 0.5) / (resolved weeks so far + 25), applied to both ranks.
9. **Calibration.** p^tau renormalised over (listed, Other), floor 1e-4. tau is picked from
   {0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.15, 1.3} by multiclass log loss on raw predictions of training events that
   resolved before t and belong to another week (per feed); 0.8 until 10 such events exist.

## Walk-forward and holdout

- Residual pools for a week use only weeks that ended before its Friday. tau and the late-chart rate use only
  events resolved before the decision time. All constants above were fixed before the first evaluation.
- Holdout: `predict` on a sealed event needs the unlock phrase for the event's own features. The fitting history
  is read without the phrase, so the harness removes sealed weeks: pools, tau and the late-chart rate come from
  training weeks only. Day factors and the level are features and use the weeks just before the event.
- `predict` was not run on holdout events. That code path (two histories, grid concatenation) is untested.

## Known limits

- The holiday calendar profile is aligned on the date, not the weekday, and rests on two earlier seasons (2023
  sparse). Holiday songs have a strong weekend pattern, so the profile is off by a weekday shift between seasons;
  the leave-one-season-out errors (median up to -0.36 log points at some k) are in the pools, which makes holiday
  weeks wide rather than wrong, but not sharp.
- Non-holiday songs get no Christmas-day adjustment, only wider residuals.
- A re-entering catalogue song is classed as a debut when it first appears in the panel (which starts 2025-09-19).
- A leader that Polymarket has not listed yet is counted as "Other" (event 637598: Billie Jean and Beauty and a
  Beat were listed on day 4; before that the model gives "Other" 55-90%).
- Restatements of daily values are not modelled; the Christmas 2025 kworb overstatement of Last Christmas is in
  the kworb feed as published.
- No release calendar, no intraday nowcast, no price information.
- At k = 0 the level is the plain mean of last week's seven days. A song that surged at the end of last week is
  under-projected (End of Beginning, week of 2026-01-02, got 0 at k = 0 and 0.76 at k = 1). Seen after the run and
  left unchanged, so that no constant is tuned on outcomes.
- Harness: no bug found. `pit.daily_history(event=...)` raises on a sealed event without the phrase, so the
  fitting history of a holdout event is read without `event` and cut at the tracking Friday in `model.py`.
