"""G01 step B - build the canonical Polymarket tables from the raw cache written by g01_a_pull.py (no network).
Outputs (strategy/data_ext/pm/):
  markets_all.parquet      one row per Gamma market (named songs, placeholders, Other) of every weekly song event
  prices_10m_all.parquet   10-minute Yes mids of every named market (team cache for markets final on 2026-11-13, own pull otherwise)
  tape_all_roles.parquet   every fill row (maker + taker) with an exact taker flag, Yes-equivalent price and USD
  event_master.csv         one row per event
  market_master.csv        one row per named market
Usage: python g01_b_build.py"""
import sys, collections
from g01_lib import *

sys.stdout.reconfigure(encoding="utf-8")
BUILT = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M:%S")


def dt(sec):
    """epoch seconds (Series, may hold NaN) -> naive UTC datetime64[s]"""
    return pd.to_datetime(pd.Series(sec, dtype="float64"), unit="s").dt.floor("s")


def split_song(label):                                   # same rule as the team puller
    for sep in (" – ", " - ", " by "):
        if sep in label:
            song, artist = label.rsplit(sep, 1) if sep == " by " else label.split(sep, 1)
            return song.strip(), artist.strip()
    return label.strip(), ""


# ------------------------------------------------------------------ markets_all
events = [rjson(p) for p in sorted((RAW / "gamma").glob("event_*.json"))]
old = pd.read_csv(OLD / "data" / "markets.csv", dtype=str)
old_events, old_markets = set(old.event_id), set(old.market_id)
rows = []
for e in events:
    fam, rank = e["_family"], e["_rank"]
    td = title_date(e["title"], e.get("endDate"))
    fri, thu = tracking_week(fam, td)
    for m in e["markets"]:
        if not m.get("clobTokenIds"): continue
        toks = json.loads(m["clobTokenIds"]); label = m.get("groupItemTitle") or m["question"]
        song, artist = split_song(label)
        closed = bool(m.get("closed")); op = json.loads(m.get("outcomePrices") or "[]")
        is_other = bool(m.get("negRiskOther")) or label.strip().lower() == "other"
        is_ph = bool(re.match(r"^Song [A-Z0-9]+$", label))
        rows.append(dict(
            family=fam, rank=rank, event_id=int(e["id"]), event_title=e["title"], event_slug=e["slug"],
            title_date=td, tracking_week_fri=fri, tracking_week_thu=thu,
            market_id=int(m["id"]), condition_id=m["conditionId"], question_id=m.get("questionID"),
            yes_token_id=toks[0], no_token_id=toks[1], label=label, song=song, artist=artist,
            is_other=is_other, is_placeholder=is_ph, is_named=not is_other and not is_ph,
            active=bool(m.get("active")), closed=closed,
            won=(float(op[0]) > 0.5) if closed and op else None,
            last_yes_price=float(op[0]) if op else np.nan,
            market_start_ts=iso_ts(m.get("startDate")), market_close_ts=iso_ts(m.get("closedTime")) if closed else None,
            accepting_orders_ts=iso_ts(m.get("acceptingOrdersTimestamp")),
            gamma_volume_shares=float(m["volume"]) if m.get("volume") is not None else np.nan,
            fees_enabled=bool(m.get("feesEnabled")), fee_type=m.get("feeType"),
            fee_rate=(m.get("feeSchedule") or {}).get("rate"),
            tick_size=m.get("orderPriceMinTickSize"), min_order_size=m.get("orderMinSize"),
            uma_resolution_status=m.get("umaResolutionStatus"),
            event_start_ts=iso_ts(e.get("startDate")), event_end_ts=iso_ts(e.get("endDate")),
            event_closed=bool(e.get("closed")), event_closed_ts=iso_ts(e.get("closedTime")),
            series_slug=e.get("seriesSlug"), found_by=e.get("_found_by"),
            in_team_markets_csv=m["id"] in old_markets, event_in_team_set=e["id"] in old_events,
            source="gamma-api /events", fetched_at_utc=utc_str(e["_fetched_at"])))
