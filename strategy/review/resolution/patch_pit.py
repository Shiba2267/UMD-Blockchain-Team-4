import re, io
p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/pit.py"
s = open(p, encoding="utf-8").read()

# ---- 1. weekly knowability -------------------------------------------------------------------
old = s[s.index("# Weekly chart of the week ending Thursday W"):s.index("APPROX_POLICIES = ")]
new = '''# Weekly chart of the week ending Thursday W: knowable from max(W + 2 days = Saturday 00:00 UTC, resolution time of
# that week's Polymarket event). Events normally resolve Friday ~17:30 UTC (the chart is out by then), so the
# Saturday floor binds. When Spotify published late the event resolved late (week ending 2026-03-12: Saturday
# 01:26) or resolved "Other" at the deadline with NO chart yet (week ending 2026-03-05, resolved Sunday 07:19):
# for a late-chart week the chart is assumed public one further day after the resolution (not observed).
WEEKLY_LAG = pd.Timedelta(days=2)
LATE_CHART_EXTRA = pd.Timedelta(days=1)
# derived_approx cells of the week starting Friday F were interpolated with the song's own series and reference
# songs up to F+20 (scripts/gapfill/g04_d_build.py: window i0-14 .. i0+21). They use nothing from the future only
# once day F+20 = week_end + 14 days is itself knowable.
APPROX_ANCHOR_LAG = pd.Timedelta(days=14)


def weekly_knowable_time(week_end_thursday, holdout_unlock=None):
    """UTC time from which the weekly chart of the week ending ``week_end_thursday`` (scalar or Series) is treated
    as public: max(week_end + 2 days, resolution time of that week's Polymarket events [+1 day if the event
    resolved on the late-chart rule]). Weeks without an event: week_end + 2 days. A week whose event is not
    resolved (or is sealed) is not knowable (NaT)."""
    scalar = not isinstance(week_end_thursday, pd.Series)
    w = pd.Series([pd.Timestamp(week_end_thursday).normalize()]) if scalar else pd.to_datetime(week_end_thursday)
    ev = data.load_events(include_holdout=True, holdout_unlock=holdout_unlock, include_unresolved=True)
    res = ev["resolution_time_utc"] + LATE_CHART_EXTRA.to_timedelta64() * ev["late_chart_flag"].fillna(False).astype(bool).to_numpy()
    by_week = pd.DataFrame({"week_key": ev["week_key"], "res": res, "open": ev["resolution_time_utc"].isna()})
    agg = by_week.groupby("week_key").agg(res=("res", "max"), any_open=("open", "max"))
    floor = w + WEEKLY_LAG
    r = w.map(agg["res"])
    open_ = w.map(agg["any_open"]).fillna(False).astype(bool)
    out = floor.where(r.isna() | (floor >= r), r)
    out = out.where(~open_, pd.NaT)
    return out.iloc[0] if scalar else out


def _listed_first_time(holdout_unlock=None) -> pd.Series:
    """song_key -> first time ANY spotify_global market for that song had a price (sealed markets excluded unless
    unlocked). Used to hide panel rows that exist only because a song is listed later."""
    unlocked = holdout_unlocked(holdout_unlock)
    mk = data.load_markets(include_holdout=unlocked, holdout_unlock=holdout_unlock, include_unresolved=unlocked)
    mk = mk.dropna(subset=["song_key", "tradable_from_utc"])
    return mk.groupby("song_key")["tradable_from_utc"].min()


'''
s = s.replace(old, new)

# ---- 2. approx policy: restated cells ----------------------------------------------------------
old = s[s.index("def _apply_approx_policy"):s.index("def _check_feed")]
new = '''def _apply_approx_policy(wk: pd.DataFrame, approx_policy: str, used_published=None) -> pd.DataFrame:
    """Cells whose value is not strictly point-in-time.

    ``derived_approx``: the week total is exact but the day split was interpolated using the weekly chart total
    and the song's later days, i.e. information from AFTER the day became public. "keep" leaves the value
    (``pit_safe`` False); "mask" turns the cell into a ``missing`` row.

    Restated cells (``streams_kworb_published`` differs from ``streams``; one cell, 2025-12-24 Last Christmas):
    the panel value was solved from the final weekly total, which nobody had that day. Where the returned value
    is that repaired one, "keep" marks it ``pit_safe`` False and "mask" replaces it by the value that was actually
    printed. ``used_published`` = boolean mask of rows already carrying the printed value."""
    if approx_policy not in APPROX_POLICIES:
        raise ValueError(f"approx_policy must be one of {APPROX_POLICIES}")
    wk = wk.copy()
    is_approx = wk["flag"].eq("derived_approx")
    wk["pit_safe"] = ~is_approx
    if "streams_kworb_published" in wk.columns:
        pub = wk["streams_kworb_published"]
        restated = pub.notna() & wk["streams"].notna() & (pub.astype("float64") != wk["streams"].astype("float64"))
        if used_published is not None:
            restated &= ~used_published
        if restated.any():
            if approx_policy == "mask":
                wk["streams"] = wk["streams"].astype("Int64").where(~restated, pub.astype("Int64"))
                wk.loc[restated, "quality"] = wk.loc[restated, "quality"].astype(str) + "|as_published_by_kworb"
            else:
                wk.loc[restated, "pit_safe"] = False
    if approx_policy == "mask" and is_approx.any():
        below = wk["quality"].astype(str).str.contains("below_top200")
        wk["streams"] = wk["streams"].astype("Int64").mask(is_approx)
        wk.loc[is_approx, "known_off_chart"] = below[is_approx]
        wk.loc[is_approx, "method"] = "masked_derived_approx"
        wk.loc[is_approx, "flag"] = "missing"
        wk.loc[is_approx, "pit_safe"] = True
    return wk


'''
s = s.replace(old, new)

