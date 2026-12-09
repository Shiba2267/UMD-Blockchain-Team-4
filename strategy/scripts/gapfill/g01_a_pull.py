"""G01 step A - pull everything needed for the canonical Polymarket set (re-runnable, raw responses cached).
  1. discovery: Gamma /events tag_id=100 (closed + open), the six weekly-song series, and two known stray ids
     -> raw/gamma/events_<id>.json (one file per classified event; closed events are final, open ones are re-fetched)
  2. 10-minute mids (CLOB /prices-history fidelity=10) for every named market that is NOT final in
     polymarket-history/cache/prices  -> raw/prices_10m/<market_id>.json
  3. trades (Data API /v2/trades): taker_only=true (true aggressor rows) AND taker_only=false (maker+taker rows)
     for EVERY event, so the whole tape comes from one pull; polymarket-history/cache/trades is used only as a
     cross-check / fallback in g01_b_build.py  -> raw/trades/<event_id>_{taker,all}.json.gz
Usage: python g01_a_pull.py [--no-discovery]   (closed events/markets already cached as final are skipped)"""
import sys, time, argparse
from concurrent.futures import ThreadPoolExecutor
from g01_lib import *

ap = argparse.ArgumentParser(); ap.add_argument("--no-discovery", action="store_true", help="reuse cached event files only")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
NOW = int(time.time())
GDIR = RAW / "gamma"; GDIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- 1. discovery
def page_events(params, tag):
    out, off = [], 0
    while True:
        sc, j, txt = http_json(f"{GAMMA}/events", dict(params, limit=50, offset=off, order="id", ascending="true"))
        if sc != 200 or not isinstance(j, list): print("discovery stop", tag, off, sc, txt[:120]); break
        if not j: break
        out += j; off += 50
    return out

if not a.no_discovery:
    t0 = time.time(); ev = {}
    n_tag = 0
    for closed in ("true", "false"):
        for e in page_events({"tag_id": 100, "closed": closed}, f"tag100 closed={closed}"):
            n_tag += 1; ev[e["id"]] = e
    print("tag_id=100 events", n_tag)
    for slug in SERIES:
        sc, j, txt = http_json(f"{GAMMA}/series", {"slug": slug})
        if sc != 200 or not j: print("series lookup failed", slug, sc, txt[:100]); continue
        sid = j[0]["id"]; got = 0
        for closed in ("true", "false"):
            for e in page_events({"series_id": sid, "closed": closed}, f"series {slug} closed={closed}"):
                got += 1
                if e["id"] not in ev: e["_found_by"] = f"series:{slug}"; ev[e["id"]] = e
        print("series", slug, sid, "events", got)
    for eid in EXTRA_EVENT_IDS:
        if eid not in ev:
            sc, j, txt = http_json(f"{GAMMA}/events/{eid}")
            if sc == 200 and isinstance(j, dict) and j.get("id"): j["_found_by"] = "explicit_id"; ev[eid] = j
            else: print("explicit id not found", eid, sc)
    kept = 0
    for eid, e in ev.items():
        c = classify(e["title"], e.get("description"))
        if not c: continue
        e["_family"], e["_rank"] = c; e["_fetched_at"] = NOW; e.setdefault("_found_by", "tag100")
        wjson(GDIR / f"event_{eid}.json", e); kept += 1
    print(f"discovery: {len(ev)} music/series events seen, {kept} weekly song events saved, requests {NREQ[0]}, {time.time()-t0:.0f}s")

events = [rjson(p) for p in sorted(GDIR.glob("event_*.json"))]
print("weekly song events on disk", len(events), "open", sum(not e.get("closed") for e in events))

