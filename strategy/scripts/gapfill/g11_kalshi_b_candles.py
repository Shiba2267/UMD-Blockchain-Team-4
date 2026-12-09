"""G11 step B - hourly candlesticks (trade price OHLC + yes bid/ask OHLC) for every market with volume > 0.
One raw file per market: data_ext/kalshi/raw/candles/<SERIES>/<ticker>.json.gz  {ticker, series, endpoint, status_at_fetch, fetched_at, candlesticks}
Re-runnable: a cached file is skipped when the market was finalized at fetch time; markets still open are re-fetched.
Usage: python g11_kalshi_b_candles.py [YYYYMMDD of the lists snapshot, default = latest]
"""
import sys, re, datetime as dt
import pandas as pd
from g11_kalshi_common import *

days = sorted(p.name for p in (RAW / "lists").iterdir() if p.is_dir())
DAY = sys.argv[1] if len(sys.argv) > 1 else days[-1]
D = RAW / "lists" / DAY
NOW = int(time.time())
CH = 4000 * 3600   # max 5,000 candles per request; chunk long-lived markets


def ts(s):
    return int(pd.Timestamp(s).timestamp())


todo = {}
for tk in ALL:
    for kind in ("hist", "live", "byevent"):
        f = D / f"markets_{kind}_{tk}.json.gz"
        if not f.exists():
            continue
        for m in rjson(f):
            if float(m.get("volume_fp") or m.get("volume") or 0) <= 0:
                continue
            k = m.get("_list", kind)
            if m["ticker"] in todo and k != "hist":
                continue          # prefer the historical endpoint when a ticker is in both listings
            todo[m["ticker"]] = (tk, k, m)
print("markets with volume > 0:", len(todo), flush=True)

done = skipped = empty = 0
for i, (ticker, (tk, kind, m)) in enumerate(todo.items()):
    d = RAW / "candles" / tk
    d.mkdir(exist_ok=True)
    f = d / (re.sub(r"[^A-Za-z0-9._-]", "_", ticker) + ".json.gz")
    final = m["status"] in ("finalized", "settled")
    if f.exists():
        old = rjson(f)
        if old.get("status_at_fetch") in ("finalized", "settled"):
            skipped += 1
            continue
    a = ts(m["open_time"]) - 3600
    b = min(NOW, ts(m["close_time"]) + 2 * 3600) if final else NOW
    paths = [f"/historical/markets/{ticker}/candlesticks", f"/series/{tk}/markets/{ticker}/candlesticks"]
    if kind != "hist":
        paths.reverse()
    cs, used = [], None
    for path in paths:
        got, ok, s = [], True, a
        while s < b:
            j = get(path, {"start_ts": s, "end_ts": min(b, s + CH), "period_interval": 60}, ok404=True)
            if j is None:
                ok = False
                break
            got += j.get("candlesticks", [])
            s += CH
        if ok:
            cs, used = got, path.split("/")[1]
            if got:
                break
    if not cs:
        empty += 1
    wjson(f, {"ticker": ticker, "series": tk, "endpoint": used, "status_at_fetch": m["status"],
              "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(), "start_ts": a, "end_ts": b, "candlesticks": cs})
    done += 1
    if done % 250 == 0:
        print(f"{i+1}/{len(todo)} fetched {done} skipped {skipped} empty {empty} requests {NREQ[0]} 429/5xx {N429[0]}", flush=True)
print(f"DONE fetched {done} skipped {skipped} empty {empty} requests {NREQ[0]} 429/5xx {N429[0]}", flush=True)
