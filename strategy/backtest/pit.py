"""Point-in-time view of the Spotify stream data (audit convention 8.5 / 8.6).

The stream panels on disk are keyed by STREAM DATE and hold final-print values. This module is the only place
that turns them into "what was knowable at time t":

    day D streams are knowable from   D+1 14:15 UTC   under feed "fast"   (official / fast source)
                                      D+1 20:00 UTC   under feed "kworb"  (kworb mirror)

Models must obtain ALL in-week stream data through ``streams_known`` (or ``week_to_date``), and history through
``daily_history`` / ``weekly_history`` / ``long_history`` / ``holiday_history``.

Missing is not zero: a listed contender with no value on a knowable day gets an explicit row with
``streams`` = NA and ``flag`` = "missing".
"""
from __future__ import annotations

import pandas as pd

from . import data
from .data import to_utc_naive, holdout_unlocked, HoldoutSealedError

FEEDS = ("fast", "kworb")
FEED_LAG = {
    "fast": pd.Timedelta(days=1, hours=14, minutes=15),
    "kworb": pd.Timedelta(days=1, hours=20),
}
# Weekly chart of the week ending Thursday W: knowable from max(W + 2 days = Saturday 00:00 UTC, resolution time of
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


APPROX_POLICIES = ("keep", "mask")


def _apply_approx_policy(wk: pd.DataFrame, approx_policy: str, used_published=None) -> pd.DataFrame:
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


def _check_feed(feed: str) -> None:
    if feed not in FEED_LAG:
        raise ValueError(f"feed must be one of {FEEDS}, got {feed!r}")


def knowable_time(stream_date, feed: str):
    """UTC time from which the streams of ``stream_date`` (scalar or Series) are knowable under ``feed``."""
    _check_feed(feed)
    if isinstance(stream_date, pd.Series):
        return pd.to_datetime(stream_date) + FEED_LAG[feed]
    return pd.Timestamp(stream_date).normalize() + FEED_LAG[feed]


def days_known_at(tracking_week_fri, decision_time, feed: str) -> int:
    """Number of in-week days (0..7) whose streams are knowable at ``decision_time``."""
    _check_feed(feed)
    fri = pd.Timestamp(tracking_week_fri).normalize()
    t = to_utc_naive(decision_time)
    n = 0
    for k in range(7):
        if fri + pd.Timedelta(days=k) + FEED_LAG[feed] <= t:
            n += 1
    return n


_OUT_COLS = ["event_id", "feed", "decision_time_utc", "stream_date", "day_index", "knowable_time_utc", "song_key",
             "title", "artist", "streams", "flag", "pit_safe", "method", "quality", "official_rank", "known_off_chart",
             "upper_bound_streams", "day_has_full_top200", "is_listed", "market_id", "label"]


