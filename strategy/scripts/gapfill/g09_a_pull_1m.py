"""G09 step A - 1-minute Yes mids for every named market: CLOB /prices-history fidelity=1, explicit startTs/endTs, 14-day windows.
Raw: strategy/data_ext/pm/raw/prices_1m/<market_id>.json.gz  (closed markets cached as final and skipped on re-run;
open markets are re-fetched in full). Every window's HTTP status and point count is stored, so the file records exactly
what the endpoint returned.   Usage: python g09_a_pull_1m.py [--limit N]"""
import sys, argparse
from concurrent.futures import ThreadPoolExecutor
from g01_lib import *
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); a = ap.parse_args()
D = RAW / "prices_1m"; D.mkdir(parents=True, exist_ok=True)
M = pd.read_parquet(PM / "markets_all.parquet"); M = M[M.is_named]
NOW = int(time.time())
ep = lambda s: None if pd.isna(s) else int((s - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1))
jobs = []
for r in M.itertuples():
    f = D / f"{r.market_id}.json.gz"
    if f.exists():
        try:
            if rjson(f).get("final"): continue
        except Exception: pass
    s = ep(r.market_start_utc) or ep(r.event_start_utc)
    if s is None: continue                                  # never-activated stub market: no start time at all
    ct = ep(r.market_close_utc) if r.closed else None
    jobs.append((r.market_id, r.yes_token_id, s - 3600, (ct + 600) if ct else NOW, bool(r.closed), f))
if a.limit: jobs = jobs[:a.limit]
print("markets to pull", len(jobs), "of", len(M), flush=True)

def pull(job):
    mid, tok, s, e_, closed, f = job
    pts, wins = [], []
    while s < e_:
        e2 = min(s + 14 * 86400, e_)
        sc, j, txt = http_json(f"{CLOB}/prices-history", {"market": tok, "startTs": s, "endTs": e2, "fidelity": 1}, sleep=0.05)
        ok = sc == 200 and isinstance(j, dict) and "history" in j
        h = j["history"] if ok else []
        pts += [[p["t"], p["p"]] for p in h]
        wins.append([s, e2, sc, len(h), "" if ok else txt[:150]])
        s = e2
    bad = [w for w in wins if w[2] != 200]
    wjson(f, {"market_id": int(mid), "yes_token_id": tok, "fidelity": 1, "fetched_at": int(time.time()), "final": closed and not bad, "windows": wins, "history": pts})
    return len(pts), len(bad), len(wins)

t0 = time.time(); done = pts = bad = 0
with ThreadPoolExecutor(4) as ex:
    for n, b, w in ex.map(pull, jobs):
        done += 1; pts += n; bad += b
        if done % 100 == 0: print(f"{done}/{len(jobs)} markets, {pts} points, {bad} failed windows, {NREQ[0]} requests, {time.time()-t0:.0f}s", flush=True)
print(f"DONE {done} markets, {pts} points, {bad} failed windows, {NREQ[0]} requests, {time.time()-t0:.0f}s", flush=True)