# ---------------------------------------------------------------- 2. 10-minute prices for non-final markets
old = pd.read_csv(OLD / "data" / "markets.csv", dtype=str)
old_final = set(old[old.closed == "1"].market_id)
old_price_cache = {p.stem for p in (OLD / "cache" / "prices").glob("*.json")}
PDIR = RAW / "prices_10m"; PDIR.mkdir(parents=True, exist_ok=True)
jobs = []
for e in events:
    for m in e["markets"]:
        lab = m.get("groupItemTitle") or ""
        if m.get("negRiskOther") or re.match(r"^Song [A-Z0-9]+$", lab) or not m.get("clobTokenIds"): continue
        mid = m["id"]
        if mid in old_final and mid in old_price_cache: continue            # final in the team cache
        f = PDIR / f"{mid}.json"
        if f.exists() and rjson(f).get("final"): continue
        s = iso_ts(m.get("startDate")) or iso_ts(e.get("startDate"))
        closed = bool(m.get("closed")); ct = iso_ts(m.get("closedTime")) if closed else None
        if s is None: continue
        jobs.append((mid, json.loads(m["clobTokenIds"])[0], s - 3600, (ct + 600) if ct else NOW, closed, f))

def pull_prices(job, fidelity=10):
    mid, tok, s, e_, closed, f = job
    pts, errs = [], []
    while s < e_:
        e2 = min(s + 14 * 86400, e_)
        sc, j, txt = http_json(f"{CLOB}/prices-history", {"market": tok, "startTs": s, "endTs": e2, "fidelity": fidelity}, sleep=0.05)
        if sc == 200 and isinstance(j, dict): pts += [[p["t"], p["p"]] for p in j.get("history", [])]
        else: errs.append([s, e2, sc, txt[:120]])
        s = e2
    wjson(f, {"market_id": mid, "yes_token_id": tok, "fidelity": fidelity, "fetched_at": int(time.time()), "final": closed and not errs, "errors": errs, "history": pts})
    return len(pts), len(errs)

t0 = time.time(); n0 = NREQ[0]
with ThreadPoolExecutor(4) as ex: res = list(ex.map(pull_prices, jobs))
print(f"10m prices: pulled {len(jobs)} markets, {sum(r[0] for r in res)} points, {sum(r[1] for r in res)} window errors, requests {NREQ[0]-n0}, {time.time()-t0:.0f}s")

# ---------------------------------------------------------------- 3. trades
TDIR = RAW / "trades"; TDIR.mkdir(parents=True, exist_ok=True)
old_trade_cache = {p.stem for p in (OLD / "cache" / "trades").glob("*.json")}
DROP = ("icon", "bio", "profile_image", "profile_image_optimized", "title", "slug")

def pull_trades(job):
    eid, mode, closed, f = job
    rows, cur, err = [], None, None
    while True:
        p = {"event_id": eid, "limit": 1000, "taker_only": "true" if mode == "taker" else "false"}
        if cur: p["cursor"] = cur
        sc, j, txt = http_json(f"{DATA}/v2/trades", p, sleep=0.05)
        if sc != 200 or not isinstance(j, dict): err = [sc, txt[:150]]; break
        for t in j["data"]:
            for k in DROP: t.pop(k, None)
        rows += j["data"]
        if not j["pagination"].get("has_more"): break
        cur = j["pagination"]["next_cursor"]
    wjson(f, {"event_id": eid, "mode": mode, "fetched_at": int(time.time()), "final": closed and err is None, "error": err, "data": rows})
    return eid, mode, len(rows), err

jobs = []
for e in events:
    for mode in ("taker", "all"):
        f = TDIR / f"{e['id']}_{mode}.json.gz"
        if f.exists() and rjson(f).get("final"): continue
        jobs.append((e["id"], mode, bool(e.get("closed")), f))
t0 = time.time(); n0 = NREQ[0]
with ThreadPoolExecutor(4) as ex: res = list(ex.map(pull_trades, jobs))
bad = [r for r in res if r[3]]
print(f"trades: pulled {len(jobs)} event/mode files, {sum(r[2] for r in res)} rows, errors {len(bad)} {bad[:5]}, requests {NREQ[0]-n0}, {time.time()-t0:.0f}s")
print("total requests", NREQ[0])