M = pd.DataFrame(rows)
M["won"] = M.won.astype("boolean")
M["is_holdout"] = M.title_date > HOLDOUT_AFTER
for c in ("market_start", "market_close", "accepting_orders", "event_start", "event_end", "event_closed"):
    M[c + "_utc"] = dt(M[c + "_ts"]); M[c + "_ts"] = M[c + "_ts"].astype("Int64")
M = M.sort_values(["family", "rank", "title_date", "event_id", "market_id"]).reset_index(drop=True)

# ------------------------------------------------------------------ prices_10m_all
named = M[M.is_named]
pp = []
n_cache = n_pull = 0
for r in named.itertuples():
    f_new = RAW / "prices_10m" / f"{r.market_id}.json"; f_old = OLD / "cache" / "prices" / f"{r.market_id}.json"
    if f_new.exists():
        j = rjson(f_new); h = j["history"]; src = "clob prices-history fid=10 (g01 pull)"; n_pull += 1
        if j["errors"]: print("WARNING window errors", r.market_id, j["errors"][:2])
    elif f_old.exists():
        h = json.loads(f_old.read_text(encoding="utf-8")); src = "clob prices-history fid=10 (polymarket-history cache)"; n_cache += 1
    else:
        print("WARNING no price file", r.market_id, r.label); continue
    if h:
        a = np.array(h, dtype="float64")
        pp.append(pd.DataFrame({"market_id": r.market_id, "ts": a[:, 0].astype("int64"), "yes_mid": a[:, 1], "source": src}))
P = pd.concat(pp, ignore_index=True).drop_duplicates(["market_id", "ts"]).sort_values(["market_id", "ts"]).reset_index(drop=True)
P = P.merge(M[["market_id", "event_id", "family", "rank", "title_date", "tracking_week_thu", "is_holdout", "market_close_ts"]], on="market_id")
P["ts_utc"] = dt(P.ts); P["price_date"] = P.ts_utc.dt.normalize()
P["after_market_close"] = (P.ts > P.market_close_ts.astype("float64")).fillna(False)
P["source"] = P.source.astype("category")
P = P[["market_id", "event_id", "family", "rank", "title_date", "tracking_week_thu", "ts", "ts_utc", "price_date", "yes_mid",
       "after_market_close", "is_holdout", "source"]]
print(f"prices: named markets {len(named)}, from team cache {n_cache}, from own pull {n_pull}, with >=1 point {P.market_id.nunique()}, rows {len(P)}")

# ------------------------------------------------------------------ tape_all_roles
KEY = ["transaction_hash", "proxy_wallet", "token_id", "side", "size", "price"]
tok2m = {}
for r in M.itertuples():
    tok2m[r.yes_token_id] = r.market_id; tok2m[r.no_token_id] = r.market_id
A, T, chk = [], [], []
for e in events:
    eid = e["id"]
    fa, ft = RAW / "trades" / f"{eid}_all.json.gz", RAW / "trades" / f"{eid}_taker.json.gz"
    ja, jt = rjson(fa), rjson(ft)
    if ja["error"] or jt["error"]: print("WARNING trade pull error", eid, ja["error"], jt["error"])
    fc = OLD / "cache" / "trades" / f"{eid}.json"
    n_c = len(json.loads(fc.read_text(encoding="utf-8"))) if fc.exists() else None
    chk.append((int(eid), len(ja["data"]), len(jt["data"]), n_c, ja["fetched_at"], bool(ja["final"])))
    for src, dst in ((ja, A), (jt, T)):
        if src["data"]:
            d = pd.DataFrame(src["data"]); d["event_id"] = int(eid); d["fetched_at"] = src["fetched_at"]; dst.append(d)
