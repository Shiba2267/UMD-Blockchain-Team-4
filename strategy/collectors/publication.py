"""G05 - publication-time log (forward only).

Each poll appends one row per source to data_ext/live/publication_log.csv and, when a source shows a chart date
(or content version) it has not shown before, one row to data_ext/live/publication_first_seen.csv.

Sources
  kworb_spotify_{global_daily,us_daily,global_weekly,us_weekly}  HEAD for Last-Modified/ETag, GET only when it changed
  spotify_public_{alias}        charts-spotify-com-service.spotify.com/public/v0/charts (weekly Global top 50, no login)
  spotify_embed_{playlist}      open.spotify.com/embed/playlist/<id>: Spotify's own `last_updated` attribute of the
                                Top 50 daily / Top Songs weekly chart playlists (Global and USA)
  billboard_hot100              www.billboard.com/charts/hot-100/ "Week of <date>" (GET only, no Last-Modified header)
"""
import datetime as dt
import email.utils
import json
import re

import pandas as pd
from bs4 import BeautifulSoup

from common import LIVE, RAW, append_csv, http, iso, load_state, log, save_raw, save_state, sha, utcnow

LOG_CSV = LIVE / "publication_log.csv"
FIRST_CSV = LIVE / "publication_first_seen.csv"
LOG_COLS = ["polled_at_utc", "source", "url", "method", "http_status", "last_modified", "etag", "source_updated_at_utc",
            "chart_date", "chart_date_quality", "top1", "top1_value", "content_hash", "is_new_chart_date",
            "is_new_content", "first_seen_utc", "error"]
FIRST_COLS = ["source", "chart_date", "chart_date_quality", "first_seen_utc", "last_poll_before_utc",
              "bracket_minutes", "source_updated_at_utc", "last_modified", "top1", "content_hash", "first_seen_quality"]

KWORB_PAGES = ["global_daily", "us_daily", "global_weekly", "us_weekly"]
KWORB_URL = "https://kworb.net/spotify/country/{}.html"
SPOTIFY_PUBLIC = "https://charts-spotify-com-service.spotify.com/public/v0/charts"
EMBED_PLAYLISTS = {  # name -> (playlist id, recurrence)
    "top50_global_daily": ("37i9dQZEVXbMDoHDwVN2tF", "daily"),
    "top50_usa_daily": ("37i9dQZEVXbLRQDuF5jeBp", "daily"),
    "top_songs_global_weekly": ("37i9dQZEVXbNG2KDcFcKOF", "weekly"),
    "top_songs_usa_weekly": ("37i9dQZEVXbLp5XoPON0wI", "weekly"),
}
EMBED_URL = "https://open.spotify.com/embed/playlist/{}"
BILLBOARD_URL = "https://www.billboard.com/charts/hot-100/"
# Billboard page is ~3 MB and has no Last-Modified: poll every 5 min only on Mon/Tue (UTC), hourly otherwise
BILLBOARD_FAST_DAYS = (0, 1)
BILLBOARD_SLOW_S = 3600


def _lm_iso(lm):
    if not lm:
        return None
    try:
        return email.utils.parsedate_to_datetime(lm).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


# ---------------------------------------------------------------- parsers (also used by daily_charts.py)
def parse_kworb_spotify(html):
    """-> (chart_date 'YYYY-MM-DD' or None, rows[list of dict])."""
    soup = BeautifulSoup(html, "lxml")
    txt = soup.get_text(" ")
    m = re.search(r"Spotify (?:Daily|Weekly) Chart - .*? - (\d{4})/(\d{2})/(\d{2})", txt)
    chart_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None
    rows = []
    table = soup.find("table")
    if table is None:
        return chart_date, rows
    head = [th.get_text(strip=True) for th in table.find("tr").find_all("th")]
    for tr in table.find_all("tr")[1:]:
        tds = tr.find_all("td")
        if len(tds) != len(head):
            continue
        d = dict(zip(head, [td.get_text(" ", strip=True) for td in tds]))
        links = tds[2].find_all("a")
        art = [a for a in links if "/artist/" in a.get("href", "")]
        trk = [a for a in links if "/track/" in a.get("href", "")]
        d["artist"] = art[0].get_text(strip=True) if art else None
        d["title"] = trk[0].get_text(strip=True) if trk else None
        d["track_id"] = re.search(r"track/([A-Za-z0-9]+)\.html", trk[0]["href"]).group(1) if trk else None
        rows.append(d)
    return chart_date, rows


