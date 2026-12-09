"""G10 - resolution metadata from the Data API (/v2/resolutions?event_id=), one cached request chain per event.
Output: strategy/data_ext/pm/resolutions.csv (one row per condition = market, joined to markets_all).
Raw: strategy/data_ext/pm/raw/resolutions/<event_id>.json (closed events cached as final; open events re-fetched).
Usage: python g10_resolutions.py"""
import sys
from g01_lib import *
sys.stdout.reconfigure(encoding="utf-8")
RD = RAW / "resolutions"; RD.mkdir(parents=True, exist_ok=True)
M = pd.read_parquet(PM / "markets_all.parquet")
ev = M.drop_duplicates("event_id")[["event_id", "event_closed"]]
n_pull = 0
for r in ev.itertuples():
    f = RD / f"{r.event_id}.json"
    if f.exists() and rjson(f).get("final"): continue
    rows, cur, err, pages = [], None, None, 0
    while True:
        p = {"event_id": r.event_id, "limit": 500}
        if cur: p["cursor"] = cur
        sc, j, txt = http_json(f"{DATA}/v2/resolutions", p, sleep=0.1)
        if sc != 200 or not isinstance(j, dict) or "data" not in j: err = [sc, txt[:200]]; break
        rows += j["data"]; pages += 1
        pg = j.get("pagination") or {}
        if not pg.get("has_more"): break
        cur = pg.get("next_cursor")
        if not cur: break
    wjson(f, {"event_id": int(r.event_id), "fetched_at": int(time.time()), "final": bool(r.event_closed) and err is None, "error": err, "pages": pages, "data": rows})
    n_pull += 1
print("events pulled now", n_pull, "requests", NREQ[0])

out, errs = [], []
for r in ev.itertuples():
    j = rjson(RD / f"{r.event_id}.json")
    if j["error"]: errs.append((r.event_id, j["error"]))
    for x in j["data"]:
        x = dict(x); x["event_id"] = r.event_id; x["fetched_at_utc"] = utc_str(j["fetched_at"]); out.append(x)
R = pd.DataFrame(out)
print("resolution rows", len(R), "| events with rows", R.event_id.nunique(), "of", len(ev), "| errors", errs[:5])
R = R.drop_duplicates(["event_id", "condition_id", "transaction_hash", "log_index"])
R["last_update_ts"] = pd.to_numeric(R.last_update_timestamp, errors="coerce").astype("Int64")
R["last_update_utc"] = R.last_update_ts.map(utc_str)
R = R.rename(columns={"status": "uma_status", "price": "uma_price", "transaction_hash": "last_update_tx_hash"}).drop(columns=["last_update_timestamp"])
print("rows per condition:", R.groupby("condition_id").size().value_counts().to_dict())
mc = ["event_id", "market_id", "condition_id", "family", "rank", "event_title", "title_date", "tracking_week_fri", "tracking_week_thu", "label", "is_named", "is_other",
      "is_placeholder", "closed", "won", "market_close_utc", "event_closed_utc", "is_holdout"]
O = M[mc].merge(R.drop(columns=["event_id"]), on="condition_id", how="left")
O["has_resolution_row"] = O.uma_status.notna()
# derived: lag between the last oracle update and Gamma closedTime (seconds); negative = oracle update precedes closedTime
ct = (O.market_close_utc - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)
O["close_minus_last_update_s"] = (ct.astype("float64") - O.last_update_ts.astype("float64"))
O["source"] = "data-api /v2/resolutions"
O["quality"] = np.where(O.has_resolution_row, "raw (only the LAST oracle update is exposed: no separate proposal timestamp)", "no row returned by endpoint")
for c_ in ("title_date", "tracking_week_fri", "tracking_week_thu"): O[c_] = O[c_].dt.strftime("%Y-%m-%d")
O = O.sort_values(["family", "rank", "title_date", "event_id", "market_id"])
O.to_csv(PM / "resolutions.csv", index=False, encoding="utf-8")
print("resolutions.csv", O.shape, "| markets with a row", int(O.has_resolution_row.sum()), "of", len(O))
print("by type:", O.groupby(["is_named", "is_other", "is_placeholder"]).has_resolution_row.agg(["sum", "size"]).to_string())
print("uma_status:", O.uma_status.value_counts(dropna=False).to_dict())
print("was_disputed:", O.was_disputed.value_counts(dropna=False).to_dict(), "| extended_review:", O.extended_review.value_counts(dropna=False).to_dict())
print("uma_price:", O.uma_price.value_counts(dropna=False).head(8).to_dict()); print("proposed_price:", O.proposed_price.value_counts(dropna=False).head(8).to_dict())
print("events with any disputed market:", O[O.was_disputed == True].event_id.nunique())
print(O[O.was_disputed == True][["event_id", "family", "rank", "title_date", "label", "won", "uma_status", "proposed_price", "reproposed_price", "uma_price", "last_update_utc", "market_close_utc"]].to_string())
x = O[O.has_resolution_row & O.closed & O.is_named]
print("close_minus_last_update_s on closed named markets:", x.close_minus_last_update_s.describe().round(1).to_dict())
