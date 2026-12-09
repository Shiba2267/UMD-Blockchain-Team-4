"""Evaluate m2_dynamics on the TRAINING events with strategy/backtest/evaluate.py and write RESULTS.md.

Fixed list of comparisons (nothing else is searched):
  thresholds 0.03, 0.05, 0.08, 0.12  x  trigger_on exec / quote      (8 evaluate calls, default Rule otherwise)
  + 1 sensitivity call: derived_approx stream cells masked, threshold 0.05, exec trigger.
Each call logs one row per feed in backtest/out/comparisons_log.csv.
"""
import json
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd

import model
from backtest import data, pit, grid as grid_mod
from backtest.evaluate import evaluate, Rule, comparisons_tried, KEYS, EPS

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
THRESHOLDS = [0.03, 0.05, 0.08, 0.12]
TRIGGERS = ["exec", "quote"]


def md(df: pd.DataFrame, floatfmt: dict | None = None, default="{:.4f}") -> str:
    floatfmt = floatfmt or {}
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                cells.append("" if np.isnan(v) else floatfmt.get(c, default).format(v))
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def boot_diff(d: pd.DataFrame, col: str, n_boot=2000, seed=20261206):
    """mean of col with a week-clustered 95% CI."""
    if d.empty:
        return np.nan, np.nan, np.nan
    w = d.groupby("week_key")[col].agg(["sum", "size"])
    a, b = w["sum"].to_numpy(float), w["size"].to_numpy(float)
    est = a.sum() / b.sum()
    if len(a) < 2:
        return est, np.nan, np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    s = a[idx].sum(1) / b[idx].sum(1)
    return est, *np.percentile(s, [2.5, 97.5])


