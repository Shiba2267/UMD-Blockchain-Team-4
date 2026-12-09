"""Decision grid: for every event, feed and days_known, the prices a strategy could have acted on.

Decision times (UTC), per event with tracking week Friday F .. Thursday F+6:

    days_known = 0      F+1 day 12:00  (Saturday noon: no in-week print is public under either feed; the
                        first fast print, Friday's streams, lands Saturday 14:15. Friday 12:00 was not used
                        because most events list their first price only on Friday evening UTC.)
    days_known = k>=1   release of day F+k-1 under the feed, plus 15 minutes:
                        fast : F+k days 14:30      kworb : F+k days 20:15

One grid row = (event_id, feed, days_known, market_id) for every named market of the event that already had a
price at the decision time (audit 8.4: tradable from the first price timestamp). The grid holds NO outcome
columns; labels come from ``data.load_outcomes()``.

Run ``python -m backtest.grid`` from ``strategy/`` (or ``build_grid()``) to rebuild
``strategy/backtest/out/decision_grid.parquet``.
"""
from __future__ import annotations

import os
import time
import warnings

import numpy as np
import pandas as pd

from . import data, pit
from .data import holdout_unlocked, HoldoutSealedError

GRID_PATH = data.OUT / "decision_grid.parquet"
GRID_HOLDOUT_PATH = data.OUT / "decision_grid_HOLDOUT.parquet"
SPREAD_TABLE_PATH = data.OUT / "spread_table.csv"
DAY_JUMPS_PATH = data.OUT / "day_jumps.csv"

DECISION_OFFSET = pd.Timedelta(minutes=15)
# Decision-time scenarios ("timing"). The information set (days_known under the feed rule of pit.FEED_LAG) is the
# same in every scenario; only the time at which the strategy is assumed to act moves. Neither publication time
# has been observed (audit 8.5, review findings on the fast and kworb feeds), so:
#   base : fast 14:30 UTC (= release 14:15 + 15 min)   kworb 20:15 UTC    <- optimistic; fast is an UPPER BOUND
#   d30  : fast 15:00                                   kworb 20:45
#   d60  : fast 15:30                                   kworb 21:15
#   late : fast 17:00                                   kworb D+2 02:00 (three Wayback captures show kworb had
#                                                       not printed the day 0.7-5.5 h after 20:00)
# days_known 0 (Saturday 12:00, before any print) is the same in every scenario.
TIMINGS = {
    "base": {"fast": pd.Timedelta(minutes=15), "kworb": pd.Timedelta(minutes=15)},
    "d30": {"fast": pd.Timedelta(minutes=45), "kworb": pd.Timedelta(minutes=45)},
    "d60": {"fast": pd.Timedelta(minutes=75), "kworb": pd.Timedelta(minutes=75)},
    "late": {"fast": pd.Timedelta(hours=2, minutes=45), "kworb": pd.Timedelta(hours=6)},
}


def active_timing() -> str:
    """Timing scenario used when none is passed: environment variable BT_TIMING, default "base"."""
    t = os.environ.get("BT_TIMING", "base") or "base"
    if t not in TIMINGS:
        raise ValueError(f"BT_TIMING must be one of {sorted(TIMINGS)}, got {t!r}")
    return t


def grid_path(timing: str | None = None, holdout: bool = False):
    timing = timing or active_timing()
    if timing not in TIMINGS:
        raise ValueError(f"timing must be one of {sorted(TIMINGS)}")
    stem = "decision_grid_HOLDOUT" if holdout else "decision_grid"
    return data.OUT / (f"{stem}.parquet" if timing == "base" else f"{stem}_{timing}.parquet")


PRIOR_FLOW_LOOKBACK = pd.Timedelta(hours=24)         # tradability proxy for fills without a tape print
DK0_OFFSET = pd.Timedelta(days=1, hours=12)          # Saturday 12:00 UTC
EXEC_WINDOW = pd.Timedelta(minutes=60)
COHERENT_LO, COHERENT_HI = 0.90, 1.10                # audit 8.3
MID_TOLERANCE = {"1m": pd.Timedelta(minutes=15), "10m": pd.Timedelta(minutes=30)}

