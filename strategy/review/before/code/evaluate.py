"""evaluate(preds, rule): probability metrics and a trading simulation on the decision grid.

- same rows for model and market mid (log loss, Brier, calibration);
- threshold rule with tape-based fills, taker fees, capacity cap, one position per market per event;
- week-clustered bootstrap confidence intervals (cluster = tracking week, shared by the #1 and #2 event);
- every table is produced for: all events, excluding the two largest events, pre / post 2026-04-10;
- each call appends to out/comparisons_log.csv and returns the running ``comparisons_tried`` count;
- holdout events raise ``HoldoutSealedError`` unless ``holdout_unlock="I_AM_THE_FROZEN_HOLDOUT_RUN"``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict, field

import numpy as np
import pandas as pd

from . import data, grid as grid_mod
from .data import HoldoutSealedError, holdout_unlocked

KEYS = ["event_id", "market_id", "feed", "days_known"]
LOG_PATH = data.OUT / "comparisons_log.csv"
EPS = 1e-3      # probabilities and mids are clipped to [EPS, 1-EPS] for log loss
CAL_BINS = [0.0, 0.02, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 0.95, 0.98, 1.0000001]


@dataclass
class Rule:
    """Threshold trading rule.

    Buy Yes on a row when ``p_model - exec_yes_buy > threshold``. With ``side="both"`` also buy No when
    ``(1 - p_model) - exec_no_buy > threshold`` (``side="no"``: only that). Positions are held to resolution.

    threshold            minimum model edge versus the executable price (probability points)
    trigger_on           "exec" (default): the trigger compares p_model with the tape-based executable price of
                         the 60 minutes after the decision time. This is a limit order at p_model - threshold
                         resting for one hour: it also fills when the price falls to it during the hour (adverse
                         selection; the mid baseline shows what that costs).
                         "quote": the trigger must hold on the decision-time quote estimate (mid +/- estimated
                         half spread); the fill is still taken at the tape-based price.
    net_of_fee           if True the per-share taker fee is subtracted from the edge before the comparison
    stake_usd            fixed stake; position cost = min(stake_usd, capacity)
    participation        share of the 60-minute taker flow on that side we assume we could have taken (capacity
                         = participation x traded notional in [t, t+60min])
    allow_no_tape_fill   allow rows without any taker fill in the window (price = mid +/- estimated half spread)
    no_tape_fill_cap_usd capacity of such rows = min(this, live-book 2-cent depth estimate when available)
    require_coherent     only rows whose event book is coherent (sum of listed Yes mids 0.90-1.10)
    days_known / feeds   restrict the decision grid (None = all)
    min_price/max_price  only enter at executable prices inside [min_price, max_price]
    one_position_per     "market" (default: first trigger per market per event) or "event" (first trigger in the
                         event; ties on the same decision time go to the larger edge)
    """
    threshold: float = 0.05
    trigger_on: str = "exec"
    side: str = "yes"
    stake_usd: float = 100.0
    participation: float = 1.0
    net_of_fee: bool = False
    allow_no_tape_fill: bool = True
    no_tape_fill_cap_usd: float = 25.0
    require_coherent: bool = True
    days_known: tuple | None = None
    feeds: tuple | None = None
    min_price: float = 0.0
    max_price: float = 1.0
    one_position_per: str = "market"
    name: str = ""

    def to_json(self) -> str:
        d = asdict(self)
        for k in ("days_known", "feeds"):
            if d[k] is not None:
                d[k] = list(d[k])
        return json.dumps(d, sort_keys=True)


# --------------------------------------------------------------------------------------------------
# bootstrap helpers (cluster = week_key)
# --------------------------------------------------------------------------------------------------
def _ratio_ci(df: pd.DataFrame, num: str, den: str | None, n_boot: int, rng) -> tuple:
    """Point estimate and percentile CI of sum(num)/sum(den) (den None = row count), resampling weeks."""
    if df.empty:
        return (np.nan, np.nan, np.nan)
    w = df.groupby("week_key")
    a = w[num].sum().to_numpy(float)
    b = (w[den].sum() if den else w[num].size()).to_numpy(float)
    est = a.sum() / b.sum() if b.sum() != 0 else np.nan
    W = len(a)
    if W < 2 or n_boot <= 0:
        return (est, np.nan, np.nan)
    idx = rng.integers(0, W, size=(n_boot, W))
    with np.errstate(invalid="ignore", divide="ignore"):
        s = a[idx].sum(1) / b[idx].sum(1)
    lo, hi = np.nanpercentile(s, [2.5, 97.5])
    return (est, lo, hi)


def _sum_ci(df: pd.DataFrame, col: str, n_boot: int, rng) -> tuple:
    if df.empty:
        return (0.0, np.nan, np.nan)
    a = df.groupby("week_key")[col].sum().to_numpy(float)
    W = len(a)
    if W < 2 or n_boot <= 0:
        return (a.sum(), np.nan, np.nan)
    idx = rng.integers(0, W, size=(n_boot, W))
    lo, hi = np.percentile(a[idx].sum(1), [2.5, 97.5])
    return (a.sum(), lo, hi)


def _segments(df: pd.DataFrame) -> list:
    return [("all", df),
            ("ex_top2_events", df[~df["is_top2_by_taker_usd"]]),
            ("pre_2026-04-10", df[df["fee_regime"] == "pre"]),
            ("post_2026-04-10", df[df["fee_regime"] == "post"])]


# --------------------------------------------------------------------------------------------------
# probability metrics
# --------------------------------------------------------------------------------------------------
def _prob_table(x: pd.DataFrame, n_boot: int, rng) -> pd.DataFrame:
    rows = []
    x = x.copy()
    y = x["won"].astype(float)
    pm = x["p_model"].clip(EPS, 1 - EPS)
    pk = x["mid"].clip(EPS, 1 - EPS)
    x["ll_model"] = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    x["ll_mid"] = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    x["br_model"] = (x["p_model"] - y) ** 2
    x["br_mid"] = (x["mid"] - y) ** 2
    x["ll_diff"] = x["ll_model"] - x["ll_mid"]
    x["br_diff"] = x["br_model"] - x["br_mid"]

    def add(feed, scope, seg, slice_name, d):
        if d.empty:
            return
        lld = _ratio_ci(d, "ll_diff", None, n_boot, rng)
        brd = _ratio_ci(d, "br_diff", None, n_boot, rng)
        rows.append({"feed": feed, "rows": scope, "segment": seg, "slice": slice_name, "n_rows": len(d),
                     "n_events": d["event_id"].nunique(), "n_weeks": d["week_key"].nunique(),
                     "n_winners": int(d["won"].sum()),
                     "logloss_model": d["ll_model"].mean(), "logloss_mid": d["ll_mid"].mean(),
                     "logloss_diff": lld[0], "logloss_diff_lo": lld[1], "logloss_diff_hi": lld[2],
                     "brier_model": d["br_model"].mean(), "brier_mid": d["br_mid"].mean(),
                     "brier_diff": brd[0], "brier_diff_lo": brd[1], "brier_diff_hi": brd[2]})

    for feed, xf in x.groupby("feed"):
        for scope, xs in (("coherent", xf[xf["coherent"]]), ("all_priced", xf)):
            for seg, d in _segments(xs):
                add(feed, scope, seg, "pooled", d)
            for r, d in xs.groupby("rank"):
                add(feed, scope, "all", f"rank={r}", d)
            for k, d in xs.groupby("days_known"):
                add(feed, scope, "all", f"days_known={k}", d)
    return pd.DataFrame(rows)


def _calibration(x: pd.DataFrame) -> pd.DataFrame:
    rows = []
    xs = x[x["coherent"]]
    for feed, xf in xs.groupby("feed"):
        for src, col in (("model", "p_model"), ("mid", "mid")):
            b = pd.cut(xf[col], CAL_BINS, right=False)
            g = xf.groupby(b, observed=True)
            t = g.agg(n=("won", "size"), n_weeks=("week_key", "nunique"), mean_p=(col, "mean"),
                      win_rate=("won", "mean")).reset_index().rename(columns={col: "bin"})
            t["bin"] = t["bin"].astype(str)
            t["win_minus_p"] = t["win_rate"] - t["mean_p"]
            t.insert(0, "source", src)
            t.insert(0, "feed", feed)
            rows.append(t)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


# --------------------------------------------------------------------------------------------------
# trading simulation
# --------------------------------------------------------------------------------------------------
def _simulate(x: pd.DataFrame, rule: Rule) -> pd.DataFrame:
    if rule.side not in ("yes", "no", "both"):
        raise ValueError("rule.side must be 'yes', 'no' or 'both'")
    if rule.one_position_per not in ("market", "event"):
        raise ValueError("rule.one_position_per must be 'market' or 'event'")
    x = x[x["tradable"]]
    if rule.require_coherent:
        x = x[x["coherent"]]
    if rule.days_known is not None:
        x = x[x["days_known"].isin(list(rule.days_known))]
    if rule.feeds is not None:
        x = x[x["feed"].isin(list(rule.feeds))]
    cands = []
    for side in (("yes", "no") if rule.side == "both" else (rule.side,)):
        c = x.copy()
        c["side"] = side
        if side == "yes":
            c["price"], c["src"], c["p_side"] = c["exec_yes_buy"], c["exec_yes_buy_source"], c["p_model"]
            c["quote"] = c["quote_yes_buy"]
            c["cap_tape"], c["depth_est"] = c["cap_yes_buy_usd"], c["book_depth_est_yes_buy_usd"]
            c["fee_ps"], c["win_side"] = c["fee_per_share_yes_buy"], c["won"].astype(float)
        else:
            c["price"], c["src"], c["p_side"] = c["exec_no_buy"], c["exec_no_buy_source"], 1.0 - c["p_model"]
            c["quote"] = c["quote_no_buy"]
            c["cap_tape"], c["depth_est"] = c["cap_no_buy_usd"], c["book_depth_est_no_buy_usd"]
            c["fee_ps"], c["win_side"] = c["fee_per_share_no_buy"], 1.0 - c["won"].astype(float)
        cands.append(c)
    c = pd.concat(cands, ignore_index=True)
    c = c[c["price"].notna() & c["src"].isin(["tape", "no_tape_fill"])]
    if not rule.allow_no_tape_fill:
        c = c[c["src"] == "tape"]
    fb_cap = np.minimum(rule.no_tape_fill_cap_usd, c["depth_est"].fillna(np.inf))
    c["capacity_usd"] = np.where(c["src"] == "tape", rule.participation * c["cap_tape"], fb_cap)
    if rule.trigger_on not in ("exec", "quote"):
        raise ValueError("rule.trigger_on must be 'exec' or 'quote'")
    trig = c["price"] if rule.trigger_on == "exec" else c["quote"]
    c["edge"] = c["p_side"] - trig - (c["fee_ps"] if rule.net_of_fee else 0.0)
    c = c[(c["edge"] > rule.threshold) & c["price"].between(rule.min_price, rule.max_price)
          & (c["price"] > 0) & (c["price"] < 1) & (c["capacity_usd"] > 0)]
    if c.empty:
        return c
    c = c.sort_values(["feed", "event_id", "decision_time_utc", "edge"], ascending=[True, True, True, False],
                      kind="stable")
    by = ["feed", "event_id"] + (["market_id"] if rule.one_position_per == "market" else [])
    t = c.groupby(by, sort=False).head(1).copy()
    t["cost_usd"] = np.minimum(rule.stake_usd, t["capacity_usd"])
    t["shares"] = t["cost_usd"] / t["price"]
    t["fee_usd"] = t["shares"] * t["fee_ps"]
    t["payoff_usd"] = t["shares"] * t["win_side"]
    t["pnl_usd"] = t["payoff_usd"] - t["cost_usd"] - t["fee_usd"]
    t["pnl_per_share"] = t["win_side"] - t["price"] - t["fee_ps"]
    t["pnl_per_share_vs_mid"] = np.where(t["side"] == "yes", t["won"].astype(float) - t["mid"],
                                         t["mid"] - t["won"].astype(float))
    t["capped_by_capacity"] = t["capacity_usd"] < rule.stake_usd
    keep = ["feed", "event_id", "market_id", "rank", "label", "song_key", "week_key", "fee_regime", "fee_flag",
            "is_top2_by_taker_usd", "is_holdout", "days_known", "decision_time_utc", "side", "p_model", "mid",
            "price", "src", "edge", "coherent", "capacity_usd", "capped_by_capacity", "cost_usd", "shares",
            "fee_ps", "fee_usd", "won", "win_side", "payoff_usd", "pnl_usd", "pnl_per_share",
            "pnl_per_share_vs_mid"]
    return t[keep].rename(columns={"src": "exec_source", "fee_ps": "fee_per_share"}).reset_index(drop=True)


def _trade_row(feed, seg, d: pd.DataFrame, n_boot: int, rng) -> dict:
    pps = _ratio_ci(d, "pnl_per_share", None, n_boot, rng)
    roi = _ratio_ci(d, "pnl_usd", "cost_usd", n_boot, rng)
    tot = _sum_ci(d, "pnl_usd", n_boot, rng)
    return {"feed": feed, "segment": seg, "n_trades": len(d), "n_events": d["event_id"].nunique(),
            "n_weeks": d["week_key"].nunique(), "n_wins": int(d["win_side"].sum()) if len(d) else 0,
            "n_tape_fills": int((d["exec_source"] == "tape").sum()) if len(d) else 0,
            "mean_price": d["price"].mean() if len(d) else np.nan,
            "mean_p_model": d["p_model"].mean() if len(d) else np.nan,
            "pnl_per_share": pps[0], "pnl_per_share_lo": pps[1], "pnl_per_share_hi": pps[2],
            "pnl_per_share_vs_mid": d["pnl_per_share_vs_mid"].mean() if len(d) else np.nan,
            "cost_usd": d["cost_usd"].sum(), "fee_usd": d["fee_usd"].sum(),
            "pnl_usd": tot[0], "pnl_usd_lo": tot[1], "pnl_usd_hi": tot[2],
            "pnl_per_dollar": roi[0], "pnl_per_dollar_lo": roi[1], "pnl_per_dollar_hi": roi[2]}


def _trade_summary(trades: pd.DataFrame, feeds, n_boot: int, rng) -> pd.DataFrame:
    rows = []
    for feed in feeds:
        d = trades[trades["feed"] == feed] if len(trades) else trades
        if d.empty:
            rows.append({"feed": feed, "segment": "all", "n_trades": 0})
            continue
        segs = _segments(d) + [("tape_fills_only", d[d["exec_source"] == "tape"]),
                               ("no_tape_fill_only", d[d["exec_source"] != "tape"])]
        segs += [(f"rank={r}", g) for r, g in d.groupby("rank")]
        segs += [(f"side={s}", g) for s, g in d.groupby("side")]
        segs += [(f"days_known={k}", g) for k, g in d.groupby("days_known")]
        for seg, g in segs:
            rows.append(_trade_row(feed, seg, g, n_boot, rng))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------------------
# comparisons log
# --------------------------------------------------------------------------------------------------
def comparisons_tried() -> int:
    """Number of comparisons logged so far (rows of out/comparisons_log.csv)."""
    if not LOG_PATH.exists():
        return 0
    try:
        return int(len(pd.read_csv(LOG_PATH)))
    except Exception:  # noqa: BLE001
        return 0


def _append_log(rows: list) -> int:
    data.OUT.mkdir(parents=True, exist_ok=True)
    n0 = comparisons_tried()
    for i, r in enumerate(rows):
        r["comparisons_tried"] = n0 + i + 1
    df = pd.DataFrame(rows)
    first = ["comparisons_tried"] + [c for c in df.columns if c != "comparisons_tried"]
    df[first].to_csv(LOG_PATH, mode="a", header=not LOG_PATH.exists(), index=False)
    return n0 + len(rows)


# --------------------------------------------------------------------------------------------------
# main entry point
# --------------------------------------------------------------------------------------------------
def evaluate(preds: pd.DataFrame, rule: Rule | None = None, *, model_name: str = "unnamed",
             holdout_unlock=None, grid: pd.DataFrame | None = None, n_boot: int = 2000, seed: int = 20261206,
             log: bool = True, notes: str = "") -> dict:
    """Score predictions against the decision grid.

    preds : DataFrame with columns [event_id, market_id, feed, days_known, p_model] (one row per key;
            p_model = probability that the market resolves Yes). Extra columns are ignored.
    rule  : ``Rule`` (default ``Rule()``: buy Yes when p_model - exec_yes_buy > 0.05, $100 stake).
    grid  : optional pre-loaded decision grid (default: out/decision_grid.parquet).

    Returns a dict:
      meta            row counts, comparisons_tried, rule, warnings
      prob_metrics    log loss / Brier for model and mid on the same rows (+ week-clustered CI of the difference)
      calibration     calibration table (coherent rows) for model and mid
      trades          one row per simulated position
      trade_summary   P&L per share / per dollar with week-clustered 95% CIs, per feed, for: all,
                      ex_top2_events, pre_2026-04-10, post_2026-04-10, tape_fills_only, by rank / side / days_known

    Raises HoldoutSealedError if any predicted event is in the sealed holdout and ``holdout_unlock`` is not
    "I_AM_THE_FROZEN_HOLDOUT_RUN".
    """
    rule = rule or Rule()
    miss = [c for c in KEYS + ["p_model"] if c not in preds.columns]
    if miss:
        raise ValueError(f"preds is missing columns {miss}")
    p = preds[KEYS + ["p_model"]].copy()
    p["event_id"] = p["event_id"].astype("int64")
    p["market_id"] = p["market_id"].astype("int64")
    p["days_known"] = p["days_known"].astype("int64")
    if p.duplicated(KEYS).any():
        raise ValueError("preds has duplicate (event_id, market_id, feed, days_known) rows")
    if p["p_model"].isna().any() or (p["p_model"] < 0).any() or (p["p_model"] > 1).any():
        raise ValueError("p_model must be a probability in [0, 1] with no NaN")

    # ---- the seal -------------------------------------------------------------------------------
    sealed = data.holdout_event_ids()
    unlocked = holdout_unlocked(holdout_unlock)
    pred_events = set(p["event_id"])
    n_sealed = len(pred_events & sealed)
    if n_sealed and not unlocked:
        raise HoldoutSealedError(
            f"{n_sealed} predicted event(s) are in the sealed holdout (title date after 2026-11-13). "
            "evaluate() scores them only with holdout_unlock='I_AM_THE_FROZEN_HOLDOUT_RUN'.")

    if grid is None:
        g = grid_mod.load_grid()
        if n_sealed and unlocked:
            g = pd.concat([g, grid_mod.load_grid(holdout_unlock=holdout_unlock)], ignore_index=True)
    else:
        g = grid
    if not unlocked and (g["event_id"].isin(sealed).any() or g["is_holdout"].any()):
        raise HoldoutSealedError("the grid passed to evaluate() contains holdout rows")
    known = set(data.load_events(include_holdout=True, include_unresolved=True)["event_id"])
    unknown = pred_events - known
    if unknown:
        raise ValueError(f"unknown event_id(s) in preds: {sorted(unknown)[:5]}")

    out = data.load_outcomes(holdout_unlock=holdout_unlock)[["market_id", "won", "other_won", "late_chart_flag"]]
    x = g.merge(p, on=KEYS, how="inner").merge(out, on="market_id", how="inner")
    g_scope = g[g["event_id"].isin(pred_events) & g["feed"].isin(p["feed"].unique()) & g["tradable"]]
    warnings = []
    n_unmatched = len(p) - len(g.merge(p, on=KEYS, how="inner"))
    if n_unmatched:
        warnings.append(f"{n_unmatched} pred rows have no grid row (market not listed at that decision time)")
    n_nopred = len(g_scope) - len(g_scope.merge(p, on=KEYS, how="inner"))
    if n_nopred:
        warnings.append(f"{n_nopred} tradable grid rows of the predicted events/feeds have no prediction")

    rng = np.random.default_rng(seed)
    scored = x[x["tradable"] & x["mid"].notna()]
    prob = _prob_table(scored, n_boot, rng) if len(scored) else pd.DataFrame()
    cal = _calibration(scored) if len(scored) else pd.DataFrame()
    trades = _simulate(x, rule)
    feeds = sorted(x["feed"].unique()) if rule.feeds is None else [f for f in sorted(x["feed"].unique())
                                                                    if f in rule.feeds]
    summ = _trade_summary(trades, feeds, n_boot, rng)

    n_tried = comparisons_tried()
    if log:
        rows = []
        for feed in feeds:
            s = summ[(summ["feed"] == feed) & (summ["segment"] == "all")]
            s = s.iloc[0].to_dict() if len(s) else {}
            pm = prob[(prob["feed"] == feed) & (prob["rows"] == "coherent") & (prob["segment"] == "all")
                      & (prob["slice"] == "pooled")] if len(prob) else prob
            pm = pm.iloc[0].to_dict() if len(pm) else {}
            rows.append({"logged_at_utc": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M:%S"),
                         "model_name": model_name, "feed": feed, "holdout_run": bool(n_sealed and unlocked),
                         "rule": rule.to_json(), "n_pred_rows": len(p), "n_scored_rows": int((scored["feed"] == feed).sum()),
                         "n_events": int(x.loc[x["feed"] == feed, "event_id"].nunique()),
                         "logloss_model": pm.get("logloss_model"), "logloss_mid": pm.get("logloss_mid"),
                         "logloss_diff": pm.get("logloss_diff"), "brier_diff": pm.get("brier_diff"),
                         "n_trades": s.get("n_trades", 0), "pnl_per_share": s.get("pnl_per_share"),
                         "pnl_per_share_lo": s.get("pnl_per_share_lo"), "pnl_per_share_hi": s.get("pnl_per_share_hi"),
                         "pnl_usd": s.get("pnl_usd"), "pnl_per_dollar": s.get("pnl_per_dollar"),
                         "notes": notes})
        n_tried = _append_log(rows)

    meta = {"model_name": model_name, "rule": json.loads(rule.to_json()), "holdout_run": bool(n_sealed and unlocked),
            "n_pred_rows": len(p), "n_rows_joined": len(x), "n_rows_scored": len(scored),
            "n_events": int(x["event_id"].nunique()), "n_weeks": int(x["week_key"].nunique()),
            "n_trades": len(trades), "comparisons_tried": n_tried, "n_boot": n_boot, "cluster": "week_key",
            "warnings": warnings}
    return {"meta": meta, "prob_metrics": prob, "calibration": cal, "trades": trades, "trade_summary": summ}


def format_report(res: dict, max_rows: int = 60) -> str:
    """Plain-text summary of an ``evaluate`` result."""
    m = res["meta"]
    lines = [f"model={m['model_name']}  events={m['n_events']}  weeks={m['n_weeks']}  rows_scored={m['n_rows_scored']}"
             f"  trades={m['n_trades']}  comparisons_tried={m['comparisons_tried']}", f"rule={m['rule']}"]
    for w in m["warnings"]:
        lines.append("WARNING: " + w)
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.float_format", "{:.4f}".format):
        if len(res["prob_metrics"]):
            pm = res["prob_metrics"]
            pm = pm[(pm["slice"] == "pooled")]
            lines.append(pm[["feed", "rows", "segment", "n_rows", "n_weeks", "logloss_model", "logloss_mid",
                             "logloss_diff", "logloss_diff_lo", "logloss_diff_hi", "brier_model", "brier_mid",
                             "brier_diff"]].head(max_rows).to_string(index=False))
        ts = res["trade_summary"]
        if len(ts) and "pnl_per_share" in ts.columns:
            lines.append(ts[["feed", "segment", "n_trades", "n_weeks", "n_wins", "n_tape_fills", "mean_price",
                             "pnl_per_share", "pnl_per_share_lo", "pnl_per_share_hi", "cost_usd", "pnl_usd",
                             "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi"]].head(max_rows)
                         .to_string(index=False))
        else:
            lines.append("no trades triggered")
    return "\n".join(lines)
