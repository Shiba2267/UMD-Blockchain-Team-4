"""Shared helpers for the forward-only collectors (worklist G05 / G06 / G18).

Everything lives under strategy/; nothing here writes outside strategy/data_ext/live/.
No personal information is sent: a generic User-Agent and nothing else.
"""
import datetime as dt
import gzip
import hashlib
import json
import logging
import os
import pathlib
import sys
import threading
import time
from urllib.parse import urlparse

import pandas as pd
import requests

STRATEGY = pathlib.Path(__file__).resolve().parents[1]
LIVE = STRATEGY / "data_ext" / "live"
RAW = LIVE / "raw"
STATE = LIVE / "state"
LOG_PATH = LIVE / "collector.log"
for _p in (LIVE, RAW, STATE):
    _p.mkdir(parents=True, exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 research-script", "Accept-Language": "en-US,en;q=0.8"}

# minimum seconds between two requests to the same host (other teammates crawl kworb at the same time)
MIN_GAP = {
    "kworb.net": 2.6,
    "web.archive.org": 6.5,
    "www.billboard.com": 2.0,
    "open.spotify.com": 1.0,
    "www.shazam.com": 1.0,
    "genius.com": 1.0,
}
DEFAULT_GAP = 0.25

_session = requests.Session()
_session.headers.update(UA)
_last_hit = {}
_host_locks = {}
_guard = threading.Lock()


def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def iso(t=None):
    return (t or utcnow()).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_logger():
    lg = logging.getLogger("collectors")
    if lg.handlers:
        return lg
    lg.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)sZ %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S")
    fmt.converter = time.gmtime
    fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
    fh.setFormatter(fmt)
    lg.addHandler(fh)
    if sys.stderr is not None:  # pythonw.exe (Task Scheduler without a console window) has no stderr
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        lg.addHandler(sh)
    return lg


log = get_logger()


class HostRefused(Exception):
    pass


def http(method, url, *, retries=3, backoff=2.0, timeout=45, **kw):
    """Polite request: per-host minimum spacing, exponential back-off on 429/5xx/network errors.

    Returns the Response (any status after retries are exhausted on 429/5xx raises HostRefused).
    """
    host = urlparse(url).netloc
    gap = MIN_GAP.get(host, DEFAULT_GAP)
    with _guard:
        lock = _host_locks.setdefault(host, threading.Lock())
    last_err = None
    for attempt in range(retries + 1):
        with lock:
            wait = _last_hit.get(host, 0) + gap - time.time()
            if wait > 0:
                time.sleep(wait)
            try:
                r = _session.request(method, url, timeout=timeout, **kw)
                last_err = None
            except requests.RequestException as e:
                r, last_err = None, e
            _last_hit[host] = time.time()
        if r is not None and r.status_code not in (429, 500, 502, 503, 504):
            return r
        if attempt < retries:
            ra = None
            if r is not None:
                try:
                    ra = float(r.headers.get("Retry-After", ""))
                except ValueError:
                    ra = None
            delay = min(120.0, ra if ra else backoff * (2 ** attempt))
            log.warning("retry %s %s in %.0fs (%s)", method, url, delay, r.status_code if r is not None else repr(last_err))
            time.sleep(delay)
    raise HostRefused(f"{method} {url}: {r.status_code if r is not None else repr(last_err)}")


def sha(b):
    if isinstance(b, str):
        b = b.encode("utf-8")
    return hashlib.sha1(b).hexdigest()[:16]


def save_raw(area, name, content, gz=True):
    """Cache a raw response body under data_ext/live/raw/<area>/. Never overwrites an existing file."""
    d = RAW / area
    d.mkdir(parents=True, exist_ok=True)
    p = d / (name + (".gz" if gz else ""))
    if p.exists():
        return p
    if isinstance(content, str):
        content = content.encode("utf-8")
    tmp = p.with_suffix(p.suffix + ".tmp")
    with (gzip.open(tmp, "wb") if gz else open(tmp, "wb")) as f:
        f.write(content)
    os.replace(tmp, p)
    return p


def load_state(name, default=None):
    p = STATE / name
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:  # corrupt state must never stop a collector
            log.warning("state %s unreadable (%r); starting fresh", name, e)
    return {} if default is None else default


def save_state(name, obj):
    p = STATE / name
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, p)


def append_parquet(path, df):
    """Append rows to a parquet file (read + concat + atomic replace). Returns total rows in the file."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        old = pd.read_parquet(path)
        df = pd.concat([old, df], ignore_index=True)
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)
    return len(df)


def append_csv(path, df, columns):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df = df.reindex(columns=columns)
    df.to_csv(path, mode="a", header=not path.exists(), index=False, encoding="utf-8", lineterminator="\n")
