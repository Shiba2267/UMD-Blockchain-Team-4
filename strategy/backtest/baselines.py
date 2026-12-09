"""Reference predictors run through the same path as every model, plus the audit section 3 reproduction.

(a) ``market_mid_preds``  : p_model = market mid (by construction log-loss difference 0, no trades).
(b) ``rank_rule_preds``   : the audit's rank rule. The song whose week-to-date cumulative streams rank equals the
                            market rank (1 for "#1 song", 2 for "#2 song") gets a fixed high probability.
(c) ``audit_section3``    : leader-vs-price table of audit section 3 (mids, coherent books, D+1 15:00 / 20:00 /
                            D+2 00:00 UTC), with a row-level comparison against audit/tables_00.

Run ``python -m backtest.baselines`` from ``strategy/``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from scipy import stats

from . import data, pit, grid as grid_mod, fills as fills_mod
from .evaluate import evaluate, Rule, format_report, KEYS, HOLIDAY_WEEKS, MIN_CLUSTERS_CI

# Fixed a priori, not fitted: #1 leader hit rate after 1-4 known days was 83-89% in the audit (row 8);
# the #2 market is closer (#2 vs #3 margin under 5% in 42% of weeks), so a lower value.
P_HIGH = {1: 0.85, 2: 0.70}
P_OTHER = 0.03          # "Other" won 5 of 200 events (audit 8.7)
AUDIT_TABLE = data.ROOT / "audit" / "tables_00" / "leader_vs_price_critic.csv"


def market_mid_preds(g: pd.DataFrame | None = None) -> pd.DataFrame:
    g = grid_mod.load_grid() if g is None else g
    x = g[g["tradable"] & g["mid"].notna()]
    return x[KEYS].assign(p_model=x["mid"].clip(0, 1).to_numpy()).reset_index(drop=True)


def _prev_week_totals(event_id: int, t, feed: str) -> pd.DataFrame:
    """days_known = 0: totals over the 7 days before the tracking Friday that are knowable at t."""
    ev = data.get_event(event_id)
    fri = ev["tracking_week_fri"]
    h = pit.daily_history(t, feed, event=event_id, start=fri - pd.Timedelta(days=7))
    h = h[h["streams"].notna()]
    n_days = h["stream_date"].nunique()
    s = h.groupby("song_key").agg(wtd_streams=("streams", "sum"), n_present=("streams", "size")).reset_index()
    s["complete"] = s["n_present"] == n_days
    s["wtd_rank_complete"] = s["wtd_streams"].astype(float).where(s["complete"]).rank(ascending=False, method="min")
    return s


def rank_rule_preds(g: pd.DataFrame | None = None, p_high: dict | None = None,
                    approx_policy: str = "keep") -> pd.DataFrame:
    """Rank rule through the point-in-time view. For each (event, feed, days_known):

    - target = the song whose cumulative week-to-date streams (songs with a value on every knowable day only;
      full chart, listed or not) rank equals the market rank. days_known 0 uses the previous 7 knowable days.
    - target listed: it gets p_high[rank]; the other listed songs share 1 - p_high - 0.03 equally.
    - target not listed (an unlisted song holds that rank): listed songs share 0.50 equally.
    - no complete song at all: listed songs share 0.97 equally.
    Extra columns: target_song_key, target_listed, any_listed_incomplete (a listed contender has an unknown day:
    the target may be wrong, audit 8.6).
    """
    g = grid_mod.load_grid() if g is None else g
    p_high = p_high or P_HIGH
    x = g[g["tradable"] & g["mid"].notna()]
    out = []
    for (eid, feed, dk), rows in x.groupby(["event_id", "feed", "days_known"], sort=False):
        t = rows["decision_time_utc"].iloc[0]
        rank = int(rows["rank"].iloc[0])
        if dk == 0:
            w = _prev_week_totals(eid, t, feed)
            incomplete = False
        else:
            w = pit.week_to_date(eid, t, feed, approx_policy=approx_policy)
            incomplete = bool(((w["is_listed"]) & (w["n_missing_unknown"] > 0)).any()) if len(w) else True
        tgt = w.loc[w["wtd_rank_complete"] == rank, "song_key"] if len(w) else pd.Series(dtype=object)
        tgt = tgt.iloc[0] if len(tgt) else None
        n = len(rows)
        keys = rows["song_key"].to_numpy()
        if tgt is None:
            p = np.full(n, (1 - P_OTHER) / n)
            listed = False
        elif tgt in set(keys):
            ph = p_high[rank]
            p = np.where(keys == tgt, ph, max(1 - ph - P_OTHER, 0.0) / max(n - 1, 1))
            listed = True
        else:
            p = np.full(n, 0.5 / n)
            listed = False
        o = rows[KEYS].copy()
        o["p_model"] = np.clip(p, 0.001, 0.999)
        o["target_song_key"], o["target_listed"], o["any_listed_incomplete"] = tgt, listed, incomplete
        out.append(o)
    return pd.concat(out, ignore_index=True)


# --------------------------------------------------------------------------------------------------
# audit section 3 reproduction
# --------------------------------------------------------------------------------------------------
_LAGS = {"D+1 15:00": pd.Timedelta(hours=15), "D+1 20:00": pd.Timedelta(hours=20), "D+2 00:00": pd.Timedelta(hours=24)}


def _boot_ci(v: np.ndarray, n_boot: int = 4000, seed: int = 7) -> tuple:
    if len(v) < 2:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    m = v[rng.integers(0, len(v), size=(n_boot, len(v)))].mean(1)
    return tuple(np.percentile(m, [2.5, 97.5]))


def audit_section3(mid_freq: str = "10m", strict: bool = False, universe: str = "audit") -> tuple:
    """Leader vs price, Spotify Global #1, training events, coherent books, mids.

    Leader = listed song with the largest cumulative Fri..D streams (k = days known), read through
    ``pit.week_to_date(event, t, "fast")`` at t = D+1 15:00 / D+1 20:00 / D+2 00:00 UTC (k days are knowable
    under the fast feed at all three times). ``strict=False`` mimics the audit (sum over the days present);
    ``strict=True`` applies convention 8.6 (skip the row when a listed contender has an unknown day, and rank
    complete songs only).

    ``universe="audit"``: leader among ALL named markets of the event, including songs Polymarket listed later
    in the week; the row is dropped when that leader has no price yet (what the audit did).
    ``universe="listed_at_t"``: leader among the songs already listed at t (what a trader could buy).

    Returns (table, rows). One event per week here, so the event-clustered bootstrap is also week-clustered.
    """
    ev = data.load_events()
    ev = ev[ev["rank"] == 1]
    pts = []
    for e in ev.itertuples(index=False):
        for k in range(1, 7):
            for lag, dt in _LAGS.items():
                pts.append((int(e.event_id), k, lag, e.tracking_week_fri + pd.Timedelta(days=k) + dt))
    pts = pd.DataFrame(pts, columns=["event_id", "k", "lag", "decision_time_utc"])
    snap = grid_mod.snapshot(pts, mid_freq=mid_freq)
    won = data.load_outcomes().set_index("market_id")["won"]
    allm = data.load_markets()
    tape = fills_mod.tape_index()
    rows = []
    for (eid, k, lag), s in snap.groupby(["event_id", "k", "lag"], sort=False):
        t = s["decision_time_utc"].iloc[0]
        w = pit.week_to_date(eid, t, "fast")
        if universe == "audit":
            em = allm[allm["event_id"] == eid].drop_duplicates("song_key").set_index("song_key")["market_id"]
            w = w[w["song_key"].isin(em.index)].copy()
            w["market_id"] = w["song_key"].map(em)
        else:
            w = w[w["is_listed"]]
        incomplete = bool((w["n_missing_unknown"] > 0).any())
        if strict:
            if incomplete:
                continue
            w = w[w["complete"]]
        w = w.dropna(subset=["wtd_streams"]).sort_values("wtd_streams", ascending=False)
        if w.empty:
            continue
        lead = w.iloc[0]
        m = s[s["market_id"] == int(lead["market_id"])]
        if m.empty or pd.isna(m["mid"].iloc[0]) or not bool(m["tradable"].iloc[0]):
            continue
        m = m.iloc[0]
        margin = (w["wtd_streams"].iloc[0] / w["wtd_streams"].iloc[1] - 1) if len(w) > 1 else np.nan
        fav = s.sort_values("mid", ascending=False).iloc[0]
        # what $100 could actually have bought: first taker fills after t, 25% of each, no price limit
        coef = data.TAKER_FEE_COEF if bool(m["fee_flag"]) else 0.0
        f = tape.walk(int(m["market_id"]), "yes", t, m["window_end_utc"], 1.0, 100.0, 0.25, fee_coef=coef)
        w_price = f["cost_usd"] / f["shares"] if f["shares"] > 0 else np.nan
        w_fee = f["fee_usd"] / f["shares"] if f["shares"] > 0 else np.nan
        rows.append({"event_id": eid, "week_key": m["week_key"], "fee_regime": m["fee_regime"],
                     "walk_price": w_price, "walk_fee_per_share": w_fee, "walk_cost_usd": f["cost_usd"],
                     "walk_pnl_usd": (f["shares"] * int(bool(won[m["market_id"]])) - f["cost_usd"] - f["fee_usd"]),
                     "k": k, "lag": lag, "decision_time_utc": t,
                     "lead": lead["song_key"], "margin": margin, "incomplete": incomplete,
                     "n_approx_lead": int(lead["n_approx"]), "p_lead": m["mid"], "won": int(bool(won[m["market_id"]])),
                     "sum_p": m["sum_mid_listed"], "coh": bool(m["coherent"]),
                     "lead_is_fav": int(fav["market_id"]) == int(m["market_id"]), "p_fav": fav["mid"],
                     "exec_yes_buy": m["exec_yes_buy"], "exec_source": m["exec_yes_buy_source"],
                     "fee_per_share": m["fee_per_share_yes_buy"]})
    rows = pd.DataFrame(rows)
    tab = []
    for (k, lag), d in rows[rows["coh"]].groupby(["k", "lag"]):
        e = (d["won"] - d["p_lead"]).to_numpy(float)
        ex = (d["won"] - d["exec_yes_buy"] - d["fee_per_share"]).to_numpy(float)
        lo, hi = _boot_ci(e)
        xlo, xhi = _boot_ci(ex)
        # review findings on the day-1 cell: ex-holiday value, pre/post split, obtainable dollars, family-wise p
        nh = d[~d["week_key"].between(*HOLIDAY_WEEKS)]
        eh = (nh["won"] - nh["p_lead"]).to_numpy(float)
        hlo, hhi = _boot_ci(eh) if len(eh) >= MIN_CLUSTERS_CI else (np.nan, np.nan)
        post = d[d["fee_regime"] == "post"]
        nf = d[~d["lead_is_fav"]]
        wk = d[d["walk_cost_usd"] > 0]
        ew = (wk["won"] - wk["walk_price"] - wk["walk_fee_per_share"]).to_numpy(float)
        p_t = stats.ttest_1samp(e, 0.0).pvalue if len(e) >= 3 and e.std() > 0 else np.nan
        tab.append({"days_known": k, "lag": lag, "n": len(d), "won": int(d["won"].sum()),
                    "mean_price": d["p_lead"].mean(), "edge_c": 100 * e.mean(), "ci_lo_c": 100 * lo, "ci_hi_c": 100 * hi,
                    "p_t": p_t, "p_bonferroni_18_cells": min(1.0, 18 * p_t) if p_t == p_t else np.nan,
                    "n_ex_holiday_2025": len(nh), "edge_ex_holiday_c": 100 * eh.mean() if len(eh) else np.nan,
                    "ex_holiday_ci_lo_c": 100 * hlo, "ex_holiday_ci_hi_c": 100 * hhi,
                    "n_post_2026_04_10": len(post),
                    "edge_post_c": 100 * (post["won"] - post["p_lead"]).mean() if len(post) else np.nan,
                    "n_leader_not_favourite": len(nf), "won_leader_not_favourite": int(nf["won"].sum()),
                    "n_tape_fill": int((d["exec_source"] == "tape").sum()),
                    "edge_exec_net_c": 100 * ex.mean(), "exec_ci_lo_c": 100 * xlo, "exec_ci_hi_c": 100 * xhi,
                    "n_tape_walk": len(wk), "edge_tape_walk_net_c": 100 * ew.mean() if len(ew) else np.nan,
                    "tape_walk_stake_usd": wk["walk_cost_usd"].sum(), "tape_walk_pnl_usd": wk["walk_pnl_usd"].sum(),
                    "tape_walk_stake_usd_post": wk.loc[wk["fee_regime"] == "post", "walk_cost_usd"].sum(),
                    "tape_walk_pnl_usd_post": wk.loc[wk["fee_regime"] == "post", "walk_pnl_usd"].sum()})
    return pd.DataFrame(tab), rows


# audit section 3 as printed (coherent books): (k, lag) -> (n, won, edge in cents)
AUDIT_PRINTED = {
    (1, "D+1 15:00"): (17, 16, 18.7), (1, "D+1 20:00"): (22, 19, 8.2), (1, "D+2 00:00"): (24, 21, 11.7),
    (2, "D+1 15:00"): (28, 23, -0.6), (2, "D+1 20:00"): (32, None, -0.1), (2, "D+2 00:00"): (30, None, 4.4),
    (3, "D+1 15:00"): (34, 29, -0.8), (3, "D+1 20:00"): (37, None, -1.8), (3, "D+2 00:00"): (36, None, -3.0),
    (4, "D+1 15:00"): (40, 35, 0.1), (4, "D+1 20:00"): (44, None, 2.1), (4, "D+2 00:00"): (44, None, 2.4),
    (5, "D+1 15:00"): (44, 41, 3.0), (5, "D+1 20:00"): (45, None, 2.9), (5, "D+2 00:00"): (45, None, 2.7),
    (6, "D+1 15:00"): (45, 43, 3.3), (6, "D+1 20:00"): (44, None, 1.6), (6, "D+2 00:00"): (44, None, 1.4),
}


def compare_with_audit(tab: pd.DataFrame, rows: pd.DataFrame) -> tuple:
    """(table with the audit's printed numbers next to ours, row-level diff against the audit csv)."""
    t = tab.copy()
    t["audit_n"] = [AUDIT_PRINTED.get((k, l), (np.nan,) * 3)[0] for k, l in zip(t["days_known"], t["lag"])]
    t["audit_won"] = [AUDIT_PRINTED.get((k, l), (np.nan,) * 3)[1] for k, l in zip(t["days_known"], t["lag"])]
    t["audit_edge_c"] = [AUDIT_PRINTED.get((k, l), (np.nan,) * 3)[2] for k, l in zip(t["days_known"], t["lag"])]
    t["edge_diff_c"] = t["edge_c"] - t["audit_edge_c"]
    diff = pd.DataFrame()
    if AUDIT_TABLE.exists():
        a = pd.read_csv(AUDIT_TABLE)
        d = rows.merge(a, on=["event_id", "k", "lag"], how="outer", suffixes=("", "_audit"), indicator=True)
        d["same_leader"] = d["lead"] == d["lead_audit"]
        d["abs_price_diff"] = (d["p_lead"] - d["p_lead_audit"]).abs()
        d["same_coh"] = d["coh"] == d["coh_audit"]
        diff = d
    return t, diff


def late_favourite(g: pd.DataFrame | None = None) -> pd.DataFrame:
    """Market-only reference (formerly m3 sub-hypothesis ii): #1 events, coherent book, the market favourite priced
    0.90-0.98 at days_known 5-6, first qualifying decision per event. With no loss in the sample a bootstrap
    interval is degenerate, so the table gives the Clopper-Pearson lower bound of the win rate and the break-even
    win rate at the price paid instead."""
    g = grid_mod.load_grid() if g is None else g
    won = data.load_outcomes().set_index("market_id")["won"]
    tape = fills_mod.tape_index()
    rows = []
    for feed, x in g[(g["rank"] == 1) & g["coherent"] & g["tradable"] & g["days_known"].isin([5, 6])
                     & (g["mid_rank_in_event"] == 1) & g["mid"].between(0.90, 0.98)].groupby("feed"):
        f = x.sort_values("days_known").groupby("event_id").head(1).copy()
        f["won"] = f["market_id"].map(won).astype(float)
        px, cost, pnl = [], [], []
        for r in f.itertuples(index=False):
            coef = data.TAKER_FEE_COEF if bool(r.fee_flag) else 0.0
            w = tape.walk(r.market_id, "yes", r.decision_time_utc, r.window_end_utc, 1.0, 100.0, 0.25, fee_coef=coef)
            px.append((w["cost_usd"] + w["fee_usd"]) / w["shares"] if w["shares"] > 0 else np.nan)
            cost.append(w["cost_usd"])
            pnl.append(w["shares"] * r.won - w["cost_usd"] - w["fee_usd"])
        f["walk_price_incl_fee"], f["walk_cost"], f["walk_pnl"] = px, cost, pnl
        n, w_ = len(f), int(f["won"].sum())
        cp = stats.binomtest(w_, n).proportion_ci(0.95, method="exact") if n else None
        t = f[f["walk_cost"] > 0]
        rows.append({"feed": feed, "n_events": n, "n_won": w_, "mean_mid": f["mid"].mean(),
                     "mean_quote_yes_buy": f["quote_yes_buy"].mean(),
                     "edge_vs_mid_c": 100 * (f["won"] - f["mid"]).mean(),
                     "win_rate_cp_lo": cp.low if cp else np.nan, "win_rate_cp_hi": cp.high if cp else np.nan,
                     "break_even_win_rate_at_quote": f["quote_yes_buy"].mean(),
                     "n_tape_walk": len(t), "mean_tape_walk_price_incl_fee": t["walk_price_incl_fee"].mean(),
                     "tape_walk_stake_usd": t["walk_cost"].sum(), "tape_walk_pnl_usd": t["walk_pnl"].sum()})
    return pd.DataFrame(rows)


def run_all(save: bool = True, log: bool = True) -> dict:
    """Reference predictors through the standard suite of ``backtest.report`` (same evaluate() calls as every
    model), plus the audit section 3 reproduction and the late-favourite reference."""
    from . import report
    res = {}
    write_variants()
    for name in ("baseline_mid", "baseline_rank_rule"):
        res[name] = report.run(name, log=log)
    tab, rows = audit_section3()
    tab_s, rows_s = audit_section3(strict=True, universe="listed_at_t")
    cmp_tab, diff = compare_with_audit(tab, rows)
    fav = late_favourite(grid_mod.load_grid(timing="base"))
    res.update(audit_table=cmp_tab, audit_rows=rows, audit_table_strict=tab_s, audit_rowdiff=diff, late_favourite=fav)
    if save:
        data.OUT.mkdir(parents=True, exist_ok=True)
        cmp_tab.to_csv(data.OUT / "baseline_audit_section3.csv", index=False)
        tab_s.to_csv(data.OUT / "baseline_audit_section3_strict.csv", index=False)
        rows.to_csv(data.OUT / "baseline_audit_section3_rows.csv", index=False)
        diff.to_csv(data.OUT / "baseline_audit_section3_rowdiff.csv", index=False)
        fav.to_csv(data.OUT / "baseline_late_favourite.csv", index=False)
    return res


def write_variants() -> None:
    """Reference predictions for every timing scenario (and the masked-cell variant on the base grid), in the layout
    ``backtest.report`` reads: models/baseline_{mid,rank_rule}/preds_variants/preds_<timing>_<policy>.parquet."""
    for timing in grid_mod.TIMINGS:
        g = grid_mod.load_grid(timing=timing)
        todo = [("baseline_mid", "keep", market_mid_preds(g)), ("baseline_rank_rule", "keep", rank_rule_preds(g))]
        if timing == "base":
            todo.append(("baseline_rank_rule", "mask", rank_rule_preds(g, approx_policy="mask")))
        for name, pol, df in todo:
            d = data.MODELS / name / "preds_variants"
            d.mkdir(parents=True, exist_ok=True)
            df.assign(timing=timing).to_parquet(d / f"preds_{timing}_{pol}.parquet", index=False)
            if timing == "base" and pol == "keep":
                df.to_parquet(data.MODELS / name / "preds.parquet", index=False)


if __name__ == "__main__":
    r = run_all(log="--no-log" not in __import__("sys").argv)
    with pd.option_context("display.width", 280, "display.max_columns", 60, "display.float_format", "{:.3f}".format):
        print("== audit section 3 reproduction (coherent books, mids)"); print(r["audit_table"].to_string(index=False))
        print("== late favourite"); print(r["late_favourite"].to_string(index=False))
        print("reference RESULTS.md: models/baseline_mid/RESULTS.md, models/baseline_rank_rule/RESULTS.md")