def main():
    preds = pd.read_parquet(HERE / "preds.parquet")
    g = grid_mod.load_grid()
    assert not g["is_holdout"].any()
    # ---- integrity checks ----------------------------------------------------------------------------------
    gk = g[g["tradable"]][KEYS]
    assert len(gk.merge(preds[KEYS], on=KEYS)) == len(gk) == len(preds), "preds must cover every grid row once"
    tot = preds.groupby(["event_id", "feed", "days_known"]).apply(lambda d: d["p_model"].sum() + d["p_other"].iloc[0])
    assert np.allclose(tot, 1.0, atol=1e-9), "probabilities must sum to 1 with Other"
    assert preds["p_model"].between(0, 1).all()

    # ---- the fixed list of evaluate() calls ----------------------------------------------------------------
    n_before = comparisons_tried()
    res = {}
    for trig in TRIGGERS:
        for thr in THRESHOLDS:
            r = evaluate(preds, Rule(threshold=thr, trigger_on=trig), model_name=model.MODEL_NAME, grid=g,
                         notes=f"m2_dynamics fixed list: threshold {thr}, trigger {trig}, default Rule otherwise")
            res[(trig, thr)] = r
            tag = f"{trig}_{int(round(thr * 100)):02d}"
            r["trades"].to_csv(OUT / f"trades_{tag}.csv", index=False)
            r["trade_summary"].to_csv(OUT / f"trade_summary_{tag}.csv", index=False)
    r0 = res[("exec", 0.05)]
    r0["prob_metrics"].to_csv(OUT / "prob_metrics.csv", index=False)
    r0["calibration"].to_csv(OUT / "calibration.csv", index=False)
    mask_path = HERE / "preds_mask.parquet"
    r_mask = None
    if mask_path.exists():
        pm_ = pd.read_parquet(mask_path)
        r_mask = evaluate(pm_, Rule(threshold=0.05, trigger_on="exec"), model_name=model.MODEL_NAME + "_mask_approx",
                          grid=g, notes="m2_dynamics sensitivity: derived_approx stream cells masked, threshold 0.05 exec")
        r_mask["trade_summary"].to_csv(OUT / "trade_summary_mask_exec_05.csv", index=False)
        r_mask["prob_metrics"].to_csv(OUT / "prob_metrics_mask.csv", index=False)
    n_after = comparisons_tried()

    # ---- own slices of the SAME comparison (no extra rule, no extra evaluate call) -----------------------------
    out = data.load_outcomes()[["market_id", "won"]]
    x = g.merge(preds.drop(columns=["rank", "week_key", "song_key"]), on=KEYS).merge(out, on="market_id")
    y = x["won"].astype(float)
    pm = x["p_model"].clip(EPS, 1 - EPS)
    pk = x["mid"].clip(EPS, 1 - EPS)
    x["ll_model"] = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    x["ll_mid"] = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    x["ll_diff"] = x["ll_model"] - x["ll_mid"]
    x["br_diff"] = (x["p_model"] - y) ** 2 - (x["mid"] - y) ** 2
    # realised margins from the weekly chart (truth), for the ex-post "close week" split
    wh = pit.weekly_history(pd.Timestamp("2026-11-14 12:00"))
    wh = wh[wh["rank"].astype(float) <= 3].pivot_table(index="week_end_thursday", columns="rank", values="streams",
                                                         aggfunc="max").astype(float)
    m12 = 1 - wh[2] / wh[1]
    m23 = 1 - wh[3] / wh[2]
    x["margin12"] = x["week_key"].map(m12)
    x["margin23"] = x["week_key"].map(m23)
    x["close_expost"] = np.where(x["rank"] == 1, x["margin12"] < 0.05, np.minimum(x["margin12"], x["margin23"]) < 0.05)
    x["close_exante"] = x["sim_top_p"] < 0.75
    x["seg_special"] = x["seg_release"] | x["seg_holiday"] | x["close_expost"]
    x.to_parquet(OUT / "scored_rows.parquet", index=False)
    segs = [("release week (a listed song is an in-week debut or unseen new release)", x["seg_release"]),
            ("holiday week (tracking Friday 20 Nov .. 8 Jan)", x["seg_holiday"]),
            ("close week ex post (decisive chart margin < 5%)", x["close_expost"]),
            ("close ex ante (model top probability < 0.75)", x["close_exante"]),
            ("any of release / holiday / close ex post", x["seg_special"]),
            ("none of the three (ordinary weeks)", ~x["seg_special"])]
    rows = []
    for feed in ("fast", "kworb"):
        for scope, ms in (("coherent", x["coherent"]), ("all_priced", pd.Series(True, index=x.index))):
            for name, mseg in segs:
                d = x[(x["feed"] == feed) & ms & mseg]
                if d.empty:
                    continue
                e, lo, hi = boot_diff(d, "ll_diff")
                b, blo, bhi = boot_diff(d, "br_diff")
                rows.append({"feed": feed, "rows": scope, "segment": name, "n_rows": len(d),
                             "n_events": d["event_id"].nunique(), "n_weeks": d["week_key"].nunique(),
                             "logloss_model": d["ll_model"].mean(), "logloss_mid": d["ll_mid"].mean(),
                             "ll_diff": e, "ll_diff_lo": lo, "ll_diff_hi": hi, "brier_diff": b,
                             "brier_diff_lo": blo, "brier_diff_hi": bhi})
    seg_tab = pd.DataFrame(rows)
    seg_tab.to_csv(OUT / "segment_metrics.csv", index=False)

    # favourite accuracy: model's top listed pick vs the market's top pick, per event x decision time (coherent)
    acc = []
    xc = x[x["coherent"]]
    for (feed, eid, dk), d in xc.groupby(["feed", "event_id", "days_known"]):
        im, ik = d["p_model"].idxmax(), d["mid"].idxmax()
        acc.append({"feed": feed, "event_id": eid, "days_known": dk, "week_key": d["week_key"].iloc[0],
                    "model_hit": float(d.loc[im, "won"]), "mid_hit": float(d.loc[ik, "won"]),
                    "agree": float(im == ik), "seg_release": d["seg_release"].iloc[0],
                    "seg_holiday": d["seg_holiday"].iloc[0], "close_expost": d["close_expost"].iloc[0],
                    "seg_special": d["seg_special"].iloc[0]})
    acc = pd.DataFrame(acc)
    acc["d"] = acc["model_hit"] - acc["mid_hit"]
    arows = []
    for feed in ("fast", "kworb"):
        for name, col in (("all", None), ("release week", "seg_release"), ("holiday week", "seg_holiday"),
                          ("close week ex post", "close_expost"), ("ordinary weeks", "~seg_special")):
            d = acc[acc["feed"] == feed]
            if col:
                d = d[~d[col[1:]]] if col.startswith("~") else d[d[col]]
            if d.empty:
                continue
            e, lo, hi = boot_diff(d, "d")
            arows.append({"feed": feed, "segment": name, "n_points": len(d), "n_weeks": d["week_key"].nunique(),
                          "model_top_pick_wins": d["model_hit"].mean(), "market_fav_wins": d["mid_hit"].mean(),
                          "same_pick": d["agree"].mean(), "diff": e, "diff_lo": lo, "diff_hi": hi})
    acc_tab = pd.DataFrame(arows)
    acc_tab.to_csv(OUT / "favourite_accuracy.csv", index=False)

    # stream-forecast accuracy by regime (no prices involved)
    h = pit.daily_history(pd.Timestamp("2026-11-14 12:00"), "fast")
    h = h[h["streams"].notna()]
    tt = h.groupby(["week_end_thursday", "song_key"])["streams"].agg(["sum", "size"]).reset_index()
    tt = tt[tt["size"] == 7].rename(columns={"sum": "real_total", "week_end_thursday": "week_key"})
    s = preds.merge(tt[["week_key", "song_key", "real_total"]], on=["week_key", "song_key"], how="inner")
    s["real_total"] = s["real_total"].astype(float)
    s["in80"] = (s["real_total"] >= s["total_p10"]) & (s["real_total"] <= s["total_p90"])
    s["below"] = s["real_total"] < s["total_p10"]
    s["above"] = s["real_total"] > s["total_p90"]
    s["abs_log_err"] = np.abs(np.log(s["real_total"] / s["total_p50"]))
    st_tab = s.groupby(["feed", "regime"]).agg(n_rows=("in80", "size"), n_song_weeks=("song_key", lambda v: len(set(zip(v, s.loc[v.index, "week_key"])))),
                                               cover_p10_p90=("in80", "mean"), below_p10=("below", "mean"),
                                               above_p90=("above", "mean"), median_abs_log_err=("abs_log_err", "median")).reset_index()
    st_tab.to_csv(OUT / "stream_forecast_by_regime.csv", index=False)
    st_k = s[s["feed"] == "fast"].groupby("days_known").agg(n_rows=("in80", "size"), cover_p10_p90=("in80", "mean"),
                                                             median_abs_log_err=("abs_log_err", "median")).reset_index()

    # ---- RESULTS.md ------------------------------------------------------------------------------------------
    ev = data.load_events()
    L = []
    A = L.append
    A("# m2_dynamics - song-dynamics model (H4: decay curves predict crossovers)\n")
    A(f"Generated by `run_eval.py` on {pd.Timestamp.now('UTC').strftime('%Y-%m-%d %H:%M')} UTC. Training events only "
      f"({ev['event_id'].nunique()} events: {(ev['rank'] == 1).sum()} #1, {(ev['rank'] == 2).sum()} #2; "
      f"{ev['week_key'].nunique()} tracking weeks). **The holdout was not touched**: `predict()` was never called on a "
      "holdout event and no holdout price or outcome was read.\n")
    A("## 1. What the model does\n")
    A("For each event, feed and days_known the model simulates the weekly total of every listed song and of the 25 "
      "largest other songs (20,000 joint draws), ranks them, and reads off P(#1) and P(#2). Known in-week days come "
      "from `pit.streams_known`; the rest of the week is projected by a regime-specific engine. All parameters are "
      "either fixed a priori (constants at the top of `model.py`) or estimated walk-forward from stream data of weeks "
      "that ended before the event's tracking Friday (and never after 2026-11-12, so the holdout call uses frozen pools).\n")
    A("| regime | engine | fitted on |\n|---|---|---|\n"
      "| in-week debut, re-entry spike | run-rate x empirical debut decay multipliers (same days-since-debut and horizon; Friday debuts) | earlier top-50 chart debuts in the daily panel |\n"
      "| post-debut week 2 / weeks 3-4, incumbent, catalyst (calendar/catalysts.csv artist match) | previous week's same weekdays x recent week-over-week ratio, + week-common factor + regime shift + shrinkage slope; run-rate analog when the song is trending (>25% off the chart median) or has holes | all earlier non-Christmas weeks of the daily panel |\n"
      "| holiday song (Nov-Jan) and non-holiday songs in Christmas / New Year weeks | level x (days-to-Christmas curve + weekday effect) | seasons 2023-24 and 2024-25 (holiday/), plus 2025-26 for later events |\n"
      "| listed song never charted, no print yet | debut-week total relative to last week's #1 | weekly charts 2023+ and earlier listed releases |\n"
      "| below the daily Top 200 | bounded by #200 | - |\n")
    A("\"Other\" = unlisted song wins the simulation (including a possible unseen new release at days_known 0) + a late-chart "
      "rate (Beta prior mean 1%, updated with earlier weeks) + a model-error floor (0.4% + 0.3% per unknown day, spread "
      "evenly over listed songs and Other). For both the #1 and the #2 market, listed probabilities + p_other = 1 "
      "(checked on every event x feed x days_known). Songs that Polymarket listed later in the week count as \"Other\" "
      "until they are listed.\n")
    A("Regime mix of the prediction rows (`preds.parquet`, fast feed):\n")
    rm = preds[preds["feed"] == "fast"].groupby(["regime", "engine"]).size().rename("rows").reset_index()
    A(md(rm) + "\n")

    A("## 2. Probability metrics vs the market mid (identical rows)\n")
    A("From `evaluate()`. Log loss clipped to [0.001, 0.999]; difference = model - mid, **negative = model better**; "
      "95% CI from a bootstrap over tracking weeks.\n")
    pmx = r0["prob_metrics"]
    t = pmx[pmx["slice"] == "pooled"][["feed", "rows", "segment", "n_rows", "n_events", "n_weeks", "logloss_model",
                                       "logloss_mid", "logloss_diff", "logloss_diff_lo", "logloss_diff_hi",
                                       "brier_model", "brier_mid", "brier_diff", "brier_diff_lo", "brier_diff_hi"]]
    A(md(t) + "\n")
    A("By rank and by days_known (coherent rows, all events):\n")
    t = pmx[(pmx["slice"] != "pooled") & (pmx["rows"] == "coherent")][
        ["feed", "slice", "n_rows", "n_weeks", "logloss_model", "logloss_mid", "logloss_diff", "logloss_diff_lo",
         "logloss_diff_hi", "brier_diff"]]
    A(md(t) + "\n")
    A("Calibration (coherent rows, fast feed):\n")
    cal = r0["calibration"]
    A(md(cal[cal["feed"] == "fast"][["source", "bin", "n", "n_weeks", "mean_p", "win_rate", "win_minus_p"]]) + "\n")

    A("## 3. Accuracy in the weeks the audit flags\n")
    A("Same rows, same comparison, split by week type (own slices of the scored rows, `out/segment_metrics.csv`; "
      "no extra rule was tried). Release week = at that decision time a listed song is in its debut week (or is an "
      "unseen new release); holiday week = tracking Friday between 20 Nov and 8 Jan; close week (ex post) = the "
      "decisive margin on the final weekly chart was under 5% (#1 over #2 for the #1 market; the smaller of #1/#2 and "
      "#2/#3 for the #2 market); close ex ante = the model's largest simulated probability is under 0.75.\n")
    A(md(seg_tab[seg_tab["rows"] == "coherent"].drop(columns=["rows"])) + "\n")
    A("All priced rows (incoherent books included):\n")
    A(md(seg_tab[seg_tab["rows"] == "all_priced"].drop(columns=["rows"])) + "\n")
    A("Top-pick accuracy on coherent books (one point = event x days_known; diff = model - market, week-clustered CI):\n")
    A(md(acc_tab, default="{:.3f}") + "\n")
    A("Stream-forecast accuracy by regime (no prices: realised weekly total of the listed song vs the model's "
      "p10-p90 interval and median; song-weeks with all 7 days in the panel):\n")
    A(md(st_tab, default="{:.3f}") + "\n")
    A("By days_known (fast feed, all regimes):\n")
    A(md(st_k, default="{:.3f}") + "\n")

    A("## 4. Trading simulation\n")
    A("`evaluate()` with the default `Rule` (buy Yes when p_model - price > threshold, $100 stake capped by capacity, "
      "coherent books only, one position per market, held to resolution, taker fee on fee-flagged events) for the "
      "fixed thresholds 0.03 / 0.05 / 0.08 / 0.12. `exec` trigger = edge against the tape price of the next 60 minutes "
      "(task spec; adversely selected: the market-mid baseline loses 15.2c/share on 8 trades with it), `quote` trigger "
      "= edge against the decision-time quote estimate (clean variant). P&L per share in cents, CI = 95% bootstrap "
      "over tracking weeks.\n")
    rows = []
    for trig in TRIGGERS:
        for thr in THRESHOLDS:
            ts = res[(trig, thr)]["trade_summary"]
            for feed in ("fast", "kworb"):
                for seg in ("all", "ex_top2_events", "pre_2026-04-10", "post_2026-04-10", "tape_fills_only",
                            "rank=1", "rank=2"):
                    q = ts[(ts["feed"] == feed) & (ts["segment"] == seg)]
                    if q.empty or "pnl_per_share" not in q.columns or q["n_trades"].iloc[0] == 0:
                        rows.append({"trigger": trig, "threshold": thr, "feed": feed, "segment": seg, "n_trades": 0})
                        continue
                    q = q.iloc[0]
                    rows.append({"trigger": trig, "threshold": thr, "feed": feed, "segment": seg,
                                 "n_trades": int(q["n_trades"]), "n_events": int(q["n_events"]),
                                 "n_weeks": int(q["n_weeks"]), "n_wins": int(q["n_wins"]),
                                 "n_tape_fills": int(q["n_tape_fills"]), "mean_price": q["mean_price"],
                                 "pnl_c_per_share": 100 * q["pnl_per_share"], "ci_lo_c": 100 * q["pnl_per_share_lo"],
                                 "ci_hi_c": 100 * q["pnl_per_share_hi"], "cost_usd": q["cost_usd"],
                                 "pnl_usd": q["pnl_usd"], "pnl_usd_lo": q["pnl_usd_lo"], "pnl_usd_hi": q["pnl_usd_hi"]})
    tr = pd.DataFrame(rows)
    tr.to_csv(OUT / "trade_table.csv", index=False)
    ff = {"threshold": "{:.2f}", "mean_price": "{:.3f}", "pnl_c_per_share": "{:+.1f}", "ci_lo_c": "{:+.1f}",
          "ci_hi_c": "{:+.1f}", "cost_usd": "{:.0f}", "pnl_usd": "{:+.0f}", "pnl_usd_lo": "{:+.0f}",
          "pnl_usd_hi": "{:+.0f}", "n_events": "{:.0f}", "n_weeks": "{:.0f}", "n_wins": "{:.0f}", "n_tape_fills": "{:.0f}"}
    A("### 4.1 Headline: all trades, by feed, threshold and trigger\n")
    A(md(tr[tr["segment"] == "all"].drop(columns=["segment"]), ff) + "\n")
    A("### 4.2 Robustness splits (excluding the two largest events, pre / post 2026-04-10, tape fills only, by rank)\n")
    A(md(tr[tr["segment"] != "all"], ff) + "\n")
    A("### 4.3 By days_known (exec trigger)\n")
    rows = []
    for thr in THRESHOLDS:
        ts = res[("exec", thr)]["trade_summary"]
        q = ts[ts["segment"].astype(str).str.startswith("days_known=")]
        for _, r in q.iterrows():
            rows.append({"threshold": thr, "feed": r["feed"], "days_known": r["segment"].split("=")[1],
                         "n_trades": int(r["n_trades"]), "n_weeks": int(r["n_weeks"]), "n_wins": int(r["n_wins"]),
                         "n_tape_fills": int(r["n_tape_fills"]), "mean_price": r["mean_price"],
                         "pnl_c_per_share": 100 * r["pnl_per_share"], "ci_lo_c": 100 * r["pnl_per_share_lo"],
                         "ci_hi_c": 100 * r["pnl_per_share_hi"], "cost_usd": r["cost_usd"], "pnl_usd": r["pnl_usd"]})
    A(md(pd.DataFrame(rows), ff) + "\n")
    A("### 4.4 By days_known (quote trigger)\n")
    rows = []
    for thr in THRESHOLDS:
        ts = res[("quote", thr)]["trade_summary"]
        q = ts[ts["segment"].astype(str).str.startswith("days_known=")]
        for _, r in q.iterrows():
            rows.append({"threshold": thr, "feed": r["feed"], "days_known": r["segment"].split("=")[1],
                         "n_trades": int(r["n_trades"]), "n_weeks": int(r["n_weeks"]), "n_wins": int(r["n_wins"]),
                         "n_tape_fills": int(r["n_tape_fills"]), "mean_price": r["mean_price"],
                         "pnl_c_per_share": 100 * r["pnl_per_share"], "ci_lo_c": 100 * r["pnl_per_share_lo"],
                         "ci_hi_c": 100 * r["pnl_per_share_hi"], "cost_usd": r["cost_usd"], "pnl_usd": r["pnl_usd"]})
    A(md(pd.DataFrame(rows), ff) + "\n")
    if r_mask is not None:
        A("### 4.5 Sensitivity: derived_approx stream cells masked (strict point-in-time), threshold 0.05, exec trigger\n")
        tsm = r_mask["trade_summary"]
        q = tsm[tsm["segment"] == "all"][["feed", "n_trades", "n_weeks", "n_wins", "n_tape_fills", "pnl_per_share",
                                          "pnl_per_share_lo", "pnl_per_share_hi", "cost_usd", "pnl_usd"]]
        A(md(q) + "\n")
        pq = r_mask["prob_metrics"]
        pq = pq[(pq["slice"] == "pooled") & (pq["segment"] == "all")][["feed", "rows", "n_rows", "logloss_model",
                                                                        "logloss_mid", "logloss_diff",
                                                                        "logloss_diff_lo", "logloss_diff_hi"]]
        A(md(pq) + "\n")
        pmk = pd.read_parquet(mask_path)
        dd = preds.merge(pmk[KEYS + ["p_model"]], on=KEYS, suffixes=("", "_mask"))
        A(f"Predictions that move by more than 0.01 when the cells are masked: "
          f"{int(((dd['p_model'] - dd['p_model_mask']).abs() > 0.01).sum())} of {len(dd)} rows in "
          f"{dd.loc[(dd['p_model'] - dd['p_model_mask']).abs() > 0.01, 'event_id'].nunique()} events.\n")

    A("## 5. Largest wins and losses per event\n")
    A("Threshold 0.05, exec trigger (the default Rule), both feeds; P&L summed over the positions of one event and feed.\n")
    t0 = r0["trades"]
    if len(t0):
        evn = ev.set_index("event_id")
        agg = t0.groupby(["feed", "event_id"]).agg(n_trades=("pnl_usd", "size"), n_wins=("win_side", "sum"),
                                                   cost_usd=("cost_usd", "sum"), pnl_usd=("pnl_usd", "sum"),
                                                   mean_pnl_c_per_share=("pnl_per_share", lambda v: 100 * v.mean()),
                                                   songs=("label", lambda v: "; ".join(sorted(set(str(a)[:28] for a in v)))),
                                                   days_known=("days_known", lambda v: ",".join(str(a) for a in sorted(set(v))))).reset_index()
        agg["rank"] = agg["event_id"].map(evn["rank"])
        agg["week_fri"] = agg["event_id"].map(evn["tracking_week_fri"]).dt.strftime("%Y-%m-%d")
        agg["winner"] = agg["event_id"].map(evn["winner_label"]).astype(str).str[:30]
        cols = ["feed", "event_id", "rank", "week_fri", "n_trades", "n_wins", "cost_usd", "pnl_usd",
                "mean_pnl_c_per_share", "days_known", "songs", "winner"]
        f2 = {"cost_usd": "{:.0f}", "pnl_usd": "{:+.1f}", "mean_pnl_c_per_share": "{:+.1f}", "n_wins": "{:.0f}"}
        A("10 largest wins:\n")
        A(md(agg.sort_values("pnl_usd", ascending=False).head(10)[cols], f2) + "\n")
        A("10 largest losses:\n")
        A(md(agg.sort_values("pnl_usd").head(10)[cols], f2) + "\n")
        agg.to_csv(OUT / "event_pnl_exec_05.csv", index=False)

    A("## 6. Comparisons tried\n")
    A(f"- `evaluate()` calls made by this model: {len(TRIGGERS) * len(THRESHOLDS) + (1 if r_mask is not None else 0)} "
      f"(4 thresholds x 2 triggers" + (" + 1 masked-cell sensitivity" if r_mask is not None else "") +
      f"), each logged once per feed: comparisons log went from {n_before} to {n_after} rows "
      f"(`backtest/out/comparisons_log.csv`).\n"
      "- No threshold, side, day, price band or stake other than the fixed list was tried. The slices in sections 2-3 "
      "and 4.2-4.4 are breakdowns of those same runs.\n"
      "- Model development: see section 8 (four full prediction runs; the structural fixes between them were made on "
      "stream-forecast diagnostics only, before any `evaluate()` call and before any model-vs-price number existed).\n")
    json.dump({"n_before": n_before, "n_after": n_after}, open(OUT / "comparisons.json", "w"))
    (HERE / "RESULTS_auto.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
