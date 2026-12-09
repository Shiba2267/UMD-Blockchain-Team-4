"""G06 - order-book snapshots for every Yes token of the open weekly music events.

One snapshot = Gamma discovery (cached 15 min) + POST clob/books (50 tokens per call) + POST clob/midpoints.
Appends one row per token to data_ext/live/books/<UTC date>.parquet.  Cannot be backfilled.
"""
import datetime as dt
import json
import re

import numpy as np
import pandas as pd

from common import LIVE, append_parquet, http, iso, load_state, log, save_raw, save_state, utcnow

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
BOOKS_DIR = LIVE / "books"
DISCOVERY_TTL_S = 15 * 60
HOLDOUT_AFTER = dt.date(2026, 11, 13)  # events with a title date after this are the sealed test set
SERIES_FAMILY = {
    "1-spotify-song": ("spotify_global", 1), "2-spotify-song": ("spotify_global", 2),
    "top-us-spotify-song": ("spotify_us", 1), "2-us-spotify-song": ("spotify_us", 2),
    "billboard-1-song": ("billboard_hot100", 1), "billboard-2-song": ("billboard_hot100", 2),
}
MONTHS = {m: i + 1 for i, m in enumerate(
    "January February March April May June July August September October November December".split())}
N_LEVELS = 5


def classify(event):
    """(family, rank) for a weekly song event, else None. Title rule from report 09, series slug as fallback."""
    title = event.get("title") or ""
    m = re.match(r"Billboard Hot 100 #([12]) Song Week of", title)
    if m:
        return "billboard_hot100", int(m.group(1))
    m = re.match(r"#([12]) .*song.*this week\?", title)
    if m and "Spotify" in (title + (event.get("description") or "")):
        return ("spotify_us" if re.search(r"\bUS\b", title) else "spotify_global"), int(m.group(1))
    for s in event.get("series") or []:
        if s.get("slug") in SERIES_FAMILY and re.search(r"this week|Week of", title):
            return SERIES_FAMILY[s["slug"]]
    return None


def title_date(event):
    """Date printed in the title ('(December 4)' / 'Week of December 12'); year taken from the event end date."""
    m = re.search(r"(?:\(|Week of )([A-Z][a-z]+) (\d+)", event.get("title") or "")
    end = pd.to_datetime(event.get("endDate"), utc=True, errors="coerce")
    if not m or m.group(1) not in MONTHS or pd.isna(end):
        return None
    best = None
    for yr in (end.year - 1, end.year, end.year + 1):
        try:
            d = dt.date(yr, MONTHS[m.group(1)], int(m.group(2)))
        except ValueError:
            continue
        if best is None or abs((d - end.date()).days) < abs((best - end.date()).days):
            best = d
    return best


def tracking_week(family, tdate):
    """Audit convention 2: Spotify = Fri..Thu ending the last Thursday on/before the title date;
    Billboard = Fri S-15 .. Thu S-9 for title Saturday S."""
    if tdate is None:
        return None, None
    if family.startswith("spotify"):
        thu = tdate - dt.timedelta(days=(tdate.weekday() - 3) % 7)
    else:
        thu = tdate - dt.timedelta(days=9)
    return thu - dt.timedelta(days=6), thu