A = pd.concat(A, ignore_index=True); T = pd.concat(T, ignore_index=True)
chk = pd.DataFrame(chk, columns=["event_id", "rows_all", "rows_taker", "rows_team_cache", "fetched_at", "final"])
c = chk.dropna(subset=["rows_team_cache"])
print(f"tape: all rows {len(A)}, taker rows {len(T)}; team cache events {len(c)} cache rows {int(c.rows_team_cache.sum())} vs own pull {int(c.rows_all.sum())}, events differing {(c.rows_all != c.rows_team_cache).sum()}")
# exact, multiplicity-aware taker flag: the n-th identical (KEY) row in the all-feed matches the n-th in the taker feed
A["_k"] = A.groupby(KEY).cumcount(); T["_k"] = T.groupby(KEY).cumcount()
A = A.merge(T[KEY + ["_k"]].assign(is_taker=True), on=KEY + ["_k"], how="left")
A["is_taker"] = A.is_taker.fillna(False).astype(bool)
print("taker rows matched", int(A.is_taker.sum()), "of", len(T), "| duplicate-key rows in all-feed", int((A._k > 0).sum()))
ntk = A.groupby("transaction_hash").is_taker.sum()
A["tx_taker_rows"] = A.transaction_hash.map(ntk).astype("int16")
A["tx_rows"] = A.groupby("transaction_hash").transaction_hash.transform("size").astype("int32")
A["taker_flag_quality"] = np.where(A.tx_taker_rows == 1, "exact_one_taker_row", np.where(A.tx_taker_rows == 0, "no_taker_row_in_tx", "multi_taker_rows_in_tx"))
print("tx:", A.transaction_hash.nunique(), "| tx by number of taker rows:", ntk.value_counts().sort_index().to_dict())
A["market_id"] = A.token_id.map(tok2m)
if A.market_id.isna().any(): print("WARNING fills with unknown token", int(A.market_id.isna().sum()))
A["market_id"] = A.market_id.astype("Int64")
A["price_yes"] = np.where(A.outcome_index == 0, A.price, 1 - A.price)
A["usd"] = A["size"] * A.price
A["yes_dir"] = np.where((A.side == "BUY") == (A.outcome_index == 0), 1, -1).astype("int8")       # +1 = adds Yes exposure
A["contested"] = (A.price_yes >= 0.10) & (A.price_yes <= 0.90)
A = A.merge(M[["market_id", "family", "rank", "title_date", "tracking_week_thu", "label", "is_holdout", "fees_enabled"]].astype({"market_id": "Int64"}), on="market_id", how="left")
A["ts_utc"] = dt(A.timestamp); A["trade_date"] = A.ts_utc.dt.normalize()
A["fee_usd_formula"] = np.where(A.is_taker & A.fees_enabled, (A["size"] * 0.01 * A.price * (1 - A.price)).round(5), 0.0)
A["source"] = "data-api /v2/trades taker_only=false + taker_only=true (g01 pull)"
A["source"] = A.source.astype("category")
A = A.rename(columns={"timestamp": "ts", "transaction_hash": "tx_hash", "proxy_wallet": "wallet", "size": "size_shares", "price": "price_token"})
A = A[["event_id", "market_id", "family", "rank", "title_date", "tracking_week_thu", "label", "ts", "ts_utc", "trade_date", "tx_hash",
       "wallet", "name", "pseudonym", "side", "outcome", "outcome_index", "token_id", "condition_id", "size_shares", "price_token",
       "price_yes", "usd", "yes_dir", "is_taker", "taker_flag_quality", "tx_rows", "tx_taker_rows", "contested", "fees_enabled",
       "fee_usd_formula", "is_holdout", "source"]].sort_values(["ts", "tx_hash", "is_taker"], ascending=[True, True, False]).reset_index(drop=True)

# ------------------------------------------------------------------ market_master
g = P.groupby("market_id")
pm_ = pd.DataFrame({"first_price_ts": g.ts.min(), "last_price_ts": g.ts.max(), "n_price_points_10m": g.ts.size(), "first_yes_mid": g.yes_mid.first(), "last_yes_mid": g.yes_mid.last()})
tk = A[A.is_taker]
tg = tk.groupby("market_id")
tm = pd.DataFrame({"first_trade_ts": A.groupby("market_id").ts.min(), "taker_usd": tg.usd.sum(), "taker_shares": tg.size_shares.sum(), "n_taker_fills": tg.size(),
                   "contested_taker_usd": tk[tk.contested].groupby("market_id").usd.sum()})