PRICE_EDGES = [0.0, 0.02, 0.05, 0.10, 0.30, 0.70, 0.90, 0.98, 1.0000001]
# Floor for a price bucket when the live books have fewer than MIN_TOKENS_PER_BUCKET tokens in it (the wider of
# this value and the thin observation is used). Values = half spreads of live/book_summary 2026-12-01, all
# families pooled, rounded up.
DEFAULT_HALF_SPREAD = [0.003, 0.022, 0.044, 0.015, 0.015, 0.011, 0.011, 0.003]
MIN_TOKENS_PER_BUCKET = 3


# --------------------------------------------------------------------------------------------------
# decision times
# --------------------------------------------------------------------------------------------------
def decision_points(events: pd.DataFrame | None = None, feeds=pit.FEEDS, days_known=range(0, 7),
                    offset: pd.Timedelta | None = None, timing: str | None = None) -> pd.DataFrame:
    """One row per (event_id, feed, days_known): release_time_utc (NaT for days_known 0), decision_time_utc.
    ``timing`` picks the per-feed offset after the assumed release (TIMINGS); ``offset`` overrides it."""
    if events is None:
        events = data.load_events()
    offs = TIMINGS[timing or active_timing()]
    rows = []
    for ev in events.itertuples(index=False):
        fri = ev.tracking_week_fri
        for feed in feeds:
            for k in days_known:
                if k == 0:
                    rel, t = pd.NaT, fri + DK0_OFFSET
                else:
                    rel = fri + pd.Timedelta(days=k - 1) + pit.FEED_LAG[feed]
                    t = rel + (offset if offset is not None else offs[feed])
                rows.append((int(ev.event_id), feed, int(k), rel, t))
    return pd.DataFrame(rows, columns=["event_id", "feed", "days_known", "release_time_utc", "decision_time_utc"])


# --------------------------------------------------------------------------------------------------
# cost table: half spread and touch depth by Yes-mid bucket (used for the decision-time quote estimate and for
# fills on rows without a tape print)
# --------------------------------------------------------------------------------------------------
TAPE_COST_MIN_FILLS = 30


def _tape_taker_cost() -> pd.DataFrame:
    """Effective half spread paid by takers on the TRAINING tape: fill price minus the 1-minute mid at least 61 s
    earlier (signed by direction), fills from Saturday to Thursday of the tracking week. Median per mid bucket,
    side and fee regime. A cost statistic of the whole training period (not point-in-time; it is not a forecast)."""
    ev = data.load_events()
    tk = data.load_tape(taker_only=True, event_ids=ev["event_id"])
    p1 = data.load_prices("1m", market_ids=tk["market_id"].unique())
    tk = tk.sort_values("ts_utc").copy()
    tk["t_ref"] = tk["ts_utc"] - pd.Timedelta(seconds=61)
    pp = p1.rename(columns={"ts_utc": "mid_ts", "yes_mid": "mid_before"}).sort_values("mid_ts")
    tk = pd.merge_asof(tk.sort_values("t_ref"), pp, left_on="t_ref", right_on="mid_ts", by="market_id",
                       direction="backward", tolerance=pd.Timedelta(minutes=10)).dropna(subset=["mid_before"])
    e = ev.set_index("event_id")
    fri = tk["event_id"].map(e["tracking_week_fri"])
    tk = tk[(tk["ts_utc"] >= fri + pd.Timedelta(days=1)) & (tk["ts_utc"] < fri + pd.Timedelta(days=7))].copy()
    tk["regime"] = tk["event_id"].map(e["fee_regime"])
    tk["cost"] = tk["yes_dir"] * (tk["price_yes"] - tk["mid_before"])
    tk["bucket"] = np.clip(np.searchsorted(PRICE_EDGES, tk["mid_before"].to_numpy(), side="right") - 1, 0,
                           len(PRICE_EDGES) - 2)
    tk["sidek"] = np.where(tk["yes_dir"] > 0, "buy", "sell")
    rows = []
    for bkt in range(len(PRICE_EDGES) - 1):
        r = {"bucket": bkt}
        for side in ("buy", "sell"):
            d = tk[(tk["bucket"] == bkt) & (tk["sidek"] == side)]
            r[f"tape_n_{side}"] = len(d)
            r[f"tape_hs_{side}_all"] = d["cost"].median() if len(d) else np.nan
            for reg in ("pre", "post"):
                dr = d[d["regime"] == reg]
                r[f"tape_n_{side}_{reg}"] = len(dr)
                r[f"tape_hs_{side}_{reg}"] = (dr["cost"].median() if len(dr) >= TAPE_COST_MIN_FILLS
                                              else (d["cost"].median() if len(d) else np.nan))
        rows.append(r)
    return pd.DataFrame(rows)