def discover(force=False):
    """List of token dicts for all open weekly song events. Cached in state/open_tokens.json for 15 minutes."""
    st = load_state("open_tokens.json")
    if not force and st.get("fetched_epoch") and utcnow().timestamp() - st["fetched_epoch"] < DISCOVERY_TTL_S:
        return st["tokens"], st["fetched_at"]
    events, off = [], 0
    while True:
        r = http("GET", f"{GAMMA}/events", params=dict(tag_id=100, closed="false", limit=50, offset=off,
                                                        order="id", ascending="true"))
        r.raise_for_status()
        page = r.json()
        events += page
        if len(page) < 50:
            break
        off += 50
    seen = {e["id"] for e in events}
    for sid_slug in SERIES_FAMILY:  # second route (report 09 item 7): series slug, in case the tag is missing
        try:
            r = http("GET", f"{GAMMA}/events", params=dict(series_slug=sid_slug, closed="false", limit=50), retries=1)
            if r.status_code == 200:
                for e in r.json():
                    if e["id"] not in seen:
                        events.append(e)
                        seen.add(e["id"])
        except Exception as e:
            log.warning("books: series route %s failed: %r", sid_slug, e)
    tokens = []
    for e in events:
        c = classify(e)
        if not c or e.get("closed"):
            continue
        td = title_date(e)
        wk0, wk1 = tracking_week(c[0], td)
        for m in e.get("markets") or []:
            if not m.get("clobTokenIds") or m.get("closed"):
                continue
            yes, no = json.loads(m["clobTokenIds"])[:2]
            label = (m.get("groupItemTitle") or "").strip()
            fs = m.get("feeSchedule") or {}
            tokens.append(dict(
                event_id=str(e["id"]), event_title=e["title"], family=c[0], rank=c[1],
                title_date=str(td) if td else None,
                tracking_week_start=str(wk0) if wk0 else None, tracking_week_end=str(wk1) if wk1 else None,
                is_holdout=bool(td and td > HOLDOUT_AFTER),
                event_end_utc=e.get("endDate"),
                market_id=str(m["id"]), condition_id=m.get("conditionId"), label=label,
                is_other=bool(m.get("negRiskOther")) or label.lower() == "other",
                is_placeholder=bool(re.match(r"^Song [A-Z0-9]+$", label)),
                token_id=yes, no_token_id=no,
                accepting_orders=bool(m.get("acceptingOrders")), active=bool(m.get("active")),
                fees_enabled=bool(m.get("feesEnabled")), fee_rate=fs.get("rate"),
                gamma_volume_shares=float(m.get("volume") or 0),
            ))
    fetched_at = iso()
    save_state("open_tokens.json", dict(fetched_at=fetched_at, fetched_epoch=utcnow().timestamp(), tokens=tokens))
    log.info("books: discovery %d open music-tag events -> %d song events, %d Yes tokens",
             len(events), len({t["event_id"] for t in tokens}), len(tokens))
    return tokens, fetched_at


def _levels(side, reverse):
    lv = sorted(((float(o["price"]), float(o["size"])) for o in side or []), reverse=reverse)
    return lv


def book_row(b):
    """Flatten one CLOB book into best quotes, top-5 levels and depth measures."""
    bids = _levels(b.get("bids"), True)    # best (highest) bid first
    asks = _levels(b.get("asks"), False)   # best (lowest) ask first
    r = {}
    bb = bids[0][0] if bids else np.nan
    ba = asks[0][0] if asks else np.nan
    r.update(best_bid=bb, best_ask=ba,
             bid_size=bids[0][1] if bids else 0.0, ask_size=asks[0][1] if asks else 0.0,
             spread=ba - bb if bids and asks else np.nan,
             mid_book=(ba + bb) / 2 if bids and asks else np.nan)
    for i in range(N_LEVELS):
        r[f"bid_px_{i+1}"] = bids[i][0] if i < len(bids) else np.nan
        r[f"bid_sz_{i+1}"] = bids[i][1] if i < len(bids) else np.nan
        r[f"ask_px_{i+1}"] = asks[i][0] if i < len(asks) else np.nan
        r[f"ask_sz_{i+1}"] = asks[i][1] if i < len(asks) else np.nan
    eps = 1e-9
    # depth within 2 cents of the touch on each side (shares, and USD = sum price*size)
    b2 = [(p, s) for p, s in bids if p >= bb - 0.02 - eps]
    a2 = [(p, s) for p, s in asks if p <= ba + 0.02 + eps]
    r.update(bid_depth_2c_shares=sum(s for _, s in b2), ask_depth_2c_shares=sum(s for _, s in a2),
             bid_depth_2c_usd=sum(p * s for p, s in b2), ask_depth_2c_usd=sum(p * s for p, s in a2))
    # depth within 2 cents of the book mid (what a taker reaches paying at most mid+2c / selling at least mid-2c)
    if bids and asks:
        mid = (ba + bb) / 2
        r.update(bid_depth_mid2c_shares=sum(s for p, s in bids if p >= mid - 0.02 - eps),
                 ask_depth_mid2c_shares=sum(s for p, s in asks if p <= mid + 0.02 + eps))
    else:
        r.update(bid_depth_mid2c_shares=0.0, ask_depth_mid2c_shares=0.0)
    r.update(bid_depth_total_usd=sum(p * s for p, s in bids), ask_depth_total_shares=sum(s for _, s in asks),
             n_bid_levels=len(bids), n_ask_levels=len(asks))
    if bids and asks:
        r["book_state"] = "two_sided"
    elif bids:
        r["book_state"] = "bid_only"
    elif asks:
        r["book_state"] = "ask_only"
    else:
        r["book_state"] = "empty"
    return r