MM = M[M.is_named].merge(pm_, left_on="market_id", right_index=True, how="left").merge(tm, left_on="market_id", right_index=True, how="left")
for c_ in ("taker_usd", "taker_shares", "n_taker_fills", "contested_taker_usd"): MM[c_] = MM[c_].fillna(0)
MM["has_price_history"] = MM.first_price_ts.notna()
MM["event_first_price_ts"] = MM.groupby("event_id").first_price_ts.transform("min")
MM["hours_after_event_first_price"] = (MM.first_price_ts - MM.event_first_price_ts) / 3600
MM["late_listed"] = MM.hours_after_event_first_price > 1
MM["late_listed_6h"] = MM.hours_after_event_first_price > 6
MM["late_listed_24h"] = MM.hours_after_event_first_price > 24
MM["tradable_from_utc"] = dt(MM.first_price_ts); MM["last_price_utc"] = dt(MM.last_price_ts); MM["first_trade_utc"] = dt(MM.first_trade_ts)
MM["tradable_from_quality"] = np.where(MM.has_price_history, "first 10-minute mid (resolution 10 min)", "no price history - never tradable")
MM["first_price_source"] = MM.market_id.map(P.groupby("market_id").source.first().astype(str))
MM["source"] = "gamma-api /events + clob prices-history + data-api /v2/trades"
mm_cols = ["family", "rank", "event_id", "event_title", "title_date", "tracking_week_fri", "tracking_week_thu", "market_id", "condition_id",
           "yes_token_id", "no_token_id", "label", "song", "artist", "has_price_history", "tradable_from_utc", "first_price_ts", "first_yes_mid",
           "hours_after_event_first_price", "late_listed", "late_listed_6h", "late_listed_24h", "tradable_from_quality", "last_price_utc", "last_yes_mid",
           "n_price_points_10m", "first_trade_utc", "n_taker_fills", "taker_shares", "taker_usd", "contested_taker_usd", "gamma_volume_shares",
           "market_start_utc", "market_close_utc", "closed", "won", "last_yes_price", "fees_enabled", "fee_type", "fee_rate", "tick_size",
           "min_order_size", "uma_resolution_status", "is_holdout", "in_team_markets_csv", "first_price_source", "source"]
MM = MM[mm_cols].sort_values(["family", "rank", "title_date", "event_id", "first_price_ts", "market_id"])

# ------------------------------------------------------------------ event_master
ag = A.groupby("event_id")
ev_tape = pd.DataFrame({"n_fill_rows": ag.size(), "n_tx": ag.tx_hash.nunique(), "n_wallets": ag.wallet.nunique(), "allrows_usd": ag.usd.sum(),
                        "first_trade_ts": ag.ts.min(), "last_trade_ts": ag.ts.max()})
tg = tk.groupby("event_id")
ev_tape = ev_tape.join(pd.DataFrame({"taker_usd": tg.usd.sum(), "taker_shares": tg.size_shares.sum(), "n_taker_fills": tg.size(), "n_taker_wallets": tg.wallet.nunique(),
                                     "contested_taker_usd": tk[tk.contested].groupby("event_id").usd.sum(), "taker_fee_usd_formula": tg.fee_usd_formula.sum()}))