def spread_table(force: bool = False) -> pd.DataFrame:
    """Half spread and touch size by Yes-mid bucket. FROZEN: built once and stored in out/spread_table.csv; later
    calls read the file (``force=True`` rebuilds).

    Sources:
    - live/books of the Billboard and Spotify US families ONLY. Every spotify_global book on disk belongs to a
      sealed holdout event and is excluded (review finding: holdout market data must not enter training P&L).
      Two-sided books with a spread of at most 0.5, one observation per token (median over snapshots). Books wider
      than 0.5 are treated as untradable rather than averaged in: evaluate() allows a fill without a tape print
      only on markets with recent two-sided taker flow.
    - the training tape: median taker cost versus the mid one minute earlier, per fee regime.
    The half spread used is the LARGER of the two (per side and regime). ``touch_*`` = size at the best quote,
    the capacity of a fill without a tape print.
    """
    if SPREAD_TABLE_PATH.exists() and not force:
        return pd.read_csv(SPREAD_TABLE_PATH)
    b = data.load_books()
    labels = [f"[{PRICE_EDGES[i]:.2f},{min(PRICE_EDGES[i + 1], 1.0):.2f})" for i in range(len(PRICE_EDGES) - 1)]
    base = pd.DataFrame({"bucket": range(len(labels)), "price_level": labels, "lo": PRICE_EDGES[:-1],
                         "hi": PRICE_EDGES[1:], "default_half_spread": DEFAULT_HALF_SPREAD})
    cols = ["bucket", "n_tokens", "obs_half_spread", "touch_ask_usd", "touch_bid_shares"]
    if b.empty:
        agg = pd.DataFrame(columns=cols)
    else:
        ok = b[(b["book_state"] == "two_sided") & (~b["is_other"].astype(bool)) & (~b["is_placeholder"].astype(bool))
               & (b["family"] != data.FAMILY) & (b["spread"] <= 0.5)].copy()
        ok["touch_ask_usd"] = ok["ask_px_1"].astype(float) * ok["ask_sz_1"].astype(float)
        tok = ok.groupby("token_id").agg(mid=("mid_book", "median"), spread=("spread", "median"),
                                         touch_ask_usd=("touch_ask_usd", "median"),
                                         touch_bid_shares=("bid_sz_1", "median")).reset_index()
        tok["bucket"] = np.clip(np.searchsorted(PRICE_EDGES, tok["mid"].to_numpy(), side="right") - 1, 0,
                                len(labels) - 1)
        agg = tok.groupby("bucket").agg(n_tokens=("token_id", "size"),
                                        obs_half_spread=("spread", lambda x: float(x.median()) / 2.0),
                                        touch_ask_usd=("touch_ask_usd", "median"),
                                        touch_bid_shares=("touch_bid_shares", "median")).reset_index()
    st = base.merge(agg, on="bucket", how="left")
    st["n_tokens"] = st["n_tokens"].fillna(0).astype(int)
    use_obs = st["n_tokens"] >= MIN_TOKENS_PER_BUCKET
    thin = np.fmax(st["default_half_spread"], st["obs_half_spread"])     # few tokens: the wider of the two
    st["book_half_spread"] = np.where(use_obs, st["obs_half_spread"], thin)
    st["book_basis"] = np.where(use_obs, "live_books_median",
                                np.where(st["n_tokens"] > 0, "max_default_thin_obs", "default_table"))
    st = st.merge(_tape_taker_cost(), on="bucket", how="left")
    for side in ("buy", "sell"):
        for reg in ("pre", "post"):
            st[f"half_spread_{side}_{reg}"] = np.fmax(st["book_half_spread"], st[f"tape_hs_{side}_{reg}"])
    st["half_spread"] = st["half_spread_buy_post"]                       # legacy column
    st["half_spread_basis"] = np.where(st["tape_hs_buy_post"] > st["book_half_spread"], "training_tape_taker_cost",
                                       st["book_basis"])
    st["books_used"] = "billboard_hot100+spotify_us (spotify_global holdout books excluded)"
    st["n_book_files"] = len(list(data.PATHS["books_dir"].glob("*.parquet")))
    st["frozen_at_utc"] = pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M:%S")
    data.OUT.mkdir(parents=True, exist_ok=True)
    st.to_csv(SPREAD_TABLE_PATH, index=False)
    return st


