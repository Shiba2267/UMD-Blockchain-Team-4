"""G17 shared helpers: polite Wayback fetcher with on-disk gzip cache, and parsers for
Apple Music playlist pages (JSON-LD + serialized-server-data), popvortex iTunes top-100 and kworb iTunes US pages."""
import os, re, json, gzip, time, html as htmlmod
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
APPLE = os.path.normpath(os.path.join(HERE, '..', '..', 'data_ext', 'apple'))
RAW = os.path.join(APPLE, 'raw')
CDX = os.path.join(RAW, 'cdx')
UA = {'User-Agent': 'Mozilla/5.0 research-script', 'Accept-Encoding': 'gzip'}
SF_ALL = ['us', 'gb', 'ca', 'au', 'de', 'fr', 'jp', 'es', 'it', 'br', 'mx', 'in', 'nl', 'se', 'ie', 'nz', 'za', 'kr', 'ph', 'ng']
MIN_GAP = 6.5          # seconds between the end of one web.archive.org request and the start of the next
_last = [0.0]
_sess = requests.Session()
_sess.headers.update(UA)


class HostRefusing(Exception):
    pass


def cache_path(area, ts):
    return os.path.join(RAW, area, ts + '.html.gz')


def read_cached(area, ts):
    p = cache_path(area, ts)
    if not os.path.exists(p):
        return None
    with gzip.open(p, 'rb') as f:
        return f.read().decode('utf-8', 'replace')


def wb_fetch(area, ts, url, log=print, max_tries=7, flag='id_'):
    """Fetch web.archive.org/web/<ts>id_/<url>, cache as raw/<area>/<ts>.html.gz. Returns (text, status) where
    status is 'cached' | 'fetched' | 'failed:<reason>'. Permanent failures are remembered in raw/<area>/_failed.json."""
    t = read_cached(area, ts)
    if t is not None:
        return t, 'cached'
    os.makedirs(os.path.join(RAW, area), exist_ok=True)
    fp = os.path.join(RAW, area, '_failed.json')
    failed = json.load(open(fp)) if os.path.exists(fp) else {}
    if ts in failed:
        return None, 'failed:' + failed[ts]
    reason = None
    for a in range(max_tries):
        w = MIN_GAP - (time.time() - _last[0])
        if w > 0:
            time.sleep(w)
        try:
            r = _sess.get(f'https://web.archive.org/web/{ts}{flag}/{url}', timeout=120)
            _last[0] = time.time()
            if r.status_code == 200 and len(r.content) > 2000:
                m = re.search(r'/web/(\d{14})', r.url)
                real = m.group(1) if m else ts
                if real != ts:
                    log(f'  note {area} {ts}: served capture {real}')
                    if abs(int(real[:8]) - int(ts[:8])) > 1:
                        reason = 'redirected_to_' + real
                        break
                with gzip.open(cache_path(area, ts), 'wb') as f:
                    f.write(r.content)
                return r.content.decode('utf-8', 'replace'), 'fetched'
            if r.status_code == 404:
                reason = 'http404'
                break
            reason = f'http{r.status_code}'
        except Exception as e:
            _last[0] = time.time()
            reason = 'exc:' + type(e).__name__
        back = min(600, 20 * 2 ** a)
        log(f'  retry {area} {ts} {reason} sleep {back}s')
        time.sleep(back)
    else:
        raise HostRefusing(f'{area} {ts}: {reason} after {max_tries} tries')
    failed[ts] = reason
    json.dump(failed, open(fp, 'w'))
    return None, 'failed:' + reason


def body_kind(area, ts):
    """'html' | 'zstd' (origin served zstd bytes that Wayback id_ returns undecoded) | 'bot_challenge' | 'missing'"""
    p = cache_path(area, ts)
    if not os.path.exists(p):
        return 'missing'
    with gzip.open(p, 'rb') as f:
        b = f.read()
    if b[:4] == bytes([0x28, 0xb5, 0x2f, 0xfd]):
        return 'zstd'
    if b'One moment, please' in b[:3000]:
        return 'bot_challenge'
    return 'html'


def cdx_rows(name):
    p = os.path.join(CDX, name + '.json')
    return json.load(open(p))['rows'] if os.path.exists(p) else []


# ---------------- Apple Music playlist page ----------------
def _walk(o, out):
    if isinstance(o, dict):
        if 'artistName' in o and isinstance(o.get('artistName'), str):
            f = ((o.get('impressionMetrics') or {}).get('fields') or {}) if isinstance(o.get('impressionMetrics'), dict) else {}
            sid = f.get('id') or o.get('id')
            if sid is not None:
                # older page format: id = 'track-lockup - <playlist id> - <song id>'
                mm = re.search(r'(\d+)$', str(sid))
                out.setdefault(mm.group(1) if mm else str(sid), o['artistName'])
            if str(o.get('rankingText', '')).isdigit():
                out.setdefault('rank:' + str(o['rankingText']), o['artistName'])
        for v in o.values():
            _walk(v, out)
    elif isinstance(o, list):
        for v in o:
            _walk(v, out)


