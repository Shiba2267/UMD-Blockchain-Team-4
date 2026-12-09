"""evaluate(preds, rule): probability metrics and a trading simulation on the decision grid (harness version 2).

- same rows for model and market mid (log loss, Brier, calibration); per feed and for both feeds pooled as one
  weekly cluster;
- threshold rule; fills walk the taker tape after the decision time at each taker's own price while the price is
  inside the limit p_model - threshold (backtest/fills.py); taker fees; one position per market per event;
- intervals: week-cluster t interval of the ratio estimator, only with at least MIN_CLUSTERS_CI weeks (the
  percentile bootstrap is kept in *_boot_* columns); sign-flip p-values; Holm adjustment over every cell of the
  call except the pre-declared primary cells;
- leave-out rows by INFLUENCE (largest position / market / week / two events / two weeks) next to the
  volume-based "two largest events" row, and a leave-one-week-out range;
- reporting splits that need hindsight (repricing after the decision time, later mid) come from separate tables
  and are never grid columns;
- each call appends to out/comparisons_log.csv (one row per feed, with the number of intervals produced);
- holdout events raise ``HoldoutSealedError`` unless ``holdout_unlock="I_AM_THE_FROZEN_HOLDOUT_RUN"``.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd
from scipy import stats

from . import data, grid as grid_mod, fills as fills_mod
from .data import HoldoutSealedError, holdout_unlocked

HARNESS_VERSION = "v2"
KEYS = ["event_id", "market_id", "feed", "days_known"]
LOG_PATH = data.OUT / "comparisons_log.csv"
EPS = 1e-3      # probabilities and mids are clipped to [EPS, 1-EPS] for log loss
CAL_BINS = [0.0, 0.02, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 0.95, 0.98, 1.0000001]
MIN_CLUSTERS_CI = 10                       # no interval is printed for a cell with fewer tracking weeks
JUMP_MIN = 0.10                            # "large repricing" = a 5-minute mid move of at least 10c
HOLIDAY_WEEKS = (pd.Timestamp("2025-12-04"), pd.Timestamp("2026-01-01"))   # week_key range, 2025 holiday season
# Reporting split requested by the review: the week ending 2026-10-08 (#2 event 1121443) carried most of the
# dollar P&L and of the m1/m2 log-loss difference in harness version 1.
REPORT_EX_WEEKS = (pd.Timestamp("2026-10-08"),)


@dataclass
class Rule:
    """Threshold trading rule.

    Buy Yes on a row when the model edge exceeds ``threshold``; with ``side="both"`` also buy No (``"no"``: only
    that). Positions are held to resolution. The order is a marketable limit at ``p_side - threshold``.

    threshold            minimum model edge (probability points) versus the price paid
    trigger_on           "quote" (default): the edge must exist on the decision-time quote estimate (mid + half
                         spread; knowable at t); the order then takes the taker-tape fills of the next 60 minutes
                         whose price is still below the limit.
                         "exec": no check at t; a limit order at p_side - threshold rests for 60 minutes and takes
                         every tape fill below the limit. It also fills when the price FALLS to the limit during
                         the hour (adverse selection).
    net_of_fee           if True the per-share taker fee is subtracted from the edge before the comparison
    stake_usd            fixed stake; position cost = what the fills give, at most stake_usd
    participation        share of each eligible taker fill we assume we could have taken instead
    allow_no_tape_fill   False (default): a position needs a tape fill. True: a row with NO taker fill on that
                         side in the window may fill at the quote estimate, but only when the market had taker
                         fills on BOTH sides in the 24 hours before t and its side price is at least
                         ``fallback_min_mid`` (thin longshots are never filled without a print)
    no_tape_fill_cap_usd capacity of such a fill = min(this, touch size of the cost table)
    fallback_min_mid     see allow_no_tape_fill
    after_first_print_fill  days_known >= 1: only fills later than the first taker fill of that market after the
                         assumed release time count (trade only once somebody else has traded on the print)
    require_coherent     only rows whose event book is coherent (sum of listed Yes mids 0.90-1.10)
    days_known / feeds   restrict the decision grid (None = all)
    min_price/max_price  only take fills at prices inside [min_price, max_price]
    one_position_per     "market" (default: first decision time with a fill, per market per event and feed) or
                         "event" (first position of the event; ties on the same decision time: larger edge)
    """
    threshold: float = 0.05
    trigger_on: str = "quote"
    side: str = "yes"
    stake_usd: float = 100.0
    participation: float = 0.25
    net_of_fee: bool = False
    allow_no_tape_fill: bool = False
    no_tape_fill_cap_usd: float = 25.0
    fallback_min_mid: float = 0.05
    after_first_print_fill: bool = False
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


# PRE-DECLARED PRIMARY CELLS (fixed 2026-12-07, before any version-2 result existed; see review/RESOLUTION.md):
#   1. forecast : log-loss difference model - mid, coherent rows, BOTH feeds pooled, clustered by week
#   2. trading  : P&L per dollar staked, kworb feed, PRIMARY_RULE (threshold 0.05, quote trigger, tape fills only,
#                 participation 0.25, $100 stake), all trades
# Every other cell is secondary and carries a Holm-adjusted p-value.
PRIMARY_RULE = Rule()
PRIMARY_FEED_TRADING = "kworb"


def _is_primary_rule(rule: Rule) -> bool:
    a, b = asdict(rule), asdict(PRIMARY_RULE)
    a.pop("name"), b.pop("name")
    return a == b


# --------------------------------------------------------------------------------------------------
# cluster statistics (cluster = week_key)
# --------------------------------------------------------------------------------------------------
def _signflip_p(a: np.ndarray, rng, n_draw: int = 4000) -> float:
    """Two-sided sign-flip p-value of sum(a) = 0 (a = week sums). Exact for up to 14 weeks."""
    a = np.asarray(a, float)
    a = a[a != 0]
    W = len(a)
    if W == 0:
        return np.nan
    obs = abs(a.sum())
    if W <= 14:
        signs = ((np.arange(2 ** W)[:, None] >> np.arange(W)) & 1) * 2.0 - 1.0
        s = np.abs(signs @ a)
        return float((s >= obs - 1e-12).mean())
    signs = rng.integers(0, 2, size=(n_draw, W)) * 2.0 - 1.0
    s = np.abs(signs @ a)
    return float(((s >= obs - 1e-12).sum() + 1) / (n_draw + 1))


def _cluster(df: pd.DataFrame, num: str, den: str | None, n_boot: int, rng, kind: str = "ratio") -> dict:
    """sum(num)/sum(den) (den None = row count; kind "sum" = sum(num)) with week-cluster inference.

    est; lo/hi = t interval on the linearised week residuals (only with >= MIN_CLUSTERS_CI weeks);
    boot_lo/boot_hi = percentile bootstrap over weeks (same condition); p = sign-flip p-value of the numerator;
    loo_min/loo_max = range of the estimate when one week is left out; n_neg = weeks with a negative numerator."""
    out = {"est": np.nan, "lo": np.nan, "hi": np.nan, "boot_lo": np.nan, "boot_hi": np.nan, "p": np.nan,
           "loo_min": np.nan, "loo_max": np.nan, "n_weeks": 0, "n_neg": 0}
    if df.empty:
        if kind == "sum":
            out["est"] = 0.0
        return out
    w = df.groupby("week_key")
    a = w[num].sum().to_numpy(float)
    b = (w[den].sum() if den else w[num].size()).to_numpy(float)
    W = len(a)
    out["n_weeks"], out["n_neg"] = W, int((a < 0).sum())
    if kind == "sum":
        est = a.sum()
        resid = a - a.mean()
        scale = 1.0
        loo = est - a
    else:
        if b.sum() == 0:
            return out
        est = a.sum() / b.sum()
        resid = a - est * b
        scale = abs(b.sum())
        with np.errstate(invalid="ignore", divide="ignore"):
            loo = (a.sum() - a) / (b.sum() - b)
    out["est"] = est
    if W >= 2:
        out["loo_min"], out["loo_max"] = float(np.nanmin(loo)), float(np.nanmax(loo))
        out["p"] = _signflip_p(a, rng)
    if W >= MIN_CLUSTERS_CI:
        se = np.sqrt(W / (W - 1.0) * (resid ** 2).sum()) / scale
        tq = stats.t.ppf(0.975, W - 1)
        out["lo"], out["hi"] = est - tq * se, est + tq * se
        if n_boot > 0:
            idx = rng.integers(0, W, size=(n_boot, W))
            with np.errstate(invalid="ignore", divide="ignore"):
                s = a[idx].sum(1) if kind == "sum" else a[idx].sum(1) / b[idx].sum(1)
            out["boot_lo"], out["boot_hi"] = np.nanpercentile(s, [2.5, 97.5])
    return out


def holm(p: pd.Series) -> pd.Series:
    """Holm step-down adjusted p-values (NaN stays NaN)."""
    out = pd.Series(np.nan, index=p.index, dtype=float)
    v = p.dropna().sort_values()
    m = len(v)
    if m == 0:
        return out
    adj = np.minimum(1.0, np.maximum.accumulate((m - np.arange(m)) * v.to_numpy()))
    out.loc[v.index] = adj
    return out


def _top_weeks(df: pd.DataFrame, col: str, n: int = 2) -> list:
    if df.empty:
        return []
    s = df.groupby("week_key")[col].sum().abs().sort_values(ascending=False)
    return list(s.index[:n])


def _wk(lst) -> str:
    return ",".join(pd.Timestamp(w).strftime("%Y-%m-%d") for w in lst)


# --------------------------------------------------------------------------------------------------
# probability metrics
# --------------------------------------------------------------------------------------------------
def _ll(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _prob_segments(d: pd.DataFrame) -> list:
    """(segment name, rows, description of what was dropped)."""
    segs = [("all", d, ""),
            ("ex_top2_events", d[~d["is_top2_by_taker_usd"]], "two largest events by taker volume"),
            ("pre_2026-04-10", d[d["fee_regime"] == "pre"], ""),
            ("post_2026-04-10", d[d["fee_regime"] == "post"], "")]
    top = _top_weeks(d, "ll_diff", 2)
    segs.append(("ex_2_most_influential_weeks", d[~d["week_key"].isin(top)], _wk(top)))
    segs.append(("ex_week_" + _wk(REPORT_EX_WEEKS), d[~d["week_key"].isin(REPORT_EX_WEEKS)], _wk(REPORT_EX_WEEKS)))
    hol = d["week_key"].between(*HOLIDAY_WEEKS)
    segs.append(("ex_holiday_2025", d[~hol], "weeks ending 2025-12-04..2026-01-01"))
    if "jump_after" in d.columns:
        dk = d[d["days_known"] >= 1]
        segs.append(("repricing_after_decision", dk[dk["jump_after"]],
                     "only decisions followed, the same day, by the day's largest 5-minute repricing (>= 10c)"))
        segs.append(("ex_repricing_after_decision", d[~d["jump_after"]], "those decisions removed"))
    return segs


def _prob_table(x: pd.DataFrame, n_boot: int, rng) -> pd.DataFrame:
    rows = []
    x = x.copy()
    y = x["won"].astype(float).to_numpy()
    x["ll_model"] = _ll(x["p_model"], y)
    x["ll_mid"] = _ll(x["mid"], y)
    x["br_model"] = (x["p_model"] - y) ** 2
    x["br_mid"] = (x["mid"] - y) ** 2
    x["ll_diff"] = x["ll_model"] - x["ll_mid"]
    x["br_diff"] = x["br_model"] - x["br_mid"]

    def add(feed, scope, seg, slice_name, d, dropped=""):
        if d.empty:
            return
        c = _cluster(d, "ll_diff", None, n_boot, rng)
        bc = _cluster(d, "br_diff", None, n_boot, rng)
        rows.append({"feed": feed, "rows": scope, "segment": seg, "slice": slice_name, "n_rows": len(d),
                     "n_events": d["event_id"].nunique(), "n_weeks": d["week_key"].nunique(),
                     "n_winners": int(d["won"].sum()),
                     "logloss_model": d["ll_model"].mean(), "logloss_mid": d["ll_mid"].mean(),
                     "logloss_diff": c["est"], "logloss_diff_lo": c["lo"], "logloss_diff_hi": c["hi"],
                     "logloss_diff_boot_lo": c["boot_lo"], "logloss_diff_boot_hi": c["boot_hi"],
                     "p_value": c["p"], "n_weeks_model_better": c["n_neg"],
                     "logloss_diff_loo_week_min": c["loo_min"], "logloss_diff_loo_week_max": c["loo_max"],
                     "brier_model": d["br_model"].mean(), "brier_mid": d["br_mid"].mean(),
                     "brier_diff": bc["est"], "brier_diff_lo": bc["lo"], "brier_diff_hi": bc["hi"],
                     "dropped": dropped})

    feeds = [(f, xf) for f, xf in x.groupby("feed")]
    if len(feeds) > 1:
        feeds.append(("both", x))
    for feed, xf in feeds:
        for scope, xs in (("coherent", xf[xf["coherent"]]), ("all_priced", xf)):
            for seg, d, dropped in _prob_segments(xs):
                add(feed, scope, seg, "pooled", d, dropped)
            for r, d in xs.groupby("rank"):
                add(feed, scope, "all", f"rank={r}", d)
            for k, d in xs.groupby("days_known"):
                add(feed, scope, "all", f"days_known={k}", d)
    t = pd.DataFrame(rows)
    if len(t):
        t["is_primary"] = (t["feed"] == ("both" if len(feeds) > 1 else feeds[0][0])) & (t["rows"] == "coherent") \
            & (t["segment"] == "all") & (t["slice"] == "pooled")
        t["p_holm"] = holm(t["p_value"].where(~t["is_primary"]))
    return t


def _later_mid(x: pd.DataFrame, n_boot: int, rng) -> pd.DataFrame:
    """Fast-feed prediction against the mid of the kworb decision time of the same day (same days_known), on rows
    coherent at both times. If the model only anticipates a repricing that the market completes within hours,
    ``model_vs_later_mid`` is not negative."""
    if not {"fast", "kworb"} <= set(x["feed"].unique()):
        return pd.DataFrame()
    f = x[x["feed"] == "fast"]
    k = x.loc[x["feed"] == "kworb", ["event_id", "market_id", "days_known", "mid", "coherent", "decision_time_utc"]]
    k = k.rename(columns={"mid": "mid_later", "coherent": "coherent_later", "decision_time_utc": "later_time_utc"})
    m = f.merge(k, on=["event_id", "market_id", "days_known"], how="inner")
    m = m[m["coherent"] & m["coherent_later"] & (m["days_known"] >= 1) & m["mid_later"].notna()].copy()
    if m.empty:
        return pd.DataFrame()
    y = m["won"].astype(float).to_numpy()
    m["d_model_later"] = _ll(m["p_model"], y) - _ll(m["mid_later"], y)
    m["d_mid_later"] = _ll(m["mid"], y) - _ll(m["mid_later"], y)
    m["d_model_mid"] = _ll(m["p_model"], y) - _ll(m["mid"], y)
    rows = []
    for name, col in (("model(fast time) - mid(kworb time)", "d_model_later"),
                      ("mid(fast time) - mid(kworb time)", "d_mid_later"),
                      ("model(fast time) - mid(fast time), same rows", "d_model_mid")):
        c = _cluster(m, col, None, n_boot, rng)
        rows.append({"comparison": name, "n_rows": len(m), "n_weeks": c["n_weeks"], "logloss_diff": c["est"],
                     "lo": c["lo"], "hi": c["hi"], "p_value": c["p"],
                     "median_hours_later": float((m["later_time_utc"] - m["decision_time_utc"]).dt.total_seconds().median() / 3600)})
    return pd.DataFrame(rows)


def _calibration(x: pd.DataFrame) -> pd.DataFrame:
    """Calibration bins on coherent rows. A market appears on up to 7 decision days, so besides the row counts the
    table gives distinct markets / events and a test on ONE observation per market (its mean p inside the bin):
    two-sided binomial p-value of the number of winning markets against the mean p."""
    rows = []
    xs = x[x["coherent"]]
    for feed, xf in xs.groupby("feed"):
        for src, col in (("model", "p_model"), ("mid", "mid")):
            b = pd.cut(xf[col], CAL_BINS, right=False)
            for bn, d in xf.groupby(b, observed=True):
                mk = d.groupby("market_id").agg(p=(col, "mean"), won=("won", "max"))
                n_m, w_m, p_m = len(mk), int(mk["won"].sum()), float(mk["p"].mean())
                pv = stats.binomtest(w_m, n_m, min(max(p_m, 1e-9), 1 - 1e-9)).pvalue if n_m else np.nan
                rows.append({"feed": feed, "source": src, "bin": str(bn), "n": len(d),
                             "n_weeks": d["week_key"].nunique(), "n_events": d["event_id"].nunique(),
                             "n_markets": n_m, "mean_p": d[col].mean(), "win_rate": d["won"].mean(),
                             "win_minus_p": d["won"].mean() - d[col].mean(), "n_market_wins": w_m,
                             "market_mean_p": p_m, "market_win_rate": w_m / n_m if n_m else np.nan,
                             "market_binom_p": pv})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------------------
# trading simulation
# --------------------------------------------------------------------------------------------------
_TRADE_COLS = ["feed", "event_id", "market_id", "rank", "label", "song_key", "week_key", "fee_regime", "fee_flag",
               "is_top2_by_taker_usd", "is_holdout", "days_known", "decision_time_utc", "side", "p_model", "mid",
               "quote", "limit_price", "price", "exec_source", "edge", "coherent", "capacity_usd",
               "capped_by_capacity", "n_fills", "first_fill_utc", "fill_delay_min", "cost_usd", "shares",
               "fee_per_share", "fee_usd", "won", "win_side", "payoff_usd", "pnl_usd", "pnl_per_share",
               "pnl_per_share_vs_mid", "jump_after"]


def _simulate(x: pd.DataFrame, rule: Rule, tape: fills_mod.TapeIndex) -> pd.DataFrame:
    if rule.side not in ("yes", "no", "both"):
        raise ValueError("rule.side must be 'yes', 'no' or 'both'")
    if rule.one_position_per not in ("market", "event"):
        raise ValueError("rule.one_position_per must be 'market' or 'event'")
    if rule.trigger_on not in ("exec", "quote"):
        raise ValueError("rule.trigger_on must be 'exec' or 'quote'")
    x = x[x["tradable"]]
    if rule.require_coherent:
        x = x[x["coherent"]]
    if rule.days_known is not None:
        x = x[x["days_known"].isin(list(rule.days_known))]
    if rule.feeds is not None:
        x = x[x["feed"].isin(list(rule.feeds))]
    x = x.sort_values(["feed", "event_id", "market_id", "decision_time_utc"], kind="stable")
    out = []
    for side in (("yes", "no") if rule.side == "both" else (rule.side,)):
        for _, g in x.groupby(["feed", "event_id", "market_id"], sort=False):
            for r in g.itertuples(index=False):
                p_side = r.p_model if side == "yes" else 1.0 - r.p_model
                mid_side = r.mid if side == "yes" else 1.0 - r.mid
                quote = r.quote_yes_buy if side == "yes" else r.quote_no_buy
                limit = p_side - rule.threshold
                if not limit > 0 or pd.isna(quote):
                    continue
                coef = data.TAKER_FEE_COEF if bool(r.fee_flag) else 0.0
                q_fee = coef * quote * (1 - quote)
                quote_ok = (quote + (q_fee if rule.net_of_fee else 0.0)) < limit
                if rule.trigger_on == "quote" and not quote_ok:
                    continue
                after = None
                if rule.after_first_print_fill and r.days_known >= 1 and not pd.isna(r.release_time_utc):
                    after = tape.first_taker_ts(r.market_id, r.release_time_utc, r.window_end_utc)
                    if after is None:
                        continue
                f = tape.walk(r.market_id, side, r.decision_time_utc, r.window_end_utc, limit, rule.stake_usd,
                              rule.participation, fee_coef=coef, net_of_fee=rule.net_of_fee,
                              min_price=rule.min_price, after_ns=after)
                if f["cost_usd"] > 0 and f["cost_usd"] / f["shares"] <= rule.max_price:
                    cost, shares, fee, src = f["cost_usd"], f["shares"], f["fee_usd"], "tape"
                    cap = rule.participation * f["flow_usd"]
                    first = pd.Timestamp(f["first_fill_ns"])
                    nf = f["n_fills"]
                elif (rule.allow_no_tape_fill and f["n_window"] == 0 and after is None and quote_ok
                      and mid_side >= rule.fallback_min_mid and r.n_taker_buy_prior24h > 0
                      and r.n_taker_sell_prior24h > 0 and rule.min_price <= quote <= rule.max_price
                      and 0 < quote < 1):
                    depth = r.book_depth_est_yes_buy_usd if side == "yes" else r.book_depth_est_no_buy_usd
                    cap = min(rule.no_tape_fill_cap_usd, depth) if not pd.isna(depth) else rule.no_tape_fill_cap_usd
                    cost = min(rule.stake_usd, cap)
                    if not cost > 0:
                        continue
                    shares, src, first, nf = cost / quote, "no_tape_fill", pd.NaT, 0
                    fee = shares * q_fee
                else:
                    continue
                price = cost / shares
                win = float(r.won) if side == "yes" else 1.0 - float(r.won)
                out.append({"feed": r.feed, "event_id": r.event_id, "market_id": r.market_id, "rank": r.rank,
                            "label": r.label, "song_key": r.song_key, "week_key": r.week_key,
                            "fee_regime": r.fee_regime, "fee_flag": r.fee_flag,
                            "is_top2_by_taker_usd": r.is_top2_by_taker_usd, "is_holdout": r.is_holdout,
                            "days_known": r.days_known, "decision_time_utc": r.decision_time_utc, "side": side,
                            "p_model": r.p_model, "mid": r.mid, "quote": quote, "limit_price": limit, "price": price,
                            "exec_source": src, "edge": p_side - price - (fee / shares if rule.net_of_fee else 0.0),
                            "coherent": r.coherent, "capacity_usd": cap, "capped_by_capacity": cost < rule.stake_usd - 1e-9,
                            "n_fills": nf, "first_fill_utc": first,
                            "fill_delay_min": (first - r.decision_time_utc).total_seconds() / 60 if nf else np.nan,
                            "cost_usd": cost, "shares": shares, "fee_per_share": fee / shares, "fee_usd": fee,
                            "won": bool(r.won), "win_side": win, "payoff_usd": shares * win,
                            "pnl_usd": shares * win - cost - fee, "pnl_per_share": win - price - fee / shares,
                            "pnl_per_share_vs_mid": win - mid_side,
                            "jump_after": bool(getattr(r, "jump_after", False))})
                break                                   # one position per market (per side)
    t = pd.DataFrame(out, columns=_TRADE_COLS)
    if len(t) and rule.one_position_per == "event":
        t = t.sort_values(["feed", "event_id", "decision_time_utc", "edge"], ascending=[True, True, True, False],
                          kind="stable").groupby(["feed", "event_id"], sort=False).head(1)
    return t.reset_index(drop=True)


def _trade_segments(d: pd.DataFrame) -> list:
    segs = [("all", d, ""),
            ("ex_top2_events", d[~d["is_top2_by_taker_usd"]], "two largest events by taker volume")]
    if len(d):
        i = d["pnl_usd"].abs().idxmax()
        segs.append(("ex_largest_position", d.drop(index=i),
                     f"market {int(d.loc[i, 'market_id'])} dk{int(d.loc[i, 'days_known'])} pnl ${d.loc[i, 'pnl_usd']:+.0f}"))
        m = d.groupby("market_id")["pnl_usd"].sum().abs().idxmax()
        segs.append(("ex_largest_market", d[d["market_id"] != m], f"market {int(m)}"))
        e2 = list(d.groupby("event_id")["pnl_usd"].sum().abs().sort_values(ascending=False).index[:2])
        segs.append(("ex_2_most_influential_events", d[~d["event_id"].isin(e2)], ",".join(str(int(e)) for e in e2)))
        w1 = _top_weeks(d, "pnl_usd", 1)
        segs.append(("ex_largest_week", d[~d["week_key"].isin(w1)], _wk(w1)))
        w2 = _top_weeks(d, "pnl_usd", 2)
        segs.append(("ex_2_most_influential_weeks", d[~d["week_key"].isin(w2)], _wk(w2)))
    segs.append(("ex_week_" + _wk(REPORT_EX_WEEKS), d[~d["week_key"].isin(REPORT_EX_WEEKS)], _wk(REPORT_EX_WEEKS)))
    segs.append(("ex_holiday_2025", d[~d["week_key"].between(*HOLIDAY_WEEKS)], "weeks ending 2025-12-04..2026-01-01"))
    segs += [("pre_2026-04-10", d[d["fee_regime"] == "pre"], ""), ("post_2026-04-10", d[d["fee_regime"] == "post"], ""),
             ("tape_fills_only", d[d["exec_source"] == "tape"], ""),
             ("no_tape_fill_only", d[d["exec_source"] != "tape"], ""),
             ("repricing_after_decision", d[d["jump_after"].astype(bool)], "decisions followed by the day's largest repricing"),
             ("ex_repricing_after_decision", d[~d["jump_after"].astype(bool)], "")]
    segs += [(f"rank={r}", g, "") for r, g in d.groupby("rank")]
    segs += [(f"side={s}", g, "") for s, g in d.groupby("side")]
    segs += [(f"days_known={k}", g, "") for k, g in d.groupby("days_known")]
    return segs


def _trade_row(feed, seg, d: pd.DataFrame, n_boot: int, rng, dropped: str = "") -> dict:
    n = len(d)
    if n == 0:
        return {"feed": feed, "segment": seg, "n_trades": 0, "dropped": dropped}
    roi = _cluster(d, "pnl_usd", "cost_usd", n_boot, rng)
    pps = _cluster(d, "pnl_per_share", None, n_boot, rng)
    tot = _cluster(d, "pnl_usd", None, n_boot, rng, kind="sum")
    wins = int(d["win_side"].sum())
    cp = stats.binomtest(wins, n).proportion_ci(0.95, method="exact")
    return {"feed": feed, "segment": seg, "n_trades": n, "n_events": d["event_id"].nunique(),
            "n_weeks": d["week_key"].nunique(), "n_wins": wins, "win_rate": wins / n,
            "win_rate_cp_lo": cp.low, "win_rate_cp_hi": cp.high,
            "n_tape_fills": int((d["exec_source"] == "tape").sum()),
            "cost_usd": d["cost_usd"].sum(), "median_cost_usd": d["cost_usd"].median(),
            "fee_usd": d["fee_usd"].sum(),
            "pnl_usd": tot["est"], "pnl_usd_lo": tot["lo"], "pnl_usd_hi": tot["hi"],
            "pnl_usd_loo_week_min": tot["loo_min"], "pnl_usd_loo_week_max": tot["loo_max"],
            "pnl_per_dollar": roi["est"], "pnl_per_dollar_lo": roi["lo"], "pnl_per_dollar_hi": roi["hi"],
            "pnl_per_dollar_boot_lo": roi["boot_lo"], "pnl_per_dollar_boot_hi": roi["boot_hi"],
            "p_value": roi["p"],
            "mean_price": d["price"].mean(), "share_price_lt_10c": float((d["price"] < 0.10).mean()),
            "mean_p_model": d["p_model"].mean(),
            "pnl_per_share": pps["est"], "pnl_per_share_lo": pps["lo"], "pnl_per_share_hi": pps["hi"],
            "pnl_per_share_boot_lo": pps["boot_lo"], "pnl_per_share_boot_hi": pps["boot_hi"],
            "p_value_per_share": pps["p"],
            "pnl_per_share_vs_mid": d["pnl_per_share_vs_mid"].mean(),
            "median_fill_delay_min": d["fill_delay_min"].median(), "dropped": dropped}


def _trade_summary(trades: pd.DataFrame, feeds, n_boot: int, rng, primary_rule: bool) -> pd.DataFrame:
    rows = []
    for feed in feeds:
        d = trades[trades["feed"] == feed] if len(trades) else trades
        if d.empty:
            rows.append({"feed": feed, "segment": "all", "n_trades": 0})
            continue
        for seg, g, dropped in _trade_segments(d):
            rows.append(_trade_row(feed, seg, g, n_boot, rng, dropped))
    t = pd.DataFrame(rows)
    for c in ("p_value", "pnl_per_share", "pnl_per_dollar", "pnl_usd", "n_weeks", "n_wins", "n_tape_fills",
              "cost_usd", "n_events", "mean_price", "mean_p_model", "pnl_per_share_lo", "pnl_per_share_hi",
              "pnl_per_dollar_lo", "pnl_per_dollar_hi", "pnl_usd_lo", "pnl_usd_hi", "fee_usd"):
        if c not in t.columns:
            t[c] = np.nan
    t["is_primary"] = primary_rule & (t["feed"] == PRIMARY_FEED_TRADING) & (t["segment"] == "all")
    t["p_holm"] = holm(t["p_value"].where(~t["is_primary"]))
    return t


# --------------------------------------------------------------------------------------------------
# comparisons log
# --------------------------------------------------------------------------------------------------
def comparisons_tried() -> int:
    """Number of comparisons logged so far (rows of out/comparisons_log.csv, harness versions 1 and 2)."""
    if not LOG_PATH.exists():
        return 0
    try:
        return int(len(pd.read_csv(LOG_PATH)))
    except Exception:  # noqa: BLE001
        return 0


_LOG_COLS = ["comparisons_tried", "logged_at_utc", "harness_version", "timing", "model_name", "feed", "holdout_run",
             "rule", "n_pred_rows", "n_scored_rows", "n_events", "logloss_model", "logloss_mid", "logloss_diff",
             "brier_diff", "n_trades", "pnl_per_share", "pnl_per_share_lo", "pnl_per_share_hi", "pnl_usd",
             "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "n_intervals", "notes"]


def _append_log(rows: list) -> int:
    """Append under a lock file so that concurrent runs cannot hand out the same comparison number."""
    data.OUT.mkdir(parents=True, exist_ok=True)
    lock = LOG_PATH.with_suffix(".lock")
    fd = None
    for _ in range(300):
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 30:      # stale lock of a crashed run
                    lock.unlink()
            except OSError:
                pass
            time.sleep(0.1)
    try:
        n0 = comparisons_tried()
        for i, r in enumerate(rows):
            r["comparisons_tried"] = n0 + i + 1
        df = pd.DataFrame(rows).reindex(columns=_LOG_COLS)
        df.to_csv(LOG_PATH, mode="a", header=not LOG_PATH.exists(), index=False)
        return n0 + len(rows)
    finally:
        if fd is not None:
            os.close(fd)
            try:
                lock.unlink()
            except OSError:
                pass


# --------------------------------------------------------------------------------------------------
# main entry point
# --------------------------------------------------------------------------------------------------
def evaluate(preds: pd.DataFrame, rule: Rule | None = None, *, model_name: str = "unnamed",
             holdout_unlock=None, grid: pd.DataFrame | None = None, n_boot: int = 2000, seed: int = 20261206,
             log: bool = True, notes: str = "") -> dict:
    """Score predictions against the decision grid.

    preds : DataFrame with columns [event_id, market_id, feed, days_known, p_model] (one row per key;
            p_model = probability that the market resolves Yes). Extra columns are ignored.
    rule  : ``Rule`` (default ``Rule()`` = the pre-declared primary rule: threshold 0.05, quote trigger, tape
            fills only, participation 0.25, $100 stake).
    grid  : optional pre-loaded decision grid (default: the grid of the active timing scenario).

    Returns a dict:
      meta            row counts, comparisons_tried, rule, timing, n_intervals, warnings
      prob_metrics    log loss / Brier for model and mid on the same rows, per feed and for both feeds pooled
      later_mid       fast-feed prediction against the mid of the kworb decision time (same day)
      calibration     calibration table (coherent rows) for model and mid, with distinct-market counts
      trades          one row per simulated position
      trade_summary   P&L per dollar (lead), total, per share; week-cluster t intervals (>= 10 weeks only),
                      sign-flip p, Holm-adjusted p, leave-out rows by influence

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
    timing = str(g["timing"].iloc[0]) if "timing" in g.columns and len(g) else "custom"
    known = set(data.load_events(include_holdout=True, include_unresolved=True)["event_id"])
    unknown = pred_events - known
    if unknown:
        raise ValueError(f"unknown event_id(s) in preds: {sorted(unknown)[:5]}")

    out = data.load_outcomes(holdout_unlock=holdout_unlock)[["market_id", "won", "other_won", "late_chart_flag"]]
    x = g.merge(p, on=KEYS, how="inner").merge(out, on="market_id", how="inner")
    # ex-post reporting split: was the day's largest repricing after this decision time?
    x["jump_after"] = False
    if not (n_sealed and unlocked):
        j = grid_mod.day_jumps()
        x = x.merge(j, on=["event_id", "days_known"], how="left")
        x["jump_after"] = (x["jump"] >= JUMP_MIN) & (x["jump_time_utc"] > x["decision_time_utc"])
        x = x.drop(columns=["jump", "jump_time_utc"])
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
    later = _later_mid(scored, n_boot, rng) if len(scored) else pd.DataFrame()
    cal = _calibration(scored) if len(scored) else pd.DataFrame()
    trades = _simulate(x, rule, fills_mod.tape_index(holdout_unlock if (n_sealed and unlocked) else None))
    feeds = sorted(x["feed"].unique()) if rule.feeds is None else [f for f in sorted(x["feed"].unique())
                                                                    if f in rule.feeds]
    summ = _trade_summary(trades, feeds, n_boot, rng, _is_primary_rule(rule))
    n_int = int(prob["logloss_diff_lo"].notna().sum() + prob["brier_diff_lo"].notna().sum()) if len(prob) else 0
    n_int += int(summ[["pnl_per_dollar_lo", "pnl_per_share_lo", "pnl_usd_lo"]].notna().sum().sum())
    n_int += int(later["lo"].notna().sum()) if len(later) else 0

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
                         "harness_version": HARNESS_VERSION, "timing": timing,
                         "model_name": model_name, "feed": feed, "holdout_run": bool(n_sealed and unlocked),
                         "rule": rule.to_json(), "n_pred_rows": len(p), "n_scored_rows": int((scored["feed"] == feed).sum()),
                         "n_events": int(x.loc[x["feed"] == feed, "event_id"].nunique()),
                         "logloss_model": pm.get("logloss_model"), "logloss_mid": pm.get("logloss_mid"),
                         "logloss_diff": pm.get("logloss_diff"), "brier_diff": pm.get("brier_diff"),
                         "n_trades": s.get("n_trades", 0), "pnl_per_share": s.get("pnl_per_share"),
                         "pnl_per_share_lo": s.get("pnl_per_share_lo"), "pnl_per_share_hi": s.get("pnl_per_share_hi"),
                         "pnl_usd": s.get("pnl_usd"), "pnl_per_dollar": s.get("pnl_per_dollar"),
                         "pnl_per_dollar_lo": s.get("pnl_per_dollar_lo"), "pnl_per_dollar_hi": s.get("pnl_per_dollar_hi"),
                         "n_intervals": n_int, "notes": notes})
        n_tried = _append_log(rows)

    meta = {"model_name": model_name, "rule": json.loads(rule.to_json()), "holdout_run": bool(n_sealed and unlocked),
            "harness_version": HARNESS_VERSION, "timing": timing, "is_primary_rule": _is_primary_rule(rule),
            "n_pred_rows": len(p), "n_rows_joined": len(x), "n_rows_scored": len(scored),
            "n_events": int(x["event_id"].nunique()), "n_weeks": int(x["week_key"].nunique()),
            "n_trades": len(trades), "comparisons_tried": n_tried, "n_intervals": n_int, "n_boot": n_boot,
            "cluster": "week_key", "warnings": warnings}
    return {"meta": meta, "prob_metrics": prob, "later_mid": later, "calibration": cal, "trades": trades,
            "trade_summary": summ}