# --------------------------------------------------------------------------------------------------
# ex-post repricing times (REPORTING SPLIT ONLY - never a feature; kept out of the grid on purpose)
# --------------------------------------------------------------------------------------------------
def day_jumps(force: bool = False) -> pd.DataFrame:
    """Per training event and in-week day k = 1..6 (calendar day F+k): the largest absolute 5-minute change of a
    1-minute Yes mid of any market of the event between 12:00 and 24:00 UTC, and its time. evaluate() uses it to
    split results into decisions made before / after the day's largest repricing (>= 10c)."""
    if DAY_JUMPS_PATH.exists() and not force and \
            DAY_JUMPS_PATH.stat().st_mtime >= data.PATHS["prices_1m"].stat().st_mtime:
        j = pd.read_csv(DAY_JUMPS_PATH, parse_dates=["jump_time_utc"])
        return j
    ev = data.load_events()
    mk = data.load_markets()
    p1 = data.load_prices("1m", market_ids=mk["market_id"])
    series = {k: v.drop_duplicates("ts_utc").set_index("ts_utc")["yes_mid"].sort_index()
              for k, v in p1.groupby("market_id")}
    rows = []
    for e in ev.itertuples(index=False):
        ms = mk.loc[mk["event_id"] == e.event_id, "market_id"].tolist()
        for k in range(1, 7):
            day = e.tracking_week_fri + pd.Timedelta(days=k)
            idx = pd.date_range(day + pd.Timedelta(hours=12), day + pd.Timedelta(hours=23, minutes=55), freq="5min")
            best, bt = 0.0, pd.NaT
            for m in ms:
                sr = series.get(m)
                if sr is None:
                    continue
                v = sr.reindex(sr.index.union(idx)).ffill().reindex(idx)
                d = v.diff().abs()
                d[idx > e.resolution_time_utc] = np.nan
                if d.notna().any() and d.max() > best:
                    best, bt = float(d.max()), d.idxmax()
            rows.append({"event_id": int(e.event_id), "days_known": k, "jump": best, "jump_time_utc": bt})
    j = pd.DataFrame(rows)
    data.OUT.mkdir(parents=True, exist_ok=True)
    j.to_csv(DAY_JUMPS_PATH, index=False)
    return j


# --------------------------------------------------------------------------------------------------
# snapshot at arbitrary decision times
# --------------------------------------------------------------------------------------------------
def _asof_mid(q: pd.DataFrame, prices: pd.DataFrame, tol: pd.Timedelta) -> pd.DataFrame:
    q = q.sort_values("decision_time_utc", kind="stable")
    r = pd.merge_asof(q, prices.rename(columns={"ts_utc": "mid_ts_utc", "yes_mid": "mid"}),
                      left_on="decision_time_utc", right_on="mid_ts_utc", by="market_id",
                      direction="backward", tolerance=tol, allow_exact_matches=True)
    return r


