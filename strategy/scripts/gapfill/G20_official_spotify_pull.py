"""G20: official Spotify charts pull (needs Bearer token file outside repo). Re-runnable; caches raw gz JSON.
Priority order: daily 2025-10-01..today, weekly 2023-01..today, daily Nov-Jan of prior seasons, then remaining dailies back to 2022-10."""
import requests, gzip, re, sys, time, threading, datetime as dt, pathlib
from concurrent.futures import ThreadPoolExecutor
BASE = pathlib.Path(r"C:\Users\Sheam\Blockchain Project")
RAW = BASE / "UMD-Blockchain-Team-4/strategy/data_ext/spotify/official/raw"; RAW.mkdir(parents=True, exist_ok=True)
t = re.sub(r'^(authorization:\s*)?bearer\s+', '', open(BASE/'.spotify_charts_token.txt', encoding='utf-8-sig').read().strip(), flags=re.I).strip()
H = {'Authorization': 'Bearer '+t, 'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'Origin': 'https://charts.spotify.com', 'Referer': 'https://charts.spotify.com/'}
today = dt.date.today() - dt.timedelta(days=1); stop = threading.Event(); lock = threading.Lock(); stats = {'ok': 0, 'skip': 0, 'err': 0, 'nf': 0}
def days(a, b):
    d = a
    while d <= b: yield d; d += dt.timedelta(days=1)
def thursdays(a, b): return [d for d in days(a, b) if d.weekday() == 3]
jobs = []
def add(kind, ds):
    for d in ds:
        for reg in ('us', 'global'): jobs.append((f'regional-{reg}-{kind}', d.isoformat()))
add('daily', sorted(days(dt.date(2025, 10, 1), today), reverse=True))
add('weekly', sorted(thursdays(dt.date(2023, 1, 1), today), reverse=True))
for y in (2024, 2023, 2022): add('daily', sorted(days(dt.date(y, 11, 1), dt.date(y+1, 1, 15)), reverse=True))
add('daily', sorted(days(dt.date(2022, 10, 1), dt.date(2025, 9, 30)), reverse=True))
seen = set(); jobs = [j for j in jobs if not (j in seen or seen.add(j))]
def fetch(job):
    alias, date = job; f = RAW / f'{alias}_{date}.json.gz'
    if f.exists(): stats['skip'] += 1; return
    if stop.is_set(): return
    for attempt in range(4):
        try:
            r = requests.get(f'https://charts-spotify-com-service.spotify.com/auth/v0/charts/{alias}/{date}', headers=H, timeout=40)
        except Exception as e:
            print('EXC', alias, date, type(e).__name__, flush=True); time.sleep(3*(attempt+1)); continue
        if r.status_code == 200:
            f.write_bytes(gzip.compress(r.content)); stats['ok'] += 1; time.sleep(1.2); return
        if r.status_code in (401, 403): stop.set(); print('AUTH STOP', r.status_code, alias, date, flush=True); return
        if r.status_code == 404: stats['nf'] += 1; (RAW / f'{alias}_{date}.404').write_text(''); return
        if r.status_code == 429: print('429', alias, date, r.headers.get('Retry-After'), flush=True); time.sleep(int(r.headers.get('Retry-After', 10)) + 2); continue
        print('HTTP', r.status_code, alias, date, r.text[:80].replace(chr(10),' '), flush=True); time.sleep(5*(attempt+1))
    stats['err'] += 1
print('jobs', len(jobs), flush=True)
jobs = [j for j in jobs if not (RAW / f'{j[0]}_{j[1]}.404').exists()]
with ThreadPoolExecutor(1) as ex:
    for i, _ in enumerate(ex.map(fetch, jobs)):
        if stop.is_set(): break
        if i % 50 == 0: print(dt.datetime.now().strftime('%H:%M:%S'), i, stats, flush=True)
print('DONE', stats, 'stopped_on_auth', stop.is_set(), flush=True)