# ---- 3. streams_known ---------------------------------------------------------------------------
old = s[s.index("    wk[\"knowable_time_utc\"] = wk[\"stream_date\"] + FEED_LAG[feed]\n    if feed == \"kworb\" and kworb_as_published and \"streams_kworb_published\" in wk.columns:"):s.index("    # explicit missing rows for listed contenders without a value on a knowable day")]
new = '''    wk["knowable_time_utc"] = wk["stream_date"] + FEED_LAG[feed]
    used_pub = pd.Series(False, index=wk.index)
    if feed == "kworb" and kworb_as_published and "streams_kworb_published" in wk.columns:
        pub = wk["streams_kworb_published"]
        used_pub = pub.notna()
        wk["streams"] = wk["streams"].where(pub.isna(), pub)
        wk.loc[pub.notna(), "quality"] = wk.loc[pub.notna(), "quality"].astype(str) + "|as_published_by_kworb"
    wk = _apply_approx_policy(wk, approx_policy, used_published=used_pub)

    mk = data.load_markets(include_holdout=True, holdout_unlock=holdout_unlock, include_unresolved=True)
    mk = mk[(mk["event_id"] == int(ev["event_id"])) & (mk["tradable_from_utc"] <= t)]
    listed = mk.dropna(subset=["song_key"]).drop_duplicates("song_key").set_index("song_key")
    # The panel carries explicit "missing" rows only for songs that are Polymarket contenders at SOME time. For a
    # song not listed in this event at t such a row would reveal the later listing: drop it.
    wk = wk[~(wk["flag"].eq("missing") & ~wk["song_key"].isin(listed.index))]

'''
assert old in s
s = s.replace(old, new)

# ---- 4. daily_history ----------------------------------------------------------------------------
old = s[s.index("    week_public = h[\"week_end_thursday\"] + WEEKLY_LAG <= t"):s.index("def weekly_history")]
new = '''    used_pub = pd.Series(False, index=h.index)
    if feed == "kworb" and kworb_as_published:
        used_pub = h["streams_kworb_published"].notna()
    wk_know = weekly_knowable_time(h["week_end_thursday"], holdout_unlock=holdout_unlock)
    week_public = wk_know.notna() & (wk_know <= t)
    anchor_public = h["week_end_thursday"] + APPROX_ANCHOR_LAG + FEED_LAG[feed] <= t
    # weekly total public AND interpolation anchors public: the estimate uses nothing from after t
    settled = week_public & (anchor_public | ~h["flag"].eq("derived_approx"))
    old = h[settled].copy()
    old["pit_safe"] = True
    new = _apply_approx_policy(h[~settled], approx_policy, used_published=used_pub[~settled])
    h = pd.concat([old, new]).sort_index()
    # explicit "missing" rows exist only for Polymarket contender songs: keep them only once the song was listed
    first = h["song_key"].map(_listed_first_time(holdout_unlock))
    panel_missing = h["flag"].eq("missing") & ~h["method"].eq("masked_derived_approx")
    h = h[~(panel_missing & ~(first <= t))]
    return h.reset_index(drop=True)


'''
s = s.replace(old, new)
s = s.replace('''    ``derived_approx`` cell of a chart week whose weekly total is itself knowable at ``decision_time``
    (week ended + 2 days) is still an estimate, but no longer uses anything from the future, so its ``pit_safe``
    is True and "mask" leaves it alone.''', '''    ``derived_approx`` cell is treated as settled (``pit_safe`` True, "mask" leaves it alone) only when the weekly
    chart of its week is public (``weekly_knowable_time``) AND the last day its interpolation could have used
    (week end + 14 days) is knowable. Until then it is ``pit_safe`` False under "keep" and missing under "mask".
    Explicit ``missing`` rows of a song are returned only from the time the song was first listed on Polymarket.''')

# ---- 5. weekly_history -----------------------------------------------------------------------------
old = s[s.index("    t = to_utc_naive(decision_time)\n    w = data._raw_weekly("):s.index("def long_history")]
new = '''    t = to_utc_naive(decision_time)
    w = data._raw_weekly("weekly_global" if region.lower() == "global" else "weekly_us")
    know = weekly_knowable_time(w["week_end_thursday"], holdout_unlock=holdout_unlock)
    h = w[know.notna() & (know <= t)]
    before = _before_week(event, holdout_unlock)
    if before is not None:
        h = h[h["week_end_thursday"] < before]
    if not holdout_unlocked(holdout_unlock):
        h = h[~h["is_holdout_week"].astype(bool)]
    h = h.copy()
    h["knowable_time_utc"] = know.loc[h.index]
    return h.reset_index(drop=True)


'''
s = s.replace(old, new)
s = s.replace('''    A week ending Thursday W is treated as knowable from Saturday 00:00 UTC (W + 2 days). With ``event`` given''',
 '''    A week ending Thursday W is knowable from ``weekly_knowable_time(W)``: Saturday 00:00 UTC (W + 2 days) or the
    resolution time of that week's Polymarket event when later (late chart: +1 further day). With ``event`` given''')
s = s.replace('"WEEKLY_LAG", "APPROX_POLICIES", "knowable_time"', '"WEEKLY_LAG", "APPROX_POLICIES", "weekly_knowable_time", "knowable_time"')
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
