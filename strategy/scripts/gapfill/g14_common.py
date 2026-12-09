"""G14 shared helpers: paths, polite cached HTTP, song keys."""
import os, re, json, time, hashlib, unicodedata, pathlib, requests
REPO = pathlib.Path(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4")
ST = REPO / "strategy"
CAL = ST / "data_ext" / "calendar"
RAW = CAL / "raw"
for d in ("gamma", "itunes", "musicbrainz", "wiki"):
    (RAW / d).mkdir(parents=True, exist_ok=True)
UA = "Mozilla/5.0 research-script"
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept": "application/json"})
_last = {}


def polite_get(url, params=None, min_gap=1.0, host_key=None, max_try=6, timeout=60, backoff_base=None):
    """GET with per-host spacing and exponential back-off on 403/429/5xx. Returns requests.Response or None."""
    hk = host_key or url.split("/")[2]
    for i in range(max_try):
        dt = time.time() - _last.get(hk, 0)
        if dt < min_gap:
            time.sleep(min_gap - dt)
        try:
            r = S.get(url, params=params, timeout=timeout)
        except requests.RequestException as e:
            _last[hk] = time.time()
            print("  net error", hk, repr(e)[:100], "retry", i, flush=True)
            time.sleep(max(5, min_gap) * 2 ** i)
            continue
        _last[hk] = time.time()
        if r.status_code == 200:
            return r
        if r.status_code in (403, 429) or r.status_code >= 500:
            back = min(300, (backoff_base or max(5, min_gap)) * 2 ** (i + 1))
            print(f"  HTTP {r.status_code} from {hk}; back-off {back:.0f}s (try {i + 1}/{max_try})", flush=True)
            time.sleep(back)
            continue
        return r
    return None


def cache_path(area, key, ext="json"):
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", key)[:80]
    h = hashlib.md5(key.encode("utf-8")).hexdigest()[:10]
    return RAW / area / f"{safe}__{h}.{ext}"


def cached_json(area, key, url, params=None, min_gap=1.0, host_key=None, max_try=6, backoff_base=None):
    """Return (json, from_cache). Raw response text is stored on disk and reused."""
    p = cache_path(area, key)
    if p.exists() and p.stat().st_size > 0:
        try:
            return json.loads(p.read_text(encoding="utf-8")), True
        except Exception:
            pass
    r = polite_get(url, params=params, min_gap=min_gap, host_key=host_key, max_try=max_try, backoff_base=backoff_base)
    if r is None or r.status_code != 200:
        return None, False
    try:
        j = r.json()
    except Exception:
        return None, False
    p.write_text(r.text, encoding="utf-8")
    return j, False


# ---------- keys ----------
KEEPVER = re.compile(r"remix|slowed|sped up|acoustic|instrumental", re.I)


def _asc(x):
    x = unicodedata.normalize("NFKD", str(x))
    x = "".join(c for c in x if not unicodedata.combining(c)).lower()
    return x.replace("\ufffd", "").replace("\u2019", "'").replace("\u2018", "'")


def tkey(x):
    """normalised title; keeps a ~remix style tag because remixes are separate releases"""
    if not isinstance(x, str):
        return ""
    x = _asc(x)
    tags = "".join(sorted(set(m.group(0).replace(" ", "") for m in KEEPVER.finditer(x))))
    x = re.sub(r"\(.*?\)|\[.*?\]", " ", x)
    x = re.sub(r"\b(feat|ft|featuring)\b\.?.*$", " ", x)
    x = re.sub(r" - .*$", " ", x)
    x = re.sub(r"\b(remix|remaster(ed)?)\b", " ", x)
    x = x.replace("&", "and")
    b = re.sub(r"[^a-z0-9]", "", x)
    return b + ("~" + tags if tags else "")


_SPLIT = r",|&| and | [Ff]t\.? | [Ff]eat\.? | [Ff]eaturing | x | [Ww]ith |:|;"
WHOLE_ARTISTS = {"she & him", "tyler, the creator", "earth, wind & fire", "florence + the machine", "simon & garfunkel",
                 "brooks & dunn", "dan + shay", "hall & oates", "mumford & sons", "macklemore & ryan lewis"}


def primary_artist(x):
    if not isinstance(x, str):
        return ""
    if x.strip().lower() in WHOLE_ARTISTS:
        return x.strip()
    for w in WHOLE_ARTISTS:
        if x.strip().lower().startswith(w):
            return x.strip()[:len(w)]
    return re.split(_SPLIT, x)[0].strip()


def akey(x):
    """primary artist key"""
    return re.sub(r"[^a-z0-9]", "", _asc(primary_artist(x)))


# ---------- release lookup helpers (g14_02 / g14_03) ----------
def nkey(x):
    return re.sub(r"[^a-z0-9]", "", _asc(x or "").replace("&", "and"))


# search-term / matching overrides, keyed by universe key
QUERY_OVERRIDE = {
    "statesidezaralarsson|pinkpantheress": dict(title="Stateside", artist="PinkPantheress Zara Larsson", match_title="stateside", must_have="zaralarsson"),
    "stateside|pinkpantheress": dict(title="Stateside", artist="PinkPantheress Zara Larsson", match_title="stateside", must_have="zaralarsson"),
    "takemehome|oliviarodrigo": dict(title="take me home (4 christmas)", artist="Olivia Rodrigo", match_title="takemehome"),
    "daddyyankeebzrpmusicsessionsvol066|bizarrap": dict(title="Daddy Yankee Bzrp Music Sessions Vol. 0/66", artist="Bizarrap", match_title="daddyyankeebzrpmusicsessionsvol066"),
    "spookyscaryskeletons~remix|andrewgold": dict(title="Spooky, Scary Skeletons Undead Tombstone Remix", artist="Andrew Gold", match_title="spookyscaryskeletons"),
    "dracula~remix|tameimpala": dict(title="Dracula JENNIE Remix", artist="Tame Impala", match_title="dracula", must_have="jennie"),
}
# two universe keys that are the same song (label variants); value = canonical key
CANONICAL = {
    "stateside|pinkpantheress": "statesidezaralarsson|pinkpantheress",
    "flowerinahurricane|tameimpala": "flowerinahurricane|justice",
    "lacancion|badbunny": "lacancion|jbalvin",
}


def clean_title(t):
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", str(t))
    t = re.sub(r" - .*$", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def song_query(row):
    """row: dict with key,title,primary_artist,artist_full -> (title_q, artist_q, match_title_key, must_have)"""
    o = QUERY_OVERRIDE.get(row["key"])
    if o:
        return o["title"], o["artist"], o["match_title"], o.get("must_have", "")
    return clean_title(row["title"]), row["primary_artist"], row["key"].split("|")[0].split("~")[0], ""


def title_match(cand_title, mt):
    """candidate title key (version tags stripped) equals the wanted title key"""
    k = tkey(cand_title).split("~")[0]
    return k == mt or nkey(clean_title(cand_title)) == mt


def artist_match(cand_artist, row):
    c = nkey(cand_artist)
    arts = {akey(row["primary_artist"])}
    for a in re.split(_SPLIT, str(row.get("artist_full") or "")):
        a = nkey(a)
        if len(a) >= 3:
            arts.add(a)
    arts.discard("")
    return any(a in c or (len(c) >= 4 and c in a) for a in arts)


# ---------- wikitext date parsing (g14_08 / g14_09) ----------
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                                      "November", "December"], 1)}


