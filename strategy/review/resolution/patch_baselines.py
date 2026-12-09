p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/baselines.py"
s = open(p, encoding="utf-8").read()
def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:70])
    s = s.replace(old, new)

rep('''from . import data, pit, grid as grid_mod
from .evaluate import evaluate, Rule, format_report, KEYS
''', '''from scipy import stats

from . import data, pit, grid as grid_mod, fills as fills_mod
from .evaluate import evaluate, Rule, format_report, KEYS, HOLIDAY_WEEKS, MIN_CLUSTERS_CI
''')

# audit rows: tape walk price
rep('''    won = data.load_outcomes().set_index("market_id")["won"]
    allm = data.load_markets()
    rows = []
''', '''    won = data.load_outcomes().set_index("market_id")["won"]
    allm = data.load_markets()
    tape = fills_mod.tape_index()
    rows = []
''')
rep('''        fav = s.sort_values("mid", ascending=False).iloc[0]
        rows.append({"event_id": eid, "week_key": m["week_key"], "k": k, "lag": lag, "decision_time_utc": t,''',
    '''        fav = s.sort_values("mid", ascending=False).iloc[0]
        # what $100 could actually have bought: first taker fills after t, 25% of each, no price limit
        coef = data.TAKER_FEE_COEF if bool(m["fee_flag"]) else 0.0
        f = tape.walk(int(m["market_id"]), "yes", t, m["window_end_utc"], 1.0, 100.0, 0.25, fee_coef=coef)
        w_price = f["cost_usd"] / f["shares"] if f["shares"] > 0 else np.nan
        w_fee = f["fee_usd"] / f["shares"] if f["shares"] > 0 else np.nan
        rows.append({"event_id": eid, "week_key": m["week_key"], "fee_regime": m["fee_regime"],
                     "walk_price": w_price, "walk_fee_per_share": w_fee, "walk_cost_usd": f["cost_usd"],
                     "walk_pnl_usd": (f["shares"] * int(bool(won[m["market_id"]])) - f["cost_usd"] - f["fee_usd"]),
                     "k": k, "lag": lag, "decision_time_utc": t,''')
rep('''        lo, hi = _boot_ci(e)
        xlo, xhi = _boot_ci(ex)
        tab.append({"days_known": k, "lag": lag, "n": len(d), "won": int(d["won"].sum()),
                    "mean_price": d["p_lead"].mean(), "edge_c": 100 * e.mean(), "ci_lo_c": 100 * lo, "ci_hi_c": 100 * hi,
                    "n_tape_fill": int((d["exec_source"] == "tape").sum()),
                    "edge_exec_net_c": 100 * ex.mean(), "exec_ci_lo_c": 100 * xlo, "exec_ci_hi_c": 100 * xhi})
    return pd.DataFrame(tab), rows''', '''        lo, hi = _boot_ci(e)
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
    return pd.DataFrame(tab), rows''')

a = s.index("def run_all(")
s = s[:a] + '''def late_favourite(g: pd.DataFrame | None = None) -> pd.DataFrame:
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


# Rules run for every reference predictor (and, through backtest/report.py, for every model)
def reference_rules() -> dict:
    return {"primary": Rule(),                                            # quote trigger, tape fills only
            "exec": Rule(trigger_on="exec"),
            "quote_fallback": Rule(allow_no_tape_fill=True),
            "exec_fallback": Rule(trigger_on="exec", allow_no_tape_fill=True)}


def run_all(save: bool = True, log: bool = True) -> dict:
    g = grid_mod.load_grid()
    res = {}
    mid = market_mid_preds(g)
    rr = rank_rule_preds(g)
    rr_mask = rank_rule_preds(g, approx_policy="mask")
    if save:
        for name, df in (("baseline_mid", mid), ("baseline_rank_rule", rr), ("baseline_rank_rule_mask", rr_mask)):
            d = data.MODELS / name
            d.mkdir(parents=True, exist_ok=True)
            df.to_parquet(d / "preds.parquet", index=False)
    for rn, rule in reference_rules().items():
        res[f"mid_{rn}"] = evaluate(mid, rule, model_name="baseline_mid", grid=g, log=log,
                                    notes=f"reference: p_model = mid, rule {rn}")
        res[f"rank_rule_{rn}"] = evaluate(rr, rule, model_name="baseline_rank_rule", grid=g, log=log,
                                          notes=f"reference: rank rule p_high 0.85/0.70, rule {rn}")
    res["rank_rule_mask_approx"] = evaluate(
        rr_mask, Rule(allow_no_tape_fill=True), model_name="baseline_rank_rule_mask_approx", grid=g, log=log,
        notes="sensitivity: rank rule with not-point-in-time stream cells masked, rule quote_fallback")
    tab, rows = audit_section3()
    tab_s, rows_s = audit_section3(strict=True, universe="listed_at_t")
    cmp_tab, diff = compare_with_audit(tab, rows)
    fav = late_favourite(g)
    res.update(audit_table=cmp_tab, audit_rows=rows, audit_table_strict=tab_s, audit_rowdiff=diff, late_favourite=fav)
    if save:
        data.OUT.mkdir(parents=True, exist_ok=True)
        cmp_tab.to_csv(data.OUT / "baseline_audit_section3.csv", index=False)
        tab_s.to_csv(data.OUT / "baseline_audit_section3_strict.csv", index=False)
        rows.to_csv(data.OUT / "baseline_audit_section3_rows.csv", index=False)
        diff.to_csv(data.OUT / "baseline_audit_section3_rowdiff.csv", index=False)
        fav.to_csv(data.OUT / "baseline_late_favourite.csv", index=False)
        ts, tr = [], []
        for k, r in res.items():
            if isinstance(r, dict) and "trade_summary" in r:
                ts.append(r["trade_summary"].assign(run=k))
                tr.append(r["trades"].assign(run=k))
        pd.concat(ts, ignore_index=True).to_csv(data.OUT / "baseline_trade_summary.csv", index=False)
        pd.concat(tr, ignore_index=True).to_csv(data.OUT / "baseline_trades.csv", index=False)
        for name in ("mid", "rank_rule"):
            res[f"{name}_primary"]["prob_metrics"].to_csv(data.OUT / f"baseline_{name}_prob_metrics.csv", index=False)
            res[f"{name}_primary"]["calibration"].to_csv(data.OUT / f"baseline_{name}_calibration.csv", index=False)
            res[f"{name}_primary"]["later_mid"].to_csv(data.OUT / f"baseline_{name}_later_mid.csv", index=False)
    return res


if __name__ == "__main__":
    r = run_all()
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.float_format", "{:.3f}".format):
        for k, v in r.items():
            if isinstance(v, dict) and "trade_summary" in v:
                print("==", k); print(format_report(v, max_rows=12))
        print("== audit section 3 reproduction (coherent books, mids)"); print(r["audit_table"].to_string(index=False))
        print("== late favourite"); print(r["late_favourite"].to_string(index=False))
'''
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