def streams_known(event, decision_time, feed: str, *, holdout_unlock=None,
                  kworb_as_published: bool = True, approx_policy: str = "keep") -> pd.DataFrame:
    """In-week daily streams knowable at ``decision_time`` under ``feed``, for the FULL chart.

    Parameters
    ----------
    event : event_id (int) or an event row. Sealed holdout events raise ``HoldoutSealedError`` unless
        ``holdout_unlock`` is the unlock phrase.
    decision_time : UTC time (naive = UTC).
    feed : "fast" (D+1 14:15 UTC) or "kworb" (D+1 20:00 UTC).
    kworb_as_published : under feed "kworb", use the value kworb actually printed where the panel later repaired
        it (``streams_kworb_published``; one cell, 2025-12-24 Last Christmas, +8%). A kworb-fed trader saw that.
    approx_policy : "keep" (default) or "mask". ``derived_approx`` cells (1.4% of the panel, 131 contender-days)
        carry a day split that was estimated with the weekly total and later days of the same song: the value a
        trader saw that day was public, but OUR estimate of it is not strictly point-in-time. "keep" returns the
        value with ``flag == "derived_approx"`` and ``pit_safe == False``; "mask" returns it as ``missing``.
        Any result that depends on such cells must be re-run with "mask".

    Returns one row per (song, stream_date) with ``knowable_time_utc <= decision_time`` and stream_date inside
    the event's tracking week (Friday..Thursday):

    - every song in the daily panel that day (listed or not: unlisted songs matter for "Other" and for #2),
    - plus one ``flag == "missing"`` row for each listed contender that has no value that day
      (``known_off_chart`` True = below the daily Top 200 that day, ``upper_bound_streams`` = that day's #200
      where a full chart exists; otherwise the day is simply unknown).

    Columns: event_id, feed, decision_time_utc, stream_date, day_index (0 = Friday), knowable_time_utc, song_key,
    title, artist, streams (Int64, NA when missing), flag (official / observed / derived_exact / derived_approx /
    missing), pit_safe (False on kept derived_approx cells), method, quality, official_rank, known_off_chart, upper_bound_streams, day_has_full_top200
    (False = absence of an unlisted song that day means "unknown", not "below #200"), is_listed (the song is a
    named market of this event that already had a price at decision_time), market_id, label.
    """
    _check_feed(feed)
    ev = data.get_event(event, holdout_unlock=holdout_unlock)
    t = to_utc_naive(decision_time)
    fri, thu = ev["tracking_week_fri"], ev["tracking_week_thu"]

    d = data._raw_daily_song_week(thu)
    d = d[(d["stream_date"] >= fri) & (d["stream_date"] <= thu)]
    wk = d[d["stream_date"] + FEED_LAG[feed] <= t].copy()
    wk["knowable_time_utc"] = wk["stream_date"] + FEED_LAG[feed]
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
    # (cells masked by approx_policy are kept: they exist for any song, listed or not)
    wk = wk[~(wk["flag"].eq("missing") & ~wk["method"].eq("masked_derived_approx")
              & ~wk["song_key"].isin(listed.index))]

    # explicit missing rows for listed contenders without a value on a knowable day
    known_days = [fri + pd.Timedelta(days=k) for k in range(7) if fri + pd.Timedelta(days=k) + FEED_LAG[feed] <= t]
    if len(listed) and known_days:
        have = set(zip(wk["song_key"], wk["stream_date"]))
        full = wk.groupby("stream_date")["day_has_full_top200"].max().to_dict()
        add = []
        for sk in listed.index:
            for day in known_days:
                if (sk, day) not in have:
                    add.append({"stream_date": day, "song_key": sk, "flag": "missing", "method": "absent_from_panel",
                                "quality": "unknown", "known_off_chart": False, "not_yet_published": False,
                                "pit_safe": True,
                                "day_has_full_top200": bool(full.get(day, False)),
                                "knowable_time_utc": day + FEED_LAG[feed]})
        if add:
            wk = pd.concat([wk, pd.DataFrame(add)], ignore_index=True)
            wk["streams"] = wk["streams"].astype("Int64")

    wk["event_id"] = int(ev["event_id"])
    wk["feed"] = feed
    wk["decision_time_utc"] = t
    wk["day_index"] = (wk["stream_date"] - fri).dt.days.astype(int) if len(wk) else pd.Series(dtype=int)
    wk["is_listed"] = wk["song_key"].isin(listed.index)
    wk["market_id"] = wk["song_key"].map(listed["market_id"]).astype("Int64") if len(listed) else pd.NA
    wk["label"] = wk["song_key"].map(listed["label"]) if len(listed) else None
    for c in ("known_off_chart", "day_has_full_top200"):
        wk[c] = wk[c].fillna(False).astype(bool)
    out = wk[[c for c in _OUT_COLS if c in wk.columns]]
    return out.sort_values(["stream_date", "streams"], ascending=[True, False], na_position="last").reset_index(drop=True)


