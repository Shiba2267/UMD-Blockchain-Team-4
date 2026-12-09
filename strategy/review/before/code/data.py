"""Loaders that apply the audit section 8 conventions (strategy/audit/00_data_audit_summary.md).

Scope: Polymarket family ``spotify_global`` only, rank 1 ("#1 song") and rank 2 ("#2 song") events.

Every loader reads its file at call time. A small cache keyed on (path, mtime, size) avoids re-reading an
unchanged file, so files that grow or are rewritten by the data-refresh agents are picked up on the next call.

All timestamps are tz-naive UTC ``pandas.Timestamp``.

HOLDOUT: events with ``is_holdout`` (title date after 2026-11-13) are sealed. By default loaders drop them.
Pass ``holdout_unlock=HOLDOUT_UNLOCK`` only in the phase explicitly named "holdout".
"""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]          # .../strategy
DATA = ROOT / "data_ext"
OUT = Path(__file__).resolve().parent / "out"
MODELS = ROOT / "models"

FAMILY = "spotify_global"
HOLDOUT_UNLOCK = "I_AM_THE_FROZEN_HOLDOUT_RUN"
HOLDOUT_AFTER_TITLE_DATE = pd.Timestamp("2026-11-13")   # title_date > this  => holdout (audit 8.11)
FEE_REGIME_START = pd.Timestamp("2026-04-10")           # tracking_week_fri >= this => "post" regime
TAKER_FEE_COEF = 0.01                                    # fee = shares * 0.01 * p * (1 - p)  (audit 8.8)

PATHS = {
    "event_master": DATA / "pm" / "event_master.csv",
    "market_master": DATA / "pm" / "market_master.csv",
    "markets_all": DATA / "pm" / "markets_all.parquet",
    "prices_10m": DATA / "pm" / "prices_10m_all.parquet",
    "prices_1m": DATA / "pm" / "prices_1m" / "spotify_global.parquet",
    "tape": DATA / "pm" / "tape_all_roles.parquet",
    "resolutions": DATA / "pm" / "resolutions.csv",
    "market_to_song": DATA / "xwalk" / "market_to_song.csv",
    "song_crosswalk": DATA / "xwalk" / "song_crosswalk.csv",
    "daily_song": DATA / "spotify" / "global_daily_song.parquet",
    "daily_patched": DATA / "spotify" / "global_daily_patched.parquet",
    "contender_completeness": DATA / "spotify" / "global_contender_completeness.csv",
    "weekly_global": DATA / "spotify" / "weekly_top200_global.parquet",
    "weekly_us": DATA / "spotify" / "weekly_top200_us.parquet",
    "long_weekly": DATA / "history" / "spotify_weekly_2023_2025.parquet",
    "holiday_daily": DATA / "holiday" / "spotify_daily_prior_seasons.parquet",
    "books_dir": DATA / "live" / "books",
    "releases": DATA / "calendar" / "releases.csv",
    "debuts": DATA / "calendar" / "debuts.csv",
    "catalysts": DATA / "calendar" / "catalysts.csv",
}


class HoldoutSealedError(RuntimeError):
    """Raised when sealed holdout data is requested without the unlock phrase."""


def holdout_unlocked(holdout_unlock) -> bool:
    return holdout_unlock == HOLDOUT_UNLOCK


# --------------------------------------------------------------------------------------------------
# file reading with an mtime-validated cache
# --------------------------------------------------------------------------------------------------
_CACHE: dict = {}


def _read(path: Path, columns=None, filters=None, **csv_kw) -> pd.DataFrame:
    """Read a csv/parquet. Cached while (mtime, size) are unchanged. Retries if a writer is mid-rewrite."""
    path = Path(path)
    key = (str(path), tuple(columns) if columns else None, repr(filters), repr(sorted(csv_kw.items())))
    last_err = None
    for attempt in range(5):
        try:
            st = path.stat()
            sig = (st.st_mtime_ns, st.st_size)
            hit = _CACHE.get(key)
            if hit is not None and hit[0] == sig:
                return hit[1]
            if path.suffix == ".parquet":
                df = pd.read_parquet(path, columns=columns, filters=filters)
            else:
                df = pd.read_csv(path, usecols=columns, low_memory=False, **csv_kw)
            if path.stat().st_mtime_ns != sig[0]:      # rewritten while reading: read again
                raise IOError("file changed during read")
            _CACHE[key] = (sig, df)
            return df
        except Exception as e:  # noqa: BLE001  (partial writes surface as many exception types)
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    raise IOError(f"could not read {path}: {last_err!r}")


