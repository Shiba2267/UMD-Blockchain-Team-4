"""Leakage and holdout-seal tests.

Run from ``strategy/``:   python -m backtest.tests.test_leakage      (plain runner, no pytest needed)
or                        python -m pytest backtest/tests -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backtest import data, pit, grid as grid_mod, fills as fills_mod          # noqa: E402
from backtest.data import HoldoutSealedError, HOLDOUT_UNLOCK  # noqa: E402
from backtest.evaluate import evaluate, Rule              # noqa: E402

N_SAMPLE = 200
SEED = 4242
# independent restatement of the rule (audit 8.5), deliberately not imported from pit.py
LAG = {"fast": pd.Timedelta(days=1, hours=14, minutes=15), "kworb": pd.Timedelta(days=1, hours=20)}


def _grid():
    return grid_mod.load_grid()


def _sample_points(n=N_SAMPLE):
    g = _grid()
    pts = g.drop_duplicates(["event_id", "feed", "days_known"])
    return pts.sample(min(n, len(pts)), random_state=SEED)


def test_streams_known_no_future_cells():
    n_cells = 0
    for r in _sample_points().itertuples(index=False):
        t = r.decision_time_utc
        sk = pit.streams_known(r.event_id, t, r.feed)
        if sk.empty:
            assert r.days_known == 0, "no stream rows although days_known > 0"
            continue
        recomputed = sk["stream_date"] + LAG[r.feed]
        assert (recomputed <= t).all(), f"future cell: event {r.event_id} {r.feed} dk={r.days_known}"
        assert (sk["knowable_time_utc"] == recomputed).all()
        assert (sk["knowable_time_utc"] <= t).all()
        assert sk["stream_date"].between(r.tracking_week_fri, r.tracking_week_thu).all()
        assert sk["stream_date"].nunique() == r.days_known, "days in view differ from days_known"
        # the first unknown day must really be absent
        nxt = r.tracking_week_fri + pd.Timedelta(days=int(r.days_known))
        assert not (sk["stream_date"] >= nxt).any()
        masked = pit.streams_known(r.event_id, t, r.feed, approx_policy="mask")
        assert masked["pit_safe"].all() and not masked["flag"].eq("derived_approx").any()
        assert len(masked) == len(sk)
        # pit_safe is False exactly on derived_approx cells and on restated cells (value solved from the final
        # weekly total where the print differed)
        restated = sk["quality"].astype(str).str.contains("repaired_kworb_merged_ids") \
            & ~sk["quality"].astype(str).str.contains("as_published_by_kworb")
        assert ((~sk["pit_safe"]) == (sk["flag"].eq("derived_approx") | restated)).all()
        # no explicit "missing" row for a song that is not listed at t (it would reveal a later listing)
        assert not (sk["flag"].eq("missing") & ~sk["is_listed"]).any()
        n_cells += len(sk)
    assert n_cells > 0
    return n_cells


def test_streams_known_random_times():
    """Arbitrary decision times (not on the grid), both feeds."""
    rng = np.random.default_rng(SEED)
    ev = data.load_events()
    for _ in range(120):
        e = ev.iloc[int(rng.integers(len(ev)))]
        t = e["tracking_week_fri"] + pd.Timedelta(minutes=int(rng.integers(0, 9 * 24 * 60)))
        feed = ("fast", "kworb")[int(rng.integers(2))]
        sk = pit.streams_known(e["event_id"], t, feed)
        if len(sk):
            assert (sk["stream_date"] + LAG[feed] <= t).all()
        assert sk["stream_date"].nunique() == pit.days_known_at(e["tracking_week_fri"], t, feed)
        wtd = pit.week_to_date(e["event_id"], t, feed)
        if len(wtd):
            assert (wtd["n_present"] <= wtd["n_days_known"]).all()


def test_history_strictly_before_week_and_knowable():
    for r in _sample_points(40).itertuples(index=False):
        t = r.decision_time_utc
        h = pit.daily_history(t, r.feed, event=r.event_id)
        assert (h["stream_date"] < r.tracking_week_fri).all()
        assert (h["stream_date"] + LAG[r.feed] <= t).all()
        assert not h["is_holdout_week"].any()
        w = pit.weekly_history(t, event=r.event_id)
        assert (w["week_end_thursday"] < r.tracking_week_fri).all()
        assert (w["week_end_thursday"] + pd.Timedelta(days=2) <= t).all()
        hol = pit.holiday_history(t, r.feed)
        assert (hol["stream_date"] + LAG[r.feed] <= t).all()
    # without an event the in-week days are included but still only the knowable ones
    r = _sample_points(1).iloc[0]
    h = pit.daily_history(r["decision_time_utc"], r["feed"])
    assert (h["stream_date"] + LAG[r["feed"]] <= r["decision_time_utc"]).all()


def test_grid_is_point_in_time_and_has_no_outcomes():
    g = _grid()
    assert not g["is_holdout"].any()
    assert not (set(g["event_id"]) & data.holdout_event_ids())
    assert "won" not in g.columns and "winner_label" not in g.columns
    assert not [c for c in g.columns if "jump" in c or "later" in c], "ex-post reporting columns must stay out of the grid"
    assert (g["tradable_from_utc"] <= g["decision_time_utc"]).all()
    m = g["mid_ts_utc"].notna()
    assert (g.loc[m, "mid_ts_utc"] <= g.loc[m, "decision_time_utc"]).all()
    assert (g["window_end_utc"] >= g["decision_time_utc"]).all()
    assert (g["window_end_utc"] <= g["decision_time_utc"] + pd.Timedelta(minutes=60)).all()
    c = g[g["coherent"]]
    assert c["sum_mid_listed"].between(0.90, 1.10).all()
    for r in g.drop_duplicates(["event_id", "feed", "days_known"]).itertuples(index=False):
        assert pit.days_known_at(r.tracking_week_fri, r.decision_time_utc, r.feed) == r.days_known


def _holdout_preds():
    ids = sorted(data.holdout_event_ids())
    assert ids, "no holdout events found - the seal cannot be tested"
    mm = pd.read_csv(data.PATHS["market_master"], usecols=["event_id", "market_id"])
    mm = mm[mm["event_id"].isin(ids)].head(5)
    return pd.DataFrame({"event_id": mm["event_id"].to_numpy(), "market_id": mm["market_id"].to_numpy(),
                         "feed": "fast", "days_known": 1, "p_model": 0.5})


def _raises(fn, exc=HoldoutSealedError):
    try:
        fn()
    except exc:
        return True
    return False


def test_holdout_scoring_raises():
    hp = _holdout_preds()
    assert _raises(lambda: evaluate(hp, Rule(), log=False))
    assert _raises(lambda: evaluate(hp, Rule(), log=False, holdout_unlock="please"))
    # mixed train + holdout predictions are refused as well
    g = _grid()
    mixed = pd.concat([g[["event_id", "market_id", "feed", "days_known"]].head(20).assign(p_model=0.5), hp])
    assert _raises(lambda: evaluate(mixed, Rule(), log=False))


def test_holdout_data_is_sealed_everywhere():
    hid = sorted(data.holdout_event_ids())
    e = hid[0]
    assert _raises(lambda: pit.streams_known(e, "2026-12-01 00:00", "fast"))
    assert _raises(lambda: pit.week_to_date(e, "2026-12-01 00:00", "kworb"))
    assert _raises(lambda: data.get_event(e))
    assert _raises(lambda: grid_mod.snapshot(pd.DataFrame({"event_id": [e],
                                                           "decision_time_utc": [pd.Timestamp("2026-12-01")]})))
    assert _raises(lambda: grid_mod.build_grid(save=False, holdout_unlock="nope"))
    assert not data.load_events()["is_holdout"].any()
    assert not data.load_markets()["is_holdout"].any()
    assert not (set(data.load_outcomes()["event_id"]) & set(hid))
    sealed_markets = data._sealed_market_ids()
    assert not (set(data.load_prices("10m")["market_id"].unique()) & sealed_markets)
    assert not (set(data.load_tape()["event_id"].unique()) & set(hid))
    ev = data.load_events(include_holdout=True, include_unresolved=True)
    assert ev.loc[ev["is_holdout"], ["winner_label", "other_won", "resolution_time_utc"]].isna().all().all()
    mk = data.load_markets(include_holdout=True, include_unresolved=True)
    assert mk.loc[mk["is_holdout"], "won"].isna().all()
    # far-future decision time must not expose holdout-week streams through the history functions
    h = pit.daily_history("2027-01-01", "fast")
    assert not h["is_holdout_week"].any()
    assert h["stream_date"].max() <= pd.Timestamp("2026-11-12")
    w = pit.weekly_history("2027-01-01")
    assert w["week_end_thursday"].max() <= pd.Timestamp("2026-11-12")


def test_mid_baseline_scores_equal_to_market():
    g = _grid()
    x = g[g["tradable"] & g["mid"].notna()]
    p = x[["event_id", "market_id", "feed", "days_known"]].assign(p_model=x["mid"].clip(0, 1).to_numpy())
    res = evaluate(p, Rule(trigger_on="quote"), log=False, n_boot=50, grid=g)
    pm = res["prob_metrics"]
    assert np.allclose(pm["logloss_diff"], 0) and np.allclose(pm["brier_diff"], 0)
    assert len(res["trades"]) == 0, "p_model = mid must never beat mid + half spread by a positive threshold"
    assert not res["meta"]["holdout_run"]


def test_pit_review_fixes():
    """Rule-level leaks found by the review (2026-12-07)."""
    # (1) weekly chart of a late-published week is not knowable before that week's event resolved (+1 day for the
    #     late-chart "Other" resolution): week ending 2026-03-05, event resolved 2026-03-08 07:19
    for t in ("2026-03-07 12:00", "2026-03-07 20:15", "2026-03-08 20:15"):
        w = pit.weekly_history(t)
        assert w["week_end_thursday"].max() < pd.Timestamp("2026-03-05"), t
    assert pit.weekly_history("2026-03-09 08:00")["week_end_thursday"].max() == pd.Timestamp("2026-03-05")
    assert pit.weekly_history("2026-03-14 00:30")["week_end_thursday"].max() == pd.Timestamp("2026-03-05")
    assert (pit.weekly_history("2026-06-20 12:00")["knowable_time_utc"] <= pd.Timestamp("2026-06-20 12:00")).all()
    # (2) derived_approx history cells whose interpolation window (week end + 14 days) is not yet knowable are
    #     not point-in-time: flagged under "keep", absent under "mask"
    n_flagged = 0
    for r in _sample_points(40).itertuples(index=False):
        t = r.decision_time_utc
        hk = pit.daily_history(t, r.feed, event=r.event_id, start=r.tracking_week_fri - pd.Timedelta(days=21))
        hm = pit.daily_history(t, r.feed, event=r.event_id, start=r.tracking_week_fri - pd.Timedelta(days=21),
                               approx_policy="mask")
        ap = hk["flag"].eq("derived_approx")
        young = hk["week_end_thursday"] + pd.Timedelta(days=14) + LAG[r.feed] > t
        assert not hk.loc[ap & young, "pit_safe"].any()
        assert hk.loc[ap & ~young, "pit_safe"].all()
        am = hm["flag"].eq("derived_approx")
        assert not (am & (hm["week_end_thursday"] + pd.Timedelta(days=14) + LAG[r.feed] > t)).any()
        n_flagged += int((ap & young).sum())
    assert n_flagged > 0
    # (3) the one restated cell (2025-12-24 Last Christmas, solved from the final weekly total)
    for feed in ("fast", "kworb"):
        sk = pit.streams_known(111963, "2025-12-25 21:00", feed)
        c = sk[(sk["song_key"] == "lastchristmas|wham") & (sk["stream_date"] == "2025-12-24")].iloc[0]
        if feed == "fast":
            assert int(c["streams"]) == 22664241 and not bool(c["pit_safe"])
        else:
            assert int(c["streams"]) == 24488959 and bool(c["pit_safe"])
        m = pit.streams_known(111963, "2025-12-25 21:00", feed, approx_policy="mask")
        c = m[(m["song_key"] == "lastchristmas|wham") & (m["stream_date"] == "2025-12-24")].iloc[0]
        assert int(c["streams"]) == 24488959 and bool(c["pit_safe"])
    # (4) event 290185, days_known 1: Lemon Pound Cake was listed later in the week; no row may reveal that
    g = _grid()
    r = g[(g["event_id"] == 290185) & (g["feed"] == "fast") & (g["days_known"] == 1)].iloc[0]
    sk = pit.streams_known(290185, r["decision_time_utc"], "fast")
    assert not (sk["flag"].eq("missing") & ~sk["is_listed"]).any()


def test_timing_scenarios_keep_the_information_set():
    base = grid_mod.decision_points(timing="base")
    for name in grid_mod.TIMINGS:
        pts = grid_mod.decision_points(timing=name)
        ev = data.load_events().set_index("event_id")["tracking_week_fri"]
        for r in pts.sample(150, random_state=SEED).itertuples(index=False):
            assert pit.days_known_at(ev[r.event_id], r.decision_time_utc, r.feed) == r.days_known, name
        assert (pts["decision_time_utc"] >= base["decision_time_utc"]).all()


def test_cost_table_has_no_holdout_books_and_is_frozen():
    st = grid_mod.spread_table()
    assert grid_mod.SPREAD_TABLE_PATH.exists()
    b = data.load_books()
    ok = b[(b["book_state"] == "two_sided") & (~b["is_other"].astype(bool)) & (~b["is_placeholder"].astype(bool))
           & (b["spread"] <= 0.5)]
    n_all = ok["token_id"].nunique()
    n_non_global = ok.loc[ok["family"] != "spotify_global", "token_id"].nunique()
    sealed = data.holdout_event_ids()
    assert not (set(ok.loc[ok["family"] != "spotify_global", "event_id"].astype(int)) & sealed)
    assert st["n_tokens"].sum() <= n_non_global < n_all
    for c in ("half_spread_buy_pre", "half_spread_buy_post"):
        assert (st[c] >= st["book_half_spread"] - 1e-12).all()


def _raw_tape():
    t = pd.read_parquet(data.PATHS["tape"])
    t = t[(t["family"] == "spotify_global") & t["is_taker"] & ~t["event_id"].isin(data.holdout_event_ids())].copy()
    t["ts_utc"] = t["ts_utc"].astype("datetime64[ns]")
    return t.sort_values("ts_utc", kind="stable")


def _manual_walk(rows, price_col, t0, t1, limit, stake, part):
    w = rows[(rows["ts_utc"] >= t0) & (rows["ts_utc"] < t1) & (rows[price_col] < limit)]
    cost = shares = 0.0
    for r in w.itertuples(index=False):
        px = getattr(r, price_col)
        take = min(part * r.size_shares, (stake - cost) / px)
        if take <= 0:
            break
        cost += take * px
        shares += take
    return cost, shares


def test_fills_reprice_from_raw_tape_yes_and_no():
    """Every simulated position, Yes and No side, is recomputed from the raw tape with independent code:
    Yes buy = taker BUY Yes / SELL No at the Yes-equivalent price; No buy = taker BUY No / SELL Yes at the No
    price. Fills are never earlier than the decision time, never above the limit, never above the stake."""
    g = _grid()
    x = g[g["tradable"] & g["mid"].notna()]
    rng = np.random.default_rng(SEED)
    p = x[["event_id", "market_id", "feed", "days_known"]].assign(
        p_model=np.clip(x["mid"].to_numpy() + rng.normal(0, 0.15, len(x)), 0.001, 0.999))
    raw = _raw_tape()
    raw["p_yes"] = np.where(raw["outcome"] == "Yes", raw["price_token"], 1.0 - raw["price_token"])
    raw["p_no"] = 1.0 - raw["p_yes"]
    adds_yes = ((raw["side"] == "BUY") & (raw["outcome"] == "Yes")) | ((raw["side"] == "SELL") & (raw["outcome"] == "No"))
    by = {"yes": {k: v for k, v in raw[adds_yes].groupby("market_id")},
          "no": {k: v for k, v in raw[~adds_yes].groupby("market_id")}}
    n_checked = {"yes": 0, "no": 0}
    for trig in ("exec", "quote"):
        res = evaluate(p, Rule(threshold=0.03, trigger_on=trig, side="both", allow_no_tape_fill=True), log=False,
                       n_boot=0, grid=g)
        tr = res["trades"]
        assert len(tr) > 20 and set(tr["side"]) == {"yes", "no"}
        assert (tr["cost_usd"] <= 100 + 1e-9).all()
        tp = tr[tr["exec_source"] == "tape"]
        assert (tp["price"] < tp["limit_price"]).all()
        assert (tp["first_fill_utc"] >= tp["decision_time_utc"]).all()
        assert (tp["first_fill_utc"] < tp["decision_time_utc"] + pd.Timedelta(minutes=60)).all()
        if trig == "quote":
            assert (tr["quote"] < tr["limit_price"]).all()
        fb = tr[tr["exec_source"] != "tape"]
        assert np.allclose(fb["price"], fb["quote"]) and (fb["cost_usd"] <= 25 + 1e-9).all()
        gk = g.set_index(["event_id", "market_id", "feed", "days_known"])
        for r in tp.itertuples(index=False):
            gr = gk.loc[(r.event_id, r.market_id, r.feed, r.days_known)]
            rows = by[r.side].get(r.market_id)
            cost, shares = _manual_walk(rows, "p_yes" if r.side == "yes" else "p_no", gr["decision_time_utc"],
                                        gr["window_end_utc"], r.limit_price, 100.0, 0.25)
            assert abs(cost - r.cost_usd) < 1e-6 and abs(shares - r.shares) < 1e-6, (r.side, r.market_id)
            payoff = shares * (float(r.won) if r.side == "yes" else 1.0 - float(r.won))
            assert abs(payoff - r.cost_usd - r.fee_usd - r.pnl_usd) < 1e-6
            n_checked[r.side] += 1
        for r in fb.itertuples(index=False):                   # fills without a print need prior two-sided flow
            gr = gk.loc[(r.event_id, r.market_id, r.feed, r.days_known)]
            assert gr["n_taker_buy_prior24h"] > 0 and gr["n_taker_sell_prior24h"] > 0
            assert (r.mid if r.side == "yes" else 1 - r.mid) >= 0.05
    assert n_checked["yes"] > 5 and n_checked["no"] > 5, n_checked
    return f"{n_checked['yes']} Yes and {n_checked['no']} No tape positions repriced"


def test_no_interval_below_ten_weeks():
    g = _grid()
    x = g[g["tradable"] & g["mid"].notna()]
    rng = np.random.default_rng(SEED + 1)
    p = x[["event_id", "market_id", "feed", "days_known"]].assign(
        p_model=np.clip(x["mid"].to_numpy() + rng.normal(0, 0.15, len(x)), 0.001, 0.999))
    res = evaluate(p, Rule(trigger_on="exec", allow_no_tape_fill=True), log=False, n_boot=200, grid=g)
    ts, pm = res["trade_summary"], res["prob_metrics"]
    small = ts["n_weeks"] < 10
    assert small.any() and (~small).any()
    for c in ("pnl_per_dollar_lo", "pnl_per_share_lo", "pnl_usd_lo", "pnl_per_dollar_boot_lo"):
        assert ts.loc[small, c].isna().all()
    assert ts.loc[~small & (ts["n_trades"] > 0), "pnl_per_dollar_lo"].notna().all()
    assert pm.loc[pm["n_weeks"] < 10, "logloss_diff_lo"].isna().all()
    assert "both" in set(pm["feed"]) and pm["is_primary"].sum() == 1
    assert {"ex_largest_market", "ex_2_most_influential_weeks", "ex_largest_position"} <= set(ts["segment"])


TESTS = [test_streams_known_no_future_cells, test_streams_known_random_times,
         test_history_strictly_before_week_and_knowable, test_grid_is_point_in_time_and_has_no_outcomes,
         test_holdout_scoring_raises, test_holdout_data_is_sealed_everywhere,
         test_mid_baseline_scores_equal_to_market, test_pit_review_fixes,
         test_timing_scenarios_keep_the_information_set, test_cost_table_has_no_holdout_books_and_is_frozen,
         test_fills_reprice_from_raw_tape_yes_and_no, test_no_interval_below_ten_weeks]

if __name__ == "__main__":
    failed = 0
    for t in TESTS:
        try:
            out = t()
            print(f"PASS {t.__name__}" + (f"  ({out}{' stream cells checked' if isinstance(out, int) else ''})" if out else ""))
        except Exception as e:  # noqa: BLE001
            failed += 1
            import traceback
            print(f"FAIL {t.__name__}: {e!r}")
            traceback.print_exc()
    print(f"{len(TESTS) - failed}/{len(TESTS)} tests passed")
    sys.exit(1 if failed else 0)
