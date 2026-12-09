p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/grid.py"
s = open(p, encoding="utf-8").read()

def rep(old, new, count=1):
    global s
    assert s.count(old) >= 1, old[:80]
    s = s.replace(old, new) if count == 0 else s.replace(old, new, count)

# ---------------- header / constants ----------------
rep('''GRID_PATH = data.OUT / "decision_grid.parquet"
GRID_HOLDOUT_PATH = data.OUT / "decision_grid_HOLDOUT.parquet"
SPREAD_TABLE_PATH = data.OUT / "spread_table.csv"

DECISION_OFFSET = pd.Timedelta(minutes=15)
''', '''GRID_PATH = data.OUT / "decision_grid.parquet"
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
''')

rep('''def decision_points(events: pd.DataFrame | None = None, feeds=pit.FEEDS, days_known=range(0, 7),
                    offset: pd.Timedelta = DECISION_OFFSET) -> pd.DataFrame:
    """One row per (event_id, feed, days_known): release_time_utc (NaT for days_known 0), decision_time_utc."""
    if events is None:
        events = data.load_events()
''', '''def decision_points(events: pd.DataFrame | None = None, feeds=pit.FEEDS, days_known=range(0, 7),
                    offset: pd.Timedelta | None = None, timing: str | None = None) -> pd.DataFrame:
    """One row per (event_id, feed, days_known): release_time_utc (NaT for days_known 0), decision_time_utc.
    ``timing`` picks the per-feed offset after the assumed release (TIMINGS); ``offset`` overrides it."""
    if events is None:
        events = data.load_events()
    offs = TIMINGS[timing or active_timing()]
''')
rep('''                    t = rel + offset
''', '''                    t = rel + (offset if offset is not None else offs[feed])
''')

# ---------------- cost table ----------------
a = s.index("# --------------------------------------------------------------------------------------------------\n# spread / depth fallback from the live order books")
b = s.index("# --------------------------------------------------------------------------------------------------\n# snapshot at arbitrary decision times")
new_cost = '''# --------------------------------------------------------------------------------------------------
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
    if DAY_JUMPS_PATH.exists() and not force and \\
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


'''
s = s[:a] + new_cost + s[b:]

# ---------------- snapshot: use new cost table ----------------
rep('''    w = _tape_windows(r, tape)
    st = spread_table()
    bidx = np.clip(np.searchsorted(PRICE_EDGES, r["mid"].fillna(0.5).to_numpy(), side="right") - 1, 0, len(st) - 1)
    hs = st["half_spread"].to_numpy()[bidx]
    r["half_spread_est"] = np.where(r["mid"].notna(), hs, np.nan)
    r["half_spread_basis"] = st["half_spread_basis"].to_numpy()[bidx]
    ask_usd = st["ask_depth_2c_usd"].to_numpy(float)[bidx]
    bid_sh = st["bid_depth_2c_shares"].to_numpy(float)[bidx]
''', '''    w = _tape_windows(r, tape)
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
''')
rep('''    fb_sell = np.clip(mid - hs, 0.001, 0.999)''', '''    fb_sell = np.clip(mid - hs_sell, 0.001, 0.999)''')
rep('''        "n_fills_no_buy", "half_spread_est", "half_spread_basis", "book_depth_est_yes_buy_usd",
        "book_depth_est_no_buy_usd", "fee_per_share_yes_buy", "fee_per_share_no_buy"] if c in r.columns]''',
    '''        "n_fills_no_buy", "half_spread_est", "half_spread_sell_est", "half_spread_basis",
        "n_taker_buy_prior24h", "n_taker_sell_prior24h", "book_depth_est_yes_buy_usd",
        "book_depth_est_no_buy_usd", "fee_per_share_yes_buy", "fee_per_share_no_buy"] if c in r.columns]''')

# ---------------- build / load with timing ----------------
a = s.index("def build_grid(")
b = s.index("def coverage(")
new_build = '''def build_grid(save: bool = True, mid_freq: str = "1m", holdout_unlock=None, timing: str | None = None) -> pd.DataFrame:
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


'''
s = s[:a] + new_build + s[b:]
rep('''if __name__ == "__main__":
    grid = build_grid()
    print("grid rows", len(grid), "events", grid["event_id"].nunique(), "->", GRID_PATH)
    print(coverage(grid).to_string(index=False))''', '''if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or [active_timing()]
    if names == ["all"]:
        names = list(TIMINGS)
    for nm in names:
        grid = build_grid(timing=nm)
        print("timing", nm, "grid rows", len(grid), "events", grid["event_id"].nunique(), "->", grid_path(nm))
    print(coverage(build_grid(save=False, timing=names[0])).to_string(index=False))''')
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