_DERIVED: dict = {}


def _memo(key, paths, fn):
    """Cache a derived table while the (mtime, size) of every source file is unchanged."""
    sig = tuple((Path(p).stat().st_mtime_ns, Path(p).stat().st_size) for p in paths)
    hit = _DERIVED.get(key)
    if hit is not None and hit[0] == sig:
        return hit[1]
    val = fn()
    _DERIVED[key] = (sig, val)
    return val


def clear_cache() -> None:
    _CACHE.clear()
    _DERIVED.clear()


def _ts(s) -> pd.Series:
    out = pd.to_datetime(s, errors="coerce", utc=True)
    return out.dt.tz_localize(None).astype("datetime64[ns]")


def to_utc_naive(t) -> pd.Timestamp:
    t = pd.Timestamp(t)
    if t.tzinfo is not None:
        t = t.tz_convert("UTC").tz_localize(None)
    return t


def _as_bool(s: pd.Series) -> pd.Series:
    """csv booleans with blanks -> pandas nullable boolean."""
    if s.dtype == bool:
        return s.astype("boolean")
    m = {True: True, False: False, "True": True, "False": False, "true": True, "false": False, 1: True, 0: False}
    return s.map(m).astype("boolean")


# --------------------------------------------------------------------------------------------------
# events
# --------------------------------------------------------------------------------------------------
_EVENT_TIME_COLS = ["open_time_utc", "first_price_time_utc", "first_trade_time_utc", "resolution_time_utc",
                    "event_closed_time_utc", "other_deadline_utc"]
_EVENT_OUTCOME_COLS = ["other_won", "late_chart_flag", "other_cause", "late_resolution_flag", "winner_label",
                       "winner_market_id", "resolution_time_utc", "res_hours_after_week_end"]


def load_events(include_holdout: bool = False, holdout_unlock=None, include_unresolved: bool = False,
                include_void: bool = False) -> pd.DataFrame:
    key = ("events", include_holdout, holdout_unlocked(holdout_unlock), include_unresolved, include_void)
    return _memo(key, [PATHS["event_master"]],
                 lambda: _load_events(include_holdout, holdout_unlock, include_unresolved, include_void)).copy()


def _load_events(include_holdout, holdout_unlock, include_unresolved, include_void) -> pd.DataFrame:
    """One row per spotify_global event (rank 1 = "#1 song", rank 2 = "#2 song").

    - ``week_key`` = ``tracking_week_thu`` = last Thursday on or before the title date (audit 8.2). The tracking
      week is Friday ``tracking_week_fri`` .. Thursday ``tracking_week_thu``. Cluster statistics on ``week_key``.
    - void events (``status`` starting with ``stub``: no winner, no trades) are dropped unless ``include_void``.
      The March 2026 "Other"/late-chart events are real and are kept (audit 8.7).
    - ``is_holdout``: title date after 2026-11-13. Dropped unless ``include_holdout``. With ``include_holdout``
      and no unlock phrase the outcome columns of holdout rows are blanked.
    - ``fee_flag``: taker fee applies (per-event flag). ``fee_regime``: "pre" / "post" 2026-04-10 by tracking Friday.
    - ``is_top2_by_taker_usd`` marks the two largest events (by taker USD) among the rows returned.
    """
    em = _read(PATHS["event_master"])
    ev = em[em["family"] == FAMILY].copy()
    for c in ["title_date", "tracking_week_fri", "tracking_week_thu"] + _EVENT_TIME_COLS:
        ev[c] = _ts(ev[c])
    for c in ["other_won", "late_chart_flag", "late_resolution_flag", "is_holdout", "fee_flag"]:
        ev[c] = _as_bool(ev[c])
    ev["is_holdout"] = (ev["is_holdout"].fillna(True) | (ev["title_date"] > HOLDOUT_AFTER_TITLE_DATE)).astype(bool)
    ev["fee_flag"] = ev["fee_flag"].fillna(False).astype(bool)
    ev["is_void"] = ev["status"].astype(str).str.startswith("stub")
    ev["is_resolved"] = ev["status"].eq("resolved")
    ev["week_key"] = ev["tracking_week_thu"]
    ev["fee_regime"] = (ev["tracking_week_fri"] >= FEE_REGIME_START).map({True: "post", False: "pre"})
    if not include_void:
        ev = ev[~ev["is_void"]]
    if not include_unresolved:
        ev = ev[ev["is_resolved"]]
    if not include_holdout:
        ev = ev[~ev["is_holdout"]]
    elif not holdout_unlocked(holdout_unlock):
        for c in _EVENT_OUTCOME_COLS:
            ev[c] = ev[c].mask(ev["is_holdout"])
    keep = ["event_id", "rank", "event_title", "status", "is_resolved", "is_void", "title_date", "tracking_week_fri",
            "tracking_week_thu", "week_key", "is_holdout", "open_time_utc", "first_price_time_utc",
            "first_trade_time_utc", "resolution_time_utc", "other_deadline_utc", "open_after_day4", "fee_flag",
            "fee_rate", "fee_regime", "other_won", "late_chart_flag", "other_cause", "late_resolution_flag",
            "winner_label", "winner_market_id", "n_named_markets", "n_named_with_prices", "n_late_listed_markets",
            "taker_usd", "contested_taker_usd", "n_taker_fills"]
    ev = ev[[c for c in keep if c in ev.columns]].sort_values(["tracking_week_fri", "rank", "event_id"])
    top2 = ev.sort_values("taker_usd", ascending=False)["event_id"].head(2).tolist()
    ev["is_top2_by_taker_usd"] = ev["event_id"].isin(top2)
    return ev.reset_index(drop=True)


