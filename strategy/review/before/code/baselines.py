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

from . import data, pit, grid as grid_mod
from .evaluate import evaluate, Rule, format_report, KEYS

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
        rows.append({"event_id": eid, "week_key": m["week_key"], "k": k, "lag": lag, "decision_time_utc": t,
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
        tab.append({"days_known": k, "lag": lag, "n": len(d), "won": int(d["won"].sum()),
                    "mean_price": d["p_lead"].mean(), "edge_c": 100 * e.mean(), "ci_lo_c": 100 * lo, "ci_hi_c": 100 * hi,
                    "n_tape_fill": int((d["exec_source"] == "tape").sum()),
                    "edge_exec_net_c": 100 * ex.mean(), "exec_ci_lo_c": 100 * xlo, "exec_ci_hi_c": 100 * xhi})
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


def run_all(save: bool = True, log: bool = True) -> dict:
    g = grid_mod.load_grid()
    res = {}
    mid = market_mid_preds(g)
    rr = rank_rule_preds(g)
    if save:
        for name, df in (("baseline_mid", mid), ("baseline_rank_rule", rr)):
            d = data.MODELS / name
            d.mkdir(parents=True, exist_ok=True)
            df.to_parquet(d / "preds.parquet", index=False)
    res["mid"] = evaluate(mid, Rule(), model_name="baseline_mid", grid=g, log=log,
                          notes="reference: p_model = mid")
    res["rank_rule"] = evaluate(rr, Rule(), model_name="baseline_rank_rule", grid=g, log=log,
                                notes="reference: rank rule p_high 0.85/0.70, default Rule")
    rr_mask = rank_rule_preds(g, approx_policy="mask")
    res["rank_rule_mask_approx"] = evaluate(
        rr_mask, Rule(), model_name="baseline_rank_rule_mask_approx", grid=g, log=log,
        notes="sensitivity: rank rule with derived_approx stream cells masked (strict point-in-time)")
    res["mid_quote"] = evaluate(mid, Rule(trigger_on="quote"), model_name="baseline_mid", grid=g, log=log,
                                notes="reference: p_model = mid, trigger on decision-time quote")
    res["rank_rule_quote"] = evaluate(rr, Rule(trigger_on="quote"), model_name="baseline_rank_rule", grid=g, log=log,
                                      notes="reference: rank rule p_high 0.85/0.70, trigger on decision-time quote")
    tab, rows = audit_section3()
    tab_s, rows_s = audit_section3(strict=True, universe="listed_at_t")
    cmp_tab, diff = compare_with_audit(tab, rows)
    res.update(audit_table=cmp_tab, audit_rows=rows, audit_table_strict=tab_s, audit_rowdiff=diff)
    if save:
        data.OUT.mkdir(parents=True, exist_ok=True)
        cmp_tab.to_csv(data.OUT / "baseline_audit_section3.csv", index=False)
        tab_s.to_csv(data.OUT / "baseline_audit_section3_strict.csv", index=False)
        rows.to_csv(data.OUT / "baseline_audit_section3_rows.csv", index=False)
        diff.to_csv(data.OUT / "baseline_audit_section3_rowdiff.csv", index=False)
        for name in ("mid_quote", "rank_rule_quote", "rank_rule_mask_approx"):
            res[name]["trade_summary"].to_csv(data.OUT / f"baseline_{name}_trade_summary.csv", index=False)
            res[name]["trades"].to_csv(data.OUT / f"baseline_{name}_trades.csv", index=False)
        for name in ("mid", "rank_rule"):
            res[name]["prob_metrics"].to_csv(data.OUT / f"baseline_{name}_prob_metrics.csv", index=False)
            res[name]["calibration"].to_csv(data.OUT / f"baseline_{name}_calibration.csv", index=False)
            res[name]["trade_summary"].to_csv(data.OUT / f"baseline_{name}_trade_summary.csv", index=False)
            res[name]["trades"].to_csv(data.OUT / f"baseline_{name}_trades.csv", index=False)
    return res


if __name__ == "__main__":
    r = run_all()
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.float_format", "{:.3f}".format):
        print("== baseline (a) market mid"); print(format_report(r["mid"]))
        print("== baseline (b) rank rule"); print(format_report(r["rank_rule"]))
        print("== audit section 3 reproduction (coherent books, mids)"); print(r["audit_table"].to_string(index=False))
        print("== strict (convention 8.6, leader among songs listed at t)"); print(r["audit_table_strict"].to_string(index=False))
        d = r["audit_rowdiff"]
        if len(d):
            both = d[d["_merge"] == "both"]
            print("rows ours", int((d["_merge"] != "right_only").sum()), "audit", int((d["_merge"] != "left_only").sum()),
                  "both", len(both), "same leader", int(both["same_leader"].sum()),
                  "same coh", int(both["same_coh"].sum()),
                  "median |price diff|", float(both["abs_price_diff"].median()),
                  "rows |price diff|>0.02", int((both["abs_price_diff"] > 0.02).sum()))