erows = []
for eid, gm in M.groupby("event_id"):
    r0 = gm.iloc[0]; nm = MM[MM.event_id == eid]; w = gm[gm.won.fillna(False).astype(bool)]
    fam, td, fri, thu = r0.family, r0.title_date, r0.tracking_week_fri, r0.tracking_week_thu
    open_ts = r0.event_start_ts if pd.notna(r0.event_start_ts) else gm[gm.is_named].market_start_ts.min()
    fp = nm.first_price_ts.min()
    res_ts = w.market_close_ts.iloc[0] if len(w) == 1 else pd.NA
    wk_start = int(pd.Timestamp(fri).timestamp()); wk_end = int((pd.Timestamp(thu) + pd.Timedelta(days=1)).timestamp())   # Fri 00:00 UTC .. next Fri 00:00 UTC
    h_open = (open_ts - wk_start) / 3600 if pd.notna(open_ts) else np.nan
    h_fp = (fp - wk_start) / 3600 if pd.notna(fp) else np.nan
    other_won = bool(len(w) == 1 and w.is_other.iloc[0])
    if fam == "billboard_hot100":   # rule text: Other if the chart is not published within 14 days of expected release (Tuesday before the title Saturday)
        deadline = pd.Timestamp(td) + pd.Timedelta(days=-4 + 14 + 1)
        deadline_ts = int(deadline.tz_localize("America/New_York").timestamp())
        late_ref_ts = wk_end + 120 * 3600                                             # Wednesday 00:00 UTC after the tracking week (normal: Mon/Tue)
    else:                           # rule text: Other if Spotify has not released the chart by title date + 1 day, 11:59 PM ET
        deadline_ts = int((pd.Timestamp(td) + pd.Timedelta(days=1, hours=23, minutes=59)).tz_localize("America/New_York").timestamp())
        late_ref_ts = wk_end + 24 * 3600                                              # Saturday 00:00 UTC after the tracking week (normal: Friday 16-19 UTC)
    resolved = len(w) == 1
    status = "resolved" if resolved else ("open" if (not r0.event_closed and nm.has_price_history.any()) else
                                          ("stub_closed_no_winner_no_trades" if r0.event_closed else "stub_never_activated"))
    erows.append(dict(
        event_id=eid, family=fam, rank=r0["rank"], event_title=r0.event_title, event_slug=r0.event_slug, status=status,
        title_date=td, tracking_week_fri=fri, tracking_week_thu=thu, week_mapping_rule=("billboard: title Saturday S -> Fri S-15..Thu S-9" if fam == "billboard_hot100" else "spotify: Fri..Thu ending last Thursday on/before title date"),
        is_holdout=bool(td > HOLDOUT_AFTER),
        open_time_utc=utc_str(open_ts), first_price_time_utc=utc_str(fp), first_trade_time_utc=None, resolution_time_utc=utc_str(res_ts),
        event_closed_time_utc=utc_str(r0.event_closed_ts), event_end_date_utc=utc_str(r0.event_end_ts),
        hours_open_after_week_start=round(h_open, 2) if pd.notna(h_open) else np.nan,
        hours_first_price_after_week_start=round(h_fp, 2) if pd.notna(h_fp) else np.nan,
        open_after_day4=bool(h_open > 96) if pd.notna(h_open) else None,
        open_after_week_end=bool(open_ts >= wk_end) if pd.notna(open_ts) else None,
        res_hours_after_week_end=round((res_ts - wk_end) / 3600, 2) if resolved else np.nan,
        other_won=other_won if resolved else None,
        late_chart_flag=bool(other_won and res_ts >= deadline_ts) if resolved else None,
        other_cause=("late_chart_deadline" if (other_won and res_ts >= deadline_ts) else "unlisted_winner_or_other") if other_won else "",
        late_resolution_flag=bool(res_ts >= late_ref_ts) if resolved else None,
        other_deadline_utc=utc_str(deadline_ts),
        fee_flag=bool(nm.fees_enabled.any()), n_named_fee_markets=int(nm.fees_enabled.sum()), fee_rate=nm.fee_rate.dropna().max() if nm.fee_rate.notna().any() else np.nan,
        n_markets_total=len(gm), n_named_markets=len(nm), n_named_with_prices=int(nm.has_price_history.sum()),
        n_late_listed_markets=int(nm.late_listed.sum()), n_placeholders=int(gm.is_placeholder.sum()), has_other_market=bool(gm.is_other.any()),
        winner_label=w.label.iloc[0] if resolved else "", winner_market_id=int(w.market_id.iloc[0]) if resolved else pd.NA,
        winner_late_listed=bool(nm[nm.market_id == w.market_id.iloc[0]].late_listed.any()) if resolved else None,
        gamma_volume_shares=gm.gamma_volume_shares.sum(min_count=1), series_slug=r0.series_slug, found_by=r0.found_by,
        event_in_team_set=bool(r0.event_in_team_set), source="gamma-api /events + clob prices-history + data-api /v2/trades", gamma_fetched_at_utc=r0.fetched_at_utc))