def holdout_event_ids() -> set:
    """event_ids of every sealed spotify_global event (resolved or not)."""
    def build():
        ev = load_events(include_holdout=True, include_unresolved=True, include_void=True)
        return frozenset(ev.loc[ev["is_holdout"], "event_id"].astype(int))
    return set(_memo(("holdout_ids",), [PATHS["event_master"]], build))


def get_event(event_id, holdout_unlock=None) -> pd.Series:
    """Row of one event. Raises HoldoutSealedError for a sealed event without the unlock phrase."""
    if isinstance(event_id, pd.Series):
        event_id = event_id["event_id"]
    event_id = int(event_id)
    ev = load_events(include_holdout=True, holdout_unlock=holdout_unlock, include_unresolved=True, include_void=True)
    row = ev[ev["event_id"] == event_id]
    if row.empty:
        raise KeyError(f"event_id {event_id} is not a spotify_global event")
    row = row.iloc[0]
    if bool(row["is_holdout"]) and not holdout_unlocked(holdout_unlock):
        raise HoldoutSealedError(f"event {event_id} is in the sealed holdout (title date after 2026-11-13)")
    return row


# --------------------------------------------------------------------------------------------------
# markets
# --------------------------------------------------------------------------------------------------
def load_markets(include_holdout: bool = False, holdout_unlock=None, include_unresolved: bool = False,
                 require_price_history: bool = True) -> pd.DataFrame:
    key = ("markets", include_holdout, holdout_unlocked(holdout_unlock), include_unresolved, require_price_history)
    return _memo(key, [PATHS["event_master"], PATHS["market_master"], PATHS["market_to_song"]],
                 lambda: _load_markets(include_holdout, holdout_unlock, include_unresolved,
                                       require_price_history)).copy()


