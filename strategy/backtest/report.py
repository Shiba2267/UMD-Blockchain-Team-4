"""Standard evaluation suite and RESULTS.md for one model (training events only).

    python -m backtest.report <model_dir> [--no-log]

Reads strategy/models/<model_dir>/preds_variants/preds_<timing>_<policy>[_<variant>].parquet (written by
``python -m backtest.run_model``), runs the fixed list of evaluate() calls below, writes csv tables to
strategy/models/<model_dir>/results/ and strategy/models/<model_dir>/RESULTS.md.

The list is the same for every model and was fixed before any harness-version-2 number existed:

    A  base timing, 4 thresholds (0.03 / 0.05 / 0.08 / 0.12) x 4 rules
           primary         quote trigger, tape fills only          <- pre-declared primary rule at threshold 0.05
           exec            resting-limit trigger, tape fills only
           quote_fallback  quote trigger, fills without a print allowed on markets with recent two-sided flow
           exec_fallback   same with the exec trigger
    B  base timing, stream cells that are not point-in-time masked: threshold 0.05 x (primary, quote_fallback)
    C  timing d30 / d60 / late (decision 30 / 60 minutes later; fast 17:00 and kworb D+2 02:00):
           threshold 0.05 x (primary, exec, quote_fallback)
    D  base timing, only fills after the first taker fill that follows the assumed release: threshold 0.05 x
           (primary, exec)
    E  model-specific nested variants found in preds_variants (e.g. m3 mid_only): primary rule
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import data, grid as grid_mod
from .evaluate import evaluate, Rule, comparisons_tried, PRIMARY_FEED_TRADING, MIN_CLUSTERS_CI, holm

THRESHOLDS = (0.03, 0.05, 0.08, 0.12)
RULES = {"primary": dict(trigger_on="quote", allow_no_tape_fill=False),
         "exec": dict(trigger_on="exec", allow_no_tape_fill=False),
         "quote_fallback": dict(trigger_on="quote", allow_no_tape_fill=True),
         "exec_fallback": dict(trigger_on="exec", allow_no_tape_fill=True)}
TIMINGS_EXTRA = ("d30", "d60", "late")
TIMING_LABEL = {"base": "fast 14:30 / kworb 20:15", "d30": "fast 15:00 / kworb 20:45",
                "d60": "fast 15:30 / kworb 21:15", "late": "fast 17:00 / kworb D+2 02:00"}
KEYS = ["event_id", "market_id", "feed", "days_known"]


def _rule(name: str, th: float, **kw) -> Rule:
    return Rule(threshold=th, **RULES[name], **kw)


# ---------------------------------------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------------------------------------
def run(model_dir: str, log: bool = True, n_boot: int = 2000) -> dict:
    mdir = data.MODELS / model_dir
    vdir = mdir / "preds_variants"
    out = mdir / "results"
    out.mkdir(exist_ok=True)
    n0 = comparisons_tried()
    ts_all, tr_all, pm_all, later_all, meta = [], [], [], [], []
    calib = None

    def call(preds, g, rule, timing, policy, rule_name, variant="", family=""):
        nonlocal calib
        nm = model_dir + ("" if policy == "keep" else "_mask_approx") + (f"_{variant}" if variant else "")
        res = evaluate(preds, rule, model_name=nm, grid=g, log=log, n_boot=n_boot,
                       notes=f"suite {family}: timing {timing}, cells {policy}, rule {rule_name}, threshold {rule.threshold}")
        tag = dict(timing=timing, policy=policy, variant=variant, rule_name=rule_name, threshold=rule.threshold,
                   family=family)
        ts_all.append(res["trade_summary"].assign(**tag))
        tr_all.append(res["trades"].assign(**tag))
        meta.append({**tag, "n_trades": res["meta"]["n_trades"], "n_intervals": res["meta"]["n_intervals"],
                     "comparisons_tried": res["meta"]["comparisons_tried"]})
        return res

    seen_pm = set()

    def keep_pm(res, timing, policy, variant=""):
        k = (timing, policy, variant)
        if k in seen_pm:
            return
        seen_pm.add(k)
        pm_all.append(res["prob_metrics"].assign(timing=timing, policy=policy, variant=variant))
        if len(res["later_mid"]):
            later_all.append(res["later_mid"].assign(timing=timing, policy=policy, variant=variant))

    # A
    g = grid_mod.load_grid(timing="base")
    p = pd.read_parquet(vdir / "preds_base_keep.parquet")
    for rn in RULES:
        for th in THRESHOLDS:
            res = call(p, g, _rule(rn, th), "base", "keep", rn, family="A")
            keep_pm(res, "base", "keep")
            if calib is None:
                calib = res["calibration"]
    # B
    if (vdir / "preds_base_mask.parquet").exists():
        pmk = pd.read_parquet(vdir / "preds_base_mask.parquet")
        for rn in ("primary", "quote_fallback"):
            res = call(pmk, g, _rule(rn, 0.05), "base", "mask", rn, family="B")
            keep_pm(res, "base", "mask")
    # C
    for tm in TIMINGS_EXTRA:
        f = vdir / f"preds_{tm}_keep.parquet"
        if not f.exists():
            continue
        gt = grid_mod.load_grid(timing=tm)
        pt = pd.read_parquet(f)
        for rn in ("primary", "exec", "quote_fallback"):
            res = call(pt, gt, _rule(rn, 0.05), tm, "keep", rn, family="C")
            keep_pm(res, tm, "keep")
    # D
    for rn in ("primary", "exec"):
        call(p, g, _rule(rn, 0.05, after_first_print_fill=True), "base", "keep", rn + "_after_first_print_fill",
             family="D")
    # E
    for f in sorted(vdir.glob("preds_base_keep_*.parquet")):
        variant = f.stem.replace("preds_base_keep_", "")
        res = call(pd.read_parquet(f), g, _rule("primary", 0.05), "base", "keep", "primary", variant=variant, family="E")
        keep_pm(res, "base", "keep", variant)

    ts = pd.concat(ts_all, ignore_index=True)
    tr = pd.concat(tr_all, ignore_index=True)
    pm = pd.concat(pm_all, ignore_index=True)
    later = pd.concat(later_all, ignore_index=True) if later_all else pd.DataFrame()
    meta = pd.DataFrame(meta)
    ts.to_csv(out / "trade_summary_all.csv", index=False)
    tr.to_csv(out / "trades_all.csv", index=False)
    pm.to_csv(out / "prob_metrics_all.csv", index=False)
    later.to_csv(out / "later_mid.csv", index=False)
    calib.to_csv(out / "calibration.csv", index=False)
    meta["log_rows_before"] = n0
    meta["log_rows_after"] = comparisons_tried()
    meta.to_csv(out / "evaluate_calls.csv", index=False)
    # optional row flags supplied by the model (boolean columns starting with "seg_")
    seg = _segment_flags(p, g)
    if len(seg):
        seg.to_csv(out / "model_segments.csv", index=False)
    write_results(model_dir)
    return {"trade_summary": ts, "prob_metrics": pm}


def _segment_flags(p: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    from .evaluate import _cluster, _ll
    cols = [c for c in p.columns if c.startswith("seg_") and p[c].dropna().isin([0, 1, True, False]).all()]
    if not cols:
        return pd.DataFrame()
    o = data.load_outcomes()[["market_id", "won"]]
    x = g[g["tradable"] & g["mid"].notna() & g["coherent"]].merge(p[KEYS + ["p_model"] + cols], on=KEYS).merge(o, on="market_id")
    y = x["won"].astype(float).to_numpy()
    x["d"] = _ll(x["p_model"], y) - _ll(x["mid"], y)
    rng = np.random.default_rng(1)
    rows = []
    for c in cols:
        for feed in ("fast", "kworb", "both"):
            d = x[x[c].astype(bool)] if feed == "both" else x[x[c].astype(bool) & (x["feed"] == feed)]
            if d.empty:
                continue
            s = _cluster(d, "d", None, 0, rng)
            rows.append({"flag": c, "feed": feed, "n_rows": len(d), "n_events": d["event_id"].nunique(),
                         "n_weeks": s["n_weeks"], "logloss_diff": s["est"], "lo": s["lo"], "hi": s["hi"], "p_value": s["p"]})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------------------
# formatting
# ---------------------------------------------------------------------------------------------------------
def _n(v, fmt="{:.0f}"):
    return "" if v is None or pd.isna(v) else fmt.format(v)


def _ci(est, lo, hi, fmt="{:+.4f}", scale=1.0, n_weeks=None):
    if pd.isna(est):
        return ""
    s = fmt.format(est * scale)
    if pd.isna(lo):
        return s + (" (no CI: <10 weeks)" if n_weeks is not None and n_weeks < MIN_CLUSTERS_CI else "")
    return f"{s} ({fmt.format(lo * scale)}..{fmt.format(hi * scale)})"


def _p(v):
    return "" if pd.isna(v) else (f"{v:.4f}" if v < 0.1 else f"{v:.2f}")


def _table(header: list, rows: list) -> list:
    L = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    L += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return L


def _trade_cells(r) -> list:
    if r is None or pd.isna(r.get("n_trades")) or r["n_trades"] == 0:
        return ["0"] + [""] * 10
    nw = r["n_weeks"]
    return [_n(r["n_trades"]), _n(nw), _n(r["n_wins"]), _n(r["n_tape_fills"]), _n(r["cost_usd"], "${:.0f}"),
            _ci(r["pnl_usd"], r["pnl_usd_lo"], r["pnl_usd_hi"], "{:+.0f}", n_weeks=nw),
            _ci(r["pnl_per_dollar"], r["pnl_per_dollar_lo"], r["pnl_per_dollar_hi"], "{:+.2f}"),
            _p(r["p_value"]), _ci(r["pnl_per_share"], r["pnl_per_share_lo"], r["pnl_per_share_hi"], "{:+.1f}c", 100.0),
            _n(r["mean_price"], "{:.2f}") + " / " + _n(r.get("share_price_lt_10c"), "{:.0%}"),
            _n(r.get("median_cost_usd"), "${:.1f}")]


_TRADE_HEAD = ["trades", "weeks", "wins", "tape fills", "stake", "P&L $ (95% CI)", "P&L per $ staked (95% CI)",
               "p (sign-flip)", "per share (95% CI)", "mean price / share of trades under 10c", "median stake"]


def _sel(ts, **kw):
    m = pd.Series(True, index=ts.index)
    for k, v in kw.items():
        m &= ts[k] == v
    d = ts[m]
    return d.iloc[0] if len(d) else None


# ---------------------------------------------------------------------------------------------------------
# RESULTS.md
# ---------------------------------------------------------------------------------------------------------
def write_results(model_dir: str) -> Path:
    mdir = data.MODELS / model_dir
    out = mdir / "results"
    ts = pd.read_csv(out / "trade_summary_all.csv")
    tr = pd.read_csv(out / "trades_all.csv")
    pm = pd.read_csv(out / "prob_metrics_all.csv")
    later = pd.read_csv(out / "later_mid.csv") if (out / "later_mid.csv").stat().st_size > 5 else pd.DataFrame()
    cal = pd.read_csv(out / "calibration.csv")
    meta = pd.read_csv(out / "evaluate_calls.csv")
    def _blank(col):
        return col.astype(object).where(col.notna(), "")
    for d in (ts, tr, pm):
        d["variant"] = _blank(d["variant"])
    if len(later):
        later["variant"] = _blank(later["variant"])
    preds = pd.read_parquet(mdir / "preds_variants" / "preds_base_keep.parquet")
    ev = data.load_events()
    n_ev, n_wk = preds["event_id"].nunique(), ev.loc[ev["event_id"].isin(preds["event_id"]), "week_key"].nunique()
    base = (ts["timing"] == "base") & (ts["policy"] == "keep") & (ts["variant"] == "")
    pmb = pm[(pm["timing"] == "base") & (pm["policy"] == "keep") & (pm["variant"] == "")]
    L = []
    L.append(f"# {model_dir} - results on the TRAINING events (harness version 2, after the review)\n")
    L.append(f"Generated {pd.Timestamp.now('UTC'):%Y-%m-%d %H:%M} UTC by `python -m backtest.report {model_dir}`. "
             f"{len(preds)} grid rows, {n_ev} events, {n_wk} tracking weeks, both feeds. Holdout events (title date after "
             "2026-11-13) were not predicted, scored or looked at. The version-1 results (before the review) are in "
             "`strategy/review/before/`; what changed and why is in `strategy/review/RESOLUTION.md`.\n")
    L.append("Reading rules for every table: intervals are week-cluster t intervals and are printed only for cells "
             f"with at least {MIN_CLUSTERS_CI} tracking weeks; p = two-sided sign-flip test over weeks; Holm = adjusted "
             "over all secondary cells of the same evaluate() call. The fast feed is an UPPER BOUND: its 14:15 UTC "
             "release time has never been observed. Dollar P&L per dollar staked leads; per-share numbers weight a $2 "
             "position like a $100 one. The per-dollar interval is a linearised ratio interval: when one week holds "
             "most of the stake it is too narrow, so read it together with the interval of total P&L and the leave-out "
             "rows of section 5.\n")

    # ---- 1. primary cells and verdict ---------------------------------------------------------------------
    pr = pmb[(pmb["feed"] == "both") & (pmb["rows"] == "coherent") & (pmb["segment"] == "all") & (pmb["slice"] == "pooled")]
    pr = pr.iloc[0] if len(pr) else None
    prt = _sel(ts[base], rule_name="primary", threshold=0.05, feed=PRIMARY_FEED_TRADING, segment="all")
    L.append("## 1. Verdict and pre-declared primary cells\n")
    v = []
    if pr is not None:
        lo, hi = pr["logloss_diff_lo"], pr["logloss_diff_hi"]
        word = ("worse than the market mid" if lo > 0 else "better than the market mid" if hi < 0
                else "not distinguishable from the market mid")
        v.append(f"**Forecast (primary):** log loss on coherent rows, both feeds pooled and clustered by week: model "
                 f"{pr['logloss_model']:.4f}, mid {pr['logloss_mid']:.4f}, difference "
                 f"{_ci(pr['logloss_diff'], lo, hi)} over {int(pr['n_weeks'])} weeks, sign-flip p {_p(pr['p_value'])}; the "
                 f"model is {word}. Leave-one-week-out range {pr['logloss_diff_loo_week_min']:+.4f}.."
                 f"{pr['logloss_diff_loo_week_max']:+.4f}; the model was better in {int(pr['n_weeks_model_better'])} of "
                 f"{int(pr['n_weeks'])} weeks.")
        ex2 = pmb[(pmb["feed"] == "both") & (pmb["rows"] == "coherent") & (pmb["slice"] == "pooled")
                  & (pmb["segment"] == "ex_2_most_influential_weeks")]
        if len(ex2):
            e = ex2.iloc[0]
            v.append(f"Without its two most influential weeks ({e['dropped']}): "
                     f"{_ci(e['logloss_diff'], e['logloss_diff_lo'], e['logloss_diff_hi'])}.")
    if prt is None or pd.isna(prt["n_trades"]) or prt["n_trades"] == 0:
        v.append("**Trading (primary: kworb feed, threshold 0.05, quote trigger, tape fills only, 25% participation, "
                 "$100 stake):** no trade.")
    else:
        nw = int(prt["n_weeks"])
        sig = (not pd.isna(prt["pnl_per_dollar_lo"])) and (prt["pnl_per_dollar_lo"] > 0 or prt["pnl_per_dollar_hi"] < 0)
        v.append(f"**Trading (primary: kworb feed, threshold 0.05, quote trigger, tape fills only, 25% participation, "
                 f"$100 stake):** {int(prt['n_trades'])} trades in {nw} weeks, {int(prt['n_wins'])} wins, "
                 f"${prt['cost_usd']:.0f} staked in total, P&L ${prt['pnl_usd']:+.0f}, per dollar staked "
                 f"{_ci(prt['pnl_per_dollar'], prt['pnl_per_dollar_lo'], prt['pnl_per_dollar_hi'], '{:+.2f}', n_weeks=nw)}, "
                 f"sign-flip p {_p(prt['p_value'])}. "
                 + ("The interval excludes zero." if sig else "This is not distinguishable from zero.")
                 + f" Median stake obtained per trade ${prt['median_cost_usd']:.1f}.")
    allb = ts[base & (ts["segment"] == "all") & (ts["n_trades"] > 0)]
    if len(allb):
        n_sig = int(((allb["pnl_per_dollar_lo"] > 0) | (allb["pnl_per_dollar_hi"] < 0)).sum())
        n_ci = int(allb["pnl_per_dollar_lo"].notna().sum())
        best = allb.sort_values("p_value").iloc[0]
        v.append(f"**All {len(allb)} pooled trading cells of the base timing** (4 thresholds x 4 rules x 2 feeds, cells "
                 f"with trades): {n_ci} have at least {MIN_CLUSTERS_CI} weeks and an interval, {n_sig} of those exclude "
                 f"zero. Smallest sign-flip p: {_p(best['p_value'])} ({best['feed']}, {best['rule_name']}, threshold "
                 f"{best['threshold']}), Holm-adjusted over these {len(allb)} cells "
                 f"{_p(holm(allb['p_value']).min())}. Total stake per configuration ${allb['cost_usd'].min():.0f} to "
                 f"${allb['cost_usd'].max():.0f} over the whole training year.")
    # fast feed = upper bound: say what its primary-rule cell is and what is left of it under each stress
    fp = _sel(ts[base], rule_name="primary", threshold=0.05, feed="fast", segment="all")
    if fp is not None and not pd.isna(fp["n_trades"]) and fp["n_trades"] > 0:
        def cell(r):
            if r is None or pd.isna(r["n_trades"]) or r["n_trades"] == 0:
                return "no trade"
            return (f"{int(r['n_trades'])} trades, ${r['pnl_usd']:+.0f} on ${r['cost_usd']:.0f}, per dollar "
                    + _ci(r['pnl_per_dollar'], r['pnl_per_dollar_lo'], r['pnl_per_dollar_hi'], '{:+.2f}', n_weeks=r['n_weeks'])
                    + f", p {_p(r['p_value'])}")
        parts = [f"**Fast feed, same rule (upper bound, not a result):** {cell(fp)}, {int(fp['n_wins'])} wins."]
        for sg, lab in (("ex_largest_market", "Without its largest market"),
                        ("ex_repricing_after_decision", "Without decisions that were followed the same day by the market's main repricing")):
            r = _sel(ts[base], rule_name="primary", threshold=0.05, feed="fast", segment=sg)
            if r is not None:
                parts.append(f"{lab}: {cell(r)}.")
        for tm in TIMINGS_EXTRA:
            r = _sel(ts, timing=tm, policy="keep", variant="", rule_name="primary", threshold=0.05, feed="fast", segment="all")
            parts.append(f"Decision at {TIMING_LABEL[tm].split(' / ')[0].replace('fast ', '')} UTC: {cell(r)}.")
        v.append(" ".join(parts))
    hmin = holm(allb["p_value"]).min() if len(allb) else np.nan
    prim_sig = (prt is not None and not pd.isna(prt.get("pnl_per_dollar_lo", np.nan))
                and (prt["pnl_per_dollar_lo"] > 0 or prt["pnl_per_dollar_hi"] < 0))
    fore_sig = pr is not None and pr["logloss_diff_hi"] < 0
    if not prim_sig and not fore_sig and not (hmin < 0.05):
        v.append("**Conclusion: no evidence of a tradable edge.** Neither pre-declared primary cell is distinguishable "
                 "from zero and no secondary trading cell survives the Holm adjustment. Positive fast-feed cells need "
                 "the unobserved 14:15 UTC release and shrink when the decision is delayed; the stake that the tape "
                 "would actually have filled is a few hundred dollars over the whole year. Sections 3-6 show how each "
                 "dollar number depends on the decision time and on single positions.")
    else:
        v.append("**Conclusion:** at least one pre-declared or Holm-adjusted cell excludes zero (see above). Read "
                 "sections 3-6 before treating it as an edge: decision-time delay, largest position, total stake.")
    L += [f"- {x}" for x in v]
    L.append("")
    notes = mdir / "NOTES.md"
    if notes.exists():
        L.append(notes.read_text(encoding="utf-8").strip() + "\n")

    # ---- 2. probability metrics -----------------------------------------------------------------------------
    L.append("## 2. Probability metrics, model vs market mid on identical rows (base timing)\n")
    L.append("Difference = model - mid; negative = model better.\n")
    rows = []
    for _, r in pmb[pmb["slice"] == "pooled"].iterrows():
        rows.append([r["feed"], r["rows"], r["segment"], int(r["n_rows"]), int(r["n_weeks"]), f"{r['logloss_model']:.4f}",
                     f"{r['logloss_mid']:.4f}", _ci(r["logloss_diff"], r["logloss_diff_lo"], r["logloss_diff_hi"], n_weeks=r["n_weeks"]),
                     _p(r["p_value"]), "primary" if r["is_primary"] else _p(r["p_holm"]),
                     f"{int(r['n_weeks_model_better'])}/{int(r['n_weeks'])}",
                     f"{r['logloss_diff_loo_week_min']:+.4f}..{r['logloss_diff_loo_week_max']:+.4f}",
                     _ci(r["brier_diff"], r["brier_diff_lo"], r["brier_diff_hi"]), r["dropped"] if isinstance(r["dropped"], str) else ""])
    L += _table(["feed", "rows", "segment", "n rows", "weeks", "log loss model", "log loss mid", "diff (95% CI)", "p",
                 "Holm p", "weeks model better", "leave-one-week-out range", "Brier diff (95% CI)", "dropped"], rows)
    L.append("\nBy market rank and by days_known (coherent rows):\n")
    rows = []
    for _, r in pmb[(pmb["slice"] != "pooled") & (pmb["rows"] == "coherent")].iterrows():
        rows.append([r["feed"], r["slice"], int(r["n_rows"]), int(r["n_weeks"]), f"{r['logloss_model']:.4f}", f"{r['logloss_mid']:.4f}",
                     _ci(r["logloss_diff"], r["logloss_diff_lo"], r["logloss_diff_hi"], n_weeks=r["n_weeks"]), _p(r["p_value"]), _p(r["p_holm"])])
    L += _table(["feed", "slice", "n rows", "weeks", "log loss model", "log loss mid", "diff (95% CI)", "p", "Holm p"], rows)

    # ---- 3. timing ----------------------------------------------------------------------------------------------
    L.append("\n## 3. Does the result depend on acting before the market reprices?\n")
    L.append("Neither publication time is observed. The same information set (same days_known) is scored at later "
             "decision times; the model is re-run on each grid. Log-loss difference on coherent rows:\n")
    rows = []
    for tm in ("base",) + TIMINGS_EXTRA:
        d = pm[(pm["timing"] == tm) & (pm["policy"] == "keep") & (pm["variant"] == "") & (pm["rows"] == "coherent")
               & (pm["segment"] == "all") & (pm["slice"] == "pooled")]
        if d.empty:
            continue
        cells = [tm, TIMING_LABEL[tm]]
        for feed in ("fast", "kworb", "both"):
            r = d[d["feed"] == feed]
            cells.append(_ci(r.iloc[0]["logloss_diff"], r.iloc[0]["logloss_diff_lo"], r.iloc[0]["logloss_diff_hi"]) if len(r) else "")
        rows.append(cells)
    L += _table(["timing", "decision time (days_known >= 1)", "fast", "kworb", "both feeds"], rows)
    d = pmb[(pmb["rows"] == "coherent") & (pmb["slice"] == "pooled")
            & pmb["segment"].isin(["repricing_after_decision", "ex_repricing_after_decision"])]
    if len(d):
        L.append("\nBase timing, split by whether the day's largest 5-minute repricing (at least 10c, 12:00-24:00 UTC) "
                 "came AFTER the decision time (hindsight split, reporting only):\n")
        rows = [[r["feed"], r["segment"], int(r["n_rows"]), int(r["n_weeks"]),
                 _ci(r["logloss_diff"], r["logloss_diff_lo"], r["logloss_diff_hi"], n_weeks=r["n_weeks"]), _p(r["p_value"])]
                for _, r in d.iterrows()]
        L += _table(["feed", "rows", "n rows", "weeks", "diff (95% CI)", "p"], rows)
    lb = later[(later["timing"] == "base") & (later["policy"] == "keep") & (later["variant"] == "")] if len(later) else later
    if len(lb):
        L.append(f"\nFast-feed prediction against the mid {lb.iloc[0]['median_hours_later']:.2f} hours later (kworb decision "
                 "time, same days_known), rows coherent at both times:\n")
        L += _table(["comparison", "n rows", "weeks", "log-loss diff (95% CI)", "p"],
                    [[r["comparison"], int(r["n_rows"]), int(r["n_weeks"]), _ci(r["logloss_diff"], r["lo"], r["hi"]), _p(r["p_value"])]
                     for _, r in lb.iterrows()])
    L.append("\nTrading at later decision times (threshold 0.05):\n")
    rows = []
    for rn in ("primary", "exec", "quote_fallback"):
        for feed in ("fast", "kworb"):
            for tm in ("base",) + TIMINGS_EXTRA:
                r = _sel(ts, timing=tm, policy="keep", variant="", rule_name=rn, threshold=0.05, feed=feed, segment="all")
                rows.append([rn, feed, tm] + _trade_cells(r))
    L += _table(["rule", "feed", "timing"] + _TRADE_HEAD, rows)
    L.append("\nOnly fills after the first taker fill that follows the assumed release (base timing, threshold 0.05):\n")
    rows = []
    for rn in ("primary", "exec"):
        for feed in ("fast", "kworb"):
            rows.append([rn, feed, "all fills"] + _trade_cells(_sel(ts[base], rule_name=rn, threshold=0.05, feed=feed, segment="all")))
            rows.append([rn, feed, "after first post-print fill"] + _trade_cells(
                _sel(ts[base], rule_name=rn + "_after_first_print_fill", threshold=0.05, feed=feed, segment="all")))
    L += _table(["rule", "feed", "fills"] + _TRADE_HEAD, rows)

    # ---- 4. trading ---------------------------------------------------------------------------------------------
    L.append("\n## 4. Trading simulation (base timing)\n")
    L.append("Buy Yes when the edge exceeds the threshold; marketable limit at p_model - threshold; the order takes 25% "
             "of each taker fill of the next 60 minutes whose price is still below the limit, in time order, up to "
             "$100; held to resolution; taker fee included; \"Other\" and late-chart resolutions are losses. `primary` / "
             "`exec` need a tape print. `*_fallback` also allow a fill at mid + half spread when the window has no print, "
             "only on markets with taker fills on both sides in the previous 24 hours and a mid of at least 0.05, capped "
             "at the touch size of the cost table.\n")
    rows = []
    for rn in RULES:
        for th in THRESHOLDS:
            for feed in ("fast", "kworb"):
                r = _sel(ts[base], rule_name=rn, threshold=th, feed=feed, segment="all")
                tag = " (primary)" if (rn == "primary" and th == 0.05 and feed == PRIMARY_FEED_TRADING) else ""
                rows.append([rn + tag, th, feed] + _trade_cells(r))
    L += _table(["rule", "threshold", "feed"] + _TRADE_HEAD, rows)

    L.append("\n## 5. How much rests on single positions, markets and weeks (threshold 0.05, base timing)\n")
    L.append("`ex_top2_events` removes the two largest events by taker volume (convention 8.10); the other rows remove "
             "what drives THIS result (largest |P&L|). Last column: range of total P&L when any one week is left out.\n")
    segs = ["all", "ex_top2_events", "ex_largest_position", "ex_largest_market", "ex_largest_week",
            "ex_2_most_influential_events", "ex_2_most_influential_weeks", "ex_week_2026-10-08", "ex_holiday_2025",
            "pre_2026-04-10", "post_2026-04-10", "tape_fills_only", "no_tape_fill_only", "repricing_after_decision",
            "ex_repricing_after_decision", "rank=1", "rank=2"]
    rows = []
    for rn in RULES:
        for feed in ("fast", "kworb"):
            for sg in segs:
                r = _sel(ts[base], rule_name=rn, threshold=0.05, feed=feed, segment=sg)
                if r is None or (sg != "all" and (pd.isna(r["n_trades"]) or r["n_trades"] == 0)):
                    continue
                loo = "" if pd.isna(r.get("pnl_usd_loo_week_min")) else f"{r['pnl_usd_loo_week_min']:+.0f}..{r['pnl_usd_loo_week_max']:+.0f}"
                rows.append([rn, feed, sg] + _trade_cells(r)[:8] + [r["dropped"] if isinstance(r.get("dropped"), str) else "", loo])
    L += _table(["rule", "feed", "segment"] + _TRADE_HEAD[:8] + ["dropped", "leave-one-week-out P&L $"], rows)
    L.append("\nBy days_known of entry (threshold 0.05; trades / wins / stake / P&L $; no intervals, every cell has few weeks):\n")
    rows = []
    for rn in RULES:
        for feed in ("fast", "kworb"):
            cells = []
            for k in range(7):
                r = _sel(ts[base], rule_name=rn, threshold=0.05, feed=feed, segment=f"days_known={k}")
                cells.append("-" if r is None or pd.isna(r["n_trades"]) or r["n_trades"] == 0 else
                             f"{int(r['n_trades'])} / {int(r['n_wins'])} / ${r['cost_usd']:.0f} / {r['pnl_usd']:+.0f}")
            rows.append([rn, feed] + cells)
    L += _table(["rule", "feed"] + [f"dk={k}" for k in range(7)], rows)

    # ---- 6. positions -------------------------------------------------------------------------------------------
    L.append("\n## 6. Largest positions (threshold 0.05, base timing)\n")
    for rn in ("primary", "exec_fallback"):
        t = tr[(tr["timing"] == "base") & (tr["policy"] == "keep") & (tr["variant"] == "") & (tr["rule_name"] == rn)
               & (tr["threshold"] == 0.05)]
        if t.empty:
            L.append(f"Rule `{rn}`: no trades.\n")
            continue
        for title, d in ((f"Rule `{rn}`: 10 largest wins", t[t["pnl_usd"] > 0].sort_values("pnl_usd", ascending=False).head(10)),
                         (f"Rule `{rn}`: 10 largest losses", t[t["pnl_usd"] < 0].sort_values("pnl_usd").head(10))):
            L.append(f"**{title}**\n")
            L += _table(["feed", "event", "week", "rank", "song", "dk", "p_model", "mid", "price paid", "source", "fills",
                         "min after decision", "stake $", "P&L $", "repricing after decision"],
                        [[r["feed"], int(r["event_id"]), str(r["week_key"])[:10], int(r["rank"]), str(r["label"])[:32],
                          int(r["days_known"]), f"{r['p_model']:.3f}", f"{r['mid']:.3f}", f"{r['price']:.3f}", r["exec_source"],
                          int(r["n_fills"]), _n(r["fill_delay_min"], "{:.0f}"), f"{r['cost_usd']:.1f}", f"{r['pnl_usd']:+.1f}",
                          "yes" if r["jump_after"] else ""] for _, r in d.iterrows()])
            L.append("")

    # ---- 7. mask ------------------------------------------------------------------------------------------------
    L.append("## 7. Stream cells that are not point-in-time masked\n")
    L.append("`approx_policy=\"mask\"` now removes: in-week `derived_approx` cells; `derived_approx` cells of earlier weeks "
             "until their interpolation window (week end + 14 days) is knowable; and replaces the one restated cell "
             "(2025-12-24 Last Christmas) by the value kworb printed.\n")
    rows = []
    for pol in ("keep", "mask"):
        d = pm[(pm["timing"] == "base") & (pm["policy"] == pol) & (pm["variant"] == "") & (pm["rows"] == "coherent")
               & (pm["segment"] == "all") & (pm["slice"] == "pooled")]
        for _, r in d.iterrows():
            t1 = _sel(ts, timing="base", policy=pol, variant="", rule_name="primary", threshold=0.05, feed=r["feed"], segment="all")
            t2 = _sel(ts, timing="base", policy=pol, variant="", rule_name="quote_fallback", threshold=0.05, feed=r["feed"], segment="all")
            f = lambda t: "" if t is None or pd.isna(t["n_trades"]) or t["n_trades"] == 0 else f"{int(t['n_trades'])} trades, ${t['pnl_usd']:+.0f} on ${t['cost_usd']:.0f}"
            rows.append([pol, r["feed"], f"{r['logloss_model']:.4f}", _ci(r["logloss_diff"], r["logloss_diff_lo"], r["logloss_diff_hi"]),
                         f(t1) if r["feed"] != "both" else "", f(t2) if r["feed"] != "both" else ""])
    L += _table(["cells", "feed", "log loss model", "diff vs mid (95% CI)", "primary rule", "quote_fallback rule"], rows)
    if len(preds) and (mdir / "preds_variants" / "preds_base_mask.parquet").exists():
        pmk = pd.read_parquet(mdir / "preds_variants" / "preds_base_mask.parquet")
        j = preds[KEYS + ["p_model"]].merge(pmk[KEYS + ["p_model"]], on=KEYS, suffixes=("", "_mask"))
        dd = (j["p_model"] - j["p_model_mask"]).abs()
        L.append(f"\nPredictions that move by more than 0.01 when masked: {int((dd > 0.01).sum())} of {len(j)} "
                 f"({j.loc[dd > 0.01, 'event_id'].nunique()} events); largest change {dd.max():.3f}.")

    # ---- 8. nested variants / model segments -------------------------------------------------------------------
    var = pm[(pm["variant"] != "") & (pm["rows"] == "coherent") & (pm["segment"] == "all") & (pm["slice"] == "pooled")]
    if len(var):
        L.append("\n## 8. Nested variants of the model (coherent rows, base timing)\n")
        rows = [["full model", r["feed"], f"{r['logloss_model']:.4f}", _ci(r["logloss_diff"], r["logloss_diff_lo"], r["logloss_diff_hi"]), _p(r["p_value"])]
                for _, r in pmb[(pmb["rows"] == "coherent") & (pmb["segment"] == "all") & (pmb["slice"] == "pooled")].iterrows()]
        rows += [[r["variant"], r["feed"], f"{r['logloss_model']:.4f}", _ci(r["logloss_diff"], r["logloss_diff_lo"], r["logloss_diff_hi"]), _p(r["p_value"])]
                 for _, r in var.iterrows()]
        L += _table(["variant", "feed", "log loss", "diff vs mid (95% CI)", "p"], rows)
    if (out / "model_segments.csv").exists():
        sg = pd.read_csv(out / "model_segments.csv")
        L.append("\n## 8b. Model-flagged regimes (coherent rows, log-loss difference vs mid)\n")
        L += _table(["flag", "feed", "n rows", "events", "weeks", "diff (95% CI)", "p"],
                    [[r["flag"], r["feed"], int(r["n_rows"]), int(r["n_events"]), int(r["n_weeks"]),
                      _ci(r["logloss_diff"], r["lo"], r["hi"], n_weeks=r["n_weeks"]), _p(r["p_value"])] for _, r in sg.iterrows()])

    # ---- 9. calibration -----------------------------------------------------------------------------------------
    L.append("\n## 9. Calibration (coherent rows, model bins)\n")
    L.append("A market appears on up to 7 decision days: `markets` is the number of distinct markets, and the test uses "
             "one observation per market (binomial p of the number of winning markets against the mean probability).\n")
    c = cal[cal["source"] == "model"]
    L += _table(["feed", "bin", "rows", "weeks", "events", "markets", "mean p", "row win rate", "winning markets", "binomial p"],
                [[r["feed"], r["bin"], int(r["n"]), int(r["n_weeks"]), int(r["n_events"]), int(r["n_markets"]), f"{r['mean_p']:.3f}",
                  f"{r['win_rate']:.3f}", f"{int(r['n_market_wins'])}/{int(r['n_markets'])}", _p(r["market_binom_p"])] for _, r in c.iterrows()])

    # ---- 10. comparisons ----------------------------------------------------------------------------------------
    L.append("\n## 10. Comparisons counted\n")
    L.append(f"- {len(meta)} `evaluate()` calls in this suite (fixed list in `backtest/report.py`): "
             + ", ".join(f"family {k}: {v}" for k, v in meta.groupby("family").size().items()) + ".")
    L.append(f"- Intervals produced by these calls: {int(meta['n_intervals'].sum())} (every one is in the csv tables; "
             "the tables above show a subset).")
    L.append(f"- Rows in `backtest/out/comparisons_log.csv`: {int(meta['log_rows_before'].iloc[0])} before this suite, "
             f"{int(meta['log_rows_after'].iloc[0])} after (two rows per call, one per feed; the first 68 rows are the "
             "version-1 runs made before the review).")
    L.append("- Primary cells were declared before the version-2 runs (`backtest/evaluate.py`, `PRIMARY_RULE`): pooled "
             "coherent log-loss difference with both feeds as one weekly cluster; P&L per dollar on the kworb feed at "
             "threshold 0.05, quote trigger, tape fills only. Everything else is secondary.")
    L.append("\n## Files\n")
    L.append("`results/prob_metrics_all.csv`, `results/trade_summary_all.csv`, `results/trades_all.csv`, "
             "`results/later_mid.csv`, `results/calibration.csv`, `results/evaluate_calls.csv`, "
             "`preds.parquet` (base timing), `preds_variants/` (other timings, masked cells, nested variants).")
    p = mdir / "RESULTS.md"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--report-only" in sys.argv:
        print(write_results(args[0]))
    else:
        run(args[0], log="--no-log" not in sys.argv)
        print("wrote", data.MODELS / args[0] / "RESULTS.md")