def format_report(res: dict, max_rows: int = 60) -> str:
    """Plain-text summary of an ``evaluate`` result."""
    m = res["meta"]
    lines = [f"model={m['model_name']}  timing={m['timing']}  events={m['n_events']}  weeks={m['n_weeks']}  "
             f"rows_scored={m['n_rows_scored']}  trades={m['n_trades']}  comparisons_tried={m['comparisons_tried']}  "
             f"intervals={m['n_intervals']}", f"rule={m['rule']}"]
    for w in m["warnings"]:
        lines.append("WARNING: " + w)
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.float_format", "{:.4f}".format):
        if len(res["prob_metrics"]):
            pm = res["prob_metrics"]
            pm = pm[(pm["slice"] == "pooled")]
            lines.append(pm[["feed", "rows", "segment", "n_rows", "n_weeks", "logloss_model", "logloss_mid",
                             "logloss_diff", "logloss_diff_lo", "logloss_diff_hi", "p_value", "p_holm"]]
                         .head(max_rows).to_string(index=False))
        ts = res["trade_summary"]
        if len(ts) and ts["n_trades"].sum() > 0:
            lines.append(ts[["feed", "segment", "n_trades", "n_weeks", "n_wins", "n_tape_fills", "cost_usd", "pnl_usd",
                             "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "p_value", "p_holm",
                             "pnl_per_share", "mean_price"]].head(max_rows).to_string(index=False))
        else:
            lines.append("no trades triggered")
    return "\n".join(lines)