def _load_markets(include_holdout, holdout_unlock, include_unresolved, require_price_history) -> pd.DataFrame:
    """One row per NAMED spotify_global market with a price history (audit 8.1: never filter on volume).

    Adds ``song_key`` from ``xwalk/market_to_song.csv`` (join key to the Spotify panels), ``tradable_from_utc``
    (first price timestamp, audit 8.4), ``late_listed``, token ids (strings) and ``won``.
    ``won`` is blank for holdout rows unless unlocked. "Other" and placeholder markets have no prices and are
    not rows here; "Other" winning shows up as every named market of the event having ``won`` False.
    """
    mm = _read(PATHS["market_master"], dtype={"yes_token_id": str, "no_token_id": str})
    m = mm[mm["family"] == FAMILY].copy()
    for c in ["tradable_from_utc", "last_price_utc", "first_trade_utc", "market_start_utc", "market_close_utc"]:
        m[c] = _ts(m[c])
    m["won"] = _as_bool(m["won"])
    m["has_price_history"] = m["has_price_history"].astype(bool)
    if require_price_history:
        m = m[m["has_price_history"]]
    xw = _read(PATHS["market_to_song"])
    xw = xw[xw["family"] == FAMILY][["market_id", "song_key", "canonical_title", "primary_artist",
                                     "spotify_track_ids", "review_flag", "quality"]]
    xw = xw.rename(columns={"quality": "xwalk_quality", "review_flag": "xwalk_review_flag"})
    m = m.merge(xw, on="market_id", how="left")
    ev = load_events(include_holdout=True, holdout_unlock=holdout_unlock, include_unresolved=True)
    m = m.drop(columns=["is_holdout"], errors="ignore").merge(
        ev[["event_id", "is_holdout", "is_resolved", "week_key", "fee_flag", "fee_regime"]], on="event_id", how="inner")
    if not include_unresolved:
        m = m[m["is_resolved"]]
    if not include_holdout:
        m = m[~m["is_holdout"]]
    elif not holdout_unlocked(holdout_unlock):
        for c in ["won", "last_yes_mid", "last_yes_price"]:
            m[c] = m[c].mask(m["is_holdout"])
    keep = ["market_id", "event_id", "rank", "label", "song_key", "canonical_title", "primary_artist",
            "spotify_track_ids", "xwalk_quality", "xwalk_review_flag", "yes_token_id", "no_token_id",
            "has_price_history", "tradable_from_utc", "first_yes_mid", "late_listed", "late_listed_6h",
            "late_listed_24h", "market_start_utc", "market_close_utc", "tracking_week_fri", "tracking_week_thu",
            "week_key", "is_holdout", "is_resolved", "fee_flag", "fee_regime", "won"]
    m = m[[c for c in keep if c in m.columns]].copy()
    for c in ["tracking_week_fri", "tracking_week_thu"]:
        m[c] = _ts(m[c])
    return m.sort_values(["tracking_week_fri", "rank", "event_id", "market_id"]).reset_index(drop=True)


def load_outcomes(holdout_unlock=None) -> pd.DataFrame:
    """market_id, event_id, won (bool) + event outcome flags, resolved events only.

    Training events only unless unlocked. Use this for labels; the decision grid carries no outcome columns.
    """
    inc = holdout_unlocked(holdout_unlock)
    m = load_markets(include_holdout=inc, holdout_unlock=holdout_unlock)
    ev = load_events(include_holdout=inc, holdout_unlock=holdout_unlock)
    out = m[["market_id", "event_id", "rank", "song_key", "week_key", "is_holdout", "won"]].merge(
        ev[["event_id", "other_won", "late_chart_flag", "resolution_time_utc"]], on="event_id", how="inner")
    out = out[out["won"].notna()].copy()
    out["won"] = out["won"].astype(bool)
    return out.reset_index(drop=True)


# --------------------------------------------------------------------------------------------------
# prices and tape
# --------------------------------------------------------------------------------------------------
def _sealed_market_ids() -> set:
    def build():
        hid = holdout_event_ids()
        mm = _read(PATHS["market_master"], dtype={"yes_token_id": str, "no_token_id": str})
        return frozenset(mm.loc[mm["event_id"].isin(hid), "market_id"].astype(int))
    return _memo(("sealed_markets",), [PATHS["event_master"], PATHS["market_master"]], build)


def load_prices(freq: str = "10m", market_ids=None, holdout_unlock=None) -> pd.DataFrame:
    """Yes mids (order-book midpoints, not trades). Columns: market_id, ts_utc, yes_mid. Sorted by ts_utc.

    ``freq`` "10m" (pm/prices_10m_all.parquet) or "1m" (pm/prices_1m/spotify_global.parquet).
    Holdout markets are removed unless unlocked.
    """
    if freq == "10m":
        p = _read(PATHS["prices_10m"], columns=["market_id", "family", "ts_utc", "yes_mid"])
        p = p[p["family"] == FAMILY][["market_id", "ts_utc", "yes_mid"]]
    elif freq == "1m":
        p = _read(PATHS["prices_1m"], columns=["market_id", "ts_utc", "yes_mid"])
    else:
        raise ValueError("freq must be '10m' or '1m'")
    if market_ids is not None:
        p = p[p["market_id"].isin(set(int(x) for x in market_ids))]
    if not holdout_unlocked(holdout_unlock):
        p = p[~p["market_id"].isin(_sealed_market_ids())]
    p = p.dropna(subset=["yes_mid"]).copy()
    p["ts_utc"] = p["ts_utc"].astype("datetime64[ns]")
    return p.sort_values("ts_utc", kind="stable").reset_index(drop=True)