def parse_embed(html):
    """-> dict(name, last_updated, tracks[list of dict(rank,title,artist,track_uri)])."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("embed page without __NEXT_DATA__")
    ent = json.loads(m.group(1))["props"]["pageProps"]["state"]["data"]["entity"]
    attrs = {a.get("key"): a.get("value") for a in ent.get("attributes") or []}
    tracks = [dict(rank=i + 1, title=t.get("title"), artist=t.get("subtitle"), track_uri=t.get("uri"))
              for i, t in enumerate(ent.get("trackList") or [])]
    return dict(name=ent.get("name"), last_updated=attrs.get("last_updated"), attrs=attrs, tracks=tracks)


def embed_chart_date(last_updated, recurrence):
    """Chart date implied by the playlist's last_updated stamp (derived, flagged as such).
    daily: the stream day is the UTC day before the update; weekly: the last Thursday before the update."""
    if not last_updated:
        return None
    d = pd.to_datetime(last_updated, utc=True).date()
    if recurrence == "daily":
        return str(d - dt.timedelta(days=1))
    d1 = d - dt.timedelta(days=1)
    return str(d1 - dt.timedelta(days=(d1.weekday() - 3) % 7))


def parse_billboard(html):
    """-> (chart_date 'YYYY-MM-DD' or None, rows[list of dict(rank,title,artist,last_week,peak,weeks)])."""
    m = re.search(r"Week of ([A-Z][a-z]+ \d{1,2}, \d{4})", html)
    chart_date = pd.to_datetime(m.group(1)).strftime("%Y-%m-%d") if m else None
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for c in soup.select("div.o-chart-results-list-row-container"):
        h3 = c.find("h3")
        if h3 is None:
            continue
        title = h3.get_text(strip=True)
        sp = h3.find_next("span")
        artist = sp.get_text(strip=True) if sp else None
        labels = [x.get_text(strip=True) for x in c.select("li.o-chart-results-list__item span.c-label")]
        rank = int(labels[0]) if labels and labels[0].isdigit() else len(rows) + 1
        nums = []
        if artist in labels:
            nums = labels[labels.index(artist) + 1: labels.index(artist) + 4]
        nums += [None] * (3 - len(nums))
        rows.append(dict(rank=rank, title=title, artist=artist, last_week=nums[0], peak=nums[1], weeks=nums[2]))
    return chart_date, rows


# ---------------------------------------------------------------- polling
def _record(rows, firsts, state, now, source, url, method, status, *, last_modified=None, etag=None,
            updated=None, chart_date=None, cd_quality=None, top1=None, top1_value=None, content_hash=None, error=None):
    """Compare with the stored state, build the log row, and register first-seen events."""
    s = state.setdefault(source, {})
    fs = s.setdefault("first_seen", {})
    new_date = bool(chart_date) and chart_date not in fs
    new_content = bool(content_hash) and content_hash != s.get("content_hash")
    if new_date:
        had_prior = bool(s.get("last_ok_poll_utc"))
        prev = s.get("last_ok_poll_utc")
        fs[chart_date] = now
        brk = None
        if prev:
            brk = round((pd.Timestamp(now) - pd.Timestamp(prev)).total_seconds() / 60, 1)
        firsts.append(dict(
            source=source, chart_date=chart_date, chart_date_quality=cd_quality, first_seen_utc=now,
            last_poll_before_utc=prev, bracket_minutes=brk, source_updated_at_utc=updated, last_modified=last_modified,
            top1=top1, content_hash=content_hash,
            first_seen_quality="observed_transition" if had_prior else "already_published_at_first_poll"))
        log.info("publication: NEW chart date %s on %s (first seen %s, previous poll %s, source stamp %s)",
                 chart_date, source, now, prev, updated)
    rows.append(dict(
        polled_at_utc=now, source=source, url=url, method=method, http_status=status, last_modified=last_modified,
        etag=etag, source_updated_at_utc=updated, chart_date=chart_date, chart_date_quality=cd_quality, top1=top1,
        top1_value=top1_value, content_hash=content_hash, is_new_chart_date=new_date, is_new_content=new_content,
        first_seen_utc=fs.get(chart_date) if chart_date else None, error=error))
    if error is None:
        s["last_ok_poll_utc"] = now
        for k, v in (("last_modified", last_modified), ("etag", etag), ("chart_date", chart_date),
                     ("chart_date_quality", cd_quality), ("top1", top1), ("top1_value", top1_value),
                     ("content_hash", content_hash), ("source_updated_at_utc", updated)):
            if v is not None:
                s[k] = v


def fetch_kworb_page(page):
    """GET one kworb Spotify chart page, cache the raw HTML, return (response, html)."""
    r = http("GET", KWORB_URL.format(page))
    r.encoding = "utf-8"
    return r, r.text


def poll_kworb(rows, firsts, state):
    for page in KWORB_PAGES:
        src, url = f"kworb_spotify_{page}", KWORB_URL.format(page)
        now = iso()
        try:
            s = state.get(src, {})
            h = http("HEAD", url)
            lm, et = h.headers.get("Last-Modified"), h.headers.get("ETag")
            if h.status_code == 200 and lm and lm == s.get("last_modified") and s.get("chart_date"):
                _record(rows, firsts, state, now, src, url, "HEAD", 200, last_modified=lm, etag=et, updated=_lm_iso(lm),
                        chart_date=s.get("chart_date"), cd_quality="page_header_date_carried", top1=s.get("top1"),
                        top1_value=s.get("top1_value"), content_hash=s.get("content_hash"))
                continue
            r, html = fetch_kworb_page(page)
            now = iso()
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            lm, et = r.headers.get("Last-Modified") or lm, r.headers.get("ETag") or et
            cd, trows = parse_kworb_spotify(html)
            if not cd or not trows:
                raise RuntimeError("could not parse chart date / rows")
            ch = sha(html)
            save_raw("kworb_spotify", f"{page}_{cd}_{ch}.html", html)
            t1 = trows[0]
            _record(rows, firsts, state, now, src, url, "GET", 200, last_modified=lm, etag=et, updated=_lm_iso(lm),
                    chart_date=cd, cd_quality="page_header_date", top1=f"{t1['artist']} - {t1['title']}",
                    top1_value=t1.get("Streams", "").replace(",", ""), content_hash=ch)
        except Exception as e:
            log.error("publication: %s failed: %r", src, e)
            _record(rows, firsts, state, now, src, url, "GET", None, error=repr(e)[:300])


def poll_spotify_public(rows, firsts, state):
    now = iso()
    try:
        r = http("GET", SPOTIFY_PUBLIC, headers={"Accept": "application/json"})
        now = iso()
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        j = r.json()
        for c in j.get("chartEntryViewResponses", []):
            dc = c.get("displayChart", {})
            meta = dc.get("chartMetadata", {})
            alias = (meta.get("alias") or "unknown").lower()
            ents = c.get("entries") or []
            ident = []
            for e in ents:
                md = e.get("trackMetadata") or e.get("albumMetadata") or e.get("artistMetadata") or {}
                ident.append(md.get("trackUri") or md.get("albumUri") or md.get("artistUri") or "")
            top1 = None
            if ents:
                md = ents[0].get("trackMetadata") or ents[0].get("albumMetadata") or ents[0].get("artistMetadata") or {}
                top1 = md.get("trackName") or md.get("albumName") or md.get("artistName")
            cd = dc.get("date") or (meta.get("dimensions") or {}).get("latestDate")
            ch = sha("|".join(ident))
            src = f"spotify_public_{alias}"
            if cd and cd not in state.get(src, {}).get("first_seen", {}) and alias.startswith("regional"):
                save_raw("spotify_public", f"charts_{cd}_{sha(r.content)}.json", r.content)
            _record(rows, firsts, state, now, src, SPOTIFY_PUBLIC, "GET", 200,
                    last_modified=r.headers.get("Last-Modified"), etag=r.headers.get("ETag"),
                    updated=_lm_iso(r.headers.get("Last-Modified")), chart_date=cd,
                    cd_quality="api_date_field", top1=top1, content_hash=ch)
    except Exception as e:
        log.error("publication: spotify_public failed: %r", e)
        _record(rows, firsts, state, now, "spotify_public_regional_global_weekly", SPOTIFY_PUBLIC, "GET", None,
                error=repr(e)[:300])


def poll_embeds(rows, firsts, state):
    for name, (pid, rec) in EMBED_PLAYLISTS.items():
        src, url = f"spotify_embed_{name}", EMBED_URL.format(pid)
        now = iso()
        try:
            r = http("GET", url)
            now = iso()
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            r.encoding = "utf-8"
            e = parse_embed(r.text)
            if not e["tracks"]:
                raise RuntimeError("no tracks in embed page")
            ch = sha("|".join(t["track_uri"] or "" for t in e["tracks"]))
            lu = e["last_updated"]
            cd = embed_chart_date(lu, rec)
            if lu and lu != state.get(src, {}).get("source_updated_at_utc"):
                save_raw("spotify_embed", f"{name}_{lu.replace(':', '')}.html", r.text)
            t1 = e["tracks"][0]
            _record(rows, firsts, state, now, src, url, "GET", 200, updated=lu, chart_date=cd,
                    cd_quality="derived_from_last_updated" if cd else None,
                    top1=f"{t1['artist']} - {t1['title']}", content_hash=ch)
        except Exception as ex:
            log.error("publication: %s failed: %r", src, ex)
            _record(rows, firsts, state, now, src, url, "GET", None, error=repr(ex)[:300])


def poll_billboard(rows, firsts, state, force=False):
    src = "billboard_hot100"
    s = state.get(src, {})
    nowt = utcnow()
    last = s.get("last_ok_poll_utc")
    if not force and last and nowt.weekday() not in BILLBOARD_FAST_DAYS:
        if (nowt - pd.Timestamp(last).to_pydatetime()).total_seconds() < BILLBOARD_SLOW_S:
            return
    now = iso()
    try:
        r = http("GET", BILLBOARD_URL)
        now = iso()
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        r.encoding = "utf-8"
        cd, brow = parse_billboard(r.text)
        if not cd or not brow:
            raise RuntimeError("could not parse chart date / rows")
        ch = sha("|".join(f"{b['title']}~{b['artist']}" for b in brow))
        if cd not in s.get("first_seen", {}):
            save_raw("billboard", f"hot100_{cd}_{ch}.html", r.text)
        _record(rows, firsts, state, now, src, BILLBOARD_URL, "GET", 200, chart_date=cd, cd_quality="page_week_of",
                top1=f"{brow[0]['artist']} - {brow[0]['title']}", content_hash=ch)
    except Exception as e:
        log.error("publication: billboard failed: %r", e)
        _record(rows, firsts, state, now, src, BILLBOARD_URL, "GET", None, error=repr(e)[:300])


def poll(force=False):
    """One polling round over all sources. Returns the number of log rows written."""
    state = load_state("publication_state.json")
    rows, firsts = [], []
    for fn in (poll_spotify_public, poll_embeds, poll_kworb):
        try:
            fn(rows, firsts, state)
        except Exception as e:  # belt and braces: a source must never stop the others
            log.error("publication: %s crashed: %r", fn.__name__, e)
    try:
        poll_billboard(rows, firsts, state, force=force)
    except Exception as e:
        log.error("publication: poll_billboard crashed: %r", e)
    if rows:
        append_csv(LOG_CSV, pd.DataFrame(rows), LOG_COLS)
    if firsts:
        append_csv(FIRST_CSV, pd.DataFrame(firsts), FIRST_COLS)
    save_state("publication_state.json", state)
    ok = sum(1 for r in rows if not r["error"])
    log.info("publication: %d rows (%d ok, %d errors), %d new chart dates", len(rows), ok, len(rows) - ok, len(firsts))
    return len(rows)