def snapshot(keep_raw=None):
    """Take one snapshot. Returns (n_rows_written, path). keep_raw: None = one raw copy per UTC hour."""
    tokens, discovered_at = discover()
    if not tokens:
        log.warning("books: no open song events found")
        return 0, None
    t0 = utcnow()
    ids = [t["token_id"] for t in tokens]
    books, mids, errors = {}, {}, []
    raw_all = []
    for i in range(0, len(ids), 50):
        body = [{"token_id": x} for x in ids[i:i + 50]]
        try:
            r = http("POST", f"{CLOB}/books", json=body, retries=2, backoff=1.0, timeout=30)
            r.raise_for_status()
            js = r.json()
            raw_all += js
            for b in js:
                books[b["asset_id"]] = b
        except Exception as e:
            errors.append(f"books[{i}]: {e!r}")
        try:
            r = http("POST", f"{CLOB}/midpoints", json=body, retries=1, backoff=1.0, timeout=30)
            if r.status_code == 200:
                mids.update(r.json())
            else:
                errors.append(f"midpoints[{i}]: HTTP {r.status_code}")
        except Exception as e:
            errors.append(f"midpoints[{i}]: {e!r}")
    t1 = utcnow()
    for e in errors:
        log.warning("books: %s", e)
    if not books:
        raise RuntimeError("books: no book returned by any batch: " + "; ".join(errors))
    rows = []
    ts = iso(t0)
    for t in tokens:
        r = dict(ts_utc=ts, request_seconds=round((t1 - t0).total_seconds(), 3), **t)
        b = books.get(t["token_id"])
        if b is None:
            r.update(book_row({}))
            r["book_state"] = "no_book"
            r.update(book_ts_utc=None, tick_size=np.nan, min_order_size=np.nan, neg_risk=None,
                     last_trade_price=np.nan, book_hash=None)
        else:
            r.update(book_row(b))
            bts = pd.to_datetime(int(b["timestamp"]), unit="ms", utc=True) if b.get("timestamp") else None
            r.update(book_ts_utc=bts.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z" if bts is not None else None,
                     tick_size=float(b.get("tick_size") or "nan"), min_order_size=float(b.get("min_order_size") or "nan"),
                     neg_risk=b.get("neg_risk"),
                     last_trade_price=float(b["last_trade_price"]) if b.get("last_trade_price") not in (None, "") else np.nan,
                     book_hash=b.get("hash"))
        mp = mids.get(t["token_id"])
        if isinstance(mp, dict):
            mp = mp.get("mid")
        r["midpoint_api"] = float(mp) if mp not in (None, "") else np.nan
        r["discovered_at_utc"] = discovered_at
        r["source"] = "clob.polymarket.com/books+midpoints"
        rows.append(r)
    df = pd.DataFrame(rows)
    # quality flag: a mid is only meaningful when the event's listed Yes mids sum to 0.90-1.10 (audit convention 3)
    sm = df.groupby("event_id").mid_book.transform(lambda s: s.sum(min_count=1))
    df["event_sum_mid"] = sm
    df["event_coherent"] = sm.between(0.90, 1.10)
    df["quality"] = np.where(df.book_state != "two_sided", df.book_state,
                             np.where(df.spread > 0.5, "placeholder_quotes",
                                      np.where(df.event_coherent, "ok", "event_incoherent")))
    path = BOOKS_DIR / f"{t0:%Y-%m-%d}.parquet"
    n = append_parquet(path, df)
    hour_key = f"{t0:%Y%m%dT%H}"
    st = load_state("books_raw.json")
    if keep_raw or (keep_raw is None and st.get("last_raw_hour") != hour_key):
        save_raw("books", f"books_{t0:%Y%m%dT%H%M%SZ}.json", json.dumps(raw_all))
        save_state("books_raw.json", {"last_raw_hour": hour_key})
    log.info("books: snapshot %s  %d tokens, %d books (%d two-sided), %d midpoints, %.2fs -> %s (%d rows in file)",
             ts, len(tokens), len(books), int((df.book_state == "two_sided").sum()), len(mids),
             (t1 - t0).total_seconds(), path.name, n)
    return len(df), path