def week_to_date(event, decision_time, feed: str, *, holdout_unlock=None,
                 kworb_as_published: bool = True, approx_policy: str = "keep") -> pd.DataFrame:
    """Per-song week-to-date summary of ``streams_known`` (one row per song seen in the knowable days).

    Columns: song_key, title, is_listed, market_id, n_days_known (knowable in-week days at decision_time),
    n_present (days with a value), n_approx (``derived_approx`` cells: weekly sum exact, day split estimated with
    information from after the week - treat with care), n_missing_off_chart, n_missing_unknown,
    wtd_streams (sum over present days), wtd_upper (present + upper bounds on off-chart days; NA when a day is
    unknown or has no bound), complete (value on every knowable day), last_day_streams,
    wtd_rank_complete (rank by wtd_streams among complete songs only; NA otherwise).
    Missing is never treated as zero: an incomplete song has no rank.
    """
    sk = streams_known(event, decision_time, feed, holdout_unlock=holdout_unlock,
                       kworb_as_published=kworb_as_published, approx_policy=approx_policy)
    cols = ["song_key", "title", "is_listed", "market_id", "n_days_known", "n_present", "n_approx",
            "n_missing_off_chart", "n_missing_unknown", "wtd_streams", "wtd_upper", "complete",
            "last_day_streams", "wtd_rank_complete"]
    if sk.empty:
        return pd.DataFrame(columns=cols)
    n_days = sk["stream_date"].nunique()
    last_day = sk["stream_date"].max()
    s = sk.copy()
    s["present"] = s["streams"].notna()
    s["sv"] = s["streams"].astype("float64").fillna(0.0)
    s["approx"] = s["flag"].eq("derived_approx")
    s["off"] = (~s["present"]) & s["known_off_chart"]
    s["unk"] = (~s["present"]) & (~s["known_off_chart"])
    s["ub"] = s["upper_bound_streams"].astype("float64") if "upper_bound_streams" in s.columns else float("nan")
    s["ub_fill"] = s["sv"].where(s["present"], s["ub"])
    s["ub_ok"] = s["ub_fill"].notna()
    s["last"] = s["streams"].astype("float64").where(s["stream_date"] == last_day)
    g = s.groupby("song_key", sort=False)
    out = g.agg(title=("title", "first"), is_listed=("is_listed", "max"), market_id=("market_id", "first"),
                n_rows=("present", "size"), n_present=("present", "sum"), n_approx=("approx", "sum"),
                n_missing_off_chart=("off", "sum"), n_missing_unknown_rows=("unk", "sum"),
                wtd_streams=("sv", "sum"), ub_sum=("ub_fill", "sum"), ub_n=("ub_ok", "sum"),
                last_day_streams=("last", "max")).reset_index()
    out["ub_sum"] = out["ub_sum"].where(out["ub_n"] == out["n_rows"])
    out["n_days_known"] = n_days
    # days with no row at all (unlisted song absent from the panel that day) are unknown as well
    out["n_missing_unknown"] = out["n_missing_unknown_rows"] + (n_days - out["n_rows"])
    out["complete"] = out["n_present"] == n_days
    out["wtd_upper"] = out["ub_sum"].where(out["n_rows"] == n_days)
    out.loc[out["n_present"] == 0, "wtd_streams"] = float("nan")
    out["wtd_rank_complete"] = out["wtd_streams"].where(out["complete"]).rank(ascending=False, method="min")
    return out[cols].sort_values("wtd_streams", ascending=False, na_position="last").reset_index(drop=True)


# --------------------------------------------------------------------------------------------------
# history strictly before the tracking week
# --------------------------------------------------------------------------------------------------
def _before_week(event, holdout_unlock):
    if event is None:
        return None
    return data.get_event(event, holdout_unlock=holdout_unlock)["tracking_week_fri"]


