"""G20 refresh, GLOBAL only (2026-12-06). Same request logic as G20_official_spotify_pull.py, restricted to
regional-global-daily / regional-global-weekly. Step 1: ONE test request. On 401/403 it stops immediately (no retry).
Step 2 (only if the test returned 200): pull the global daily dates 2025-10-01..yesterday and the global weekly
Thursdays 2025-10-02..today that are not on disk, newest first, 1.2 s spacing. The token is sent only to
charts-spotify-com-service.spotify.com and is never printed."""
import requests, gzip, re, time, datetime as dt, pathlib
BASE = pathlib.Path(r"C:\Users\Sheam\Blockchain Project")
RAW = BASE / "UMD-Blockchain-Team-4/strategy/data_ext/spotify/official/raw"
HOST = "https://charts-spotify-com-service.spotify.com/auth/v0/charts"
t = re.sub(r'^(authorization:\s*)?bearer\s+', '', open(BASE / '.spotify_charts_token.txt', encoding='utf-8-sig').read().strip(), flags=re.I).strip()
H = {'Authorization': 'Bearer ' + t, 'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json',
     'Origin': 'https://charts.spotify.com', 'Referer': 'https://charts.spotify.com/'}
now = dt.datetime.now(dt.timezone.utc)
last = (now - dt.timedelta(days=1)).date()


def get(alias, date):
    r = requests.get(f"{HOST}/{alias}/{date}", headers=H, timeout=40, allow_redirects=False)
    return r


def drange(a, b):
    d = b
    while d >= a:
        yield d
        d -= dt.timedelta(days=1)


jobs = [("regional-global-daily", d.isoformat()) for d in drange(dt.date(2025, 10, 1), last)]
jobs += [("regional-global-weekly", d.isoformat()) for d in drange(dt.date(2025, 10, 2), last) if d.weekday() == 3]
jobs = [j for j in jobs if not (RAW / f"{j[0]}_{j[1]}.json.gz").exists() and not (RAW / f"{j[0]}_{j[1]}.404").exists()]
print(now.isoformat(timespec="seconds"), "missing global jobs", len(jobs), flush=True)
test = ("regional-global-daily", "2026-11-30")
r = get(*test)
print("TEST", test, "HTTP", r.status_code, "bytes", len(r.content), flush=True)
if r.status_code != 200:
    print("STOP: token not usable (no retry). Nothing pulled.", flush=True)
    raise SystemExit(0)
(RAW / f"{test[0]}_{test[1]}.json.gz").write_bytes(gzip.compress(r.content))
st = {"ok": 1, "nf": 0, "err": 0}
for i, (alias, date) in enumerate(jobs):
    f = RAW / f"{alias}_{date}.json.gz"
    if f.exists():
        continue
    time.sleep(1.2)
    try:
        r = get(alias, date)
    except Exception as e:
        print("EXC", alias, date, type(e).__name__, flush=True); st["err"] += 1; continue
    if r.status_code == 200:
        f.write_bytes(gzip.compress(r.content)); st["ok"] += 1
    elif r.status_code in (401, 403):
        print("AUTH STOP", r.status_code, alias, date, flush=True); break
    elif r.status_code == 404:
        st["nf"] += 1; (RAW / f"{alias}_{date}.404").write_text("")
    elif r.status_code == 429:
        print("429 - stopping", alias, date, flush=True); break
    else:
        print("HTTP", r.status_code, alias, date, flush=True); st["err"] += 1
    if i % 25 == 0:
        print(dt.datetime.now().strftime("%H:%M:%S"), i, st, flush=True)
print("DONE", st, flush=True)