def _tape_windows(q: pd.DataFrame, tape: pd.DataFrame) -> pd.DataFrame:
    """Sum taker fills per row of q over [t0, t1) for yes_dir +1 (lifting the Yes offer) and -1 (hitting the bid)."""
    n = len(q)
    out = {f"{k}_{d}": np.zeros(n) for k in ("sh", "pv", "n") for d in ("buy", "sell")}
    t0 = q["decision_time_utc"].to_numpy("datetime64[ns]").astype("int64")
    t1 = q["window_end_utc"].to_numpy("datetime64[ns]").astype("int64")
    mids = q["market_id"].to_numpy()
    pos_by_market = pd.Series(np.arange(n)).groupby(mids).apply(lambda s: s.to_numpy()).to_dict()
    for (mid, ydir), g in tape.groupby(["market_id", "yes_dir"], sort=False):
        pos = pos_by_market.get(mid)
        if pos is None:
            continue
        ts = g["ts_utc"].to_numpy("datetime64[ns]").astype("int64")
        sh = g["size_shares"].to_numpy(float)
        pv = sh * g["price_yes"].to_numpy(float)
        o = np.argsort(ts, kind="stable")
        ts, sh, pv = ts[o], sh[o], pv[o]
        c_sh = np.concatenate([[0.0], np.cumsum(sh)])
        c_pv = np.concatenate([[0.0], np.cumsum(pv)])
        i0 = np.searchsorted(ts, t0[pos], side="left")
        i1 = np.searchsorted(ts, t1[pos], side="left")
        i1 = np.maximum(i1, i0)
        d = "buy" if ydir > 0 else "sell"
        out[f"sh_{d}"][pos] = c_sh[i1] - c_sh[i0]
        out[f"pv_{d}"][pos] = c_pv[i1] - c_pv[i0]
        out[f"n_{d}"][pos] = i1 - i0
    return pd.DataFrame(out, index=q.index)


