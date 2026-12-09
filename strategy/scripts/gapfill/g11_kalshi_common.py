"""G11 - Kalshi music markets. Shared helpers: polite cached GET, paths, series list."""
import json, time, pathlib, re, gzip, sys
import requests

ROOT = pathlib.Path(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4")
ST = ROOT / "strategy"
OUT = ST / "data_ext" / "kalshi"
RAW = OUT / "raw"
for d in (RAW / "lists", RAW / "candles", RAW / "series"):
    d.mkdir(parents=True, exist_ok=True)
K = "https://api.elections.kalshi.com/trade-api/v2"

# Core = "which song is #1 / #2 on a chart" series (same question type as the Polymarket markets).
CORE = {
    "KXTOPSONG": ("billboard_hot100", 1, "weekly"),
    "KXHOT100": ("billboard_hot100", 1, "weekly"),            # 2022 predecessor of KXTOPSONG
    "KXBILLBOARDRUNNERUPSONG": ("billboard_hot100", 2, "weekly"),
    "KXSPOTIFYW": ("spotify_us", 1, "weekly"),
    "KXSPOTIFYD": ("spotify_us", 1, "daily"),
    "KXSPOTIFY2D": ("spotify_us", 2, "daily"),
    "KXSPOTIFYGLOBALD": ("spotify_global", 1, "daily"),
    "KXGLOBAL200": ("billboard_global200", 1, "weekly"),
}
# Adjacent = other song-chart series found in the series list (events + markets pulled; candles too).
ADJACENT = {
    "KXRANKLISTSONGTOP10": ("billboard_hot100", None, "weekly"),   # which songs in the Hot 100 top 10
    "KXBBSINGLE": ("billboard_hot100", None, "weekly"),            # rank bracket of a single
    "KXBBCHARTPOSITIONSONG": ("billboard_hot100", None, "weekly"), # position of a song
    "KXSPOTSTREAMSUSA": ("spotify_us", None, "daily"),             # streams of the daily US #1
    "KXSPOTIFYUKD": ("spotify_uk", 1, "daily"),
    "KXSPOTIFYCANADAD": ("spotify_ca", 1, "daily"),
    "KXSPOTIFYAUSTRALIAD": ("spotify_au", 1, "daily"),
    "KXSPOTIFYBRAZILD": ("spotify_br", 1, "daily"),
    "KXSPOTIFYCOSTARICAD": ("spotify_cr", 1, "daily"),
    "KXSPOTIFYVIRALD": ("spotify_us_viral", 1, "daily"),
    "KXRANKLISTBB100ARTIST": ("billboard_hot100", 1, "weekly"),
    # further song-chart series found by searching the full series list (2026-12-01)
    "KXBILLBOARDRUNNERUP": ("billboard_hot100", 2, "weekly"),
    "KXSPOTIFYD2": ("spotify_us", 2, "daily"),
    "KXSPOTIFY3D": ("spotify_us", 3, "daily"),
    "KXSPOTIFY4D": ("spotify_us", 4, "daily"),
    "KXSPOTIFY5D": ("spotify_us", 5, "daily"),
    "KXCOSTARICAD": ("spotify_cr", 1, "daily"),
    "KXSOTW": ("other_song_of_week", None, "weekly"),
    "KXYOUTUBEW": ("youtube_weekly", 1, "weekly"),
    "KXRANKLISTSONGBBH100": ("billboard_hot100", None, "weekly"),
    "KXTOPSONGRUNNERUPUSA": ("spotify_us", 2, "other"),
    # second sweep of the series list (2026-12-01): other music-chart "who is #N" series. Not Polymarket questions; calibration context only.
    "KXTOPALBUM": ("billboard_200", 1, "weekly"),
    "KXBILLBOARDRUNNERUPALBUM": ("billboard_200", 2, "weekly"),
    "KXBBCHARTPOSITIONALBUM": ("billboard_200", None, "weekly"),
    "KXALBUMDEBUT": ("billboard_200", None, "weekly"),
    "KXDEBUTSONG": ("billboard_hot100", None, "weekly"),
    "KXRANKLISTSONGOPHELIA": ("billboard_hot100", None, "other"),
    "KXYTTOPSONGW": ("youtube_us", 1, "weekly"),
    "KXYTTOPSONGGW": ("youtube_global", 1, "weekly"),
    "KXYTDAILYTOPVIDEO": ("youtube_us_video", 1, "daily"),
    "KXSPOTIFYXMAS": ("spotify_global", 1, "daily"),
    "KXSPOTSTREAMGLOBAL": ("spotify_global", None, "daily"),
    "KXTOPSONGTHIRDUSA": ("spotify_us", 3, "other"),
    "KXRANKLISTSONGSPOTUSA": ("spotify_us", None, "monthly"),
    "KXRANKLISTSONGSPOTGLOBAL": ("spotify_global", None, "monthly"),
    "KXSPOTIFYALBUMW": ("spotify_us_albums", 1, "weekly"),
    "KXSPOTIFYARTISTW": ("spotify_us_artists", 1, "weekly"),
    "KXSPOTIFYARTISTD": ("spotify_us_artists", 1, "daily"),
    "KXSPOTIFYSONGCITYATLANTAW": ("spotify_city_atlanta", 1, "weekly"),
    "KXSPOTIFYSONGCITYCHICAGOW": ("spotify_city_chicago", 1, "weekly"),
    "KXSPOTIFYSONGCITYLAW": ("spotify_city_la", 1, "weekly"),
    "KXSPOTIFYSONGCITYMIAMIW": ("spotify_city_miami", 1, "weekly"),
    "KXSPOTIFYSONGCITYNASHVILLEW": ("spotify_city_nashville", 1, "weekly"),
    "KXSPOTIFYSONGCITYNYCW": ("spotify_city_nyc", 1, "weekly"),
    "KXSPOTIFYSONGCITYSANJUANW": ("spotify_city_sanjuan", 1, "weekly"),
}
ALL = {**CORE, **ADJACENT}

S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 research-script", "Accept": "application/json"})
MIN_GAP = 0.25          # <= 4 requests/s
_last = [0.0]
NREQ = [0]
N429 = [0]


def get(path, params=None, ok404=False):
    """Rate-limited GET with exponential back-off on 429/5xx. Returns parsed json (or None on 404 if ok404)."""
    delay = 2.0
    for attempt in range(8):
        w = MIN_GAP - (time.time() - _last[0])
        if w > 0:
            time.sleep(w)
        _last[0] = time.time()
        NREQ[0] += 1
        try:
            r = S.get(K + path, params=params, timeout=60)
        except requests.RequestException as e:
            print("  net error", type(e).__name__, "retry in", delay, flush=True)
            time.sleep(delay); delay *= 2
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404 and ok404:
            return None
        if r.status_code == 429 or r.status_code >= 500:
            N429[0] += 1
            print(f"  HTTP {r.status_code} on {path} - back off {delay}s", flush=True)
            time.sleep(delay); delay *= 2
            continue
        raise RuntimeError(f"HTTP {r.status_code} {path} {params} {r.text[:200]}")
    raise RuntimeError(f"host keeps refusing: {path} {params}")


def wjson(p, obj):
    p = pathlib.Path(p)
    tmp = p.with_suffix(p.suffix + ".tmp")
    if p.suffix == ".gz":
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            json.dump(obj, f)
    else:
        tmp.write_text(json.dumps(obj), encoding="utf-8")
    tmp.replace(p)


def rjson(p):
    p = pathlib.Path(p)
    if p.suffix == ".gz":
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return json.load(f)
    return json.loads(p.read_text(encoding="utf-8"))


MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def ticker_date(event_ticker):
    """KXTOPSONG-26DEC12 -> 2026-12-12 ; TOPSONG-10JUN2023 -> 2023-06-10 ; HOT100-22FEB12 -> 2022-02-12.
    Returns ISO date string or None."""
    suf = event_ticker.split("-", 1)[1] if "-" in event_ticker else ""
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{4})", suf)          # 10JUN2023
    if m and m.group(2) in MON:
        return f"{m.group(3)}-{MON[m.group(2)]:02d}-{int(m.group(1)):02d}"
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", suf)          # 26DEC12
    if m and m.group(2) in MON:
        return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"
    return None
