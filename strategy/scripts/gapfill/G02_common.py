"""G02 shared helpers: polite cached fetching of kworb Spotify pages, parsers, Polymarket contender -> track id mapping.

Raw layout (strategy/data_ext/spotify/raw_kworb/):
  charts/<UTC stamp>/<page>.html          four live chart pages (+ totals pages), one folder per run
  tracks/<kworb chart date>/<track_id>.html   track pages, keyed by the newest chart date kworb showed at fetch time
  wayback/<page>_<capture ts>.html        Wayback copies of the daily chart pages (seed discovery only)
  gamma/open_events_<UTC date>.json       Polymarket open music events (contender labels)
  manifest.csv                            one row per HTTP fetch: fetched_at_utc, url, status, last_modified, bytes, path
"""
import os, re, sys, time, json, csv, unicodedata, datetime as dt
import requests
import pandas as pd

ROOT = r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
SP = os.path.join(ROOT, "strategy", "data_ext", "spotify")
RAW = os.path.join(SP, "raw_kworb")
PROBE = os.path.join(ROOT, "strategy", "data_ext", "probe_spotify")
MANIFEST = os.path.join(RAW, "manifest.csv")
UA = {"User-Agent": "Mozilla/5.0 research-script"}
KW = "https://kworb.net/spotify/"
CHART_PAGES = ["global_daily", "us_daily", "global_weekly", "us_weekly"]
TOTALS_PAGES = ["global_daily_totals", "us_daily_totals", "global_weekly_totals", "us_weekly_totals"]
MIN_GAP = {"kworb.net": 2.6, "web.archive.org": 6.5, "gamma-api.polymarket.com": 0.5}
_last = {}
S = requests.Session()
S.headers.update(UA)


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def stamp(t=None):
    return (t or now_utc()).strftime("%Y%m%dT%H%M%SZ")


def log(*a):
    print(now_utc().strftime("%H:%M:%S"), *a, flush=True)


def _manifest_row(row):
    os.makedirs(RAW, exist_ok=True)
    new = not os.path.exists(MANIFEST)
    with open(MANIFEST, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["fetched_at_utc", "url", "status", "last_modified", "bytes", "path"])
        w.writerow(row)


def fetch(url, path, max_tries=6):
    """GET url -> path (skip if cached). Host-level spacing, exponential back-off on 429/5xx/network errors.
    Returns (status, fetched_at_iso or None if cached). Raises RuntimeError if the host keeps refusing."""
    if os.path.exists(path) and os.path.getsize(path) > 500:
        return 200, None
    host = re.sub(r"^https?://([^/]+)/.*$", r"\1", url)
    gap = MIN_GAP.get(host, 1.0)
    wait = 20.0
    for k in range(max_tries):
        d = gap - (time.time() - _last.get(host, 0))
        if d > 0:
            time.sleep(d)
        try:
            r = S.get(url, timeout=90)
            code = r.status_code
        except requests.RequestException as e:
            code, r = -1, None
            log("  network error", type(e).__name__, url)
        _last[host] = time.time()
        t = now_utc().isoformat(timespec="seconds")
        if code == 200 and len(r.content) > 500:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(r.content)
            _manifest_row([t, url, code, r.headers.get("Last-Modified", ""), len(r.content), os.path.relpath(path, RAW).replace("\\", "/")])
            return 200, t
        if code == 404:
            _manifest_row([t, url, code, "", 0, ""])
            return 404, t
        log(f"  HTTP {code} on {url}; back-off {wait:.0f}s (try {k + 1}/{max_tries})")
        time.sleep(wait)
        wait *= 2
    raise RuntimeError(f"host keeps refusing: {url}")


def manifest_times():
    """path -> fetched_at_utc (latest)."""
    if not os.path.exists(MANIFEST):
        return {}
    m = pd.read_csv(MANIFEST)
    m = m[m.status == 200]
    return dict(zip(m.path, m.fetched_at_utc))


# ---------------------------------------------------------------- parsers
ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)  # new entries carry a class on <tr>
TID = re.compile(r'track/([A-Za-z0-9]{22})\.html">(.*?)</a>')
AID = re.compile(r'artist/([A-Za-z0-9]{22})\.html">(.*?)</a>')
TAG = re.compile(r"<[^>]+>")


def _txt(s):
    import html
    return html.unescape(TAG.sub("", s)).strip()


def read(path):
    return open(path, "rb").read().decode("utf-8", "replace")