def daily_history(decision_time, feed: str, *, event=None, start=None, song_keys=None, holdout_unlock=None,
                  kworb_as_published: bool = True, approx_policy: str = "keep") -> pd.DataFrame:
    """Daily song-level streams (spotify/global_daily_song.parquet, from 2025-09-19) knowable at ``decision_time``.

    With ``event`` given, only stream dates strictly before that event's tracking Friday are returned (use
    ``streams_known`` for the week itself). Without it, every knowable day is returned (in-week days included).
    Rows of sealed holdout weeks are dropped unless unlocked. Explicit ``missing`` rows are kept (flag column).
    Extra columns ``knowable_time_utc`` and ``pit_safe``. ``approx_policy`` as in ``streams_known``; in addition a
    ``derived_approx`` cell is treated as settled (``pit_safe`` True, "mask" leaves it alone) only when the weekly
    chart of its week is public (``weekly_knowable_time``) AND the last day its interpolation could have used
    (week end + 14 days) is knowable. Until then it is ``pit_safe`` False under "keep" and missing under "mask".
    Explicit ``missing`` rows of a song are returned only from the time the song was first listed on Polymarket.
    """
    _check_feed(feed)
    t = to_utc_naive(decision_time)
    d = data._raw_daily_song()
    h = d[d["stream_date"] + FEED_LAG[feed] <= t]
    before = _before_week(event, holdout_unlock)
    if before is not None:
        h = h[h["stream_date"] < before]
    if start is not None:
        h = h[h["stream_date"] >= pd.Timestamp(start)]
    if song_keys is not None:
        h = h[h["song_key"].isin(set(song_keys))]
    if not holdout_unlocked(holdout_unlock):
        h = h[~h["is_holdout_week"]]
    h = h.copy()
    h["knowable_time_utc"] = h["stream_date"] + FEED_LAG[feed]
    if feed == "kworb" and kworb_as_published:
        pub = h["streams_kworb_published"]
        h["streams"] = h["streams"].where(pub.isna(), pub)
    used_pub = pd.Series(False, index=h.index)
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


def weekly_history(decision_time, *, event=None, region: str = "global", holdout_unlock=None) -> pd.DataFrame:
    """Weekly Top 200 rows (spotify/weekly_top200_{global,us}.parquet, 2022-12 onward) knowable at decision_time.

    A week ending Thursday W is knowable from ``weekly_knowable_time(W)``: Saturday 00:00 UTC (W + 2 days) or the
    resolution time of that week's Polymarket event when later (late chart: +1 further day). With ``event`` given
    only weeks that ended before the event's tracking Friday are returned. Holdout weeks dropped unless unlocked.
    Check ``quality`` / ``week_quality`` / ``rank_is_estimated``: weeks before 2025-10 are partly approximate.
    """
    t = to_utc_naive(decision_time)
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


def long_history(decision_time=None, region: str | None = "global") -> pd.DataFrame:
    """history/spotify_weekly_2023_2025.parquet (weeks ending 2022-12-29 .. 2025-09-25): prior for model fitting.
    It ends before the first Polymarket event; ``decision_time`` (optional) still applies the weekly rule."""
    w = data._read(data.PATHS["long_weekly"]).copy()
    w["week_end_thursday"] = pd.to_datetime(w["week_end_thursday"]).astype("datetime64[ns]")
    w["week_start_friday"] = pd.to_datetime(w["week_start_friday"]).astype("datetime64[ns]")
    if region is not None:
        w = w[w["region"].str.lower() == region.lower()]
    if decision_time is not None:
        w = w[w["week_end_thursday"] + WEEKLY_LAG <= to_utc_naive(decision_time)]
    return w.reset_index(drop=True)


def holiday_history(decision_time, feed: str, region: str | None = "Global") -> pd.DataFrame:
    """holiday/spotify_daily_prior_seasons.parquet (daily streams, holiday seasons before 2025-26) restricted to
    days knowable at ``decision_time`` under ``feed``. Read holiday/README.md for value_type / quality."""
    _check_feed(feed)
    h = data._read(data.PATHS["holiday_daily"]).copy()
    h["stream_date"] = pd.to_datetime(h["stream_date"]).astype("datetime64[ns]")
    if region is not None:
        h = h[h["region"].str.lower() == region.lower()]
    h = h[h["stream_date"] + FEED_LAG[feed] <= to_utc_naive(decision_time)].copy()
    h["knowable_time_utc"] = h["stream_date"] + FEED_LAG[feed]
    return h.reset_index(drop=True)


__all__ = ["FEEDS", "FEED_LAG", "WEEKLY_LAG", "APPROX_POLICIES", "weekly_knowable_time", "knowable_time", "days_known_at", "streams_known", "week_to_date",
           "daily_history", "weekly_history", "long_history", "holiday_history", "HoldoutSealedError"]
