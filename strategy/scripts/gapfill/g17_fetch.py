"""G17 step 2: download Wayback captures (>= 6.5 s spacing, gzip cache in data_ext/apple/raw/<area>/<ts>.html.gz).
Phases (run in order, each skips what is cached):
  A  Apple Music Top 100 USA + Global (us storefront): first capture of every day
  B  iTunes US top-100: popvortex.com top-100-songs (last capture of every day) + kworb charts/itunes/us.html (first per day)
  C  Apple adaptive: for every playlist version date D (JSON-LD datePublished) still missing, try other captures
     (any storefront) taken between D 07:00 UTC and D+1 08:00 UTC until one carries version D (max 4 tries per date)
  D  kworb charts/apple_s/us.html (Apple Music US top 200 mirror), first capture per day
  E  popvortex repair: days whose phase-B capture is a bot-challenge page or undecoded zstd bytes -> try the other
     captures of that day, then the Wayback replay form (no id_) of the zstd ones into raw/popvortex_replay/
Needs g17_cdx.py to have been run first. Usage: python g17_fetch.py [A B C D]   (default: A B C D E)"""
import sys, os, collections, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import g17_lib as L

FROM = '20251001'
USA = 'https://music.apple.com/us/playlist/top-100-usa/pl.606afcbb70264d2eb2b51d8dbcfa6a12'
GLB = 'https://music.apple.com/us/playlist/top-100-global/pl.d25f5d1181894928af76c85c967f8f31'
STORE = L.SF_ALL[1:]


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def by_day(rows):
    d = collections.defaultdict(list)
    for r in sorted(rows):
        if r[0][:8] >= FROM:
            d[r[0][:8]].append(r)
    return d


def run(jobs, label):
    n = collections.Counter()
    log(f'phase {label}: {len(jobs)} jobs')
    for i, (area, ts, url) in enumerate(jobs):
        t, st = L.wb_fetch(area, ts, url, log=log)
        n[st.split(':')[0]] += 1
        if st != 'cached' and (i % 10 == 0 or st.startswith('failed')):
            log(f'  {label} {i + 1}/{len(jobs)} {area} {ts} {st} {len(t or "")}')
    log(f'phase {label} done', dict(n))


def versions(area):
    """set of datePublished dates (YYYYMMDD) seen in cached captures of an Apple area, and ts -> version map"""
    out = {}
    d = os.path.join(L.RAW, area)
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith('.html.gz'):
            meta, rows = L.parse_apple(L.read_cached(area, f[:14]))
            out[f[:14]] = (meta.get('playlist_updated_utc') or '')[:10].replace('-', '') if rows else ''
    return out


phases = [a.upper() for a in sys.argv[1:]] or ['A', 'B', 'C', 'D', 'E']
try:
    for ph in phases:
        if ph == 'A':
            u, g = by_day(L.cdx_rows('am_usa_us')), by_day(L.cdx_rows('am_global_us'))
            jobs = []
            for day in sorted(set(u) | set(g)):
                if day in u: jobs.append(('am_usa', u[day][0][0], USA))
                if day in g: jobs.append(('am_global', g[day][0][0], GLB))
            run(jobs, 'A')
        elif ph == 'B':
            pv, kw = by_day(L.cdx_rows('popvortex_top100')), by_day(L.cdx_rows('kworb_itunes_us'))
            jobs = []
            for day in sorted(set(pv) | set(kw)):
                if day in pv: jobs.append(('popvortex', pv[day][-1][0], pv[day][-1][1]))
                if day in kw: jobs.append(('kworb_itunes_us', kw[day][0][0], kw[day][0][1]))
            run(jobs, 'B')
        elif ph == 'C':
            # Apple publishes a new playlist version once a day at 00:00 US Pacific (07:00 or 08:00 UTC). For every
            # version date D still missing, try captures (any storefront) taken between D 07:00 UTC and D+1 08:00 UTC,
            # safest window first, until one carries version D.
            import datetime as dt
            for area, slug in (('am_usa', 'usa'), ('am_global', 'global')):
                allc = {}
                for sf in ['us'] + STORE:
                    for r in L.cdx_rows(f'am_{slug}_{sf}'):
                        if r[0][:8] >= FROM:
                            allc[r[0]] = r[1]
                ver = versions(area)
                have = set(ver.values())
                fetched_digestless = set(ver)
                d0, d1 = dt.date(2025, 10, 1), dt.datetime.utcnow().date()
                missing = [d0 + dt.timedelta(days=i) for i in range((d1 - d0).days + 1)]
                missing = [d for d in missing if d.strftime('%Y%m%d') not in have]
                log(f'phase C {area}: {len(have)} versions on disk, {len(missing)} version dates missing')
                n_try = n_ok = 0
                for d in missing:
                    D, N = d.strftime('%Y%m%d'), (d + dt.timedelta(days=1)).strftime('%Y%m%d')
                    safe = sorted([t for t in allc if D + '080500' <= t <= N + '065500'], reverse=True)
                    edge = sorted([t for t in allc if (D + '070000' <= t < D + '080500') or (N + '065500' < t <= N + '080000')])
                    got = False
                    for ts in [t for t in safe + edge if t not in fetched_digestless][:4]:
                        t, st = L.wb_fetch(area, ts, allc[ts], log=log)
                        n_try += 1
                        fetched_digestless.add(ts)
                        if t:
                            meta, rows = L.parse_apple(t)
                            v = (meta.get('playlist_updated_utc') or '')[:10].replace('-', '')
                            if rows and v == D:
                                got = True; n_ok += 1
                                break
                    if n_try and n_try % 10 == 0:
                        log(f'  C {area} tried {n_try} recovered {n_ok} (at {D})')
                log(f'phase C {area} done: tried {n_try}, recovered {n_ok} of {len(missing)} missing version dates')
        elif ph == 'D':
            ka = by_day(L.cdx_rows('kworb_apple_us'))
            run([('kworb_apple_us', c[0][0], c[0][1]) for d, c in sorted(ka.items())], 'D')
        elif ph == 'E':
            pv = by_day(L.cdx_rows('popvortex_top100'))

            def good(area, ts):
                t = L.read_cached(area, ts)
                return bool(t) and len(L.parse_popvortex(t)[1]) >= 50
            n_try = n_ok = 0
            for day, cs in sorted(pv.items()):
                if any(good('popvortex', c[0]) or good('popvortex_replay', c[0]) for c in cs):
                    continue
                ok = False
                for c in sorted(cs, key=lambda c: c[0], reverse=True):       # other raw captures of the day, big ones only
                    if L.body_kind('popvortex', c[0]) == 'missing' and int(c[4] or 0) > 10000:
                        t, st = L.wb_fetch('popvortex', c[0], c[1], log=log); n_try += 1
                        if good('popvortex', c[0]):
                            ok = True; break
                if not ok:
                    for c in sorted(cs, key=lambda c: c[0], reverse=True):   # replay form decodes zstd server-side
                        if L.body_kind('popvortex', c[0]) == 'zstd':
                            t, st = L.wb_fetch('popvortex_replay', c[0], c[1], log=log, flag=''); n_try += 1
                            if good('popvortex_replay', c[0]):
                                ok = True; break
                n_ok += ok
                log(f'  E {day} {"recovered" if ok else "NOT recovered"} kinds={[L.body_kind("popvortex", c[0]) for c in cs]}')
            log(f'phase E done: {n_try} fetches, {n_ok} days recovered')
except L.HostRefusing as e:
    log('STOPPED: host keeps refusing:', e)
    sys.exit(2)
log('all phases finished')