def parse_apple(text):
    """-> (meta dict, rows list of dict(rank,title,artist,apple_id,duration_iso)). rows empty if no JSON-LD track list."""
    meta, rows = {}, []
    for m in re.finditer(r'<script[^>]*type="?application/ld\+json"?[^>]*>(.*?)</script>', text, re.S):
        try:
            j = json.loads(m.group(1))
        except Exception:
            continue
        if isinstance(j, dict) and isinstance(j.get('track'), list):
            meta = {'playlist_name': j.get('name'), 'playlist_updated_utc': j.get('datePublished'), 'num_tracks': j.get('numTracks')}
            for i, x in enumerate(j['track']):
                url = x.get('url') or ''
                mid = re.search(r'/(\d+)(?:\?.*)?$', url)
                ba = x.get('byArtist')
                art = None
                if isinstance(ba, dict):
                    art = ba.get('name')
                elif isinstance(ba, list) and ba:
                    art = ', '.join(b.get('name', '') for b in ba if isinstance(b, dict)) or None
                rows.append({'rank': i + 1, 'title': x.get('name'), 'artist': art, 'apple_id': mid.group(1) if mid else None,
                             'duration_iso': x.get('duration')})
            break
    if rows:
        m = re.search(r'<script[^>]*id="?serialized-server-data"?[^>]*>(.*?)</script>', text, re.S)
        amap = {}
        if m:
            try:
                _walk(json.loads(m.group(1)), amap)
            except Exception:
                pass
        for r in rows:
            if not r['artist']:
                r['artist'] = amap.get(r['apple_id']) or amap.get('rank:%d' % r['rank'])
    return meta, rows


# ---------------- popvortex iTunes top 100 songs ----------------
def _txt(s):
    return re.sub(r'\s+', ' ', htmlmod.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def parse_popvortex(text):
    """-> (meta, rows(rank,title,artist,apple_id,release_date,genre))"""
    meta = {}
    mu = re.search(r'last updated on\s*<time>([^<]+)</time>\s*([A-Za-z ]*Time)?', text, re.I)
    meta['page_updated_text'] = (_txt(mu.group(1)) + (' ' + mu.group(2).strip() if mu.group(2) else '')) if mu else None
    rows = []
    for blk in re.split(r'<p class="chart-position">', text)[1:]:
        rk = re.match(r'\s*(\d+)', blk)
        ti = re.search(r'<cite class="title">(.*?)</cite>', blk, re.S)
        ar = re.search(r'<em class="artist">(.*?)</em>', blk, re.S)
        if not (rk and ti):
            continue
        idm = re.search(r'[?&;]i=(\d+)', blk) or re.search(r'/id(\d+)', blk) or re.search(r'/album/[^"\s]*?/(\d+)', blk)
        rd = re.search(r'Release Date</strong>:?\s*([^<]+)<', blk)
        ge = re.search(r'Genre</strong>:?\s*(?:<a[^>]*>)?([^<]+)<', blk)
        rows.append({'rank': int(rk.group(1)), 'title': _txt(ti.group(1)), 'artist': _txt(ar.group(1)) if ar else None,
                     'apple_id': idm.group(1) if idm else None, 'release_date': _txt(rd.group(1)) if rd else None,
                     'genre': _txt(ge.group(1)) if ge else None})
    return meta, rows


# ---------------- kworb charts/itunes/us.html and charts/apple_s/us.html ----------------
def parse_kworb_chart(text):
    """-> (meta, rows(rank,title,artist,...)) for kworb.net/charts/<itunes|apple_s>/us.html"""
    meta = {}
    m = re.search(r'Last updated:?\s*([^<|]+)', text, re.I)
    meta['page_updated_text'] = _txt(m.group(1)) if m else None
    rows = []
    tb = re.search(r'<table[^>]*>(.*?)</table>', text, re.S)
    if not tb:
        return meta, rows
    trs = re.findall(r'<tr[^>]*>(.*?)</tr>', tb.group(1), re.S)
    hdr = [_txt(c) for c in re.findall(r'<th[^>]*>(.*?)</th>', trs[0], re.S)] if trs else []
    meta['header'] = hdr
    for tr in trs:
        tds = re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)
        if len(tds) < 3:
            continue
        c = [_txt(x) for x in tds]
        if not c[0].isdigit():
            continue
        # the "Artist and Title" cell is the first cell containing ' - '
        at = next((x for x in c[1:] if ' - ' in x), None)
        if at is None:
            continue
        artist, title = at.split(' - ', 1)
        d = {'rank': int(c[0]), 'title': title, 'artist': artist, 'apple_id': None}
        for h, v in zip(hdr, c):
            if h and h not in ('Pos', 'Artist and Title'):
                d['kworb_' + re.sub(r'\W+', '_', h).strip('_').lower()] = v
        rows.append(d)
    return meta, rows
