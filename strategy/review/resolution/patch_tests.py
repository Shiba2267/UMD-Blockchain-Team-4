p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/tests/test_leakage.py"
s = open(p, encoding="utf-8").read()
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
rep('''from backtest import data, pit, grid as grid_mod          # noqa: E402''', '''from backtest import data, pit, grid as grid_mod, fills as fills_mod          # noqa: E402''')
rep('''        assert (sk["pit_safe"] == ~sk["flag"].eq("derived_approx")).all()
''', '''        # pit_safe is False exactly on derived_approx cells and on restated cells (value solved from the final
        # weekly total where the print differed)
        restated = sk["quality"].astype(str).str.contains("repaired_kworb_merged_ids") \\
            & ~sk["quality"].astype(str).str.contains("as_published_by_kworb")
        assert ((~sk["pit_safe"]) == (sk["flag"].eq("derived_approx") | restated)).all()
        # no explicit "missing" row for a song that is not listed at t (it would reveal a later listing)
        assert not (sk["flag"].eq("missing") & ~sk["is_listed"]).any()
''')
a = s.index("TESTS = [")
new_tests = '''def test_pit_review_fixes():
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
        assert (fb["price"] == fb["quote"]).all() and (fb["cost_usd"] <= 25 + 1e-9).all()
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


'''
s = s[:a] + new_tests + s[a:]
rep('''TESTS = [test_streams_known_no_future_cells, test_streams_known_random_times,
         test_history_strictly_before_week_and_knowable, test_grid_is_point_in_time_and_has_no_outcomes,
         test_holdout_scoring_raises, test_holdout_data_is_sealed_everywhere,
         test_mid_baseline_scores_equal_to_market]''', '''TESTS = [test_streams_known_no_future_cells, test_streams_known_random_times,
         test_history_strictly_before_week_and_knowable, test_grid_is_point_in_time_and_has_no_outcomes,
         test_holdout_scoring_raises, test_holdout_data_is_sealed_everywhere,
         test_mid_baseline_scores_equal_to_market, test_pit_review_fixes,
         test_timing_scenarios_keep_the_information_set, test_cost_table_has_no_holdout_books_and_is_frozen,
         test_fills_reprice_from_raw_tape_yes_and_no, test_no_interval_below_ten_weeks]''')
rep('''            print(f"PASS {t.__name__}" + (f"  ({out} stream cells checked)" if out else ""))''',
    '''            print(f"PASS {t.__name__}" + (f"  ({out}{' stream cells checked' if isinstance(out, int) else ''})" if out else ""))''')
rep('''    assert "won" not in g.columns and "winner_label" not in g.columns''', '''    assert "won" not in g.columns and "winner_label" not in g.columns
    assert not [c for c in g.columns if "jump" in c or "later" in c], "ex-post reporting columns must stay out of the grid"''')
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
