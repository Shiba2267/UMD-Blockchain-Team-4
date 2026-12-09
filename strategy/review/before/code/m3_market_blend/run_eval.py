"""Walk-forward predictions on TRAINING events, evaluation, RESULTS.md.   python run_eval.py [--dry]

--dry : no comparisons-log rows, small bootstrap, nothing written except to _dry/ (bug checks only).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model  # noqa: E402
from backtest import data, grid as grid_mod  # noqa: E402
from backtest.evaluate import evaluate, Rule, comparisons_tried  # noqa: E402

DRY = "--dry" in sys.argv
OUT = HERE / "_dry" if DRY else HERE
OUT.mkdir(exist_ok=True)
NB = 300 if DRY else 2000
THRESHOLDS = [0.03, 0.05, 0.08, 0.12]          # fixed list from the task
NAME = "m3_market_blend"


def boot(df, col, n=4000, seed=11):
    """mean of col over rows, CI resampling weeks."""
    if df.empty:
        return (np.nan, np.nan, np.nan)
    w = df.groupby("week_key")[col].agg(["sum", "size"]).to_numpy(float)
    est = w[:, 0].sum() / w[:, 1].sum()
    if len(w) < 2:
        return (est, np.nan, np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(w), size=(n, len(w)))
    s = w[idx, 0].sum(1) / w[idx, 1].sum(1)
    return (est, *np.percentile(s, [2.5, 97.5]))


def md(df, floatfmt="{:.4f}"):
    d = df.copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else floatfmt.format(v))
    lines = ["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * len(d.columns)]
    lines += ["| " + " | ".join(map(str, r)) + " |" for r in d.itertuples(index=False)]
    return "\n".join(lines)


def ci(a, lo, hi, scale=100, fmt="{:+.1f}"):
    if pd.isna(a):
        return ""
    if pd.isna(lo):
        return fmt.format(a * scale)
    return f"{fmt.format(a * scale)} ({fmt.format(lo * scale)}..{fmt.format(hi * scale)})"


def main():
    n0 = comparisons_tried()
    g = grid_mod.load_grid()
    ev = data.load_events()
    assert not ev["is_holdout"].any()
    ids = ev["event_id"].tolist()
    outc = data.load_outcomes()[["market_id", "won"]]

    preds, params = model.predict(ids, return_params=True)
    chk = preds.groupby(["event_id", "feed", "days_known"]).agg(s=("p_model", "sum"), o=("p_other", "first"))
    max_dev = float((chk["s"] + chk["o"] - 1).abs().max())
    preds.to_parquet(OUT / "preds.parquet", index=False)
    params.to_csv(OUT / "params_walkforward.csv", index=False)
    fin = model.final_params()
    fin.to_csv(OUT / "params_final_all_training.csv", index=False)
    p0 = model.predict(ids, variant="mid_only")
    p0b = model.predict(ids, variant="mid_book")
    p0.to_parquet(OUT / "preds_nested_mid_only.parquet", index=False)
    p0b.to_parquet(OUT / "preds_nested_mid_book.parquet", index=False)

    # ---- harness evaluations ---------------------------------------------------------------------
    runs = {}
    for trig in ("exec", "quote"):
        for th in THRESHOLDS:
            runs[(trig, th)] = evaluate(preds, Rule(threshold=th, trigger_on=trig), model_name=NAME, grid=g,
                                        n_boot=NB, log=not DRY,
                                        notes=f"full model, lambda {model.LAMBDA}, threshold {th}, trigger {trig}")
    r0 = evaluate(p0, Rule(), model_name=NAME + "_nested_mid_only", grid=g, n_boot=NB, log=not DRY,
                  notes="nested: b and Other constant only")
    r0b = evaluate(p0b, Rule(), model_name=NAME + "_nested_mid_book", grid=g, n_boot=NB, log=not DRY,
                   notes="nested: mid + incoherent-book slope, no stream features")
    pm_mask = model.predict(ids, approx_policy="mask")
    pm_mask.to_parquet(OUT / "preds_mask_approx.parquet", index=False)
    rmask = evaluate(pm_mask, Rule(), model_name=NAME + "_mask_approx", grid=g, n_boot=NB, log=not DRY,
                     notes="sensitivity: derived_approx stream cells masked")

    base = runs[("exec", 0.05)]
    base["prob_metrics"].to_csv(OUT / "prob_metrics.csv", index=False)
    base["calibration"].to_csv(OUT / "calibration.csv", index=False)
    ts_all, tr_all = [], []
    for (trig, th), r in runs.items():
        t = r["trade_summary"].copy(); t.insert(0, "threshold", th); t.insert(0, "trigger", trig); ts_all.append(t)
        t = r["trades"].copy(); t.insert(0, "threshold", th); t.insert(0, "trigger", trig); tr_all.append(t)
    ts_all = pd.concat(ts_all, ignore_index=True)
    tr_all = pd.concat(tr_all, ignore_index=True)
    ts_all.to_csv(OUT / "trade_summary_all_runs.csv", index=False)
    tr_all.to_csv(OUT / "trades_all_runs.csv", index=False)

    # ---- nested comparison on identical rows (model vs model) ------------------------------------
    x = g[g["tradable"] & g["mid"].notna()].merge(preds[model.KEYS + ["p_model", "z", "miss"]], on=model.KEYS)
    x = x.merge(p0[model.KEYS + ["p_model"]].rename(columns={"p_model": "p_m0"}), on=model.KEYS)
    x = x.merge(p0b[model.KEYS + ["p_model"]].rename(columns={"p_model": "p_m0b"}), on=model.KEYS)
    x = x.merge(outc, on="market_id")
    y = x["won"].astype(float)

    def ll(p):
        p = p.clip(1e-3, 1 - 1e-3)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    for c, src in (("ll_full", "p_model"), ("ll_m0", "p_m0"), ("ll_m0b", "p_m0b"), ("ll_mid", "mid")):
        x[c] = ll(x[src])
    x["d_full_m0"] = x["ll_full"] - x["ll_m0"]
    x["d_full_m0b"] = x["ll_full"] - x["ll_m0b"]
    x["d_full_mid"] = x["ll_full"] - x["ll_mid"]
    x["d_m0_mid"] = x["ll_m0"] - x["ll_mid"]
    x["d_m0b_mid"] = x["ll_m0b"] - x["ll_mid"]
    nest = []
    slices = [("coherent", lambda d: d[d["coherent"]]), ("all_priced", lambda d: d),
              ("coherent rank=1", lambda d: d[d["coherent"] & (d["rank"] == 1)]),
              ("coherent rank=2", lambda d: d[d["coherent"] & (d["rank"] == 2)]),
              ("coherent, >=20 training events", None)]
    ntr = preds[model.KEYS + ["n_train_events"]]
    x = x.merge(ntr, on=model.KEYS)
    slices[-1] = ("coherent, >=20 training events", lambda d: d[d["coherent"] & (d["n_train_events"] >= 20)])
    for feed, xf in x.groupby("feed"):
        for nm, fn in slices:
            d = fn(xf)
            row = {"feed": feed, "rows": nm, "n_rows": len(d), "n_weeks": d["week_key"].nunique(),
                   "ll_mid": d["ll_mid"].mean(), "ll_mid_only": d["ll_m0"].mean(), "ll_mid_book": d["ll_m0b"].mean(),
                   "ll_full": d["ll_full"].mean()}
            for c in ("d_m0_mid", "d_m0b_mid", "d_full_mid", "d_full_m0", "d_full_m0b"):
                row[c] = ci(*boot(d, c), scale=1, fmt="{:+.4f}")
            nest.append(row)
    nest = pd.DataFrame(nest)
    nest.to_csv(OUT / "nested_comparison.csv", index=False)

    # by days_known: full vs mid and full vs mid_only, coherent rows
    bydk = []
    for (feed, dk), d in x[x["coherent"]].groupby(["feed", "days_known"]):
        bydk.append({"feed": feed, "days_known": dk, "n_rows": len(d), "n_weeks": d["week_key"].nunique(),
                     "ll_mid": d["ll_mid"].mean(), "ll_full": d["ll_full"].mean(),
                     "full - mid (CI)": ci(*boot(d, "d_full_mid"), scale=1, fmt="{:+.4f}"),
                     "full - mid_only (CI)": ci(*boot(d, "d_full_m0"), scale=1, fmt="{:+.4f}")})
    bydk = pd.DataFrame(bydk)

    # where does the log-loss difference come from? by mid bucket, coherent rows
    x["mid_bucket"] = pd.cut(x["mid"], [-1, 0.02, 0.10, 0.90, 0.98, 2], labels=["<0.02", "0.02-0.10", "0.10-0.90", "0.90-0.98", ">0.98"])
    bkt = []
    for (feed, b), d in x[x["coherent"]].groupby(["feed", "mid_bucket"], observed=True):
        tot = len(x[x["coherent"] & (x["feed"] == feed)])
        bkt.append({"feed": feed, "mid bucket": str(b), "n_rows": len(d), "n_weeks": d["week_key"].nunique(),
                    "winners": int(d["won"].sum()), "mean mid": d["mid"].mean(), "mean p_model": d["p_model"].mean(),
                    "win rate": d["won"].mean(), "ll_mid": d["ll_mid"].mean(), "ll_full": d["ll_full"].mean(),
                    "full - mid (CI)": ci(*boot(d, "d_full_mid"), scale=1, fmt="{:+.4f}"),
                    "share of pooled diff": d["d_full_mid"].sum() / tot})
    bkt = pd.DataFrame(bkt)
    bkt.to_csv(OUT / "logloss_by_mid_bucket.csv", index=False)

    # disagreement slice: events/times where the top-z listed song is not the market favourite (coherent)
    x["zr"] = x.where(x["miss"] == 0).groupby(["event_id", "feed", "days_known"])["z"].rank(ascending=False, method="first")
    grp = x.groupby(["event_id", "feed", "days_known"])
    x["any_miss"] = grp["miss"].transform("max") > 0
    lead = x[(x["zr"] == 1) & x["coherent"] & ~x["any_miss"]].copy()
    lead["disagree"] = lead["mid_rank_in_event"] != 1
    dis_rows = []
    for (feed, rk), d in lead[lead["disagree"]].groupby(["feed", "rank"]):
        d = d.assign(e_mid=d["won"].astype(float) - d["mid"],
                     e_exec=d["won"].astype(float) - d["exec_yes_buy"] - d["fee_per_share_yes_buy"])
        dis_rows.append({"feed": feed, "rank": rk, "event-days": len(d), "events": d["event_id"].nunique(),
                         "leader won": int(d["won"].sum()), "mean mid": d["mid"].mean(),
                         "mean p_model": d["p_model"].mean(),
                         "won - mid, c (CI)": ci(*boot(d, "e_mid")),
                         "won - exec - fee, c (CI)": ci(*boot(d, "e_exec"))})
    dis = pd.DataFrame(dis_rows)

    # ---- pre-registered sub-hypotheses (rank 1, coherent books, executable price net of fee) ------
    sub = []
    for feed in ("fast", "kworb"):
        # (i) first print: listed stream leader at days_known = 1
        d = lead[(lead["feed"] == feed) & (lead["rank"] == 1) & (lead["days_known"] == 1)].copy()
        d["e_exec"] = d["won"].astype(float) - d["exec_yes_buy"] - d["fee_per_share_yes_buy"]
        d["e_quote"] = d["won"].astype(float) - d["quote_yes_buy"] - d["fee_per_share_yes_buy"]
        d["e_mid"] = d["won"].astype(float) - d["mid"]
        d["e_model"] = d["won"].astype(float) - d["p_model"]
        sub.append({"hypothesis": "(i) first print: buy listed stream leader, days_known=1", "feed": feed,
                    "n events": len(d), "won": int(d["won"].sum()), "tape fills": int((d["exec_yes_buy_source"] == "tape").sum()),
                    "mean mid": d["mid"].mean(), "mean p_model": d["p_model"].mean(),
                    "vs mid, c (CI)": ci(*boot(d, "e_mid")), "exec net of fee, c (CI)": ci(*boot(d, "e_exec")),
                    "quote net of fee, c (CI)": ci(*boot(d, "e_quote")), "won - p_model, c (CI)": ci(*boot(d, "e_model"))})
        # (ii) late-week favourite priced 0.90-0.98, days_known 5-6, first qualifying time per event
        f = x[(x["feed"] == feed) & (x["rank"] == 1) & x["coherent"] & x["days_known"].isin([5, 6])
              & (x["mid_rank_in_event"] == 1) & x["mid"].between(0.90, 0.98)].sort_values("days_known")
        f = f.groupby("event_id").head(1).copy()
        f["e_exec"] = f["won"].astype(float) - f["exec_yes_buy"] - f["fee_per_share_yes_buy"]
        f["e_quote"] = f["won"].astype(float) - f["quote_yes_buy"] - f["fee_per_share_yes_buy"]
        f["e_mid"] = f["won"].astype(float) - f["mid"]
        f["e_model"] = f["won"].astype(float) - f["p_model"]
        sub.append({"hypothesis": "(ii) late-week favourite at 0.90-0.98, days_known 5-6", "feed": feed,
                    "n events": len(f), "won": int(f["won"].sum()), "tape fills": int((f["exec_yes_buy_source"] == "tape").sum()),
                    "mean mid": f["mid"].mean(), "mean p_model": f["p_model"].mean(),
                    "vs mid, c (CI)": ci(*boot(f, "e_mid")), "exec net of fee, c (CI)": ci(*boot(f, "e_exec")),
                    "quote net of fee, c (CI)": ci(*boot(f, "e_quote")), "won - p_model, c (CI)": ci(*boot(f, "e_model"))})
    sub = pd.DataFrame(sub)
    sub.to_csv(OUT / "subhypotheses.csv", index=False)

    # ---- tables ------------------------------------------------------------------------------------
    pm = base["prob_metrics"]
    pmt = pm[pm["slice"] == "pooled"].copy()
    pmt["logloss diff (CI)"] = [ci(a, b, c, 1, "{:+.4f}") for a, b, c in zip(pmt["logloss_diff"], pmt["logloss_diff_lo"], pmt["logloss_diff_hi"])]
    pmt["brier diff (CI)"] = [ci(a, b, c, 1, "{:+.4f}") for a, b, c in zip(pmt["brier_diff"], pmt["brier_diff_lo"], pmt["brier_diff_hi"])]
    pmt = pmt[["feed", "rows", "segment", "n_rows", "n_events", "n_weeks", "logloss_model", "logloss_mid",
               "logloss diff (CI)", "brier_model", "brier_mid", "brier diff (CI)"]]
    pms = pm[(pm["slice"] != "pooled") & (pm["rows"] == "coherent")].copy()
    pms["logloss diff (CI)"] = [ci(a, b, c, 1, "{:+.4f}") for a, b, c in zip(pms["logloss_diff"], pms["logloss_diff_lo"], pms["logloss_diff_hi"])]
    pms = pms[["feed", "slice", "n_rows", "n_weeks", "logloss_model", "logloss_mid", "logloss diff (CI)"]]

    def tstab(d):
        d = d.copy()
        for c in ("n_weeks", "n_wins", "n_tape_fills", "n_events"):
            if c in d:
                d[c] = d[c].fillna(0).astype(int)
        d["P&L c/share (CI)"] = [ci(a, b, c) for a, b, c in zip(d.get("pnl_per_share", np.nan), d.get("pnl_per_share_lo", np.nan), d.get("pnl_per_share_hi", np.nan))]
        d["P&L $ (CI)"] = [ci(a, b, c, 1, "{:+.0f}") for a, b, c in zip(d.get("pnl_usd", np.nan), d.get("pnl_usd_lo", np.nan), d.get("pnl_usd_hi", np.nan))]
        d["P&L per $ (CI)"] = [ci(a, b, c, 1, "{:+.3f}") for a, b, c in zip(d.get("pnl_per_dollar", np.nan), d.get("pnl_per_dollar_lo", np.nan), d.get("pnl_per_dollar_hi", np.nan))]
        return d[["trigger", "threshold", "feed", "segment", "n_trades", "n_events", "n_weeks", "n_wins", "n_tape_fills",
                  "mean_price", "mean_p_model", "P&L c/share (CI)", "cost_usd", "P&L $ (CI)", "P&L per $ (CI)"]]
    for c in ("pnl_per_share", "pnl_per_share_lo", "pnl_per_share_hi", "pnl_usd", "pnl_usd_lo", "pnl_usd_hi",
              "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "n_weeks", "n_wins", "n_tape_fills",
              "n_events", "mean_price", "mean_p_model", "cost_usd"):
        if c not in ts_all:
            ts_all[c] = np.nan
    head = tstab(ts_all[ts_all["segment"] == "all"])
    segs = tstab(ts_all[ts_all["segment"].isin(["ex_top2_events", "pre_2026-04-10", "post_2026-04-10",
                                                 "tape_fills_only", "no_tape_fill_only", "rank=1", "rank=2",
                                                 "side=yes"]) & (ts_all["n_trades"] > 0)])
    dks = tstab(ts_all[ts_all["segment"].str.startswith("days_known") & (ts_all["n_trades"] > 0)])

    # per-event wins / losses: default rule (exec trigger, threshold 0.05) and the widest (0.03)
    evt = data.load_events()[["event_id", "event_title", "rank", "week_key"]]

    def per_event(trig, th):
        t = tr_all[(tr_all["trigger"] == trig) & (tr_all["threshold"] == th)]
        if t.empty:
            return pd.DataFrame(), pd.DataFrame()
        a = t.groupby(["feed", "event_id"]).agg(n_trades=("pnl_usd", "size"), n_wins=("win_side", "sum"),
                                               cost_usd=("cost_usd", "sum"), pnl_usd=("pnl_usd", "sum"),
                                               mean_price=("price", "mean"), mean_p_model=("p_model", "mean"),
                                               days_known=("days_known", lambda s: ",".join(map(str, sorted(set(s))))),
                                               songs=("label", lambda s: "; ".join(sorted(set(map(str, s)))[:3]))
                                               ).reset_index().merge(evt, on="event_id")
        a["week_key"] = a["week_key"].dt.strftime("%Y-%m-%d")
        a["n_wins"] = a["n_wins"].astype(int)
        cols = ["feed", "event_id", "event_title", "rank", "week_key", "n_trades", "n_wins", "days_known",
                "mean_price", "mean_p_model", "cost_usd", "pnl_usd", "songs"]
        a = a[cols]
        return (a[a["pnl_usd"] > 0].sort_values("pnl_usd", ascending=False).head(10),
                a[a["pnl_usd"] < 0].sort_values("pnl_usd").head(10))
    wins5, loss5 = per_event("exec", 0.05)
    wins3, loss3 = per_event("exec", 0.03)

    cal = base["calibration"]
    n1 = comparisons_tried()
    verdict = (HERE / "verdict.md").read_text(encoding="utf-8") if (HERE / "verdict.md").exists() else "(verdict pending)"
    tr_ev = preds.drop_duplicates(["event_id"])
    L = []
    L.append(f"# m3_market_blend - results on TRAINING events (walk-forward, out of sample)\n")
    L.append(f"Generated {pd.Timestamp.now('UTC'):%Y-%m-%d %H:%M} UTC by `run_eval.py`. Holdout events were not predicted, loaded or scored.\n")
    L.append("## Verdict\n\n" + verdict + "\n")
    L.append("## Model\n")
    L.append("Conditional logit over the songs listed at the decision time plus an explicit \"Other\" outcome, so the "
             "probabilities of one event sum to 1 (max deviation in this run: %.1e). Score = b x log(mid) + six features "
             "(incoherent-book mid slope; projected-margin z-score; week-to-date minus projected margin; missing-cell "
             "indicator; debut flag x share of week left; z-score on incoherent books), ridge penalty %.0f towards "
             "\"normalised mid with 2.5%% Other\". Definitions in `model.py`. Nothing was tuned: feature set, penalty, "
             "clip and sigma rule were fixed before the first scored run. Walk-forward: parameters at decision time t "
             "use only events resolved before t whose week ended before the target week's Friday. "
             "Features not used (budget of six): holiday flag, time to resolution other than through sigma_k, "
             "calendar files, isotonic step.\n" % (max_dev, model.LAMBDA))
    L.append(f"Rows predicted: {len(preds)} ({preds['event_id'].nunique()} events, {preds['week_key'].nunique()} weeks, "
             f"both feeds, days_known 0-6). Training events available per prediction: median "
             f"{int(preds['n_train_events'].median())}, min {int(preds['n_train_events'].min())}, max {int(preds['n_train_events'].max())} "
             "(early weeks are close to the prior).\n")
    L.append("Parameters fitted on all training events (used for holdout weeks; `params_final_all_training.csv`). "
             "Prior: L 1, is_other log(0.025) = -3.689, others 0.\n\n" + md(fin, "{:+.3f}") + "\n")
    L.append("## Comparisons tried\n")
    L.append(f"- Harness log (`backtest/out/comparisons_log.csv`) before this run: {n0} rows; after: {n1} rows "
             "(other model agents may append concurrently).\n"
             "- This model: 11 `evaluate()` calls = 22 log rows (4 thresholds x 2 triggers for the full model, 2 nested "
             "models, 1 masked-approx sensitivity), each for 2 feeds.\n"
             "- Outside the harness log: 2 pre-registered sub-hypotheses x 2 feeds = 4 tests; 1 disagreement slice x 2 feeds "
             "x 2 ranks; nested model-vs-model log-loss differences (5 row sets x 2 feeds); log-loss difference by mid bucket (5 buckets x 2 feeds).\n"
             "- No alternative feature sets, penalties or thresholds were scored. One dry run of this same script "
             "(no logging) was made to check for bugs before the logged run.\n")
    L.append("## Probability metrics vs market mid (identical rows; negative difference = model better; week-clustered 95% CI)\n")
    L.append(md(pmt) + "\n")
    L.append("By rank and days_known (coherent rows):\n\n" + md(pms) + "\n")
    L.append("## Do the stream features earn their place? Nested models, same walk-forward protocol\n")
    L.append("`mid_only` = b and Other constant; `mid_book` adds the incoherent-book slope; `full` adds the five stream "
             "features. Columns d_* are log-loss differences with week-clustered CIs (first minus second).\n\n" + md(nest) + "\n")
    L.append("By days_known, coherent rows:\n\n" + md(bydk) + "\n")
    L.append("Where the difference to the mid comes from, by mid bucket (coherent rows; `share of pooled diff` = bucket sum / all "
             "coherent rows of the feed, so the column adds up to the pooled difference):" + chr(10) * 2 + md(bkt) + chr(10))
    L.append("Masked `derived_approx` cells (coherent rows, pooled): log loss model "
             + ", ".join(f"{r.feed} {r.logloss_model:.4f} (diff vs mid {r.logloss_diff:+.4f})" for r in
                         rmask["prob_metrics"].query("rows=='coherent' and segment=='all' and slice=='pooled'").itertuples())
             + "; default-rule trades: "
             + ", ".join(f"{r.feed} {int(r.n_trades)} trades" + (f", {100*r.pnl_per_share:+.1f}c/share" if r.n_trades else "")
                         for r in rmask["trade_summary"].query("segment=='all'").itertuples()) + ".\n")
    L.append("## Calibration (coherent rows)\n\n" + md(cal) + "\n")
    L.append("## Trading simulation (Yes side, $100 stake, capacity-capped, held to resolution, fees included)\n")
    L.append("`exec` trigger = harness default (adversely selected: the mid baseline loses 15.2c/share on 8 fast trades). "
             "`quote` trigger = edge must exist on the decision-time quote estimate. CIs resample tracking weeks.\n\n" + md(head) + "\n")
    L.append("Segments (rows with trades only):\n\n" + md(segs) + "\n")
    L.append("By days_known of entry:\n\n" + md(dks) + "\n")
    L.append("## Pre-registered sub-hypotheses (#1 markets, coherent books, no listed contender with an unknown day)\n")
    L.append("Tested once each as stated, not tuned. P&L in cents per share; `exec` = tape price of the next 60 minutes or "
             "mid + estimated half spread, net of taker fee.\n\n" + md(sub) + "\n")
    L.append("Stream leader (highest projected-margin z among listed songs) is NOT the market favourite, coherent books, "
             "all days_known pooled (event-days are not independent; CI clustered by week):\n\n" + (md(dis) if len(dis) else "none") + "\n")
    L.append("## Ten largest per-event wins and losses\n")
    L.append("Default rule (exec trigger, threshold 0.05), P&L summed per event and feed.\n\nWins:\n\n" + (md(wins5, "{:.3f}") if len(wins5) else "none") + "\n")
    L.append("Losses:\n\n" + (md(loss5, "{:.3f}") if len(loss5) else "none") + "\n")
    L.append("Threshold 0.03 (exec trigger; the run with the most trades).\n\nWins:\n\n" + (md(wins3, "{:.3f}") if len(wins3) else "none") + "\n")
    L.append("Losses:\n\n" + (md(loss3, "{:.3f}") if len(loss3) else "none") + "\n")
    L.append("## Files\n\n`model.py` (predict), `run_eval.py`, `preds.parquet`, `preds_nested_*.parquet`, `preds_mask_approx.parquet`, "
             "`params_walkforward.csv`, `params_final_all_training.csv`, `prob_metrics.csv`, `calibration.csv`, "
             "`nested_comparison.csv`, `subhypotheses.csv`, `trade_summary_all_runs.csv`, `trades_all_runs.csv`.\n")
    (OUT / "RESULTS.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