E = pd.DataFrame(erows).merge(ev_tape, left_on="event_id", right_index=True, how="left")
E["first_trade_time_utc"] = E.first_trade_ts.map(utc_str); E["last_trade_time_utc"] = E.last_trade_ts.map(utc_str)
for c_ in ("n_fill_rows", "n_tx", "n_wallets", "n_taker_fills", "n_taker_wallets"): E[c_] = E[c_].fillna(0).astype(int)
for c_ in ("allrows_usd", "taker_usd", "taker_shares", "contested_taker_usd", "taker_fee_usd_formula"): E[c_] = E[c_].fillna(0).round(2)
E = E.drop(columns=["first_trade_ts", "last_trade_ts"]).sort_values(["family", "rank", "title_date", "event_id"])
# optional: oracle metadata from g10_resolutions.py (run g10 after this script, then this script once more)
rf = PM / "resolutions.csv"
if rf.exists():
    Rz = pd.read_csv(rf, dtype={"uma_price": str, "proposed_price": str})
    wz = Rz[Rz.won == True].drop_duplicates("event_id").set_index("event_id")
    E["winner_oracle_last_update_utc"] = E.event_id.map(wz.last_update_utc)
    E["n_markets_disputed"] = E.event_id.map(Rz.groupby("event_id").was_disputed.apply(lambda x: int((x == True).sum()))).fillna(0).astype(int)
    E["n_markets_extended_review"] = E.event_id.map(Rz.groupby("event_id").extended_review.apply(lambda x: int((x == True).sum()))).fillna(0).astype(int)
else:
    print("NOTE resolutions.csv not found - oracle columns skipped (run g10_resolutions.py, then re-run)")
E["tape_final"] = E.event_id.map(chk.set_index("event_id").final)
E["tape_fetched_at_utc"] = E.event_id.map(chk.set_index("event_id").fetched_at).map(utc_str)

# ------------------------------------------------------------------ write
PM.mkdir(parents=True, exist_ok=True)
M.drop(columns=[c for c in M.columns if c.endswith("_ts")]).to_parquet(PM / "markets_all.parquet", index=False)
P.to_parquet(PM / "prices_10m_all.parquet", index=False)
A.to_parquet(PM / "tape_all_roles.parquet", index=False)
for d in (E, MM):
    for c_ in ("title_date", "tracking_week_fri", "tracking_week_thu"): d[c_] = pd.to_datetime(d[c_]).dt.strftime("%Y-%m-%d")
E.to_csv(PM / "event_master.csv", index=False, encoding="utf-8")
MM.drop(columns=["first_price_ts"]).to_csv(PM / "market_master.csv", index=False, encoding="utf-8")
chk.to_csv(PM / "raw" / "tape_pull_vs_team_cache.csv", index=False)

# ------------------------------------------------------------------ report (coverage only; no price-vs-outcome analysis)
print("built", BUILT)
print("markets_all", M.shape, "| events", M.event_id.nunique(), "| named", int(M.is_named.sum()), "placeholders", int(M.is_placeholder.sum()), "other", int(M.is_other.sum()))
print("prices_10m_all", P.shape, P.ts_utc.min(), "->", P.ts_utc.max())
print("tape_all_roles", A.shape, A.ts_utc.min(), "->", A.ts_utc.max(), "| taker USD", round(A[A.is_taker].usd.sum(), 0), "| all-rows USD", round(A.usd.sum(), 0))
print("event_master", E.shape); print("market_master", MM.shape, "| with price history", int(MM.has_price_history.sum()))
print(E.groupby(["family", "rank"]).agg(events=("event_id", "size"), resolved=("status", lambda s: (s == "resolved").sum()), open=("status", lambda s: (s == "open").sum()),
      stub=("status", lambda s: s.str.startswith("stub").sum()), holdout=("is_holdout", "sum"), first=("title_date", "min"), last=("title_date", "max"),
      taker_usd=("taker_usd", "sum")).to_string())
R = E[E.status == "resolved"]
print("resolved", len(R), "| other_won", int(R.other_won.sum()), "| late_chart", int(R.late_chart_flag.sum()), "| late_resolution", int(R.late_resolution_flag.sum()),
      "| fee_flag (all events)", int(E.fee_flag.sum()), "| open_after_day4 by family", E[~E.status.str.startswith("stub")].groupby("family").open_after_day4.sum().to_dict())
print(R[R.other_won][["event_id", "family", "rank", "title_date", "resolution_time_utc", "other_deadline_utc", "other_cause"]].to_string())
print("late-listed named markets (>1h / >6h / >24h):", int(MM.late_listed.sum()), int(MM.late_listed_6h.sum()), int(MM.late_listed_24h.sum()), "| events", MM[MM.late_listed].event_id.nunique())
