"""G11 step A - series list, events and markets (live + historical) for every music-chart series.
Raw pages cached per day in data_ext/kalshi/raw/lists/<YYYYMMDD>/ ; re-running the same day makes no requests.
Usage: python g11_kalshi_a_lists.py [--refresh]
"""
import sys, datetime as dt
from g11_kalshi_common import *

REFRESH = "--refresh" in sys.argv
DAY = dt.datetime.utcnow().strftime("%Y%m%d")
D = RAW / "lists" / DAY
D.mkdir(parents=True, exist_ok=True)


def paged(path, key, params, tag, limit):
    f = D / f"{tag}.json.gz"
    if f.exists() and not REFRESH:
        return rjson(f)
    out, cur = [], None
    while True:
        p = dict(params, limit=limit)
        if cur:
            p["cursor"] = cur
        j = get(path, p)
        out += j.get(key, [])
        cur = j.get("cursor")
        if not cur or not j.get(key):
            break
    wjson(f, out)
    return out


# series list (whole exchange, one call) + cutoff
f = D / "series_all.json.gz"
if not f.exists() or REFRESH:
    wjson(f, get("/series")["series"])
    wjson(D / "historical_cutoff.json", get("/historical/cutoff"))
series = rjson(f)
print("series on exchange:", len(series), "| cutoff:", rjson(D / "historical_cutoff.json"))

for tk in ALL:
    ev = paged("/events", "events", {"series_ticker": tk}, f"events_{tk}", 200)
    mh = paged("/historical/markets", "markets", {"series_ticker": tk}, f"markets_hist_{tk}", 1000)
    ml = paged("/markets", "markets", {"series_ticker": tk}, f"markets_live_{tk}", 1000)
    print(f"{tk:26s} events {len(ev):4d} | markets historical {len(mh):6d} live {len(ml):5d}", flush=True)

# events that the series-level market listings missed (legacy tickers etc.) -> per-event historical fetch
import collections
for tk in ALL:
    ev = rjson(D / f"events_{tk}.json.gz")
    have = collections.Counter(m["event_ticker"] for m in rjson(D / f"markets_hist_{tk}.json.gz") + rjson(D / f"markets_live_{tk}.json.gz"))
    miss = [e["event_ticker"] for e in ev if e["event_ticker"] not in have]
    f = D / f"markets_byevent_{tk}.json.gz"
    if miss and (not f.exists() or REFRESH):
        out = []
        for et in miss:
            for path in ("/historical/markets", "/markets"):
                cur = None
                while True:
                    p = {"event_ticker": et, "limit": 1000}
                    if cur: p["cursor"] = cur
                    j = get(path, p)
                    ms = j.get("markets", [])
                    for m in ms: m["_list"] = "hist" if path.startswith("/hist") else "live"
                    out += ms
                    cur = j.get("cursor")
                    if not cur or not ms: break
        wjson(f, out)
    if miss:
        got = {m["event_ticker"] for m in rjson(f)}
        print(f"{tk}: {len(miss)} events absent from series listings; per-event fetch recovered {len(got)}; still empty {len(set(miss)-got)}", flush=True)
print("requests", NREQ[0], "429/5xx", N429[0])
