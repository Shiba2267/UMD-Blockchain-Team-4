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

from backtest import data, pit, grid as grid_mod          # noqa: E402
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
        assert (sk["pit_safe"] == ~sk["flag"].eq("derived_approx")).all()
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


TESTS = [test_streams_known_no_future_cells, test_streams_known_random_times,
         test_history_strictly_before_week_and_knowable, test_grid_is_point_in_time_and_has_no_outcomes,
         test_holdout_scoring_raises, test_holdout_data_is_sealed_everywhere,
         test_mid_baseline_scores_equal_to_market]

if __name__ == "__main__":
    failed = 0
    for t in TESTS:
        try:
            out = t()
            print(f"PASS {t.__name__}" + (f"  ({out} stream cells checked)" if out else ""))
        except Exception as e:  # noqa: BLE001
            failed += 1
            import traceback
            print(f"FAIL {t.__name__}: {e!r}")
            traceback.print_exc()
    print(f"{len(TESTS) - failed}/{len(TESTS)} tests passed")
    sys.exit(1 if failed else 0)
