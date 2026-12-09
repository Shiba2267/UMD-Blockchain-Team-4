"""G17 step 1: Wayback CDX listings (all status-200 captures, not collapsed) for Apple Music Top 100 playlist
pages and iTunes-US chart candidates. Cached in data_ext/apple/raw/cdx/<name>.json; cached files are skipped.
Usage: python g17_cdx.py [--force name]"""
import requests, time, json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'data_ext', 'apple', 'raw', 'cdx'))
os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 research-script'}
FROM, TO = '20251001', '20261231'
USA = 'pl.606afcbb70264d2eb2b51d8dbcfa6a12'
GLB = 'pl.d25f5d1181894928af76c85c967f8f31'
SF = ['us', 'gb', 'ca', 'au', 'de', 'fr', 'jp', 'es', 'it', 'br', 'mx', 'in', 'nl', 'se', 'ie', 'nz', 'za', 'kr', 'ph', 'ng']
T = {}
for sf in SF:
    T[f'am_global_{sf}'] = (f'music.apple.com/{sf}/playlist/top-100-global/{GLB}', 'prefix')
    T[f'am_usa_{sf}'] = (f'music.apple.com/{sf}/playlist/top-100-usa/{USA}', 'prefix')
T.update({
    'kworb_itunes_us': ('kworb.net/charts/itunes/us.html', 'exact'),
    'kworb_apple_us': ('kworb.net/charts/apple_s/us.html', 'exact'),
    'kworb_pop': ('kworb.net/pop/', 'exact'),
    'kworb_popus': ('kworb.net/popus/', 'exact'),
    'itunes_rss_topsongs': ('itunes.apple.com/us/rss/topsongs/', 'prefix'),
    'apple_rss_v2_us': ('rss.applemarketingtools.com/api/v2/us/music/', 'prefix'),
    'apple_rss_v2_us_b': ('rss.marketingtools.apple.com/api/v2/us/music/', 'prefix'),
    'popvortex_top100': ('popvortex.com/music/charts/top-100-songs.php', 'exact'),
    'itunescharts_us': ('itunescharts.net/us/charts/songs/', 'prefix'),
    'apple_music_charts_top_songs_us': ('music.apple.com/us/top-charts/songs', 'prefix'),
    'kworb_radio': ('kworb.net/radio/', 'exact'),
})
force = set(sys.argv[2:]) if len(sys.argv) > 2 and sys.argv[1] == '--force' else set()
only = set(sys.argv[2:]) if len(sys.argv) > 2 and sys.argv[1] == '--only' else None
last = 0
for name, (url, mt) in T.items():
    if only and name not in only: continue
    p = os.path.join(OUT, name + '.json')
    if os.path.exists(p) and name not in force:
        rows = json.load(open(p))['rows']
    else:
        q = {'url': url, 'matchType': mt, 'output': 'json', 'fl': 'timestamp,original,statuscode,digest,length',
             'filter': 'statuscode:200', 'from': FROM, 'to': TO, 'limit': '20000'}
        rows = None
        for a in range(6):
            w = 6 - (time.time() - last)
            if w > 0: time.sleep(w)
            try:
                r = requests.get('https://web.archive.org/cdx/search/cdx', params=q, headers=UA, timeout=120)
                last = time.time()
                if r.status_code != 200: raise Exception('http %s' % r.status_code)
                rows = r.json()[1:] if r.text.strip() else []
                break
            except Exception as e:
                last = time.time()
                print('  retry', name, str(e)[:120], flush=True); time.sleep(15 * 2 ** a)
        if rows is None:
            print(name, 'FAILED', flush=True); continue
        json.dump({'url': url, 'matchType': mt, 'fetched_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'rows': rows}, open(p, 'w'))
    days = sorted({x[0][:8] for x in rows})
    print(f'{name:34s} caps={len(rows):5d} days={len(days):4d} {days[0] if days else None}..{days[-1] if days else None}',
          dict(sorted(collections.Counter(d[:6] for d in days).items())), flush=True)