def parse_chart(path):
    """Daily / weekly / totals chart page -> (chart_date or None, DataFrame[pos, track_id, title, artist, artist_all, streams?])."""
    raw = read(path)
    m = re.search(r'class="pagetitle">(.*?)</span>', raw, re.S)
    title = _txt(m.group(1)) if m else ""
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", title)
    chart_date = "-".join(m.groups()) if m else None
    hm = re.search(r"<thead>(.*?)</thead>", raw, re.S)
    heads = [_txt(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", hm.group(1), re.S)] if hm else []
    body = raw[raw.find("<tbody>"):]
    rows = []
    for tr in ROW.findall(body):
        t = TID.search(tr)
        if not t:
            continue
        tds = [_txt(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        arts = [_txt(a[1]) for a in AID.findall(tr)]
        rec = {"track_id": t.group(1), "title": _txt(t.group(2)), "artist": arts[0] if arts else "", "artist_all": ", ".join(arts)}
        for h, v in zip(heads, tds):
            if h in ("Pos", "Streams", "Days", "Wks", "Pk", "Total", "7Day", "PkStreams", "T10"):
                v2 = v.replace(",", "")
                rec[h] = int(v2) if v2.isdigit() else None
        rows.append(rec)
    return chart_date, pd.DataFrame(rows)


CELLRX = re.compile(r"^\s*(\d+)\s*(?:\(\s*([\d,]+)\s*\))?\s*$")


def parse_track(path):
    """Track page -> dict(title, artist, daily=[(date, region, rank, streams)]) for Global and US only."""
    raw = read(path)
    mt = re.search(r"Title:\s*(.*?)<br", raw, re.S)
    ma = re.search(r"Artists?:\s*(.*?)<br", raw, re.S)
    out = {"title": _txt(mt.group(1)) if mt else "", "artist": _txt(ma.group(1)) if ma else "", "daily": [], "has_daily_div": False}
    i = raw.find('<div class="daily">')
    if i < 0:
        return out
    out["has_daily_div"] = True
    j = raw.find("</table>", i)
    tab = raw[i:j]
    trs = re.findall(r"<tr[^>]*>(.*?)</tr>", tab, re.S)
    if not trs:
        return out
    heads = [_txt(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", trs[0], re.S)]
    idx = {h: k for k, h in enumerate(heads) if h in ("Global", "US")}
    for tr in trs[1:]:
        tds = [_txt(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if not tds or not re.match(r"\d{4}/\d{2}/\d{2}$", tds[0]):
            continue
        d = tds[0].replace("/", "-")
        for reg, k in idx.items():
            if k < len(tds):
                m = CELLRX.match(tds[k])
                if m:
                    out["daily"].append((d, reg, int(m.group(1)), int(m.group(2).replace(",", "")) if m.group(2) else None))
    return out


# ---------------------------------------------------------------- song keys (same logic as scripts/04_common.py)
KEEPVER = re.compile(r"remix|slowed|sped up|ao vivo|acoustic|instrumental|festival", re.I)


def _ascii(x):
    x = unicodedata.normalize("NFKD", x)
    return "".join(c for c in x if not unicodedata.combining(c)).lower().replace("\ufffd", "").replace("&", "and")


def norm(x):
    if not isinstance(x, str):
        return ""
    x = _ascii(x)
    tags = "".join(sorted(set(m.group(0).replace(" ", "") for m in KEEPVER.finditer(x))))
    x = re.sub(r"\(.*?\)|\[.*?\]", "", x)
    x = re.sub(r"\b(feat|ft|featuring)\b\.?.*$", "", x)
    x = re.sub(r" - .*$", "", x)
    x = re.sub(r"\b(remix|remaster(ed)?)\b", "", x)
    b = re.sub(r"[^a-z0-9]", "", x)
    return b + ("~" + tags if tags else "")


def atoks(x):
    if not isinstance(x, str):
        return set()
    parts = re.split(r",|;| and | ft\.? | feat\.? | x | with |/", _ascii(x))
    return {re.sub(r"[^a-z0-9]", "", p) for p in parts if re.sub(r"[^a-z0-9]", "", p)}


def split_label(label):
    """'Song - Artist' (artist after the LAST ' - ') -> (song, artist)."""
    if not isinstance(label, str) or " - " not in label:
        return (label if isinstance(label, str) else ""), ""
    a, b = label.rsplit(" - ", 1)
    return a.strip(), b.strip()


# ---------------------------------------------------------------- Polymarket contender labels
def classify_title(t):
    m = re.match(r"Billboard Hot 100 #([12]) Song Week of", t)
    if m:
        return "billboard_hot100"
    m = re.match(r"#([12]) .*song.*this week\?", t)
    if m:
        return "spotify_us" if re.search(r"\bUS\b", t) else "spotify_global"
    return None


def gamma_open_labels():
    """Open weekly-song events from the public Gamma API (cached once per UTC day). -> DataFrame[family, event_title, label]."""
    p = os.path.join(RAW, "gamma", f"open_events_{now_utc():%Y-%m-%d}.json")
    if not os.path.exists(p):
        ev, off = [], 0
        while True:
            d = 0.5 - (time.time() - _last.get("gamma", 0))
            if d > 0:
                time.sleep(d)
            r = S.get("https://gamma-api.polymarket.com/events", params={"tag_id": 100, "closed": "false", "limit": 50, "offset": off, "order": "id", "ascending": "true"}, timeout=60)
            _last["gamma"] = time.time()
            if r.status_code != 200:
                log("gamma HTTP", r.status_code, "- continuing without live labels")
                break
            j = r.json()
            if not j:
                break
            ev += [{"id": e["id"], "title": e["title"], "markets": [{"groupItemTitle": m.get("groupItemTitle"), "negRiskOther": m.get("negRiskOther")} for m in e.get("markets", [])]} for e in j]
            off += 50
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump({"fetched_at_utc": now_utc().isoformat(timespec="seconds"), "events": ev}, open(p, "w", encoding="utf-8"))
    ev = json.load(open(p, encoding="utf-8"))["events"]
    rows = []
    for e in ev:
        fam = classify_title(e["title"])
        if not fam:
            continue
        for m in e["markets"]:
            lab = m.get("groupItemTitle") or ""
            if m.get("negRiskOther") or re.match(r"^Song [A-Z0-9]+$", lab) or lab.lower() == "other" or not lab:
                continue
            rows.append({"family": fam, "event_title": e["title"], "label": lab, "label_source": "gamma_open"})
    return pd.DataFrame(rows, columns=["family", "event_title", "label", "label_source"])


def all_labels(include_history=True, live=True):
    fr = []
    if include_history:
        m = pd.read_csv(os.path.join(ROOT, "polymarket-history", "data", "markets.csv"), usecols=["family", "event_title", "label"])
        m["label_source"] = "markets.csv"
        fr.append(m)
        gp = os.path.join(ROOT, "strategy", "data_ext", "probe_polymarket", "gap_fill", "markets.parquet")
        if os.path.exists(gp):
            g = pd.read_parquet(gp)
            g = g[~g.is_other & ~g.is_placeholder][["family", "event_title", "label"]].copy()
            g["label_source"] = "gap_fill"
            fr.append(g)
    if live:
        try:
            fr.append(gamma_open_labels())
        except Exception as e:  # network trouble must not stop the crawl
            log("gamma labels failed:", repr(e))
    L = pd.concat(fr, ignore_index=True)
    L = L[L.label.notna() & (L.label.str.lower() != "other") & ~L.label.str.match(r"^Song [A-Z0-9]+$", na=False)]
    return L


def build_catalog(chart_dir):
    """All (track_id, title, artist) known from the chart + totals pages saved in chart_dir."""
    fr = []
    for p in CHART_PAGES + TOTALS_PAGES:
        fp = os.path.join(chart_dir, p + ".html")
        if os.path.exists(fp):
            _, d = parse_chart(fp)
            d["page"] = p
            fr.append(d)
    C = pd.concat(fr, ignore_index=True)
    C["tkey"] = C.title.map(norm)
    C["atoks"] = C.artist_all.map(atoks)
    return C


def map_labels(labels, C):
    """labels: iterable of 'Song - Artist'. -> DataFrame[label, track_id, title, artist, match] (several ids per label possible)."""
    by = {}
    for r in C.drop_duplicates("track_id").itertuples():
        by.setdefault(r.tkey.split("~")[0], []).append(r)
    rows = []
    for lab in sorted(set(labels)):
        song, artist = split_label(lab)
        k = norm(song).split("~")[0]
        at = atoks(artist)
        ajoin = "".join(sorted(at))
        hit = False
        for r in by.get(k, []):
            cj = "".join(sorted(r.atoks))
            ok = bool(at & r.atoks) or any(a and (a in cj) for a in at) or any(c and (c in ajoin) for c in r.atoks)
            if ok or not at:
                rows.append({"label": lab, "track_id": r.track_id, "title": r.title, "artist": r.artist_all, "match": "title+artist" if ok else "title_only"})
                hit = True
        if not hit:
            fz = _fuzzy(lab, C, by)
            rows += [{"label": lab, **f} for f in fz] or [{"label": lab, "track_id": None, "title": None, "artist": None, "match": "unmatched"}]
    return pd.DataFrame(rows)


MANUAL_LABEL_IDS = {"la canci": "0fea68AdmYNygeTGI4RC18"}  # LA CANCION - J Balvin, Bad Bunny (label is mojibake, kworb lists J Balvin only)


def _fuzzy(lab, C, by):
    """Second pass for labels the exact pass missed: 'Song by Artist', 'Artist - Song', misspelt artist, mojibake title.
    Needs title similarity >= 0.85 AND (artist token overlap / artist similarity >= 0.75); flagged match='fuzzy'."""
    import difflib
    cands = []
    if " by " in lab and " - " not in lab:
        a, b = lab.rsplit(" by ", 1)
        cands.append((a, b))
    if " - " in lab:
        a, b = lab.rsplit(" - ", 1)
        cands += [(a, b), (b, a)]
        a, b = lab.split(" - ", 1)
        cands += [(a, b), (b, a)]
    keys = list(by.keys())
    out, seen = [], set()
    for frag, tid in MANUAL_LABEL_IDS.items():  # hand-checked against the live totals pages
        if frag in _ascii(lab):
            r = C[C.track_id == tid]
            if len(r):
                return [{"track_id": tid, "title": r.iloc[0].title, "artist": r.iloc[0].artist_all, "match": "manual"}]
    for song, artist in cands:
        k = norm(song).split("~")[0]
        at = atoks(artist)
        aj = "".join(sorted(at))
        if not k or not at:
            continue
        near = [k] if k in by else difflib.get_close_matches(k, keys, n=5, cutoff=0.85)
        if not near and len(k) >= 6:  # kworb appends the featured artist to the title ('Stateside + Zara Larsson')
            near = [x for x in keys if x.startswith(k) and x[len(k):] and x[len(k):] in aj]
        for kk in near:
            for r in by[kk]:
                cj = "".join(sorted(r.atoks))
                ok = bool(at & r.atoks) or any(a in cj for a in at if len(a) > 2) or any(c in aj for c in r.atoks if len(c) > 2) \
                    or difflib.SequenceMatcher(None, aj, cj).ratio() >= 0.75
                if ok and r.track_id not in seen:
                    seen.add(r.track_id)
                    out.append({"track_id": r.track_id, "title": r.title, "artist": r.artist_all, "match": "fuzzy"})
        if out:
            break
    return out


def fetch_chart_pages(with_totals=True, reuse_hours=0.0):
    """Save the live chart pages into charts/<stamp>/. If a folder younger than reuse_hours exists, reuse it. -> folder path."""
    base = os.path.join(RAW, "charts")
    os.makedirs(base, exist_ok=True)
    pages = CHART_PAGES + (TOTALS_PAGES if with_totals else [])
    if reuse_hours > 0:
        for d in sorted(os.listdir(base), reverse=True):
            try:
                age = (now_utc() - dt.datetime.strptime(d, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)).total_seconds() / 3600
            except ValueError:
                continue
            if age <= reuse_hours and all(os.path.exists(os.path.join(base, d, p + ".html")) for p in pages):
                log("reusing chart snapshot", d)
                return os.path.join(base, d)
    d = os.path.join(base, stamp())
    for p in pages:
        code, t = fetch(KW + f"country/{p}.html", os.path.join(d, p + ".html"))
        log("chart page", p, code)
    return d


def crawl_tracks(ids, key, extra_cache_dirs=()):
    """Fetch track pages for ids into tracks/<key>/. Returns number fetched."""
    d = os.path.join(RAW, "tracks", key)
    os.makedirs(d, exist_ok=True)
    todo = [i for i in ids if not os.path.exists(os.path.join(d, i + ".html")) and not os.path.exists(os.path.join(d, i + ".404"))]
    log(f"track pages: {len(ids)} wanted, {len(todo)} to fetch into tracks/{key}")
    n = 0
    for k, i in enumerate(todo):
        code, _ = fetch(KW + f"track/{i}.html", os.path.join(d, i + ".html"))
        if code == 404:
            open(os.path.join(d, i + ".404"), "w").close()
        n += code == 200
        if (k + 1) % 50 == 0:
            log(f"  {k + 1}/{len(todo)}")
    return n