def load_tape(taker_only: bool = True, event_ids=None, holdout_unlock=None) -> pd.DataFrame:
    """Fill rows of spotify_global markets (pm/tape_all_roles.parquet).

    ``yes_dir`` = +1 when the row's wallet adds Yes exposure (BUY Yes or SELL No), -1 otherwise;
    ``price_yes`` = Yes-equivalent price; ``usd`` = size_shares x price_token.
    Holdout events are removed unless unlocked.
    """
    cols = ["event_id", "market_id", "family", "ts_utc", "wallet", "side", "outcome", "size_shares", "price_token",
            "price_yes", "usd", "yes_dir", "is_taker", "contested", "fees_enabled", "tx_hash"]
    t = _read(PATHS["tape"], columns=cols)
    t = t[t["family"] == FAMILY]
    if taker_only:
        t = t[t["is_taker"]]
    if event_ids is not None:
        t = t[t["event_id"].isin(set(int(x) for x in event_ids))]
    if not holdout_unlocked(holdout_unlock):
        t = t[~t["event_id"].isin(holdout_event_ids())]
    t = t.dropna(subset=["market_id"]).copy()
    t["market_id"] = t["market_id"].astype("int64")
    t["ts_utc"] = t["ts_utc"].astype("datetime64[ns]")
    return t.sort_values("ts_utc", kind="stable").reset_index(drop=True)


def load_books() -> pd.DataFrame:
    """All live order-book snapshots on disk (live/books/*.parquet), every family. Only a few days exist and
    every row is a holdout-period book: use for spread/depth statistics only, never for model-vs-price work."""
    files = sorted(Path(PATHS["books_dir"]).glob("*.parquet"))
    frames = []
    for f in files:
        try:
            frames.append(_read(f))
        except IOError:
            continue
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------------------------------
# Spotify panels (RAW, keyed by stream date - NOT point in time). Models must go through pit.py.
# --------------------------------------------------------------------------------------------------
def _raw_daily_song() -> pd.DataFrame:
    """global_daily_song.parquet with parsed dates. NOT point-in-time: use pit.streams_known / pit.daily_history."""
    key = ("_daily_song_parsed",)
    st = PATHS["daily_song"].stat()
    sig = (st.st_mtime_ns, st.st_size)
    hit = _CACHE.get(key)
    if hit is not None and hit[0] == sig:
        return hit[1]
    d = _read(PATHS["daily_song"]).copy()
    d["stream_date"] = pd.to_datetime(d["stream_date"]).astype("datetime64[ns]")
    d["week_end_thursday"] = pd.to_datetime(d["week_end_thursday"]).astype("datetime64[ns]")
    for c in ["known_off_chart", "not_yet_published", "day_has_full_top200", "is_holdout_week",
              "is_pm_contender_song"]:
        d[c] = d[c].fillna(False).astype(bool)
    d = d.sort_values(["stream_date", "song_key"]).reset_index(drop=True)
    _CACHE[key] = (sig, d)
    return d


def _raw_daily_song_week(week_end_thursday) -> pd.DataFrame:
    """Rows of one Fri..Thu chart week of the daily song panel (NOT point-in-time; pit.py filters it)."""
    def build():
        d = _raw_daily_song()
        return {k: v for k, v in d.groupby("week_end_thursday", sort=False)}
    by_week = _memo(("daily_song_by_week",), [PATHS["daily_song"]], build)
    wk = by_week.get(pd.Timestamp(week_end_thursday))
    return wk if wk is not None else _raw_daily_song().iloc[0:0]


def _raw_weekly(which: str = "weekly_global") -> pd.DataFrame:
    key = ("_weekly_parsed", which)
    st = PATHS[which].stat()
    sig = (st.st_mtime_ns, st.st_size)
    hit = _CACHE.get(key)
    if hit is not None and hit[0] == sig:
        return hit[1]
    w = _read(PATHS[which]).copy()
    w["week_end_thursday"] = pd.to_datetime(w["week_end_thursday"]).astype("datetime64[ns]")
    w["week_start_friday"] = pd.to_datetime(w["week_start_friday"]).astype("datetime64[ns]")
    _CACHE[key] = (sig, w)
    return w


def load_contender_completeness(include_holdout: bool = False) -> pd.DataFrame:
    """spotify/global_contender_completeness.csv (one row per event x listed song). Describes the FINAL panel:
    a diagnostic, not a point-in-time feature."""
    c = _read(PATHS["contender_completeness"]).copy()
    if not include_holdout:
        c = c[~c["is_holdout"].astype(bool)]
    return c.reset_index(drop=True)


load_events.__doc__ = _load_events.__doc__
load_markets.__doc__ = _load_markets.__doc__