def parse_date_field(v):
    """-> (start, end) ISO or (None, None)"""
    v = re.sub(r"<ref.*?(</ref>|/>)", "", v)
    m = re.search(r"\{\{\s*[Ss]tart and end dates?\|(\d{4})\|(\d{1,2})\|(\d{1,2})\|(\d{4})\|(\d{1,2})\|(\d{1,2})", v)
    if m:
        a = list(map(int, m.groups()))
        return f"{a[0]}-{a[1]:02d}-{a[2]:02d}", f"{a[3]}-{a[4]:02d}-{a[5]:02d}"
    m = re.search(r"\{\{\s*(?:[Ss]tart date|[Ff]ilm date|[Ee]nd date)[^|]*\|(\d{4})\|(\d{1,2})\|(\d{1,2})", v)
    if m:
        a = list(map(int, m.groups()))
        return f"{a[0]}-{a[1]:02d}-{a[2]:02d}", None
    m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?, (20\d\d)", v)
    if m:
        s = f"{m.group(4)}-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}"
        e = f"{m.group(4)}-{MONTHS[m.group(1)]:02d}-{int(m.group(3)):02d}" if m.group(3) else None
        return s, e
    m = re.search(r"(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (20\d\d)", v)
    if m:
        return f"{m.group(3)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}", None
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", v)
    if m:
        return m.group(0), None
    return None, None