def snapshot(points: pd.DataFrame, *, mid_freq: str = "1m", exec_window: pd.Timedelta = EXEC_WINDOW,
             holdout_unlock=None) -> pd.DataFrame:
    """Price snapshot for arbitrary (event_id, decision_time_utc) rows; extra columns of ``points`` are carried.

    ``mid_freq``: "1m" = last 1-minute mid at or before t (within 15 min), falling back to the 10-minute series
    (within 30 min); "10m" = 10-minute series only (what the audit used).

    Output: one row per (point, named market listed at t). See README.md for the column definitions.
    """
    if mid_freq not in ("1m", "10m"):
        raise ValueError("mid_freq must be '1m' or '10m'")
    pts = points.copy()
    pts["decision_time_utc"] = pd.to_datetime(pts["decision_time_utc"]).astype("datetime64[ns]")
    sealed = data.holdout_event_ids()
    unlocked = holdout_unlocked(holdout_unlock)
    if not unlocked and set(pts["event_id"].astype(int)) & sealed:
        raise HoldoutSealedError("snapshot() was asked for sealed holdout events")

    ev = data.load_events(include_holdout=unlocked, holdout_unlock=holdout_unlock, include_unresolved=unlocked)
    mk = data.load_markets(include_holdout=unlocked, holdout_unlock=holdout_unlock, include_unresolved=unlocked)
    ev_cols = ["event_id", "tracking_week_fri", "tracking_week_thu", "week_key", "is_holdout", "fee_flag",
               "fee_regime", "resolution_time_utc", "is_top2_by_taker_usd"]
    pts = pts.merge(ev[ev_cols], on="event_id", how="inner")
    mk_cols = ["market_id", "event_id", "rank", "label", "song_key", "xwalk_quality", "tradable_from_utc",
               "late_listed", "market_close_utc"]
    q = pts.merge(mk[mk_cols], on="event_id", how="inner")
    q = q[q["tradable_from_utc"] <= q["decision_time_utc"]].reset_index(drop=True)      # listed at t
    if q.empty:
        return q

    ids = q["market_id"].unique()
    p10 = data.load_prices("10m", market_ids=ids, holdout_unlock=holdout_unlock)
    r = _asof_mid(q, p10, MID_TOLERANCE["10m"])
    r["mid_source"] = np.where(r["mid"].notna(), "10m", "none")
    if mid_freq == "1m" and data.PATHS["prices_1m"].exists():
        p1 = data.load_prices("1m", market_ids=ids, holdout_unlock=holdout_unlock)
        r1 = _asof_mid(q, p1, MID_TOLERANCE["1m"])
        key = ["event_id", "market_id", "decision_time_utc"] + [c for c in ("feed", "days_known") if c in q.columns]
        r = r.merge(r1[key + ["mid", "mid_ts_utc"]].drop_duplicates(key), on=key, how="left", suffixes=("", "_1m"))
        use1 = r["mid_1m"].notna()
        r["mid"] = r["mid_1m"].where(use1, r["mid"])
        r["mid_ts_utc"] = r["mid_ts_utc_1m"].where(use1, r["mid_ts_utc"])
        r.loc[use1, "mid_source"] = "1m"
        r = r.drop(columns=["mid_1m", "mid_ts_utc_1m"])
    r["mid_age_s"] = (r["decision_time_utc"] - r["mid_ts_utc"]).dt.total_seconds()

    # tradable: listed (already filtered), has a mid, market still open, event not yet resolved
    res = r["resolution_time_utc"]
    before_res = res.isna() | (r["decision_time_utc"] < res)
    before_close = r["market_close_utc"].isna() | (r["decision_time_utc"] < r["market_close_utc"])
    r["tradable"] = r["mid"].notna() & before_res & before_close

    # coherent book: sum of the Yes mids of the listed named markets of the event at t  (audit 8.3)
    gkey = ["event_id", "decision_time_utc"] + [c for c in ("feed", "days_known") if c in r.columns]
    grp = r.groupby(gkey, sort=False)
    r["sum_mid_listed"] = grp["mid"].transform(lambda s: s.sum(min_count=1))
    r["n_listed"] = grp["market_id"].transform("size")
    r["n_listed_with_mid"] = grp["mid"].transform("count")
    r["coherent"] = r["sum_mid_listed"].between(COHERENT_LO, COHERENT_HI)
    r["mid_rank_in_event"] = grp["mid"].rank(ascending=False, method="min")

    # executable prices from the tape
    r["window_end_utc"] = r["decision_time_utc"] + exec_window
    r["window_end_utc"] = r["window_end_utc"].where(res.isna() | (r["window_end_utc"] <= res), res)
    r["window_end_utc"] = r[["window_end_utc", "decision_time_utc"]].max(axis=1)
    tape = data.load_tape(taker_only=True, event_ids=r["event_id"].unique(), holdout_unlock=holdout_unlock)
    w = _tape_windows(r, tape)
    # taker fills of the 24 hours BEFORE the decision time (knowable at t): tradability proxy
    prior = r.copy()
    prior["window_end_utc"] = r["decision_time_utc"]
    prior["decision_time_utc"] = r["decision_time_utc"] - PRIOR_FLOW_LOOKBACK
    wp = _tape_windows(prior, tape)
    r["n_taker_buy_prior24h"] = wp["n_buy"].to_numpy().astype(int)
    r["n_taker_sell_prior24h"] = wp["n_sell"].to_numpy().astype(int)
    st = spread_table()
    bidx = np.clip(np.searchsorted(PRICE_EDGES, r["mid"].fillna(0.5).to_numpy(), side="right") - 1, 0, len(st) - 1)
    post = (r["fee_regime"] == "post").to_numpy()
    hs = np.where(post, st["half_spread_buy_post"].to_numpy(float)[bidx], st["half_spread_buy_pre"].to_numpy(float)[bidx])
    hs_sell = np.where(post, st["half_spread_sell_post"].to_numpy(float)[bidx],
                       st["half_spread_sell_pre"].to_numpy(float)[bidx])
    r["half_spread_est"] = np.where(r["mid"].notna(), hs, np.nan)
    r["half_spread_sell_est"] = np.where(r["mid"].notna(), hs_sell, np.nan)
    r["half_spread_basis"] = st["half_spread_basis"].to_numpy()[bidx]
    ask_usd = st["touch_ask_usd"].to_numpy(float)[bidx]
    bid_sh = st["touch_bid_shares"].to_numpy(float)[bidx]

    has_buy, has_sell = w["sh_buy"].to_numpy() > 0, w["sh_sell"].to_numpy() > 0
    mid = r["mid"].to_numpy(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        vw_buy = w["pv_buy"].to_numpy() / w["sh_buy"].to_numpy()
        vw_sell = w["pv_sell"].to_numpy() / w["sh_sell"].to_numpy()
    fb_buy = np.clip(mid + hs, 0.001, 0.999)
    fb_sell = np.clip(mid - hs_sell, 0.001, 0.999)
    r["quote_yes_buy"] = fb_buy                  # decision-time ask estimate: mid + half spread
    r["quote_no_buy"] = 1.0 - fb_sell            # decision-time No ask estimate: 1 - (mid - half spread)
    r["exec_yes_buy"] = np.where(has_buy, vw_buy, fb_buy)
    r["exec_yes_buy_source"] = np.where(has_buy, "tape", np.where(np.isnan(mid), "none", "no_tape_fill"))
    r["cap_yes_buy_usd"] = w["pv_buy"].to_numpy()
    r["cap_yes_buy_shares"] = w["sh_buy"].to_numpy()
    r["n_fills_yes_buy"] = w["n_buy"].to_numpy().astype(int)
    r["exec_yes_sell"] = np.where(has_sell, vw_sell, fb_sell)
    r["exec_no_buy"] = 1.0 - r["exec_yes_sell"]
    r["exec_no_buy_source"] = np.where(has_sell, "tape", np.where(np.isnan(mid), "none", "no_tape_fill"))
    r["cap_no_buy_usd"] = w["sh_sell"].to_numpy() - w["pv_sell"].to_numpy()
    r["cap_no_buy_shares"] = w["sh_sell"].to_numpy()
    r["n_fills_no_buy"] = w["n_sell"].to_numpy().astype(int)
    r["book_depth_est_yes_buy_usd"] = np.where(np.isnan(mid), np.nan, ask_usd)
    r["book_depth_est_no_buy_usd"] = np.where(np.isnan(mid), np.nan, bid_sh * (1.0 - mid))
    fee = np.where(r["fee_flag"].to_numpy(bool), data.TAKER_FEE_COEF, 0.0)
    r["fee_per_share_yes_buy"] = fee * r["exec_yes_buy"] * (1 - r["exec_yes_buy"])
    r["fee_per_share_no_buy"] = fee * r["exec_no_buy"] * (1 - r["exec_no_buy"])

    lead = [c for c in ("event_id", "feed", "days_known", "market_id") if c in r.columns]
    cols = lead + [c for c in [
        "rank", "label", "song_key", "xwalk_quality", "tracking_week_fri", "tracking_week_thu", "week_key",
        "is_holdout", "fee_flag", "fee_regime", "is_top2_by_taker_usd", "release_time_utc", "decision_time_utc",
        "window_end_utc", "tradable_from_utc", "late_listed", "mid", "mid_ts_utc", "mid_age_s", "mid_source",
        "tradable", "sum_mid_listed", "n_listed", "n_listed_with_mid", "coherent", "mid_rank_in_event",
        "quote_yes_buy", "quote_no_buy",
        "exec_yes_buy", "exec_yes_buy_source", "cap_yes_buy_usd", "cap_yes_buy_shares", "n_fills_yes_buy",
        "exec_yes_sell", "exec_no_buy", "exec_no_buy_source", "cap_no_buy_usd", "cap_no_buy_shares",
        "n_fills_no_buy", "half_spread_est", "half_spread_sell_est", "half_spread_basis",
        "n_taker_buy_prior24h", "n_taker_sell_prior24h", "book_depth_est_yes_buy_usd",
        "book_depth_est_no_buy_usd", "fee_per_share_yes_buy", "fee_per_share_no_buy"] if c in r.columns]
    extra = [c for c in points.columns if c not in cols and c in r.columns]
    r = r[cols + extra]
    sort_cols = [c for c in ("tracking_week_fri", "event_id", "feed", "days_known", "decision_time_utc", "market_id")
                 if c in r.columns]
    return r.sort_values(sort_cols, kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------------------------------
# the standard grid
# --------------------------------------------------------------------------------------------------
def build_grid(save: bool = True, mid_freq: str = "1m", holdout_unlock=None, timing: str | None = None) -> pd.DataFrame:
    """Build the decision grid of one timing scenario (default: the active one). Training events only, unless
    ``holdout_unlock`` is the unlock phrase, in which case ONLY the holdout events are built and written to a
    separate file."""
    if holdout_unlock is not None and not holdout_unlocked(holdout_unlock):
        raise HoldoutSealedError("wrong unlock phrase")
    timing = timing or active_timing()
    unlocked = holdout_unlocked(holdout_unlock)
    ev = data.load_events(include_holdout=unlocked, holdout_unlock=holdout_unlock, include_unresolved=unlocked)
    ev = ev[ev["is_holdout"]] if unlocked else ev[~ev["is_holdout"]]
    pts = decision_points(ev, timing=timing)
    g = snapshot(pts, mid_freq=mid_freq, holdout_unlock=holdout_unlock)
    # consistency with the point-in-time rule
    chk = g.drop_duplicates(["event_id", "feed", "days_known"])
    for row in chk.itertuples(index=False):
        assert pit.days_known_at(row.tracking_week_fri, row.decision_time_utc, row.feed) == row.days_known
    g["timing"] = timing
    g["grid_built_at_utc"] = pd.Timestamp.now("UTC").tz_localize(None).floor("s")
    if save:
        data.OUT.mkdir(parents=True, exist_ok=True)
        path = grid_path(timing, holdout=unlocked)
        tmp = path.with_name(f"{path.stem}.{os.getpid()}.tmp.parquet")
        g.to_parquet(tmp, index=False)
        for attempt in range(6):                     # Windows: replace fails while another reader has it open
            try:
                tmp.replace(path)
                break
            except PermissionError:
                time.sleep(0.5 * (attempt + 1))
        else:
            tmp.unlink(missing_ok=True)
            warnings.warn(f"could not replace {path.name} (file in use); returning the fresh grid unsaved")
    return g


# Files whose change makes the saved grid stale. live/books is deliberately NOT in the list: the cost table is
# frozen in out/spread_table.csv.
GRID_SOURCES = ("event_master", "market_master", "prices_10m", "prices_1m", "tape", "market_to_song")


def grid_is_stale(holdout_unlock=None, timing: str | None = None) -> bool:
    """True when a source file was modified after the saved grid was written (or the grid does not exist)."""
    path = grid_path(timing, holdout=holdout_unlocked(holdout_unlock))
    if not path.exists():
        return True
    built = path.stat().st_mtime
    return any(data.PATHS[k].exists() and data.PATHS[k].stat().st_mtime > built for k in GRID_SOURCES)


def load_grid(holdout_unlock=None, rebuild_if_missing: bool = True, rebuild_if_stale: bool = True,
              timing: str | None = None) -> pd.DataFrame:
    """Read the saved grid of a timing scenario (default: the active one, env BT_TIMING, "base"). Training events;
    with the unlock phrase: the holdout grid instead.

    The grid is rebuilt (about 5 s) when the file is missing or when a pm/ or xwalk/ source file is newer than
    it (``grid_is_stale``), so a data refresh is picked up without a manual step."""
    timing = timing or active_timing()
    unlocked = holdout_unlocked(holdout_unlock)
    path = grid_path(timing, holdout=unlocked)
    if not path.exists():
        if not rebuild_if_missing:
            raise FileNotFoundError(path)
        return build_grid(save=True, holdout_unlock=holdout_unlock, timing=timing)
    if rebuild_if_stale and grid_is_stale(holdout_unlock, timing):
        return build_grid(save=True, holdout_unlock=holdout_unlock, timing=timing)
    g = pd.read_parquet(path)
    if not unlocked and g["is_holdout"].any():
        raise HoldoutSealedError("training grid file contains holdout rows")
    return g


def coverage(g: pd.DataFrame | None = None) -> pd.DataFrame:
    """Share of events with a coherent book at each decision time (audit 8.3 asks for this to be recorded)."""
    if g is None:
        g = load_grid()
    e = g.groupby(["rank", "feed", "days_known", "event_id"]).agg(
        coherent=("coherent", "max"), any_tradable=("tradable", "max"),
        any_tape_buy=("n_fills_yes_buy", lambda s: (s > 0).any()), cap_usd=("cap_yes_buy_usd", "sum")).reset_index()
    n_ev = data.load_events().groupby("rank")["event_id"].nunique()
    c = e.groupby(["rank", "feed", "days_known"]).agg(
        n_events_listed=("event_id", "size"), n_tradable=("any_tradable", "sum"), n_coherent=("coherent", "sum"),
        n_with_tape_buy=("any_tape_buy", "sum"), median_buy_flow_usd_60m=("cap_usd", "median")).reset_index()
    c["n_events_total"] = c["rank"].map(n_ev)
    c["share_coherent"] = c["n_coherent"] / c["n_events_total"]
    return c


if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or [active_timing()]
    if names == ["all"]:
        names = list(TIMINGS)
    for nm in names:
        grid = build_grid(timing=nm)
        print("timing", nm, "grid rows", len(grid), "events", grid["event_id"].nunique(), "->", grid_path(nm))
    print(coverage(build_grid(save=False, timing=names[0])).to_string(index=False))
