"""G01/G09/G10/G19 shared helpers: paths, polite cached HTTP, event classification, title date, tracking-week mapping.
Read-only public Polymarket endpoints (Gamma, CLOB, Data API v2). Generic User-Agent, no keys, no personal data."""
import json, gzip, time, re, pathlib, threading
import requests
import pandas as pd, numpy as np

REPO = pathlib.Path(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4")
ST = REPO / "strategy"
PM = ST / "data_ext" / "pm"
RAW = PM / "raw"
OLD = REPO / "polymarket-history"
GAMMA = "https://gamma-api.polymarket.com"; CLOB = "https://clob.polymarket.com"; DATA = "https://data-api.polymarket.com"
HOLDOUT_AFTER = pd.Timestamp("2026-11-13")          # title date strictly after this = sealed test set
SERIES = ["1-spotify-song", "top-us-spotify-song", "2-spotify-song", "2-us-spotify-song", "billboard-1-song", "billboard-2-song"]
EXTRA_EVENT_IDS = ["86363", "612701"]               # report 09: in a series but not returned by the tag_id=100 listing

_local = threading.local()
NREQ = [0]
_lock = threading.Lock()


def sess():
    if not hasattr(_local, "s"):
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0 research-script", "Accept": "application/json"})
        _local.s = s
    return _local.s


def http_json(url, params=None, sleep=0.08, tries=7):
    """GET with exponential back-off on 429/5xx/network errors. Returns (status, json_or_None, text)."""
    for a in range(tries):
        time.sleep(sleep)
        with _lock:
            NREQ[0] += 1
        try:
            r = sess().get(url, params=params, timeout=60)
        except requests.RequestException as e:
            time.sleep(min(60, 1.5 * 2 ** a)); last = repr(e); continue
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(min(60, 1.5 * 2 ** a)); last = f"{r.status_code} {r.text[:100]}"; continue
        try:
            return r.status_code, r.json(), r.text
        except ValueError:
            return r.status_code, None, r.text
    raise RuntimeError(f"host keeps refusing: {url} {params} last={last}")


def wjson(path, obj):
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    if str(path).endswith(".gz"):
        with gzip.open(tmp, "wt", encoding="utf-8") as f: json.dump(obj, f)
    else:
        tmp.write_text(json.dumps(obj), encoding="utf-8")
    tmp.replace(path)


def rjson(path):
    path = pathlib.Path(path)
    if str(path).endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as f: return json.load(f)
    return json.loads(path.read_text(encoding="utf-8"))


def classify(title, description=""):
    """Same rule as polymarket-history/pull_polymarket_history.py (family, rank) or None."""
    m = re.match(r"Billboard Hot 100 #([12]) Song Week of", title)
    if m: return "billboard_hot100", int(m.group(1))
    m = re.match(r"#([12]) .*song.*this week\?", title)
    if m and "Spotify" in (title + (description or "")):
        return ("spotify_us" if re.search(r"\bUS\b", title) else "spotify_global"), int(m.group(1))
    return None


def title_date(title, end_date):
    """Date printed in the event title; year = the one that puts it nearest the event endDate."""
    mm = re.search(r"(?:\(|Week of )([A-Z][a-z]+ \d+)", title)
    if not mm or end_date is None: return pd.NaT
    y = pd.Timestamp(end_date).tz_localize(None) if pd.Timestamp(end_date).tzinfo else pd.Timestamp(end_date)
    best = None
    for yr in (y.year - 1, y.year, y.year + 1):
        try: d = pd.to_datetime(f"{mm.group(1)} {yr}")
        except Exception: continue
        if best is None or abs((d - y).days) < abs((best - y).days): best = d
    return best


def last_thu_on_or_before(d):
    d = pd.Timestamp(d).normalize()
    return d - pd.Timedelta(days=(d.weekday() - 3) % 7)


def tracking_week(family, tdate):
    """VERIFIED mapping (audit 00 section 1 rows 1-3, scripts/c00_common.py, c01_week_mapping.py).
    Spotify: Fri..Thu ending the last Thursday on or before the title date.
    Billboard: title Saturday S -> tracking Fri S-15 .. Thu S-9.  Returns (fri, thu) as dates."""
    if pd.isna(tdate): return pd.NaT, pd.NaT
    if family == "billboard_hot100":
        thu = pd.Timestamp(tdate).normalize() - pd.Timedelta(days=9)
    else:
        thu = last_thu_on_or_before(tdate)
    return thu - pd.Timedelta(days=6), thu


def iso_ts(s):
    """Gamma timestamp string -> epoch seconds (int) or None."""
    if s is None or (isinstance(s, float) and np.isnan(s)) or s == "": return None
    s = re.sub(r"\+00$", "+00:00", str(s).replace(" ", "T"))
    return int(pd.to_datetime(s, utc=True, format="ISO8601").timestamp())


def utc_str(ts):
    return None if ts is None or pd.isna(ts) else pd.Timestamp(int(ts), unit="s").strftime("%Y-%m-%d %H:%M:%S")
